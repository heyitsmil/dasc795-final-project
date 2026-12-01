# References

Every source the project relies on, and where it is used. Bibliographic details were checked on
2026-10-22 against Crossref (DOIs) or the publisher/arXiv page. BibTeX for all entries: `docs/references.bib`.

Our own design choices (the 0.05 margin, the number of runs per model, the 300-row selection sample) are not
taken from a paper; they are stated as decisions in the methods, with the references below as motivation.

## Related work (from the proposal)

| # | Reference | Used for |
|---|---|---|
| 1 | F. Chiang and R. J. Miller. Discovering data quality rules. *PVLDB* 1(1):1166–1177, 2008. doi:10.14778/1453856.1453980 | Motivation: data-quality rules need domain knowledge and are not known in advance |
| 2 | A. Narayan, I. Chami, L. Orr and C. Ré. Can foundation models wrangle your data? *PVLDB* 16(4):738–746, 2022. doi:10.14778/3574245.3574258 | FMs for cleaning and integration; prompting for error detection (Hospital) |
| 3 | Z. Huang and E. Wu. Cocoon: Semantic table profiling using large language models. arXiv:2404.12552, 2024 | Semantic profiling before detection (our Stage A) |
| 4 | S. Zhang, Z. Huang and E. Wu. Data cleaning using large language models. arXiv:2410.15547, 2024 | LLM cleaning on the same five Raha datasets we use; comparison point |
| 5 | D. Qi, Z. Miao and J. Wang. CleanAgent: Automating data standardization with LLM-based agents. arXiv:2403.08291; VLDB 2025 Workshop: Data-Driven AI | LLM-based standardization (related to category grouping) |
| 6 | M. Mondal, J. Audiffren, L. Dolamic, G. Bovet and P. Cudré-Mauroux. Cleaning semi-structured errors in open data using large language models. *11th IEEE Swiss Conference on Data Science (SDS)*, pp. 258–261, 2024. doi:10.1109/SDS60720.2024.00047 | LLM cleaning of semi-structured (non-tabular) data |

## Datasets

| # | Reference | Used for |
|---|---|---|
| 7 | M. Mahdavi, Z. Abedjan, R. Castro Fernandez, S. Madden, M. Ouzzani, M. Stonebraker and N. Tang. Raha: A configuration-free error detection system. *SIGMOD 2019*, pp. 865–882. doi:10.1145/3299869.3324956 | The benchmark: dirty/clean pairs of Hospital, Flights, Beers, Rayyan, Movies (ground truth without manual labelling) |
| 8 | Raha repository, github.com/BigDaMa/raha, `datasets/`, commit 7be1334b8c7bbdac3f47ef514fb3e1e8c5fc181c (2025-06-05), Apache-2.0. Downloaded 2026-10-20 | The exact files used (`data/raw/raha/`) |
| 9 | M. Mahdavi and Z. Abedjan. Baran: Effective error correction via a unified context representation and transfer learning. *PVLDB* 13(12):1948–1961, 2020. doi:10.14778/3407790.3407801 | Describes the origins of the benchmark datasets (refs 10–13) |
| 10 | T. Rekatsinas, X. Chu, I. F. Ilyas and C. Ré. HoloClean: Holistic data repairs with probabilistic inference. *PVLDB* 10(11):1190–1201, 2017. doi:10.14778/3137628.3137631 | Origin of Hospital (and Flights) as cleaning benchmarks |
| 11 | X. Li, X. L. Dong, K. Lyons, W. Meng and D. Srivastava. Truth finding on the deep web: Is the problem solved? *PVLDB* 6(2):97–108, 2012. doi:10.14778/2535568.2448943 | Origin of Flights (conflicting times from many websites) |
| 12 | J.-N. Hould. Craft beers dataset. Kaggle, 2017. kaggle.com/datasets/nickhould/craft-cans | Origin of Beers |
| 13 | M. Ouzzani, H. Hammady, Z. Fedorowicz and A. Elmagarmid. Rayyan—a web and mobile app for systematic reviews. *Systematic Reviews* 5:210, 2016. doi:10.1186/s13643-016-0384-4 | Origin of Rayyan |
| 14 | F. Neutatz, M. Mahdavi and Z. Abedjan. ED2: Two-stage active learning for error detection – technical report. arXiv:1908.06309, 2019 (short paper: *CIKM 2019*, pp. 2249–2252, doi:10.1145/3357384.3358129) | Describes Movies (Rotten Tomatoes and IMDb records) |
| 15 | T. A. Kass-Hout, Z. Xu, M. Mohebbi, H. Nelsen, A. Baker, J. Levine, E. Johanson and R. A. Bright. OpenFDA: an innovative platform providing access to a wealth of FDA's publicly available data. *JAMIA* 23(3):596–600, 2016. doi:10.1093/jamia/ocv153 | openFDA as a data source |
| 16 | U.S. Food and Drug Administration. openFDA drug adverse event API, open.fda.gov/apis/drug/event/ (terms: open.fda.gov/terms/). Snapshot of 600 reports received January 2024, downloaded 2026-10-19 | The openFDA JSON data; `openfda.generic_name` as the reference for drug-name grouping |

