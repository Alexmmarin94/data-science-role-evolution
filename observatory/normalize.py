"""Map public job ads to observations. Keep uncertain geography out of US metrics."""

import html
import re
from datetime import UTC, datetime
from hashlib import sha256

US_COUNTRY = re.compile(
    r"\b(?:U\.?S\.?(?:A\b)?|United States(?: of America)?)\b", re.IGNORECASE
)
STATE = re.compile(
    r",\s*(?:AL|AK|AZ|AR|CA|CO|CT|DE|DC|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY)\b(?=\s*(?:$|\d|[(/;|–-]|or\b))"
)
PLACE = re.compile(
    r"\b(?:Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming|District of Columbia|San Francisco|NYC|SF Bay Area|Bay Area|Los Angeles|San Diego|Seattle|Chicago|Austin|Boston|Philadelphia|Atlanta|Houston|Dallas|Denver|Miami|Minneapolis|Brooklyn|Manhattan|Palo Alto|Sunnyvale|Mountain View|San Jose|Santa Clara|Las Vegas|Phoenix|Salt Lake City|Raleigh|Pittsburgh)\b",
    re.IGNORECASE,
)
FOREIGN = re.compile(
    r"\b(?:Canada|Costa Rica|United Kingdom|Australia|Ontario|British Columbia|(?<!New )Mexico|Toronto|Germany|India|France|Brazil|Japan|Colombia|Spain|Ireland|Singapore|Philippines)\b",
    re.IGNORECASE,
)


def geo_evidence(location, country=""):
    """Country codes are authoritative for their own location only."""
    if country:
        return (
            "country"
            if country.upper().strip()
            in {"US", "USA", "UNITED STATES", "UNITED STATES OF AMERICA"}
            else ""
        )
    if US_COUNTRY.search(location):
        return "country_text"
    if (
        FOREIGN.search(location)
        or re.match(
            r"^(?:Toronto|Montreal|Vancouver|Ottawa|Calgary|London), CA$",
            location,
            re.IGNORECASE,
        )
        or re.fullmatch(r"(?:remote|hybrid),\s*CA", location, re.IGNORECASE)
    ):
        return ""
    if STATE.search(location) or PLACE.search(location):
        return "place"
    return ""


def clean(s):
    return " ".join((s or "").split())


TAG = re.compile(r"<[^>]+>")


def strip_html(s):
    return html.unescape(TAG.sub(" ", s or ""))


def ashby_location(item):
    addr = (item.get("address") or {}).get("postalAddress") or {}
    return item.get("location", ""), addr.get("addressCountry", "")


def normalize(b, j, at):
    match b.source:
        case "greenhouse":
            title = j["title"]
            locations = [((j.get("location") or {}).get("name"), "")]
            # Some feeds put only a work mode in location. Never override
            # an explicit foreign location with a company's US headquarters.
            if re.fullmatch(
                r"(?:(?:Hybrid|Remote|In-Office|Distributed|Multiple Locations|N/A|BLANK)[,; ]*)*",
                clean(locations[0][0]),
                re.IGNORECASE,
            ):
                for office in j.get("offices") or []:
                    locations.append((office.get("location") or office.get("name"), ""))
            desc = strip_html(html.unescape(j.get("content") or ""))
            url = j.get("absolute_url")
            date = j.get("first_published")
        case "lever":
            title = j["text"]
            cat = j.get("categories") or {}
            primary = cat.get("location")
            locations = [(primary, j.get("country"))] + [
                (x, "") for x in cat.get("allLocations") or [] if x != primary
            ]
            parts = [j.get("descriptionPlain") or strip_html(j.get("description"))]
            for part in j.get("lists") or []:
                parts.extend([part.get("text"), strip_html(part.get("content"))])
            parts.append(j.get("additionalPlain"))
            desc = " ".join(filter(None, parts))
            url = j.get("hostedUrl")
            date = (
                datetime.fromtimestamp(j["createdAt"] / 1000, UTC).isoformat()
                if j.get("createdAt")
                else None
            )
        case "ashby":
            title = j["title"]
            locations = [
                ashby_location(x) for x in [j, *(j.get("secondaryLocations") or [])]
            ]
            desc = j.get("descriptionPlain") or strip_html(j.get("descriptionHtml"))
            date = j.get("publishedAt")
            url = j.get("jobUrl")
        case "smartrecruiters":
            title = j["name"]
            loc = j.get("location") or {}
            locations = [(loc.get("fullLocation"), loc.get("country"))]
            desc = j.get("detail_text", "")
            date = j.get("releasedDate")
            url = j.get("ref")
    title = clean(title)
    if not title:
        raise ValueError("Missing job title")
    desc = clean(desc)
    evidence = next(
        (
            x
            for place, country in locations
            if (x := geo_evidence(clean(place), country))
        ),
        "",
    )
    location = " | ".join(dict.fromkeys(clean(x) for x, _ in locations if x))
    fingerprint = sha256(f"{title}\n{location}\n{desc}".casefold().encode()).hexdigest()
    return {
        "board": b.key,
        "sector": b.sector,
        "job_id": str(j["id"]),
        "title": title,
        "location": location,
        "evidence": evidence,
        "description": desc,
        "url": url or "",
        "source_date": date or "",
        "observed_at": at,
        "content_hash": fingerprint,
    }
