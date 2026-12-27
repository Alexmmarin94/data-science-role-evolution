# Data Science Atlas

[Latest counts](https://github.com/Alexmmarin94/data-science-role-evolution/tree/history/atlas) · [Download the interactive report](https://raw.githubusercontent.com/Alexmmarin94/data-science-role-evolution/history/atlas/atlas.html) · [Daily series](https://raw.githubusercontent.com/Alexmmarin94/data-science-role-evolution/history/atlas/series.json)

**Which titles do employers use for work traditionally done by data scientists? How do the qualifications for that work change?** We follow one set of responsibilities across all occupations. Select a responsibility on the flow chart to see its titles. On a phone, expand a title to see the associated responsibilities. The optional Junior view uses the same work criteria.

## How a listing enters the sample

1. Start with one canonical US listing per observation after [deduplication](README.md#method-and-limitations). Use descriptions from Greenhouse, Ashby and Lever, which are retrieved without checking titles. SmartRecruiters only provides text to this collector for preselected titles. Its listings remain in the broader archive.
2. Remove repeated employer boilerplate. Detect work with the [local semantic classifier](SEMANTICS.md) and direct action phrases, including maintaining dashboards and analyzing product metrics. Identify skills in context. The selection function receives text, duties and skill evidence. It has no title, occupation, employer or seniority argument.
3. Require relevant evidence in at least one of six areas. These are modeling and prediction, product and business analysis, dashboards and reporting, experimentation and causal inference, statistical analysis, and model evaluation. Infrastructure, model deployment, data pipelines and generative AI alone are insufficient.
4. Require a relevant tool used at work or listed as a qualification, or at least two quantitative or ML credentials. A preferred or incidental mention alone is insufficient. Area-specific checks reduce false matches, such as monitoring systems or running lab experiments. A single skill alongside a single area needs a direct work phrase and a tool. See [the decision rules](observatory/cohort.py).
5. Only after inclusion, map the advertised title to the first matching occupation in an ordered vocabulary. For example, “Senior Data Scientist, Growth” maps to Data Scientist. The top-line percentage uses the share outside that label and includes unmatched names. “Other titles” groups names outside the vocabulary. The count of recognized labels excludes this residual category. Employer-specific wording and individual titles stay private.

**Junior** covers explicit junior, Jr, new or recent graduate, early career, entry-level and selected level I or 1 titles. Internships, senior and managerial titles are excluded from this subset. The all-levels sample includes internships. A missing seniority label cannot identify an entry-level role. Small samples carry a warning.

## How to read the figures

Each title counts once per listing. Each responsibility counts at most once per listing. One listing can have multiple responsibilities. Ribbon width encodes the number of listings connecting one responsibility with one title group. The sum of links can therefore exceed the number of jobs. The percentages in the skill chart use all matched listings in the selected level as the denominator.

Requested skills combine explicit requirements with other qualifications, including alternatives. Preferred-only skills are shown separately. Work-only and incidental mentions contribute nothing to requested skill counts. The selection criteria favor measurable analytical tools and can affect their apparent prevalence. The vocabulary and English-language heuristics can omit jobs or include adjacent work. The classifier is exploratory and has no independent whole-ad accuracy estimate.

Each UTC date measures open listings. Compare shares over time on a common panel of boards with successful responses on every included date, using compatible collection and Atlas versions. The series recalculates past shares on that panel as coverage changes. The daily board files keep the original coverage. A board can respond with zero postings. A new employer mix can still affect results. A job that stays open can appear on many dates.

The dashboard shows the latest shares and percentage point changes from the first comparable observation. Trend lines use actual observation dates and independent scales. Changes are hidden when either endpoint has fewer than 20 matching jobs. An intermediate observation below that threshold breaks the line. A single date establishes a baseline. Shifts in shares cannot show that a particular employer renamed or replaced a job.

## Reproduce the report

Run from the repository root with Python 3.12. The collector and semantic stage create the private inputs. Use the date of the local capture.

```bash
uv sync --locked --extra semantic --extra dashboard
.venv/bin/python -m observatory.semantic YYYY-MM-DD
.venv/bin/python -m observatory.atlas YYYY-MM-DD
.venv/bin/python -m observatory.atlas YYYY-MM-DD --publish /path/to/history-checkout
.venv/bin/streamlit run app/streamlit_app.py
```

The publication step verifies the original daily report, board coverage, known labels, sums, junior subset, task-to-title links and skill counts. The history branch holds the daily board aggregates in `atlas/YYYY-MM-DD.json`, along with the compact timeline, summary and self-contained HTML. Change the Atlas version when selection rules, upstream semantic definitions, title labels or seniority definitions change.

The Streamlit app only needs [its dependencies](app/requirements.txt) and public aggregates. It caches the public timeline for 15 minutes and refreshes an open session every 30 minutes. On a network or validation error it identifies the dated fallback bundled with the app. The offline HTML contains a snapshot of the same interface. Its CSV export contains aggregate counts for the selected level. Zero counts are omitted.