## Methods

| # | Reference | Used for |
|---|---|---|
| 17 | Z. Abedjan, X. Chu, D. Deng, R. C. Fernandez, I. F. Ilyas, M. Ouzzani, P. Papotti, M. Stonebraker and N. Tang. Detecting data errors: Where are we and what needs to be done? *PVLDB* 9(12):993–1004, 2016. doi:10.14778/2994509.2994518 | Evaluating error detection on datasets with known ground truth; cell-level precision/recall |
| 18 | C. J. van Rijsbergen. *Information Retrieval*, 2nd ed. Butterworths, London, 1979 | Precision, recall and the F-measure (F1) |
| 19 | Z. Ji, N. Lee, R. Frieske, T. Yu, D. Su, Y. Xu, E. Ishii, Y. J. Bang, A. Madotto and P. Fung. Survey of hallucination in natural language generation. *ACM Computing Surveys* 55(12):1–38, 2023. doi:10.1145/3571730 | Why the FM's claims are verified in Python (evidence ids, selectors) before an issue is shown |
| 20 | S. Ouyang, J. M. Zhang, M. Harman and M. Wang. An empirical study of the non-determinism of ChatGPT in code generation. *ACM TOSEM* 34(2):1–28, 2025. doi:10.1145/3697010 | Why models are run more than once (same prompt, different answers) |
| 21 | L. Chen, M. Zaharia and J. Zou. FrugalGPT: How to use large language models while reducing cost and improving performance. *TMLR*, 2024. arXiv:2305.05176 | Large price differences between LLM APIs; cost–quality trade-off behind the "cheapest model within 0.05 of the best" rule and the budget plan |
| 22 | Anthropic. Structured outputs. platform.claude.com/docs/en/build-with-claude/structured-outputs. OpenAI. Structured outputs. platform.openai.com/docs/guides/structured-outputs. Google. Structured output (Gemini API). ai.google.dev/gemini-api/docs/structured-output. Accessed 2026-10-22 | Forcing every answer into a JSON schema (valid-JSON rate) |
| 23 | Anthropic. Pricing. platform.claude.com/docs/en/about-claude/pricing. OpenAI. API pricing. openai.com/api/pricing. Google. Gemini API pricing. ai.google.dev/gemini-api/docs/pricing. Accessed 2026-10-22 | Prices per million tokens in `eval/models.json`, the cost estimate and the cost per run. **To do:** OpenAI and Gemini prices were taken from third-party summaries; confirm them on these official pages and update the access date |

## Software

| # | Reference | Used for |
|---|---|---|
| 24 | W. McKinney. Data structures for statistical computing in Python. *Proc. 9th Python in Science Conference*, pp. 56–61, 2010. doi:10.25080/Majora-92bf1922-00a | pandas: loading and comparing the data |
| 25 | Streamlit, docs.streamlit.io | The prototype's user interface |

## Where each reference goes in the midterm slides

| Slide | Cite |
|---|---|
| Recap / motivation | [1]–[6] |
| Data (CSV, JSON) | [7], [8]; Hospital [10], Flights [11], Beers [12], Rayyan [13], Movies [14]; openFDA [15], [16] |
| Candidate models, budget | [21], [23] |
| Prompt design | [3] (semantic profiling), [22] (structured outputs) |
| Step 2 identification (verification) | [19] |
| Procedure and decision rule | [20] (repeated runs), [21] (cost trade-off) |
| Metrics | [17], [18] |
| Results | [4] uses the same five datasets |
| Case 3 (openFDA grouping) | [16] (`generic_name` reference), [5] |
