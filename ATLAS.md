# Data Science Atlas

[Latest counts](https://github.com/Alexmmarin94/data-science-role-evolution/tree/history/atlas) · [Download the interactive report](https://raw.githubusercontent.com/Alexmmarin94/data-science-role-evolution/history/atlas/atlas.html) · [Daily series](https://raw.githubusercontent.com/Alexmmarin94/data-science-role-evolution/history/atlas/series.json)

**How many open jobs involve work traditionally done by data scientists? How do their titles and qualifications change?** We follow one set of responsibilities across all occupations. Select a responsibility to trace its connections or a job title to open its profile. The optional Junior view uses the same work criteria.

## How a listing enters the sample

1. Start with one canonical US listing per observation after [deduplication](README.md#method-and-limitations). Use descriptions from Greenhouse, Ashby and Lever, which are retrieved without checking titles. SmartRecruiters only provides text to this collector for preselected titles. Its listings remain in the broader archive.
2. Remove repeated employer boilerplate. Detect work with the [local semantic classifier](SEMANTICS.md) and direct action phrases, including maintaining dashboards and analyzing product metrics. Identify skills in context. The selection function receives text, duties and skill evidence. It has no title, occupation, employer or seniority argument.
3. Require relevant evidence in at least one of six areas. These are modeling and prediction, product and business analysis, dashboards and reporting, experimentation and causal inference, statistical analysis, and model evaluation. Infrastructure, model deployment, data pipelines and generative AI alone are insufficient.
4. Require a relevant tool used at work or listed as a qualification, or at least two quantitative or ML credentials. A preferred or incidental mention alone is insufficient. Area-specific checks reduce false matches, such as monitoring systems or running lab experiments. A single skill alongside a single area needs a direct work phrase and a tool. See [the decision rules](observatory/cohort.py).
5. Only after inclusion, map the advertised title to the first matching occupation in an ordered vocabulary. For example, “Senior Data Scientist, Growth” maps to Data Scientist. The top-line percentage uses the share outside that label and includes unmatched names. “Other titles” groups names outside the vocabulary. The count of recognized labels excludes this residual category. Employer-specific wording and individual titles stay private.

**Junior** covers explicit junior, Jr, new or recent graduate, early career, entry-level and selected level I or 1 titles. Internships, senior and managerial titles are excluded from this subset. The all-levels sample includes internships. A missing seniority label cannot identify an entry-level role. Small samples carry a warning.

## How to read the figures

Each title counts once per listing. Each responsibility counts at most once per listing. One listing can have multiple responsibilities. Ribbon width encodes the number of listings connecting one responsibility with one title group. The sum of links can therefore exceed the number of jobs. The percentages in the skill chart use all matched listings in the selected level as the denominator.

The flow charts show up to eight activities. The six core areas above determine admission. Two additional activities appear only when the semantic classifier finds evidence of building data pipelines or deploying and monitoring models in an already selected ad. A reference to a tool such as Airflow alone cannot establish either duty.

The main chart shows the ten most frequent recognized titles, with alphabetical tie breaks. **More titles** opens a second chart of the remaining titles with at least five jobs each. If only one additional title qualifies, it appears directly in the main chart. The cutoff is a display choice. Rarer titles outside the top ten share a block with unclassified jobs. **View all titles** lists every recognized title separately and preserves the original **Other titles** count.

Each chart has its own ribbon scale. In the second chart, the counts on both sides use only those additional titles. To reduce crossing, the titles are ordered by the average position of the activities they connect to, weighted by job count. Hover over a label to see connected counts on the opposite side.

### Role profiles

Select a named title in either flow chart or **View all titles**. The introduction comes from a [short editorial description](app/role_descriptions.json) of the occupation. The numbers use only matching listings at the selected seniority level. Close the profile or press Escape to return to the title.

The line tracks daily open jobs with that normalized title across common boards. Zero means no matching listing on an observed day. A gap means there was no observation. The responsibility bars use the latest observed day. Each percentage divides the number of listings linking that duty to the title by the total open listings with that title. Percentages can sum to more than 100%. The all-levels profile keeps earlier USAJOBS announcements in a separate section.

### Topics and qualifications

Requested skills combine explicit requirements with other qualifications, including alternatives. Preferred-only skills are shown separately. Work-only and incidental mentions contribute nothing to requested skill counts. The selection criteria favor measurable analytical tools and can affect their apparent prevalence. The vocabulary and English-language heuristics can omit jobs or include adjacent work. The classifier is exploratory and has no independent whole-ad accuracy estimate.

In **Skills & titles over time**, each row shows the share of selected ads in a period. Expand a row for raw counts. The five green points track the federal sample only. Each line starts its scale at zero and uses its own maximum. Shading increases with the share. The purple column shows the latest open jobs. After a second comparable daily observation, expanding a row also shows the daily trend on common boards when both endpoints have at least 20 matches.

Atlas v3 applies the same reporting rules **after** admission to the federal and daily samples. The initial observation and all five federal years were reprocessed. Changing a topic or turning off **Include AI estimates** leaves the selected jobs, title counts and denominators unchanged.

| CSV measure | What one job contributes |
|---|---|
| `mentions` | One direct match for a topic or named method anywhere in the cleaned description. Duties, preferences and incidental references can all count. |
| `inferred` | One additional case if the model found related work and the job had no direct match for that topic. |
| `topics` | The sum of those two disjoint counts. The checkbox changes the display only. |
| `requested` | A subset of direct matches in requirements or qualifications. Inferred cases never enter this count. |
| `preferred` | A direct match in a preference without a stronger qualification, available in the daily CSV. |

Terms overlap. A single ad mentioning both A/B testing and experimental design contributes **one** job to Experimentation. If a term appears in different contexts, the strongest context wins. Direct matches describe wording and can include a negated mention. They cannot establish that the job involves performing the activity.

The topic and qualification views group specific methods and tools within each ad. **Experimentation** includes A/B testing and experimental design. An A/B test compares variants, while other experiments may use different designs. **BI tools** covers Power BI and Tableau, **ML frameworks** covers PyTorch, TensorFlow and scikit-learn, and **Cloud platforms** covers AWS, Azure and GCP. The tool families cover only the named products. Search for a member to find its group, then expand the row for counts by method or product. The detail uses direct mentions in Topics and qualification counts in Qualifications.

For the daily skill rankings and changes, employers' specific software names remain visible and experimentation methods share one row. Both CSVs preserve member counts alongside group counts. These breakdowns overlap and should never be added to the group total.

| Topic | Direct evidence, including examples | Possible additional model evidence |
|---|---|---|
| Experimentation | “Experimentation” alone, A/B testing, experimental design, controlled experiments and randomized trials | Randomly allocating visitors to page versions and comparing conversions |
| A/B testing | A/B test, AB testing, A/B experiment, experimentation A/B, split test | Direct matches only |
| Experimental design | Design of experiments, experimental design, randomized trials | Direct matches only |
| Causal inference | Causal inference, difference-in-differences, regression discontinuity, instrumental variables, synthetic controls, propensity score matching | Estimating the effect of an intervention using matched controls |
| Machine learning | Machine learning, ML, deep learning | Training predictive models using gradient boosting |
| LLMs | LLM, LLMs, large language models | Fine-tuning a transformer to generate text |

The [reporting vocabulary](observatory/concepts.py) extends the [skill dictionary](observatory/semantic/language.py). The [topic classifier](observatory/topics.py) retrieves candidate passages using cues about mechanisms such as assignment or control groups. It ignores common recruitment boilerplate and negated passages. A pinned local MiniLM encoder embeds each candidate and example. The closest positive example must beat the closest counterexample by at least 0.10 in cosine similarity. Minimum positive similarities are 0.54 for experimentation and LLMs, 0.50 for machine learning and 0.44 for causal inference. No descriptions go to an external model.

These are exploratory cutoffs, without calibrated probabilities or an independent accuracy estimate. Candidate retrieval can miss unfamiliar wording. The model can also confuse research, product testing and software evaluation. [Tests](tests/test_semantic.py) check paraphrases and common confusions. A zero means no qualifying matches in the selected sample. It cannot establish that the work was absent.

### Open jobs over time

Each UTC observation counts open listings involving data science across all titles, including unrecognized names. A listing open on Monday and Tuesday contributes one to each count. Adding the two counts would double-count that listing. A change of ten jobs means a net increase of ten open listings. The number of newly published listings cannot be inferred from this difference.

The chart and headline use the same hiring boards on every date. Only compatible collection and Atlas versions are included. When a board fails to respond, the chart recalculates all dates on the remaining common boards. **Daily counts** also shows the original total for every successful board on each date. A successful response may contain zero jobs. Only boards with descriptions contribute to the description count.

The first date establishes the baseline. From the second observation, hover, tap or use the arrow keys to see the total and its change from the first date. Percentage change is omitted when the initial count is zero. Gaps in collection break the line. Counts remain visible even for small samples.

### Changes in titles and skills

The dashboard shows the latest shares and percentage point changes from the first comparable observation. Trend lines use actual observation dates and independent scales. Changes are hidden when either endpoint has fewer than 20 matching jobs. An intermediate observation below that threshold breaks the line. A single date establishes a baseline. Shifts in shares cannot show that a particular employer renamed or replaced a job.

### Federal reference sample

The annual columns in **Skills & titles over time** use two public US Office of Personnel Management APIs, [Historic job announcements](https://developer.usajobs.gov/api-reference/get-api-historicjoa) and [Announcement text](https://developer.usajobs.gov/api-reference/get-api-announcementtext). The sample covers announcements opened from January 2022 through November 2026 in series 1515 (Operations Research), 1530 (Statistics) and 1560 (Data Science). The last year covers eleven months.

1. Retrieve every page for each occupational series and opening year. Match metadata with text by USAJOBS control number. Count announcements listed under multiple series once.
2. Keep ads with at least one US location. Within each year, collapse duplicate combinations of agency, US locations, normalized title text and description. An announcement may cover multiple vacancies.
3. Use the summary, duties, qualifications and education sections. Remove repeated boilerplate by agency and year and apply the same responsibility, corroborating skill, title normalization and qualification rules as the daily report.
4. Divide the number of selected announcements with each title, topic or qualification by all selected announcements opened that year. The annual CSV includes zero counts. Very small samples can vary sharply, especially the 68 matching ads in 2025.

The fixed archive contains 9,635 unique US descriptions, of which 1,343 passed the work and skill checks. Only one description matched the A/B vocabulary before selection. That announcement did not pass the corroborating skill check. The zeros in this row are specific to the selected federal sample. The broader Experimentation row also captures other named methods.

This archive covers a selected group of federal occupations. Hiring policies, standardized education requirements and agency mix can influence the results. The daily sample begins on December 26, 2026 and covers open listings across a different set of employers. The dashed line separates these populations. The dashboard never calculates changes across that boundary or uses these annual observations to reconstruct daily volumes. The archive is shown for all levels only, with its own CSV.

To reproduce the fixed reference sample with the semantic dependencies installed, run `python -m observatory.federal`. The command caches pages privately in `data/retrospective/federal/` and writes the validated counts to `app/federal.json`. New API responses may contain revisions to historical announcements. Daily collection and the Streamlit app use the bundled counts without contacting USAJOBS.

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

The [Streamlit app](https://alexmmarin94-data-science-role-evolutio-appstreamlit-app-snijga.streamlit.app/) only needs [its dependencies](app/requirements.txt) and public aggregates. It caches the public timeline for 15 minutes and refreshes an open session every 30 minutes. On a network or validation error it identifies the dated fallback bundled with the app. The offline HTML contains a snapshot of the same interface.

In the CSV, filter to `measure = volume` for exactly one row per observed date in the selected level, including zero counts. `jobs` gives the total on `common_boards`. `all_reporting_jobs` gives the original total on `reporting_boards`. The remaining rows describe titles, responsibilities and skills as shares of matched jobs on the common boards. Those rows omit zero counts.
