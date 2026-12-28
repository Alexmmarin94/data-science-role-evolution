# Data Science Role Evolution

**How many new jobs involve data science, what do employers call them and which skills do they ask for?** Role Atlas finds analytical work in US job descriptions across occupations. It reads the job title only after a listing qualifies.

[Latest Atlas report](https://github.com/Alexmmarin94/data-science-role-evolution/tree/history/atlas) · [Download the interactive HTML](https://raw.githubusercontent.com/Alexmmarin94/data-science-role-evolution/history/atlas/atlas.html) · [Method](ATLAS.md) · [Collection runs](https://github.com/Alexmmarin94/data-science-role-evolution/actions/workflows/collect.yml)

## Explore the dashboard

[Open Role Atlas on Streamlit](https://alexmmarin94-data-science-role-evolutio-appstreamlit-app-snijga.streamlit.app/), save the interactive HTML or run the dashboard locally. No API key or private archive is needed.

```bash
uv run --locked --extra dashboard streamlit run app/streamlit_app.py
```

- **Roles & skills** shows one sample across the headline, chart and skill rankings. **All listings** counts jobs open at the start of the period plus new arrivals on later days. Choose **New only** for first appearances throughout the period. The initial capture establishes a baseline.
- Choose exact dates, all tracked dates or a recent 7, 30 or 90 day window once available. The dashboard starts with up to 30 days. **Junior** limits the sample to explicitly marked entry-level openings.
- Select a responsibility to trace its job titles. Select **more titles** for a second chart of additional titles with at least five jobs each. **View all titles** includes rare names.
- Select a title to see its description, daily counts, responsibilities, requested skills and a LinkedIn search. Use **Other titles to search for** to find alternatives to Data Scientist for a specific activity.
- [**Yearly trends**](https://alexmmarin94-data-science-role-evolutio-appstreamlit-app-snijga.streamlit.app/?view=yearly) shows how topics, skills and job titles changed across 1,343 [USAJOBS postings](ATLAS.md#federal-reference-sample) from January 2022 through November 2026. Select a row for annual counts and method details. This sample covers all levels and has its own CSV.
- **Daily trends** compares the share of open jobs with each title, skill, duty or topic on different dates. Search for A/B testing to find **Experimentation**. In Topics, switch off **Include AI estimates** to see only direct mentions. [How topics are counted](ATLAS.md#topics-and-qualifications)
- **See daily counts** jumps to open jobs and first appearances side by side. Export daily statistics for the selected group as CSV. When two consecutive periods have enough new listings, Daily trends also compares their title and skill shares.
- The date and seniority filters apply to the daily employer sample starting December 26, 2026. Your selections stay in place while you explore the yearly data.

The Atlas uses Greenhouse, Ashby and Lever, where descriptions are collected regardless of title. The [full collection report](https://github.com/Alexmmarin94/data-science-role-evolution/tree/history) also covers SmartRecruiters. Its title-selected descriptions are excluded from the Atlas. [Text signals](SEMANTICS.md) support classification.

## Collect locally

Use Python 3.12 and [uv](https://docs.astral.sh/uv/). No paid API or LLM key is required.

```bash
uv sync --locked
uv run --locked pytest -q
uv run --locked python -m observatory.collect
```

Successful responses are cached by UTC date and board. Rerunning on the same day retries missing feeds and details. A new day builds a new snapshot. To reprocess an existing local capture offline, supply its date with `--replay YYYY-MM-DD`. To test a different panel, specify both `--panel path/to/boards.csv` and a separate output directory with `--data data/experiment`.

| Local path | Contents |
|---|---|
| `data/raw/YYYY-MM-DD/` | Compressed board responses and selected SmartRecruiters detail text |
| `data/snapshots/YYYY-MM-DD.parquet` | US observations, source IDs, original titles, text, dates, locations, hashes and extracted signals |
| `data/observatory.duckdb` | Views over the local Parquet files. Rerun after moving the files to refresh absolute paths. |
| `data/reports/YYYY-MM-DD.json` | Counts, coverage, extraction method and board-level status |

The local dataset stays under the ignored `data/` directory. Keep it private and follow each source's use and retention terms. The repository's MIT license covers the code. Employers retain their rights to listings.

### Query the local history

```python
import duckdb

with duckdb.connect("data/observatory.duckdb", read_only=True) as db:
    print(
        db.sql("""
        SELECT observed_at[:10] AS day, role, count(*) AS ads
        FROM candidates GROUP BY day, role ORDER BY day, ads DESC
    """)
    )
    print(
        db.sql("""
        SELECT board, title, first_seen_at, last_seen_at, versions
        FROM jobs ORDER BY first_seen_at DESC LIMIT 10
    """)
    )
```

`observations` keeps unique board and posting IDs per day. The `jobs` view tracks first and last observations and content changes for each ID. `candidates` includes canonical US ads with a matching title or at least one tracked activity. A missing feed never establishes that an ad closed.

## Sources and coverage

The panel started with 407 public boards in 24 manually assigned sectors. The unit is a hiring board. A parent company can have several brands, and some boards cover multiple subsidiaries. This is a convenience sample with substantial technology and large-employer exposure. Smaller firms, employers on other hiring systems and location-ambiguous remote roles are underrepresented.

| Feed | Retrieval |
|---|---|
| [Greenhouse](https://developers.greenhouse.io/job-board.html) | Public job board with descriptions and offices |
| [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api) | Listed jobs with descriptions and secondary locations |
| [Lever](https://github.com/lever/postings-api) | JSON postings, including duties and qualifications lists |
| [SmartRecruiters](https://developers.smartrecruiters.com/docs/posting-api) | Paginated US listings, then job description and qualifications for matching titles only |

Requests are spaced by at least one second per host, with bounded concurrency, transient error retries and throttling on HTTP 429. Use only public boards appropriate for this research. For panel changes, check the board identity, permitted use, US coverage and industry before editing the CSV. Preserve old panel revisions for historical comparisons.

## Method and limitations

1. **Geography.** Prefer explicit country codes. Otherwise match country names, US place names and state abbreviations. For generic Greenhouse work modes, check offices. Multi-location ads count once if a US location qualifies. Remote alone is insufficient. Geography is heuristic, especially for cities with shared names.
2. **Identity.** Within each board, deduplicate posting IDs. For metrics also collapse identical normalized title, location and nonempty description combinations. The lowest sorted ID is retained. Distinct locations and near-duplicates may remain. Different requisitions sharing identical text may be collapsed.
3. **Basic signals.** [Rules](observatory/signals.py) assign the first matching title family, then count each skill or task at most once per ad. Long sentences (70+ characters) repeated in at least eight ads and over half of a board's US observations are excluded from text matching. This can suppress genuine shared requirements. The separate semantic report adds context to these basic signals.
4. **Dates.** Source dates use Greenhouse first publication, Ashby publication, Lever creation or SmartRecruiters release. Daily reports use UTC observation dates. Source dates are not interchangeable.
5. **Denominators.** `listed` mixes worldwide board results with US-filtered SmartRecruiters listings. Use `us_ads` for title shares and `described` for text analysis. Missing SmartRecruiters detail is never treated as evidence of absent skills. Cross-title discovery outside the matching families relies on the other three feeds.

## Daily automation

[GitHub Actions](.github/workflows/collect.yml) schedules collection at **06:23 UTC** on the default branch. GitHub may delay runs. Manual runs use **Run workflow** on main. Relevant pushes run tests, exercise four live boards and build the work-based sample. The scheduled and manual paths process the entire panel.

The workflow validates the aggregate schema and writes one JSON file per UTC day and a current summary on the **history** branch. The first snapshot of the day is retained unless a later run has more successful boards. Below 90% board availability, publication stops. Check the workflow log and the per-board status before drawing comparisons. Changes in a single large board can materially affect totals.

Hosted runners are ephemeral. The public workflow retains counts and panel-wide [Bloom filters](ATLAS.md#new-jobs-and-selected-periods) to recognize previously observed public postings across runs. Posting-level longitudinal analysis requires running the collector against a persistent private `data/` directory. No raw job texts, URLs, contact details or individual IDs are published by the workflow.
