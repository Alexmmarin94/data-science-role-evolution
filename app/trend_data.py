"""Validate the public daily and annual datasets for Streamlit and offline reports."""

import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent


VERSION = 3
MODELED = {"Experimentation", "Causal inference", "Machine learning", "LLMs"}
# Single source for the extractor, publication checks and both dashboard builds.
TOPIC_GROUPS = {
    "Experimentation": ("A/B testing", "Experimental design"),
    "BI tools": ("Power BI", "Tableau"),
    "ML frameworks": ("PyTorch", "TensorFlow", "scikit-learn"),
    "Cloud platforms": ("AWS", "Azure", "GCP"),
}


def check_topics(group):
    mentions = group["mentions"]
    inferred = group["inferred"]
    requested = group["requested"]
    preferred = group.get("preferred", {})
    if not inferred.keys() <= MODELED or any(
        v + mentions.get(k, 0) > group["n"] for k, v in inferred.items()
    ):
        raise ValueError("Invalid inferred topic counts")
    for key in requested.keys() | preferred.keys():
        if requested.get(key, 0) + preferred.get(key, 0) > mentions.get(key, 0):
            raise ValueError("Inconsistent skill contexts")
    for counts in (mentions, requested):
        for parent, children in TOPIC_GROUPS.items():
            total = counts.get(parent, 0)
            parts = [counts.get(child, 0) for child in children]
            if max(parts) > total or (
                parent != "Experimentation" and total > sum(parts)
            ):
                raise ValueError("Inconsistent topic group counts")


def check_observed(day, panel):
    observed = day["observed"]
    if (
        set(observed) != {"boards", "text", "all", "junior"}
        or any(type(v) is not int for v in observed.values())
        or observed["boards"] < panel
    ):
        raise ValueError("Invalid reporting board counts")
    extra = observed["text"] - day["text"]
    if observed["boards"] == panel and extra != 0:
        raise ValueError("Inconsistent coverage for identical boards")
    extra_junior = observed["junior"] - day["junior"]["n"]
    extra_all = observed["all"] - day["all"]["n"]
    if not 0 <= extra_junior <= extra_all <= extra:
        raise ValueError("Inconsistent totals outside common boards")


def checked(series):
    """External data can only supply ISO dates, counters and plain chart labels."""
    if (
        series["version"] != VERSION
        or not series["days"]
        or type(series["panel"]) is not int
    ):
        raise ValueError("Invalid timeline")
    if series["panel"] < 1:
        raise ValueError("Empty panel")
    previous = ""
    for day in series["days"]:
        stamp = day["date"]
        if stamp <= previous or date.fromisoformat(stamp).isoformat() != stamp:
            raise ValueError("Expected distinct chronological days")
        previous = stamp
        if not (
            type(day["text"]) is int
            and type(day["active"]) is int
            and 0 <= day["active"] <= series["panel"]
        ):
            raise ValueError("Invalid coverage")
        for level in ("all", "junior"):
            g = day[level]
            n = g["n"]
            if type(n) is not int or not 0 <= n <= day["all"]["n"] <= day["text"]:
                raise ValueError("Invalid cohort size")
            for field in (
                "titles",
                "areas",
                "links",
                "mentions",
                "inferred",
                "requested",
                "preferred",
            ):
                for k, v in g[field].items():
                    if (
                        not re.fullmatch(r"[A-Za-z][A-Za-z0-9 &/|.-]{0,100}", k)
                        or type(v) is not int
                        or not 0 < v <= n
                    ):
                        raise ValueError("Invalid chart label or count")
            check_topics(g)
            if sum(g["titles"].values()) != n or sum(g["links"].values()) != sum(
                g["areas"].values()
            ):
                raise ValueError("Inconsistent totals")
        if "observed" in day:
            check_observed(day, series["panel"])
    # Before coverage totals were published, a single observation still
    # covered every responding board. This cannot be inferred for longer series.
    if len(series["days"]) == 1 and "observed" not in series["days"][0]:
        day = series["days"][0]
        observed = {
            "boards": series["panel"],
            "text": day["text"],
            "all": day["all"]["n"],
            "junior": day["junior"]["n"],
        }
        return {**series, "days": [{**day, "observed": observed}]}
    return series


def check_federal(archive):
    """Keep annual counts separate from the open-listing series."""
    if (
        set(archive) != {"version", "through", "years"}
        or archive["version"] != VERSION
        or archive["through"] != "2026-11-30"
        or [a["year"] for a in archive["years"]] != list(range(2022, 2027))
    ):
        raise ValueError("Invalid federal archive period")
    for row in archive["years"]:
        counts = ("n", "unique", "us", "announcements")
        if (
            set(row) != {"year", *counts, "titles", "mentions", "inferred", "requested"}
            or any(type(row[c]) is not int for c in counts)
            or not 0 < row["n"] <= row["unique"] <= row["us"] <= row["announcements"]
        ):
            raise ValueError("Invalid federal sample size")
        for field in ("titles", "mentions", "inferred", "requested"):
            for label, n in row[field].items():
                if (
                    not re.fullmatch(r"[A-Za-z][A-Za-z0-9 &/.-]{0,100}", label)
                    or type(n) is not int
                    or not 0 < n <= row["n"]
                ):
                    raise ValueError("Invalid federal count")
        check_topics(row)
        if sum(row["titles"].values()) != row["n"]:
            raise ValueError("Invalid federal title distribution")


def dashboard_data(series):
    archive = json.loads((ROOT / "federal.json").read_text())
    check_federal(archive)
    series = {**series, "topicGroups": TOPIC_GROUPS}
    if series["days"][0]["date"] > archive["through"]:
        return {**series, "federal": archive}
    return series


def check_title_skills(group):
    totals = {}
    for pair, n in group["titleSkills"].items():
        skill, title = pair.split("|")
        if type(n) is not int or not 0 < n <= group["titles"].get(title, 0):
            raise ValueError("Invalid title-specific qualification count")
        totals[skill] = totals.get(skill, 0) + n
    if totals != group["requested"]:
        raise ValueError("Inconsistent title-specific qualifications")


def checked_hiring(series):
    """Treat the initial observation as a stock, never as an inflow."""
    checked(series)
    for i, day in enumerate(series["days"]):
        for level in ("all", "junior"):
            check_title_skills(day[level])
        if i == 0:
            if day["new"] is not None:
                raise ValueError("Baseline cannot be a daily arrival count")
            continue
        new = day["new"]
        checked(
            {
                "version": VERSION,
                "panel": series["panel"],
                "days": [
                    {
                        **{k: day[k] for k in ("date", "text", "active")},
                        "all": new["all"],
                        "junior": new["junior"],
                    }
                ],
            }
        )
        for level in ("all", "junior"):
            subset, total = new[level], day[level]
            check_title_skills(subset)
            if subset["n"] > total["n"]:
                raise ValueError("More arrivals than open jobs")
            for key in (
                "titles",
                "areas",
                "links",
                "mentions",
                "requested",
                "preferred",
                "inferred",
                "titleSkills",
            ):
                if any(v > total[key].get(k, 0) for k, v in subset[key].items()):
                    raise ValueError("Invalid first-seen subset")
    return series
