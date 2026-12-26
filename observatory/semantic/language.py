"""Generate candidate clauses and disambiguate skill mentions in normalized English ads."""

import re

from observatory.signals import TERMS

# Recall gates keep inference bounded. Matching a cue never suffices for a duty.
CUES = {
    "Experimentation": r"a/?b (?:test|experimen)\w*|experiments?|experimentation|experimental design|randomi[sz]ed (?:trial|test)s?|holdout(?:s| groups?)?",
    "Causal inference": r"causal\w*|treatment effects?|incrementality|quasi-experiments?|difference.in.differences|counterfactuals?|propensity score\w*",
    "Predictive modeling": r"predict(?:s|ive|ing|ion)?|forecast(?:s|ing)?|(?:train|fit|tun|build|develop)\w* [^.;]{0,40}models?|classifiers?|recommend(?:er|ation) systems?",
    "Model deployment": r"productioni[sz]\w+|model serving|inference (?:pipelines?|systems?|infrastructure|services?|performance)|(?:deploy\w*|serving|monitor\w*) [^.;]{0,45}models?|models? [^.;]{0,30}production|mlops",
    "Model evaluation": r"(?:llm|model|agent|ai) (?:eval\w*|benchmark\w*|performance|quality|accuracy|safety)|(?:evaluat\w+|benchmark\w*|measur\w+) [^.;]{0,45}(?:models?|llms?|agents?)|evaluation (?:harness\w*|suites?|frameworks?|datasets?)|hallucinations?",
    "Statistical analysis": r"statistical\w*|regression\w*|hypothesis test\w*|bayesian|confidence intervals?|time series|survival analysis",
    "Data pipelines": r"data pipelin\w*|(?:etl|elt)(?: pipelines?)?|data (?:ingestion|transformation|integration)|batch and streaming|data warehous\w*",
    "Reporting & metrics": r"dashboards?|business intelligence|kpis?|(?:product|success|north.star|business|growth) metrics",
    "Generative AI systems": r"retrieval.augmented|rag pipelines?|agentic (?:workflows?|systems?|ai)|(?:ai|llm) agents?|llm.powered|(?:fine.tun\w*|integrat\w*) [^.;]{0,40}(?:llms?|language models?)",
}

SKILLS = {
    **TERMS,
    "Airflow": r"airflow",
    "Snowflake": r"snowflake",
    "Databricks": r"databricks",
    "AWS": r"aws|amazon web services",
    "Azure": r"azure",
    "GCP": r"gcp|google cloud",
    "Docker": r"docker",
    "Kubernetes": r"kubernetes|k8s",
    "scikit-learn": r"scikit-learn|sklearn",
    "A/B testing": r"a/b test(?:ing|s)?",
    "Causal inference": r"causal inference",
    "Statistics": r"statistics|statistical (?:model\w*|analysis|methods)",
    "R": r"(?-i:R)(?!\s*(?:&|and)\s*D\b)(?= programming| language|[,/) ]|$)",
}


def matcher(definitions):
    return re.compile(
        r"\b(?:"
        + "|".join(f"(?P<n{i}>{pat})" for i, pat in enumerate(definitions.values()))
        + r")\b",
        re.IGNORECASE,
    )


