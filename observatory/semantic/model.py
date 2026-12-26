"""Contrast each candidate clause with positive and confusable examples of the work."""

import re

import numpy as np

from .language import CUES

# Positive and negative prototypes are authored examples, never job ad excerpts.
PROTOTYPES = {
    "Experimentation": (
        [
            "Design and analyze randomized A/B tests to measure the impact of product changes.",
            "Run controlled experiments on customer conversion, measure lift and interpret results.",
            "Design experiments to compare ML models, test hypotheses and evaluate outcomes.",
            "Plan experiments, choose success metrics and calculate sample sizes and statistical power.",
            "Set up product experiments, A/B testing and feature rollouts to improve activation and retention.",
        ],
        [
            "Experiment with new technology, try new ideas and be curious.",
            "Run laboratory experiments on biological samples and chemical materials.",
            "Conduct hardware experiments to verify physical performance and manufacturing tolerances.",
            "We encourage a culture of experimentation and continuous innovation.",
        ],
    ),
    "Causal inference": (
        [
            "Estimate treatment effects with causal inference and quasi-experimental methods.",
            "Measure the incremental lift of marketing campaigns using counterfactual analysis.",
            "Apply causal modeling to estimate the impact of changes on user outcomes.",
            "Plan and run incrementality tests to measure marketing performance, attribution and conversion lift.",
        ],
        [
            "Identify root causes of incidents and implement corrective actions.",
            "Improve pipeline incrementally to meet quarterly sales goals.",
        ],
    ),
    "Predictive modeling": (
        [
            "Build and train machine learning models using data to predict customer behavior.",
            "Develop predictive models and forecasting algorithms for demand using time series data.",
            "Fit classifiers and evaluate model accuracy using training data and feature engineering.",
            "Train and fine-tune deep learning models on large datasets.",
            "Develop statistical models to predict risk, fraud and future outcomes.",
            "Train and optimize neural network models for autonomous systems and perception tasks.",
        ],
        [
            "Maintain an accurate sales pipeline and forecast revenue against account quotas.",
            "Own the budget and lead financial planning, expense forecasts and headcount reporting.",
            "Build financial models for corporate investments and business valuation.",
            "Develop 3D CAD models and structural drawings for hardware components.",
            "Design a business operating model and manage staffing and resource plans.",
            "Build and maintain data models in SQL for the data warehouse.",
            "Forecast inventory, maintain a project schedule and coordinate operations.",
        ],
    ),
    "Model deployment": (
        [
            "Deploy and monitor machine learning models in production and manage model drift.",
            "Optimize inference latency, model serving throughput and reliability on GPUs.",
            "Build scalable ML infrastructure for production model deployment and inference.",
            "Productionize predictive models in low latency services.",
            "Develop high performance inference services and integrate ML models into products.",
        ],
        [
            "Deploy software applications and maintain production systems.",
            "Serve as a role model for other members of the team.",
            "Deploy a new operational model to improve service delivery.",
        ],
    ),
    "Model evaluation": (
        [
            "Evaluate model quality, safety and accuracy on benchmarks and real-world datasets.",
            "Build evaluation harnesses to test language models and measure hallucinations.",
            "Design benchmarks and automated evals for AI agents, LLM responses and model behavior.",
            "Monitor predictive model performance and evaluate predictions against ground truth.",
            "Build evaluation frameworks and benchmarks for multimodal LLM capabilities and AI safety.",
            "Improve machine learning evaluation methods, datasets, model tests and judging pipelines.",
        ],
        [
            "Evaluate employee performance and give feedback.",
            "Benchmark hardware, optimize GPU inference performance and reduce latency.",
            "Measure business performance under the new operating model.",
        ],
    ),
    "Statistical analysis": (
        [
            "Use statistical analysis, regression and hypothesis testing to draw insights from data.",
            "Apply Bayesian statistics and time series methods to quantify uncertainty.",
            "Conduct statistical analysis of clinical trial data and survival outcomes.",
            "Build statistical models to analyze customer data and estimate trends.",
            "Use statistical modeling for economic research, financial risk analysis and pricing.",
        ],
        [
            "Perform statistical process control on manufacturing lines and inspect parts.",
            "Run software regression tests and verify bug fixes.",
            "Prepare routine reports and track operational statistics.",
        ],
    ),
    "Data pipelines": (
        [
            "Build data pipelines for ingestion, cleaning and transformation of large datasets.",
            "Design ETL and ELT workflows to load and maintain a data warehouse.",
            "Implement reliable streaming and batch pipelines for analytics and machine learning.",
            "Build scalable distributed data pipelines with Python to process real time sensor data.",
        ],
        [
            "Manage a sales pipeline and report revenue to leadership.",
            "Sell our data platform and demonstrate data integration products to customers.",
            "Use existing datasets to build a simple report.",
        ],
    ),
    "Reporting & metrics": (
        [
            "Build business intelligence dashboards and automate reporting for decision makers.",
            "Define and analyze key product metrics to guide strategy and measure user engagement.",
            "Develop visualization dashboards and track key performance indicators using SQL.",
            "Design KPI frameworks to measure business outcomes and report insights.",
            "Create interactive dashboards to visualize customer data, product metrics, retention and trends.",
            "Define success metrics and KPIs to measure adoption, quality and customer experience.",
        ],
        [
            "Meet individual sales targets, achieve team KPIs and close deals.",
            "Review daily store metrics, supervise employees and ensure operational targets are met.",
            "Monitor infrastructure health in an existing dashboard and respond to incidents.",
            "Use dashboards to manage team performance and meet productivity targets.",
        ],
    ),
    "Generative AI systems": (
        [
            "Build and deploy AI agents, tool calling and agentic workflows using large language models.",
            "Implement retrieval augmented generation and vector search for LLM applications.",
            "Integrate language models into product features and fine-tune LLMs.",
            "Build automation with AI agents and orchestration frameworks.",
            "Develop AI agents for customer service with retrieval augmented generation and LLMs.",
            "Design and build agentic AI systems, connect tools via MCP and implement RAG pipelines.",
        ],
        [
            "Use AI tools and coding assistants to increase personal productivity.",
            "Sell enterprise AI solutions to customers and develop account plans.",
            "Create marketing content about AI agents and generative AI products.",
        ],
    ),
}

