# Data science work across titles

[Latest report](https://github.com/Alexmmarin94/data-science-role-evolution/tree/history/semantic) · [Download the Spanish comparison](https://raw.githubusercontent.com/Alexmmarin94/data-science-role-evolution/history/semantic/compare.html)

Save the HTML file and open it locally. Choose any two title families and switch between responsibilities, qualifications and other skill contexts. The file contains aggregate counts and runs offline. Each chart uses one observation date.

## How to interpret the series

1. **Titles.** Measure each of the 11 original families as a share of all canonical US ads on boards that responded on both dates. This includes ads without text. Data science includes Decision Science. For text analysis only, six extra groups break out adjacent roles from Other using ordered title rules. A title gets one family. Mixed titles and broad labels can be ambiguous.
2. **Work.** Among ads with a description, count how often a duty appears under a given title family. Also track the share of ads with that duty outside Data science. For example, a high count in software engineering may reflect the size of that group. Compare within-family rates as well. A match for dashboards or data pipelines alone says little about whether a role resembles a Data Scientist.
3. **Skills.** Count the strongest observed context per skill per ad. For the requested profile, combine explicit requirements and general qualifications. Employers can list several acceptable alternatives. A reference to SQL or Python can count toward both skills.
4. **Dates.** The daily summary compares the latest observation with the earliest compatible observation. It uses the same method versions and restricts text measures to boards with descriptions on both dates. A change of 10% to 12% is +2 percentage points. The report omits changes with either denominator under 20. This is a readability cutoff and provides no test of significance.

Results describe the stock of open listings in a selected US panel. The same ad can recur, hiring volume can shift between employers, and the sample overrepresents technology firms. SmartRecruiters descriptions are retrieved only for selected titles. Missing text limits discovery of adjacent work. Two dates can show a difference. Sustained changes across many observations and stable employer groups would be needed to investigate migration of duties. Neither the older project nor the basic lexical counts provide a comparable earlier point for this series.

## Method v1

The [pipeline](observatory/semantic/pipeline.py) reads canonical US ads with nonempty descriptions from the daily snapshot. It suppresses repeated board boilerplate within that subset, detects headings and splits flattened English descriptions into clauses. It filters screening notices, negation, company background and common past-experience statements. Flattened bullets and combined requirements can cause errors.

[Language rules](observatory/semantic/language.py) identify 26 skills. The priority order is **required**, **qualification**, **preferred**, **work**, then **mention**. Required includes minimum requirements sections. Qualification includes experience or proficiency and general candidate criteria. Preferred includes explicit preferences. Work captures use on the job. Mention includes unclear or negated contexts. The labels come from text rules. Each skill occupies only one column per listing.

For responsibilities, a clause must have both a work action and a topic cue. A local [MiniLM encoder](observatory/semantic/encoder.py) embeds a short window around each cue. The analysis covers experimentation, causal inference, predictive modeling, deployment, model evaluation, statistical analysis, data pipelines, reporting and metrics, and generative AI systems. It processes each distinct candidate text once per run.

The [scoring rules](observatory/semantic/model.py) compare the best cosine similarity to authored examples of the work against the best similarity to confusable examples. Common confusions include lab experiments, sales forecasts and software regression tests. The standard minimum similarity is 0.47 with a 0.07 margin. More specific language for the same task uses 0.36 and 0.02. Additional exclusions apply to qualifications, forecasting and generic experimentation. These scores are heuristic, uncalibrated similarities. One ad can match multiple activities, each at most once.

The model is [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41) (Apache 2.0), quantized for CPU inference with ONNX Runtime. The tokenizer and weights are pinned by revision and SHA-256. Mean pooling over up to 128 tokens and L2 normalization yield one vector per text. Scores near thresholds can vary by CPU. No job text is sent to an inference API. Change the semantic version in the pipeline when changing extraction or scoring.

## Initial quality check

During development, a first set of 72 candidate clauses informed the prototype and threshold changes. For a separate diagnostic on the 2026-12-26 baseline, an AI reviewer labeled a different 72 candidate clauses before inspecting their final classifications. Eight distinct candidates were sampled per activity from the earlier extraction, excluding the development sample. All were also present in the final extraction.

The reviewer marked 43 as duties. The classifier accepted 31, of which 27 agreed with the reviewer. It missed 16 reviewer positives, including work on reporting and metrics. The small, equally allocated sample excludes text that never passed candidate selection and tests only the final duty decision. It does not evaluate skill contexts or whole-ad accuracy. These figures are exploratory. Independent human review across sectors, title families and rejected text is still needed.

## Run locally

Collect or restore a matching daily Parquet snapshot and report as described in the [README](README.md). Replace the example date with your UTC observation date.

```bash
uv sync --locked --extra semantic
TEST_ENCODER=1 .venv/bin/python -m pytest -q
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m observatory.semantic 2026-12-26
.venv/bin/python -m observatory.semantic 2026-12-26 --publish /path/to/history-checkout
```

The first encoder run downloads the two pinned files to `data/minilm/`. Subsequent runs reuse verified files. The analysis writes private evidence and skill context Parquet files under `data/semantic/` for local checks. The `--publish` command writes files locally, checks the original public report against the retained daily observation, and validates counts, known labels and denominators. Only the aggregate JSON, summary and self-contained chart belong under `semantic/` on the history branch.

On GitHub Actions the base report is published first, so a model download or inference failure leaves basic coverage available. A repeat run with different base statistics from the retained day skips semantic publication. Review the date at the top of each report. Hosted runners discard posting-level evidence at the end of the run.