# A broad match like "build ... models" must not consume "deploy ML models".
CUE = re.compile("(?=" + matcher(CUES).pattern + ")", re.IGNORECASE)
SKILL = matcher(SKILLS)
HEADINGS = {
    "preferred": r"preferred (?:qualifications|skills|experience)|nice[- ]to[- ]haves?|bonus points|extra credit|desirable qualifications|what sets you apart",
    "required": r"(?:minimum|basic|required|essential) (?:qualifications|skills|experience|requirements)|must[- ]haves?|what you must have",
    "qualification": r"qualifications|requirements|what (?:we(?:'re| are) looking for|you(?:'ll| will) need|you bring)|who you are|you might thrive (?:here|in this role) if|about you|ideal candidate",
    "work": r"(?:key |your |primary )?responsibilities|what you(?:'ll| will) (?:do|build|work on)|your impact|what this job involves|the role|in this role,? you(?:'ll| will)",
    "background": r"about (?:us|the company|the team)|our benefits|benefits and perks|equal opportunity|why join us|compensation and benefits",
}
# Scope case insensitivity to the heading. The next word can start a bullet.
HEADER = re.compile(
    r"\b(?i:"
    + "|".join(f"(?P<{k}>{v})" for k, v in HEADINGS.items())
    + r")\b(?=[:•]|\s+(?:[A-Z0-9•*-]|$)|$)"
)
BREAKS = re.compile(r"(?<=[.!?;])\s+|\s*[•●▪]\s*|\s+-\s+|\n+")
IGNORE = re.compile(
    r"\b(?:equal opportunity|applicant tracking|application screening|recruitment process|screen(?:ing)? (?:candidates|applications)|accommodation|background check|we (?:may )?use ai (?:tools )?to (?:review|screen)|hiring process|regardless of|employment decisions)\b",
    re.IGNORECASE,
)
BONUS = re.compile(
    r"\b(?:preferred|a (?:big )?plus|bonus|nice.to.have|desirable|optional|not required|a strong advantage|ideally)\b",
    re.IGNORECASE,
)
MUST = re.compile(
    r"\b(?:must (?:have|know|be|demonstrate|possess)|required|mandatory|essential|we require)\b",
    re.IGNORECASE,
)
EXPERIENCE = re.compile(
    r"\b(?:experience (?:with|in|\w+ing)|background in|proficien\w* (?:with|in)|familiarity with|knowledge of|understanding of|years? of|ability to|expertise in|strong (?:python|sql)|you have|prior experience)\b",
    re.IGNORECASE,
)
NEGATED = re.compile(
    r"\b(?:do not|will not|won't|never|not responsible|no need to|not (?:be )?expected to|does not|don't)\b",
    re.IGNORECASE,
)
ACT = re.compile(
    r"\b(?:build|create|own|support|design|develop|conduct|run|apply|use|perform|implement|execute|lead|analy[sz]e|deploy|evaluate|monitor|scale|maintain|deliver|optimi[sz]e|measure|productioni[sz]e|train|serve|fine.tune|orchestrate|integrate|benchmark|improve|drive|define|establish|infer|estimate|test|validate|automate|manage|operate|architect|launch|produce|forecast|predict|track|report|assess|building|developing|designing|training|running|creating|deploying|evaluating|conducting|implementing|analy[sz]ing|applying|leading|measuring|maintaining|monitoring)\b",
    re.IGNORECASE,
)
DIRECT = re.compile(
    r"\b(?:you(?:'ll| will)|responsible for|your (?:job|role|mission) (?:is|will))\b",
    re.IGNORECASE,
)
COMPANY = re.compile(
    r"\b(?:we (?:are|build|provide|help|offer|use)|our (?:company|platform|mission|product|customers|team|clients)|customers (?:can|use)|allows? (?:users|customers)|is a leading)\b",
    re.IGNORECASE,
)


def clauses(text):
    text = text.replace("’", "'").replace("–", "-")
    section = "mention"
    start = 0
    for hit in HEADER.finditer(text):
        if not (hit[0][0].isupper() or text.startswith(":", hit.end())):
            continue
        yield from pieces(text[start : hit.start()], section)
        start = hit.end()
        section = hit.lastgroup
    yield from pieces(text[start:], section)


def pieces(text, section):
    for line in BREAKS.split(text):
        line = line.strip(" :.-*")
        if not line:
            continue
        # Some ATSs flatten bullets without punctuation. Split clear new actions.
        for part in re.split(
            r" (?=(?:Build|Develop|Design|Create|Implement|Conduct|Deploy|Own|Analyze|Proficiency in|Experience with|Strong knowledge of|Collaborate with) )",
            line,
        ):
            if part:
                for unit in re.split(
                    r"(?i)(?<=required),\s*(?:and |but )?|(?<=preferred),\s*(?:and |but )?|\s+but\s+(?=[^.]{0,40}(?:optional|preferred|a plus))",
                    part,
                ):
                    yield section, unit


def context(section, line):
    if NEGATED.search(line):
        return "mention"
    if re.search(r"\bno .{1,40} required\b", line, re.IGNORECASE):
        return "mention"
    if BONUS.search(line):
        return "preferred"
    if COMPANY.search(line) and not DIRECT.search(line):
        return "mention"
    if MUST.search(line):
        return "required"
    if DIRECT.search(line):
        return "work"
    if section in ("required", "preferred", "qualification"):
        return section
    if EXPERIENCE.search(line):
        return "qualification"
    if ACT.search(line) and (section == "work" or ACT.match(line)):
        return "work"
    return "mention"


PRIORITY = ("mention", "work", "preferred", "qualification", "required")


def extract(text):
    skills = {}
    duties = []
    for section, line in clauses(text):
        skill_hits = list(SKILL.finditer(line))
        cues = list(CUE.finditer(line))
        if (not skill_hits and not cues) or IGNORE.search(line):
            continue
        kind = context(section, line)
        for hit in skill_hits:
            skill = list(SKILLS)[hit.lastindex - 1]
            if skill not in skills or PRIORITY.index(kind) > PRIORITY.index(
                skills[skill]
            ):
                skills[skill] = kind
        if kind != "work" or not ACT.search(line):
            continue
        for match in cues:
            task = list(CUES)[match.lastindex - 1]
            evidence = line[
                max(0, match.start() - 170) : match.end(match.lastindex) + 150
            ].strip()
            duties.append((task, evidence))
    return skills, list(dict.fromkeys(duties))
