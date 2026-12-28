"""Find data science work from descriptions. Read titles only after selection."""

import re
from collections import Counter, defaultdict

import polars as pl

from .concepts import concepts
from .signals import without_templates
from .topics import candidates, infer

VERSION = 3
SOURCES = {"greenhouse", "lever", "ashby"}
LEVELS = ("all", "junior")

# A responsibility plus relevant evidence of analytical skills is needed.
# Supplement the semantic labels with direct work phrases missed in flattened ads.
AREAS = {
    "Modeling & prediction": r"(?:predictive (?:models?|modell?ing|analytics)|forecasting models?|(?:machine learning|ml|statistical|propensity|risk|recommendation|fraud|classification|regression|time.series|ranking|deep learning|churn) (?:algorithms?|models?|systems?)|recommender systems?|demand forecasts?|model training|feature engineering)",
    "Product & business analysis": r"(?:product analytics|(?:product|user|customer|business|growth|conversion|performance|retention|engagement|funnel|adoption|behavioral|behavioural) (?:data|metrics?|behaviou?r|trends?|patterns?|insights?|journeys?)|cohort analys(?:is|es)|(?:conversion|sales|product) funnels?|(?:complex|large|structured|observational|transactional|multidimensional) data(?:sets?| sets?)?|actionable insights|exploratory data analysis|ad.hoc analys(?:is|es)|data.driven insights)",
    "Dashboards & reporting": r"(?:(?:tableau|looker|power ?bi|analytics|reporting|data) (?:reports?|solutions?|visuali[sz]ations?)|dashboards?|(?:self.service|automated|analytical|bi) report(?:ing|s)|reporting (?:pipelines?|frameworks?|tools?)|kpi (?:reports?|frameworks?))",
    "Experimentation & causality": r"(?:a/?b test\w*|(?:controlled |online |product |randomi[sz]ed )?experiments?|experimentation|causal (?:inference|analysis|methods?|impact)|incrementality test\w*|hypothesis test\w*|treatment effects?)",
    "Statistical analysis": r"(?:statistical (?:analys\w*|inference|methods?|models?|modeling|techniques?|tests?)|regression (?:models?|analys\w*)|bayesian (?:model\w*|statisti\w*|methods?)|time.series analys\w*)",
    "Model evaluation": r"(?:(?:ml|ai|llm|model) (?:evaluation\w*|quality|accuracy|predictions?)|(?:prediction|classification) accuracy|model performance)",
}
DUTY_AREAS = {
    "Predictive modeling": "Modeling & prediction",
    "Experimentation": "Experimentation & causality",
    "Causal inference": "Experimentation & causality",
    "Statistical analysis": "Statistical analysis",
    "Reporting & metrics": "Dashboards & reporting",
    "Model evaluation": "Model evaluation",
}
ACTION = re.compile(
    r"\b(?:analy[sz]|creat|defin|improv|optimi[sz]|evaluat|generat|deriv|measur|execut|automat|manag|investigat|explor|translat)(?:e|ing)\b|\b(?:design|build|develop|conduct|maintain|apply|train|implement|deliver|monitor|interpret|extract|uncover|run|own|perform|test|lead|model|deploy)(?:ing)?\b",
    re.IGNORECASE,
)
TOPIC = re.compile(
    r"\b(?:"
    + "|".join(f"(?P<a{i}>{p})" for i, p in enumerate(AREAS.values()))
    + r")\b",
    re.IGNORECASE,
)
PAST = re.compile(
    r"\b(?:experience (?:in |with |of )?|ability to |knowledge of |familiarity with |proficiency in |how to |not (?:required to |expected to )?|do not |will not |won't |never |we |clients |customers |our (?:team|company|platform) )$",
    re.IGNORECASE,
)
BAD_CONTEXT = re.compile(
    r"\b(?:background check|hiring process|candidate screening|(?:hardware|laboratory|lab|chemical) experiments?|sales quota|regression testing|system health|observability|incident response)\b",
    re.IGNORECASE,
)
QUANT = {"Statistics", "A/B testing", "Causal inference", "R", "scikit-learn"}
ML = {"Machine learning", "PyTorch", "TensorFlow", "scikit-learn"}
ANALYSIS = {"SQL", "Power BI", "Tableau", "dbt", "R"}
CORE = QUANT | ANALYSIS | ML | {"Python", "Spark"}
AREA_NAMES = tuple(AREAS)
# Report adjacent duties only after an ad qualifies for the core sample.
SUPPORTING = {"Data pipelines", "Model deployment"}


