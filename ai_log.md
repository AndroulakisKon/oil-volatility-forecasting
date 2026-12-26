# AI Disclosure

**Project:** Forecasting Crude Oil Volatility: Do Implied Volatility, Fundamentals and Geopolitical Risk Beat the HAR Model?
**Author:** Konstantinos Androulakis
**Course:** Advanced Data Analytics, HEC Lausanne (Prof. D. Karyampas), autumn 2026

---

## Summary

Throughout this project I used Claude (Anthropic) as a supportive technical assistant. I defined the tasks; the AI helped with specific parts of the implementation and acted as a reviewer.Its main contributions were to the organisation of the codebase, the speed of the pipeline, the implementation of the Gaussian Process functions and the review of my methodology. Every decision on the research question, the data, the model design and the interpretation of results was mine. All AI-assisted code was read, tested and, where needed, corrected by me.

---

## Use of AI by stage

| Stage | File | Role of the AI |
|---|---|---|
| Data download | `01_get_data.py` | Code review; suggested two safeguards (validating each download before it is saved, preserving original retrieval dates in `sources.csv`), which I assessed and implemented |
| Cleaning | `02_clean.ipynb` | Review of the publication-date alignment for look-ahead risk |
| Modelling | `03_model.ipynb` | Review of the evaluation code; discussion of HAC errors, the Diebold–Mariano test and GP diagnostics |
| Robustness (post-test) | `03b_robustness.ipynb` | Support for the post-test timing audit (EIA release dates, GPR publication day, OVX/VIX closing time) and the implementation of several checks |
| Figures and tables | `04_figures.ipynb` | Support for the plotting layout (colour-blind palette, log-scale axes) and the `to_tex` table writer |
| Shared functions | `helpers.py` | Organisation of shared code and performance improvements. Helped me implement the Gaussian Process functions `make_gp()` and `fit_gp()`: the kernel, the five fits on every fifth week, and their combination into one forecast mean and variance |
| Debugging | all files | Explaining Python, pandas, statsmodels and scikit-learn error messages |

---

## Where AI added value

**1. Project architecture**
The most significant contribution was organisational. With the AI's help I arrived at a clear, stage-based structure: one file per stage of the analysis, a single `helpers.py` for all shared functions, and one place for every constant and feature group. As a result, each stage can be rerun on its own and every model variant uses identical data and code. A reader can follow the analysis from the raw files to the final figures.

**2. Performance**
At first, several steps were slow enough to limit how often I could rerun the analysis. The AI helped me identify the bottlenecks and replace them with more efficient implementations. The whole pipeline can now be rerun from start to finish in a fresh Nuvolos kernel, which was essential for reproducibility.
Before submission, I also used it to check the paper and the repository against the course requirements, to re-run the code on a separate copy, and to suggest corrections and wording for the README and this declaration. I assessed each suggestion and made the changes myself.

**3. Methodological review**
I used the AI as a second pair of eyes on the points where forecasting studies most often go wrong: look-ahead bias, publication delays in the weekly EIA data, overlapping forecast targets and the statistical comparison of forecasts. After the test, it supported a timing audit of the data. Whenever it explained a method, I checked the explanation against the original literature before applying it.

**4. Presentation**
The AI supported the technical layout of the figures and the code that writes the LaTeX tables. The choice of figures and tables, and what they show, is my own.

---

## Controls applied

- I read every AI-assisted change line by line and committed only code I could explain.
- Each notebook runs from top to bottom in a fresh kernel on Nuvolos.
- Look-ahead safeguards (publication-lag rules and assertions) are built into the code.
- Model choices were made on the validation period (2017–2019) only.
- This disclosure was drafted with AI assistance and reviewed and edited by me.

---

## Data integrity

I did not use AI to create, change or select data. All data comes from FRED, the EIA and the Geopolitical Risk Index website, and is downloaded by `01_get_data.py` exactly as published.

---

## Test-set integrity

I ran the test period (2020–2026) for the first time on 21 November 2026. Every check made after that date, including the late EIA publication date identified in the post-test timing audit, is kept separately in `03b_robustness.ipynb` and labelled post-test. The original result therefore remains fully reproducible.

---

## Accountability

I take full responsibility for the content of this repository, including any code or text produced with AI assistance.
