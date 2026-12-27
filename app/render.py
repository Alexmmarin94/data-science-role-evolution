"""One interactive report for the Streamlit app and the offline export."""

import base64
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent


def checked(series):
    """External data can only supply ISO dates, counters and plain chart labels."""
    if series["version"] != 1 or not series["days"] or type(series["panel"]) is not int:
        raise ValueError("Invalid timeline")
    previous = ""
    for day in series["days"]:
        stamp = day["date"]
        if stamp <= previous or date.fromisoformat(stamp).isoformat() != stamp:
            raise ValueError("Expected distinct chronological days")
        previous = stamp
        if not (type(day["text"]) is int and type(day["active"]) is int):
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
    return series


def assets():
    return tuple((ROOT / f"atlas.{ext}").read_text() for ext in ("html", "css", "js"))


def offline(series):
    html, css, js = assets()
    payload = base64.b64encode(
        json.dumps(checked(series), ensure_ascii=True, sort_keys=True).encode()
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