def responsibilities(text, duties, skills):
    """No title, existing title family, employer or seniority input."""
    relevant = {
        s for s, c in skills.items() if c in ("required", "qualification", "work")
    }
    tools = relevant & (
        ANALYSIS | {"Python", "Spark", "PyTorch", "TensorFlow", "scikit-learn"}
    )
    credentials = {
        k for k in relevant & CORE if skills[k] in ("required", "qualification")
    }
    if not tools and len(credentials & (QUANT | ML)) < 2:
        return set()
    areas = {DUTY_AREAS[t] for t in duties if t in DUTY_AREAS}
    direct = set()
    for topic in TOPIC.finditer(text):
        area = AREA_NAMES[int(topic.lastgroup[1:])]
        if area in areas:
            continue
        left = text[max(0, topic.start() - 115) : topic.start()]
        clause = re.split(r"[.;!?•]|\s-\s", left)[-1]
        if BAD_CONTEXT.search(clause + text[topic.start() : topic.end() + 32]):
            continue
        # A nearby work verb is needed. A list of technologies is insufficient.
        verbs = list(ACTION.finditer(clause))
        if (
            not verbs
            or PAST.search(clause[: verbs[-1].start()])
            or len(clause) - verbs[-1].end() > 65
        ):
            continue
        if re.search(r"\b(?:not|never|no|without)\b", clause, re.IGNORECASE):
            continue
        relation = clause[verbs[-1].end() :]
        if re.search(
            r"\b(?:tools? for|infrastructure|platform|support|enable|assist|view|using|used for|experience|software|customer.s)\b",
            relation,
            re.IGNORECASE,
        ):
            continue
        if (
            area == "Experimentation & causality"
            and topic[0].lower() in {"experiment", "experiments", "experimentation"}
            and not relevant & {"A/B testing", "Causal inference", "Statistics"}
        ):
            continue
        if len(relation) < 32 and re.match(
            r"analy|maintain|build|creat|automat|train|develop|conduct|design",
            verbs[-1][0],
            re.IGNORECASE,
        ):
            direct.add(area)
        areas.add(area)
    modeling, product, reporting, experiments, stats, evaluation = AREA_NAMES
    # Distinguish BI from IT monitoring, and model assessment from generic AI usage.
    if not (relevant & ANALYSIS or relevant & QUANT):
        areas -= {reporting, product}
    if not relevant & (QUANT | {"SQL"}) and not areas & {modeling, stats}:
        areas.discard(experiments)
    if not relevant & (ML | QUANT) and modeling not in areas:
        areas.discard(evaluation)
    if not relevant & (ML | QUANT | {"Python", "Spark"}):
        areas -= {modeling, stats}
    # Avoid counting a skill that merely repeats the topic as corroboration.
    if (
        len(areas) == 1
        and len(relevant & CORE) < 2
        and (not areas & direct or not tools)
    ):
        return set()
    if areas == {experiments} and not relevant & {
        "SQL",
        "Causal inference",
        "A/B testing",
    }:
        return set()
    if areas == {evaluation} and not relevant & ML:
        return set()
    return areas | (duties & SUPPORTING) if areas else set()


