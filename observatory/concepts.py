"""Reporting vocabulary applied only after the work-based inclusion decision."""

import re

from .semantic.language import IGNORE, PRIORITY, SKILLS, clauses, context, matcher

# Additional names for the existing measures, plus separate broader topics.
# The same extra patterns run on both federal and current ads. The original
# skill evidence still drives admission, so terms cannot select their own sample.
ALIASES = {
    "Machine learning": r"(?-i:ML)|(?:machine|deep)[-‐‑–]learning",
    "LLMs": r"large[ -]language[- ]models?",
    "Generative AI": r"generative[- ](?:artificial intelligence|ai)|gen[- ]?ai",
    "Retrieval augmented generation": r"(?-i:RAG)",
    "A/B testing": (
        r"(?:a\s*[/\-]?\s*b(?:/n)?|split)[ -]+(?:tests?|testing|experiments?|experimentation)"
        r"|(?:tests?|testing|experiments?|experimentation)[: -]+a\s*[/\-]\s*b"
        r"|a/b and multivariate test(?:ing|s)?"
    ),
    "Experimentation": r"experimentation",
    "Causal inference": (
        r"causal[- ](?:inference|estimation|analysis|effects?|impacts?|model(?:l?ing|s)?)"
        r"|infer(?:ring)? causality"
        r"|differences?[- ]in[- ]differences?|regression[- ]discontinuity"
        r"|instrumental[- ]variables?|synthetic[- ]controls?|propensity[- ]score[- ](?:matching|weighting)"
    ),
    "Experimental design": (
        r"(?<!non-)(?<!non )experiment(?:al)?[- ]designs?|design of experiments?|design(?:ing)? (?:controlled )?experiments?"
        r"|randomi[sz]ed (?:control(?:led)? )?(?:trials?|experiments?)|controlled experiments?"
    ),
    "Natural language processing": r"natural[- ]language[- ]processing|(?-i:NLP)",
    "scikit-learn": r"scikit learn",
}
TERMS = set(SKILLS) | set(ALIASES)
ALIAS = matcher(ALIASES)
NAMES = tuple(ALIASES)


def concepts(text, skills):
    """Count one occurrence per concept and keep its strongest qualification context."""
    found = dict(skills)
    text = re.sub("[‐‑–]", "-", text)
    for section, line in clauses(text):
        hits = list(ALIAS.finditer(line))
        if not hits or IGNORE.search(line):
            continue
        kind = context(section, line)
        for hit in hits:
            name = NAMES[hit.lastindex - 1]
            if name not in found or PRIORITY.index(kind) > PRIORITY.index(found[name]):
                found[name] = kind
    # A specific design is also evidence for the broader topic, never the reverse.
    for name in ("A/B testing", "Experimental design"):
        if name in found and (
            "Experimentation" not in found
            or PRIORITY.index(found[name]) > PRIORITY.index(found["Experimentation"])
        ):
            found["Experimentation"] = found[name]
    return found
