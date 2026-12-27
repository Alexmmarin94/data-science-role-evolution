"""One interactive report for the Streamlit app and the offline export."""

import base64
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent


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
    if series["version"] != 1 or not series["days"] or type(series["panel"]) is not int:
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
            for field in ("titles", "areas", "links", "requested", "preferred"):
                for k, v in g[field].items():
                    if (
                        not re.fullmatch(r"[A-Za-z][A-Za-z0-9 &/|.-]{0,100}", k)
                        or type(v) is not int
                        or not 0 < v <= n
                    ):
                        raise ValueError("Invalid chart label or count")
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


def assets():
    return tuple((ROOT / f"atlas.{ext}").read_text() for ext in ("html", "css", "js"))


def offline(series):
    from app.federal_reference import dashboard_data

    html, css, js = assets()
    payload = base64.b64encode(
        json.dumps(
            dashboard_data(checked(series)), ensure_ascii=True, sort_keys=True
        ).encode()
    ).decode()
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Role Atlas · Data science</title><style>body{margin:0;background:#f7f8fb}"
        + css
        + "</style></head><body>"
        + html
        + "<script>"
        + js
        + f'drawAtlas(document.getElementById("atlas"), JSON.parse(atob("{payload}")));'
        + "</script></body></html>\n"
    )
