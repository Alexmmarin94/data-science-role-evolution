"""One interactive report for the Streamlit app and the offline export."""

import base64
import json
from pathlib import Path

ROOT = Path(__file__).parent


def assets():
    return tuple((ROOT / f"atlas.{ext}").read_text() for ext in ("html", "css", "js"))


def offline(series):
    from app.trend_data import checked, dashboard_data

    html, css, js = assets()
    data = dashboard_data(checked(series))
    data["roleDescriptions"] = json.loads((ROOT / "role_descriptions.json").read_text())
    payload = base64.b64encode(
        json.dumps(data, ensure_ascii=True, sort_keys=True).encode()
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