# Require a task-specific cue to use the lower threshold on mixed sentences.
THRESHOLD = 0.47
SPECIFIC = {
    "Experimentation": r"a/?b (?:test|experimen)\w*|randomi[sz]ed|controlled experiments?|experimental design",
    "Causal inference": r"causal (?:inference|method\w*|analy\w*|models?)|quasi.experimental|treatment effects?|incrementality test\w*|difference.in.differences",
    "Predictive modeling": r"(?:predictive|forecasting|machine learning|ml|deep learning) models?|train(?:ing)? (?:\w+ ){0,3}models?",
    "Model deployment": r"model serving|mlops|inference (?:systems?|services?|infrastructure)|(?:ml|machine learning) models? (?:in|into|to) production",
    "Model evaluation": r"(?:model|llm|agent|ai) eval\w*|evaluation (?:harness\w*|frameworks?|datasets?|suites?)|(?:evaluat\w+|benchmark\w*|measur\w+) [^.;]{0,40}(?:llms?|models?)",
    "Statistical analysis": r"statistical (?:models?|modeling|analys\w*|methods?|regressions?)|hypothesis test\w*|bayesian",
    "Data pipelines": r"(?:build|maintain|implement|design|develop|create)\w* [^.;]{0,60}(?:data pipelines?|etl|elt|data ingestion)",
    "Reporting & metrics": r"(?:build|creat|develop|design|defin|establish|automat)\w* [^.;]{0,55}(?:dashboards?|(?:success|product) metrics|kpis?)",
    "Generative AI systems": r"agentic (?:workflows?|systems?)|retrieval.augmented generation|(?:build|develop|design|implement|integrat)\w* [^.;]{0,60}(?:ai agents?|rag pipelines?|llms?)",
}
QUALIFIER = re.compile(
    r"\b(?:depth in|experience (?:\w+ing|with|in)|strong track record|demonstrated ability|years? of|ideal candidate|proven ability|familiarity with|knowledge of)\b",
    re.IGNORECASE,
)
PREDICTION = re.compile(
    r"\b(?:ml|ai|deep learning|machine learning|statistical|predictive|forecasting models?|time.series|training models?|train (?:\w+ ){0,3}models?|classifiers?|algorithms?|neural|recommendation systems?|regression|predict\w+ (?:risk|customer|user|demand))\b",
    re.IGNORECASE,
)
MARGIN = 0.07


def classify(candidates, encoder):
    """Return scores per (task, clause), reusing identical sentences across ads."""
    if not candidates:
        return {}
    if CUES.keys() != PROTOTYPES.keys():
        raise ValueError("Missing task prototypes")
    anchors = [s for pair in PROTOTYPES.values() for group in pair for s in group]
    vectors = dict(zip(anchors, encoder.batch(anchors), strict=True))
    tasks = list(PROTOTYPES)
    texts = sorted({text for task, text in candidates})
    index = {text: i for i, text in enumerate(texts)}
    matrix = encoder.batch(texts)
    result = {}
    for task in tasks:
        subset = sorted(key for key in candidates if key[0] == task)
        if not subset:
            continue
        rows = matrix[[index[text] for _, text in subset]]
        pos, neg = [
            (rows @ np.stack([vectors[a] for a in examples]).T).max(axis=1)
            for examples in PROTOTYPES[task]
        ]
        for key, p, n in zip(subset, pos, neg, strict=True):
            result[key] = (round(float(p), 4), round(float(n), 4))
    return result


def accepted(task, text, score):
    pos, neg = score
    if QUALIFIER.search(text):
        return False
    if task == "Predictive modeling" and not PREDICTION.search(text):
        return False
    if task == "Experimentation" and re.search(
        r"experiments? (?:are not|with new|with different)", text, re.IGNORECASE
    ):
        return False
    specific = re.search(r"\b(?:" + SPECIFIC[task] + r")\b", text, re.IGNORECASE)
    cutoff, margin = (0.36, 0.02) if specific else (THRESHOLD, MARGIN)
    return pos >= cutoff and round(pos - neg, 4) >= margin
