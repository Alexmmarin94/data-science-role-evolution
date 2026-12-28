"""Explore roles, yearly trends and daily trends with streamlit run app/streamlit_app.py."""

import json
from urllib.request import urlopen

import streamlit as st
from render import ROOT, assets
from trend_data import VERSION, checked_hiring, dashboard_data

URL = "https://raw.githubusercontent.com/Alexmmarin94/data-science-role-evolution/history/atlas/hiring.json"
st.set_page_config(page_title="Role Atlas · Data science", page_icon="◈", layout="wide")


@st.cache_data(ttl=900, show_spinner=False)
def fetch(url, version):
    with urlopen(f"{url}?v={version}", timeout=8) as response:
        return checked_hiring(json.load(response))


html, css, js = assets()
descriptions = json.loads((ROOT / "role_descriptions.json").read_text())
atlas = st.components.v2.component(
    "role_atlas",
    html=html,
    css=css,
    js=js
    + """
    export default function({parentElement, data}) {
        drawAtlas(parentElement.querySelector("#atlas"), data, data.initialView);
    }
    """,
)


@st.fragment(run_every="30m")
def report():
    try:
        data = fetch(URL, VERSION)
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        data = checked_hiring(json.loads((ROOT / "baseline.json").read_text()))
        st.info(
            "The live feed is unavailable. Showing the saved snapshot from "
            + data["days"][-1]["date"]
            + "."
        )
    atlas(
        data={
            **dashboard_data(data),
            "roleDescriptions": descriptions,
            "initialView": st.query_params.get("view", "roles"),
        },
        key="atlas",
    )


st.html("""<style>
[data-testid="stHeader"], [data-testid="stToolbar"] {display:none}
[data-testid="stMainBlockContainer"] {max-width:none;padding:0}
[data-testid="stAppViewContainer"] {background:#f7f8fb}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap:0}
</style>""")
report()