# The public vocabulary contains normalized occupation names only. First match wins.
OCCUPATIONS = {
    "Data Scientist": r"data scientists?",
    "Decision Scientist": r"decision scientists?",
    "Data Science Manager": r"(?:head|manager|director|lead|vp)(?: of|,)? (?:product )?data science|data science (?:manager|lead|director)",
    "Data Science Intern": r"data science intern",
    "ML Infrastructure Engineer": r"(?:machine learning|ml) (?:infrastructure|platform) engineer",
    "Machine Learning Engineer": r"(?:machine learning|ml|ai/ml|ml/ai) engineer(?:s|ing)?|engineer,? (?:machine learning|ml|ai/ml)",
    "Machine Learning Scientist": r"(?:machine learning|ml) scientist",
    "Applied Scientist": r"applied scientists?",
    "Research Scientist": r"research scientists?",
    "Research Engineer": r"research engineers?",
    "AI Engineer": r"(?:gen(?:erative)? ?ai|ai|llm) engineer(?:s|ing)?|engineer,? (?:generative )?ai",
    "Analytics Engineer": r"analytics engineers?",
    "Data Engineer": r"data engineers?",
    "Business Intelligence Analyst": r"(?:business intelligence|bi) analysts?",
    "Business Intelligence Engineer": r"(?:business intelligence|bi) (?:engineers?|developers?)",
    "Product Analyst": r"product analysts?|analyst,? product(?: analytics)?",
    "Data Analyst": r"data analysts?|analyst,? data(?: analytics)?",
    "Business Analyst": r"business analysts?",
    "Marketing Analyst": r"(?:marketing|growth) analysts?|analyst,? (?:growth|marketing)",
    "Quantitative Researcher": r"quant(?:itative)? researchers?",
    "Quantitative Analyst": r"quant(?:itative)? analysts?",
    "Software Engineer": r"software engineers?|(?:backend|full.stack|front.end|platform) engineers?",
    "Product Manager": r"product managers?|manager,? product",
    "Analytics Manager": r"analytics manager|manager,? (?:of )?(?:product |marketing )?analytics",
    "Financial Analyst": r"financial analysts?|finance analysts?",
    "Operations Analyst": r"operations analysts?",
    "Risk Analyst": r"risk analysts?",
    "Statistician": r"(?:bio)?statisticians?",
    "Economist": r"economists?",
    "Machine Learning Researcher": r"(?:machine learning|ml|deep learning) researchers?",
    "Member of Technical Staff": r"member of technical staff",
    "Engineering Manager": r"engineering manager|manager,? engineering",
    "Researcher": r"researchers?",
    "Marketing Manager": r"marketing manager|manager,? (?:growth|marketing)",
    "Finance Manager": r"finance manager|manager,? finance",
    "Analytics Lead": r"analytics lead|lead,? analytics",
    "Program Manager": r"program manager",
    "Strategy & Operations": r"strategy (?:and|&) operations|operations (?:and|&) strategy",
    "Business Operations": r"business operations",
    "Solutions Architect": r"solutions? architects?",
    "Forward Deployed Engineer": r"forward deployed (?:ai )?engineer|fde",
    "Growth Manager": r"growth manager|manager,? growth",
    "Actuary": r"actuar(?:y|ial)",
    "Operations Manager": r"operations manager|manager,? (?:core )?operations",
    "Systems Engineer": r"systems engineer",
    "Analyst": r"analysts?",
    "Scientist": r"scientists?",
}
TITLES = {
    name: re.compile(r"\b(?:" + pat + r")\b", re.IGNORECASE)
    for name, pat in OCCUPATIONS.items()
}
OTHER = "Other titles"
JUNIOR = re.compile(
    r"\b(?:junior|jr|entry[ -]level|new grad(?:uate)?s?|early career|recent grad(?:uate)?s?|(?:scientist|engineer|analyst|researcher|statistician) (?:i|1))\b",
    re.IGNORECASE,
)
SENIOR = re.compile(
    r"\b(?:senior|sr|lead|staff|principal|head|director|manager|intern(?:ship)?|vp)\b",
    re.IGNORECASE,
)


def occupation(title):
    return next((name for name, rx in TITLES.items() if rx.search(title)), OTHER)


