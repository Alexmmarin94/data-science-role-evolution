"""Validate and attach the fixed USAJOBS sample to a daily dashboard."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).parent


def check_federal(archive):
    """Keep annual counts separate from the open-listing series."""
    if (
        set(archive) != {"version", "through", "years"}
        or archive["version"] != 1
        or archive["through"] != "2026-11-30"
        or [a["year"] for a in archive["years"]] != list(range(2022, 2027))
    ):
        raise ValueError("Invalid federal archive period")
    for row in archive["years"]:
        counts = ("n", "unique", "us", "announcements")
        if (
            set(row) != {"year", *counts, "titles", "requested"}
            or any(type(row[c]) is not int for c in counts)
            or not 0 < row["n"] <= row["unique"] <= row["us"] <= row["announcements"]
        ):
            raise ValueError("Invalid federal sample size")
        for field in ("titles", "requested"):
            for label, n in row[field].items():
                if (
                    not re.fullmatch(r"[A-Za-z][A-Za-z0-9 &/.-]{0,100}", label)
                    or type(n) is not int
                    or not 0 < n <= row["n"]
                ):
                    raise ValueError("Invalid federal count")
        if sum(row["titles"].values()) != row["n"]:
            raise ValueError("Invalid federal title distribution")


def dashboard_data(series):
    archive = json.loads((ROOT / "federal.json").read_text())
    check_federal(archive)
    if series["days"][0]["date"] > archive["through"]:
        return {**series, "federal": archive}
    return series
