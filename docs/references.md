# References

Every source the project relies on, and where it is used. Bibliographic details were checked on
2026-10-22 against Crossref (DOIs) or the publisher/arXiv page. BibTeX for all entries: `docs/references.bib`. Entries 26–30 were added on 2026-12-10 from the paper's bibliography.

Our own design choices (the models compared, the number of labelled examples, the 300-record dev split) are not
taken from a paper; they were made on the dev split, with the references below as motivation.

## Related work (from the proposal)

| # | Reference | Used for |
|---|---|---|
| 1 | F. Chiang and R. J. Miller. Discovering data quality rules. *PVLDB* 1(1):1166–1177, 2008. doi:10.14778/1453856.1453980 | Motivation: data-quality rules need domain knowledge and are not known in advance |
| 2 | A. Narayan, I. Chami, L. Orr and C. Ré. Can foundation models wrangle your data? *PVLDB* 16(4):738–746, 2022. doi:10.14778/3574245.3574258 | FMs for cleaning and integration; prompting for error detection (Hospital) |
| 3 | Z. Huang and E. Wu. Cocoon: Semantic table profiling using large language models. arXiv:2404.12552, 2024 | Semantic profiling before detection (our Stage A) |
| 4 | S. Zhang, Z. Huang and E. Wu. Data cleaning using large language models. arXiv:2410.15547, 2024 | LLM cleaning on the same five Raha datasets we use; comparison point |
| 5 | D. Qi, Z. Miao and J. Wang. CleanAgent: Automating data standardization with LLM-based agents. arXiv:2403.08291; VLDB 2025 Workshop: Data-Driven AI | Format standardisation: the FM picks a type-specific standardiser, code applies it |
| 6 | M. Mondal, J. Audiffren, L. Dolamic, G. Bovet and P. Cudré-Mauroux. Cleaning semi-structured errors in open data using large language models. *11th IEEE Swiss Conference on Data Science (SDS)*, pp. 258–261, 2024. doi:10.1109/SDS60720.2024.00047 | LLM cleaning of semi-structured (non-tabular) data |
| 26 | S. Kandel, A. Paepcke, J. Hellerstein and J. Heer. Wrangler: Interactive visual specification of data transformation scripts. *CHI 2011*, pp. 3363–3372. doi:10.1145/1978942.1979444 | The accept-or-reject loop: the tool suggests, the person previews and approves |
| 27 | S. Kandel, A. Paepcke, J. M. Hellerstein and J. Heer. Enterprise data analysis and visualization: An interview study. *IEEE TVCG* 18(12):2917–2926, 2012. doi:10.1109/TVCG.2012.219 | Motivation: data wrangling takes much of an analyst's time |
| 28 | Anaconda. The State of Data Science 2020: Moving from hype toward maturity. Survey report, 2020. know.anaconda.com (accessed 2026-12-09) | Motivation: about 45% of data scientists' time goes to preparing and cleaning data |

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
| 29 | J. Golbeck. A messy dataset of pet names. Tech Report 19722, Social Intelligence Lab, University of Maryland, College Park, 2019. github.com/jgolbeck/petnames | The case study: a real messy survey with no clean version |

## Methods

| # | Reference | Used for |
|---|---|---|
| 17 | Z. Abedjan, X. Chu, D. Deng, R. C. Fernandez, I. F. Ilyas, M. Ouzzani, P. Papotti, M. Stonebraker and N. Tang. Detecting data errors: Where are we and what needs to be done? *PVLDB* 9(12):993–1004, 2016. doi:10.14778/2994509.2994518 | Evaluating error detection on datasets with known ground truth; cell-level precision/recall |
| 18 | C. J. van Rijsbergen. *Information Retrieval*, 2nd ed. Butterworths, London, 1979 | Precision, recall and the F-measure (F1) |
| 30 | T. B. Brown, B. Mann, N. Ryder, M. Subbiah, J. Kaplan et al. Language models are few-shot learners. *NeurIPS 2020* 33:1877–1901 | In-context learning: labelled examples in the prompt, no model weights trained |
| 19 | Z. Ji, N. Lee, R. Frieske, T. Yu, D. Su, Y. Xu, E. Ishii, Y. J. Bang, A. Madotto and P. Fung. Survey of hallucination in natural language generation. *ACM Computing Surveys* 55(12):1–38, 2023. doi:10.1145/3571730 | Why every FM claim is checked by rule-based verification (cited cells, selectors) before an issue is shown |
| 20 | S. Ouyang, J. M. Zhang, M. Harman and M. Wang. An empirical study of the non-determinism of ChatGPT in code generation. *ACM TOSEM* 34(2):1–28, 2025. doi:10.1145/3697010 | Models give different answers to the same prompt: one more reason no FM answer is applied without verification and approval |
| 21 | L. Chen, M. Zaharia and J. Zou. FrugalGPT: How to use large language models while reducing cost and improving performance. *TMLR*, 2024. arXiv:2305.05176 | Large price differences between LLM APIs; cost–quality trade-off: a cheaper model is worth using when it comes close to the best |
| 22 | Anthropic. Structured outputs. platform.claude.com/docs/en/build-with-claude/structured-outputs. OpenAI. Structured outputs. platform.openai.com/docs/guides/structured-outputs. Google. Structured output (Gemini API). ai.google.dev/gemini-api/docs/structured-output. Accessed 2026-10-22 | Making every answer follow a JSON schema |
| 23 | Anthropic. Pricing. platform.claude.com/docs/en/about-claude/pricing. OpenAI. API pricing. openai.com/api/pricing. Google. Gemini API pricing. ai.google.dev/gemini-api/docs/pricing. Accessed 2026-12-09 | Prices per million tokens in `eval/models.json`, the cost estimate and the cost per run. All ten checked on these official pages on 2026-12-09 and unchanged. Gemini 3.8 Flash's price ($0.75 / $3.75) is valid through 2026-12-31 and doubles on 2027-01-01; every run here is before that. |

## Software

| # | Reference | Used for |
|---|---|---|
| 24 | W. McKinney. Data structures for statistical computing in Python. *Proc. 9th Python in Science Conference*, pp. 56–61, 2010. doi:10.25080/Majora-92bf1922-00a | pandas: loading and comparing the data |
| 25 | Streamlit, docs.streamlit.io | The prototype's user interface |