def is_junior(title):
    return bool(JUNIOR.search(title) and not SENIOR.search(title))


def empty():
    return {
        "n": 0,
        "titles": Counter(),
        "areas": Counter(),
        "links": Counter(),
        "mentions": Counter(),
        "inferred": Counter(),
        "requested": Counter(),
        "preferred": Counter(),
    }


def record(group, label, areas, skills):
    group["n"] += 1
    group["titles"][label] += 1
    group["areas"].update(areas)
    group["links"].update(f"{area}|{label}" for area in areas)
    group["mentions"].update(skills.keys())
    for skill, kind in skills.items():
        if kind in ("required", "qualification"):
            group["requested"][skill] += 1
        elif kind == "preferred":
            group["preferred"][skill] += 1


def eligible(coverage):
    return {
        b: info["described"]
        for b, info in coverage["boards"].items()
        if info["status"] == "ok" and b.split("/", 1)[0] in SOURCES
    }


def classify_ads(
    frame, evidence, skill_rows, coverage, encoder=None, selected_ads=None
):
    """Join only on source and job ID. Never reuse the old family column."""
    counts = eligible(coverage)
    boards = {
        b: {"text": n, **{level: empty() for level in LEVELS}}
        for b, n in counts.items()
    }
    duties = defaultdict(set)
    if evidence.height:
        for b, i, t in (
            evidence.filter("accepted").select("board", "job_id", "task").iter_rows()
        ):
            duties[b, i].add(t)
    skills = defaultdict(dict)
    if skill_rows.height:
        for b, i, s, c in skill_rows.select(
            "board", "job_id", "skill", "context"
        ).iter_rows():
            skills[b, i][s] = c
    selected = frame.filter(
        pl.col("canonical")
        & pl.col("description").ne("")
        & pl.col("board").is_in(list(counts))
    )
    if Counter(selected["board"]) != Counter(counts):
        raise ValueError("Text coverage does not match the capture")
    pending = []
    for group in selected.select(
        "board", "job_id", "description", "title"
    ).partition_by("board"):
        cleaned = without_templates(group["description"].to_list())
        for (b, i, title), text in zip(
            group.select("board", "job_id", "title").iter_rows(), cleaned, strict=True
        ):
            labels = skills[b, i]
            areas = responsibilities(text, duties[b, i], labels)
            if areas:
                labels = concepts(text, labels)
                name = occupation(title)
                record(boards[b]["all"], name, areas, labels)
                junior = is_junior(title)
                if junior:
                    record(boards[b]["junior"], name, areas, labels)
                if selected_ads is not None:
                    selected_ads.append(
                        {
                            "board": b,
                            "job_id": i,
                            "title": name,
                            "junior": junior,
                            "areas": sorted(areas),
                            "skills": labels,
                            "topics": [],
                        }
                    )
                if encoder is not None:
                    pending.append((b, junior, list(candidates(text, labels))))
    if pending:
        matches = infer([pairs for _, _, pairs in pending], encoder)
        for index, ((board, junior, _), topics) in enumerate(
            zip(pending, matches, strict=True)
        ):
            if selected_ads is not None:
                selected_ads[index]["topics"] = sorted(topics)
            boards[board]["all"]["inferred"].update(topics)
            if junior:
                boards[board]["junior"]["inferred"].update(topics)
    return {"date": coverage["date"], "version": VERSION, "boards": boards}


def extract_day(data, coverage, selected_ads=None):
    from .semantic.encoder import Encoder

    day = coverage["date"]
    return classify_ads(
        pl.read_parquet(
            data / "snapshots" / f"{day}.parquet",
            columns=["board", "job_id", "canonical", "title", "description"],
        ),
        pl.read_parquet(data / "semantic" / f"{day}.evidence.parquet"),
        pl.read_parquet(data / "semantic" / f"{day}.skills.parquet"),
        coverage,
        encoder=Encoder(data / "minilm"),
        selected_ads=selected_ads,
    )
