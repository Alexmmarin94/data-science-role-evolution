# Data Science Role Evolution

How does data science work change as employers adopt AI? This observatory follows US job postings across industries, including positions outside conventional data science titles.

[Responsibilities and skill context](https://github.com/Alexmmarin94/data-science-role-evolution/tree/history/semantic) · [Latest daily report](https://github.com/Alexmmarin94/data-science-role-evolution/tree/history) · [Collection runs](https://github.com/Alexmmarin94/data-science-role-evolution/actions/workflows/collect.yml) · [Board panel](configs/boards.csv)

## Questions the data can answer

- Which title families advertise the work? Compare the share of ads for data science, applied science, ML engineering and related roles.
- Which skills appear in ads for a given role? Divide mentions by the number of ads with a description for that role.
- Where else do tasks such as experimentation and causal inference appear? Compare responsibilities by title and the share of matches outside Data science. These measures need review before inferring a shift in responsibility.

A single day establishes a baseline. Each snapshot measures listings visible at collection time. Ads can persist across days and a single listing can cover multiple openings. To compare dates, keep the same method version, intersect successful boards and check text coverage. Daily counts cannot be summed to estimate new jobs.

## Explore the work behind the titles

[Download the interactive comparison in Spanish](https://raw.githubusercontent.com/Alexmmarin94/data-science-role-evolution/history/semantic/compare.html) and open it locally. Choose two title families to compare nine responsibilities and 26 skills as percentages of ads with descriptions. Separate minimum requirements, general qualifications, preferences, on-the-job use and other mentions.

The [semantic analysis](SEMANTICS.md) uses local CPU inference for duties and contextual rules for skills. It runs after the basic report and publishes a separate series. Once there are two comparable dates, the summary tracks title shares, the distribution of work and Data science qualifications across common boards.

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
    print(db.sql("""
        SELECT observed_at[:10] AS day, role, count(*) AS ads
        FROM candidates GROUP BY day, role ORDER BY day, ads DESC
    """))
    print(db.sql("""
        SELECT board, title, first_seen_at, last_seen_at, versions
        FROM jobs ORDER BY first_seen_at DESC LIMIT 10
    """))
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

[GitHub Actions](.github/workflows/collect.yml) schedules collection at **06:23 UTC** on the default branch. GitHub may delay runs. Manual runs use **Run workflow** on main. Relevant pushes exercise four live boards and run offline tests. The scheduled and manual paths process the entire panel.

The workflow validates the aggregate schema and writes one JSON file per UTC day and a current summary on the **history** branch. The first snapshot of the day is retained unless a later run has more successful boards. Below 90% board availability, publication stops. Check the workflow log and the per-board status before drawing comparisons. Changes in a single large board can materially affect totals.

Hosted runners are ephemeral. This public workflow retains only aggregate history. Posting-level longitudinal analysis requires running the collector against a persistent private `data/` directory. No raw job texts, URLs, contact details or individual IDs are published by the workflow.
