# Predicting Engagement with YouTube Comments

**EDST 679 — Machine Learning for Data Science**
University of Oregon, College of Education · Fall 2026
Febe Lin

This repository holds the analysis pipeline and the raw data it reads, so the
results can be reproduced end to end from a clone.

---

## Research question

Does a YouTube comment get engagement because of **what it says** or because of
**where it sits** in the comment section?

Engagement is defined as receiving at least one like. Like counts are heavily
right-skewed — a few comments collect many likes and pull the mean up — so the
task is framed as binary classification (`any_engagement`: yes / no) rather than
regression on the raw count.

Content features and structural features are built from the same dataset and
compared on how well each block predicts engagement.

---

## What is in this repository

| Path | What it is |
| --- | --- |
| `R/Youtube_Project_pipeline.qmd` | The analysis. Cleaning, feature building, modelling and evaluation, in one Quarto document. |
| `R/Youtube_Project_pipeline.html` | The knitted output. Open this to read the results without running anything. |
| `R/Predicting Comment Engagement_Febe.pdf` | Written report. |
| `data/raw/youtube_comments/` | The raw data (see below). |

---

## Reproducing the analysis

### Requirements

Developed and knitted under:

- R 4.6.1
- Quarto 1.8.26

Install the R packages:

```r
install.packages(c(
  "jsonlite", "dplyr", "stringr", "stringi", "readr", "tidyr",
  "syuzhet", "caret", "glmnet", "gbm", "rpart", "rpart.plot",
  "ggplot2", "knitr", "ragg"
))
```

`ragg` is the graphics device set in the YAML header (`dev: ragg_png`); the rest
are loaded in the setup chunk.

### Run it

From the repository root:

```bash
quarto render R/Youtube_Project_pipeline.qmd
```

Or open `R/Youtube_Project_pipeline.qmd` in RStudio and click **Render**.

Either works without editing any paths. The setup chunk resolves the data
location itself:

```r
ROOT <- if (dir.exists("data/raw")) "." else ".."
```

so the document finds `data/raw/` whether the working directory is the
repository root or `R/`. A `stopifnot(file.exists(...))` on the two input files
fails loudly and early if the data is missing.

### Reproducibility

`set.seed(679)` is set in the setup chunk and again before each split, resample
and model fit, so the train/test split, cross-validation folds and fitted models
come out identical on every run.

The pipeline writes nothing to disk — every table and figure is produced inside
the rendered document. Running it cannot overwrite the committed outputs.

---

## The data

Comments scraped from one YouTube video (`osxr7xSxsGo`), a news investigation
into surveillance pricing, around 7 July 2026, using the Python script
included here.

| File | Rows | Role |
| --- | --- | --- |
| `osxr7xSxsGo_comments.json` | 14,966 | **Read by the pipeline.** JSONL dump: comment id, text, likes, relative timestamp, reply flag. |
| `osxr7xSxsGo_ANNOTATION_SHEET.csv` | 22,195 | **Read by the pipeline.** Thread structure and parent-comment text. |
| `osxr7xSxsGo_metadata.csv` | 14,786 | Supplementary sidecar: author, channel, votes, parsed time. Not read by the pipeline. |
| `yt_to_annotation_sheet.py` | — | Converts the JSONL dump into the annotation sheet format. |

Comment ids are deduplicated on load, abbreviated like counts (`1.2K`) are
parsed to numbers, relative timestamps (`3 months ago`) become `age_days`, and
reply threads are reconstructed from the id structure.

---

## Data protection

**This repository is private, and needs to stay private.**

The raw files contain YouTube author display names, channel ids and the full
text of public comments. That is personal data about identifiable people who did
not consent to being studied. It is included here only so this analysis can be
verified.

Please do not redistribute it, publish it, or make this repository public. Doing
so would expose the data permanently — GitHub history keeps files even after a
later commit deletes them, so making the repository public and then removing the
data would not undo it.
