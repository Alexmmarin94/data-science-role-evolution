"""Exploratory lexical signals. A mention is not necessarily a job requirement."""

import re
from collections import Counter

import polars as pl

VERSION = 1
ROLES = {
    "Data science": r"data scien(?:tists?|ce)|decision scien(?:tists?|ce)",
    "Analytics engineering": r"analytics engineers?|analytics engineering",
    "ML operations": r"mlops|ml ops|llmops|ml (?:platform|infrastructure)",
    "Machine learning": r"machine learning|ml engineers?|ml scientists?|deep learning|ai/ml|ml/ai",
    "AI engineering": r"(?:generative |gen[ -]?)?ai (?:engineers?|engineering|developers?|architects?)|llm engineers?|artificial intelligence engineers?|engineers?, (?:generative )?ai",
    "Applied science": r"applied scientists?|applied science",
    "Data engineering": r"data engineers?|data engineering|data (?:platform|infrastructure|architects?)|big data engineers?",
    "Business intelligence": r"business intelligence|bi (?:analysts?|developers?|engineers?)",
    "Data & product analytics": r"(?:data|product|marketing|growth|digital|web|customer insights?) analysts?|analytics|data analysis|analysts?, (?:data|product)",
    "Quantitative research": r"quant(?:itative)? (?:researchers?|research|analysts?|developers?|traders?)",
    "AI research": r"(?:ai|nlp|computer vision|llm|robotics) research(?:ers?| engineers?| scientists?)?|research (?:scientists?|engineers?), (?:ai|nlp|computer vision|llms?)",
}
TERMS = {
    "Python": r"python(?:3)?",
    "SQL": r"sql|t-sql|postgresql|mysql",
    "PyTorch": r"pytorch",
    "TensorFlow": r"tensorflow",
    "Spark": r"apache spark|pyspark",
    "dbt": r"dbt",
    "Power BI": r"power ?bi",
    "Tableau": r"tableau",
    "Machine learning": r"machine learning|deep learning",
    "LLMs": r"large language models?|llms?",
    "Generative AI": r"generative ai|gen[ -]?ai",
    "Retrieval augmented generation": r"retrieval[ -]augmented generation",
    "MLOps": r"mlops|ml ops|llmops",
}
TASKS = {
    "Experimentation": r"a/b test(?:ing|s)?|design(?:ing)? (?:and (?:run|analy[sz]e) )?experiments|experimental design|controlled experiments?",
    "Causal inference": r"causal inference|causal (?:models?|analysis)|difference.in.differences|causal impact",
    "Predictive modeling": r"predictive (?:model(?:s|ing|ling)?|analytics)|forecasting models?|train(?:ing)? (?:machine learning|ml) models?",
    "Model deployment": r"model deployment|deploy(?:ing)? (?:ml |machine learning |predictive )?models|models (?:in|into|to) production|model serving",
    "Model evaluation": r"(?:llm|model) eval(?:uation)?s?|evaluat(?:ing|e) (?:llms|model performance|ai models)",
    "Statistical analysis": r"statistical (?:analysis|analyses|model(?:s|ing|ling)?)|hypothesis testing",
}


def matches(col, pattern):
    return pl.col(col).str.contains(r"(?i)\b(?:" + pattern + r")\b")


# Long sentences shared by the majority of a board are often company intros
# or disclosures about the hiring process. Preserve the full text in storage.
BOUNDARY = re.compile(r"(?<=[.!?])\s+")


def without_templates(texts):
    if len(texts) < 8:
        return texts
    split = [BOUNDARY.split(text) for text in texts]
    frequency = Counter(s for chunks in split for s in set(chunks) if len(s) >= 70)
    templates = {s for s, n in frequency.items() if n >= 8 and n * 2 > len(texts)}
    return [" ".join(s for s in chunks if s not in templates) for chunks in split]


def classify(frame):
    frame = frame.sort(["board", "job_id"])
    cleaned = []
    for group in frame.select("board", "description").partition_by(
        "board", maintain_order=True
    ):
        cleaned.extend(without_templates(group["description"].to_list()))
    frame = frame.with_columns(pl.Series("_analysis", cleaned))
    role = pl.lit("Other")
    for label, pattern in reversed(ROLES.items()):
        role = pl.when(matches("title", pattern)).then(pl.lit(label)).otherwise(role)
    expressions = [role.alias("role")]
    for col, terms in (("skills", TERMS), ("tasks", TASKS)):
        expressions.append(
            pl.concat_list(
                [
                    pl.when(matches("_analysis", p)).then(pl.lit(label))
                    for label, p in terms.items()
                ]
            )
            .list.drop_nulls()
            .alias(col)
        )
    return (
        frame.with_columns(expressions)
        .drop("_analysis")
        .with_columns(
            ((pl.col("role") != "Other") | (pl.col("tasks").list.len() > 0)).alias(
                "candidate"
            )
        )
    )
