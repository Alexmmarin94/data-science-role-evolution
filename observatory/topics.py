"""Find semantic evidence of a topic when no direct name occurs in an ad.

Candidates describe possible mechanisms. A match needs semantic similarity to
a positive example and a margin over hard negatives, never just a cue word.
"""

import re

from .semantic.language import IGNORE, NEGATED, clauses

# Each entry has a retrieval pattern, examples of the work, and confounders.
TOPICS = {
    "Experimentation": (
        (
            r"experiment\w*|randomi[sz]\w*|random(?:ly)? (?:assign|split|allocat)\w*|hold[ -]?out\w*|"
            r"control (?:arm|group|cohort)s?|treatment groups?|two versions|test and control|"
            r"test groups?|variants?|split\w* (?:users|traffic|visitors|customers)|multivariate test\w*|"
            r"(?:test|compar\w+|evaluat\w+) (?:the )?(?:impact of|two|different|alternative|new)\b|"
            r"traffic allocation|incrementality|test and learn"
        ),
        [
            "Randomly assign users to different groups and measure how a product change affects conversions.",
            "Compare outcomes between treatment and control groups to evaluate a new feature.",
            "Design and run experiments and analyze results to guide product decisions.",
            "Split traffic between two versions to compare click through rates.",
            "Use holdout groups to test the impact of marketing campaigns on sales.",
            "Design randomized studies, calculate sample size and statistical power for trials.",
            "Run multivariate tests of product variants and measure changes in user behavior.",
        ],
        [
            "Experiment with new software, tools and emerging technologies.",
            "Be willing to try new approaches, rapidly iterate and experiment.",
            "Own a project from its first prototype to launch and production.",
            "Run laboratory experiments on biological samples.",
            "Conduct experimental tests of military equipment and hardware.",
            "Experimental psychology, chemistry, psychometrics and other academic coursework.",
            "Estimate sample sizes for household surveys and quality assurance audits.",
            "Evaluate performance on a held out test set to validate model accuracy.",
            "Apply experimental methods to engineering simulation and research.",
            "Compare different models on benchmark datasets.",
            "Test new software releases for bugs and system reliability.",
        ],
    ),
    "Causal inference": (
        (
            r"caus\w*|counterfactual\w*|incremental\w*|propensity|natural experiments?|quasi[- ]?experiment\w*|"
            r"treatment effects?|matched (?:controls|groups)|(?:isolate|estimat\w+|measur\w+) (?:the )?(?:effect|impact|lift)"
        ),
        [
            "Estimate the treatment effect of interventions using matched controls and counterfactual analysis.",
            "Measure the incremental lift attributable to a campaign using holdout groups.",
            "Isolate the impact of policy changes on outcomes by controlling for confounders.",
            "Evaluate the effect of interventions through quasi-experimental methods.",
            "Estimate causal relationships using propensity scores and treatment weighting.",
        ],
        [
            "Identify and fix the root causes of system incidents.",
            "Deliver incremental software improvements and product updates.",
            "Monitor business impact and track key performance indicators.",
            "Predict purchase propensity using customer segmentation.",
            "Measure the impact of data science work on our business.",
        ],
    ),
    "Machine learning": (
        (
            r"neural (?:net\w*|architecture\w*)|classifiers?|random forests?|gradient boost\w*|"
            r"train\w*\b.{0,45}\bmodels?|predictive models?|recommender systems?|reinforcement learning"
        ),
        [
            "Train models on labeled data to make predictions for new examples.",
            "Build predictive models using random forests, gradient boosting and classification algorithms.",
            "Develop and train neural networks and deep learning architectures.",
            "Build and evaluate recommendation systems for personalized ranking.",
        ],
        [
            "Deliver training on business operating models to employees.",
            "Deploy models and support model serving infrastructure.",
            "Develop financial business models and sales forecasts.",
            "Create data models and relational database schemas.",
        ],
    ),
    "LLMs": (
        (
            r"language models?|prompt\w*|(?:chat)?gpt\w*|llama|claude|text generation|"
            r"fine[- ]?tun\w*|pre[- ]?trained transformers?|chatbots?|conversational ai"
        ),
        [
            "Fine tune a pretrained transformer language model for text generation.",
            "Engineer prompts for GPT models and evaluate the quality of generated responses.",
            "Develop conversational applications using Claude, Llama or ChatGPT models.",
            "Evaluate hallucinations and safety of generated text from language models.",
        ],
        [
            "Respond promptly to questions and perform duties in a timely manner.",
            "Fine tune database performance and optimize software.",
            "Build rule based chatbots and automated workflows.",
            "Classify text with traditional natural language processing.",
            "Use computer vision models to generate images.",
        ],
    ),
}
GATES = {
    k: re.compile(r"\b(?:" + v[0] + r")\b", re.IGNORECASE) for k, v in TOPICS.items()
}


def candidates(text, names):
    gates = [(k, pattern) for k, pattern in GATES.items() if k not in names]
    for _, line in clauses(text):
        if len(line) < 24 or IGNORE.search(line) or NEGATED.search(line):
            continue
        for key, pattern in gates:
            hit = pattern.search(line)
            if hit:
                yield key, line[max(0, hit.start() - 130) : hit.end() + 155]


def score(pairs, encoder):
    import numpy as np

    pairs = sorted(set(pairs))
    if not pairs:
        return {}
    examples = [
        s for _, positive, negative in TOPICS.values() for s in positive + negative
    ]
    vectors = dict(zip(examples, encoder.batch(examples), strict=True))
    texts = sorted({text for _, text in pairs})
    vectors.update(zip(texts, encoder.batch(texts), strict=True))
    scores = {}
    for key, (_, yes, no) in TOPICS.items():
        subset = [pair for pair in pairs if pair[0] == key]
        if not subset:
            continue
        X = np.stack([vectors[t] for _, t in subset])
        pos, neg = [
            (X @ np.stack([vectors[t] for t in anchors]).T).max(axis=1)
            for anchors in (yes, no)
        ]
        for pair, p, n in zip(subset, pos, neg, strict=True):
            scores[pair] = round(float(p), 4), round(float(n), 4)
    return scores


# These are similarity cutoffs, not probabilities. Only evidence beyond the
# explicit vocabulary is scored. An ad contributes at most one vote per topic.
MIN_SCORE = {
    "Experimentation": 0.54,
    "Causal inference": 0.44,
    "Machine learning": 0.50,
    "LLMs": 0.54,
}


def qualifies(key, scores):
    pos, neg = scores
    return pos >= MIN_SCORE[key] and round(pos - neg, 4) >= 0.10


def infer(groups, encoder):
    scores = score({pair for group in groups for pair in group}, encoder)
    return [
        {key for key, text in group if qualifies(key, scores[key, text])}
        for group in groups
    ]
