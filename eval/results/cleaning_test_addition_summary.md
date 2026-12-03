# Cleaning evaluation: GPT-6.1 Sol and Gemini 3.8 Flash (test split, added 2026-12-03)

Run after the main test run (`cleaning_test_summary.md`, 2026-12-02) with the same frozen v16 prompts and the same 600 test records per dataset, one process per dataset. Added because Sol was the model selected for JSON and Flash was the best at finding issues; no prompt or setting was changed.

Prompt version `v16` · 1 run(s) · policy: accept every suggested change · generated 2026-12-03 17:10

Cleaning F1: a cell counts only if it was changed to the clean value. Strict compares values exactly; lenient applies Cocoon's exceptions (case, same number, missing-value placeholders).

## Cleaning F1 (strict)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.824 | 0.065 | 0.294 | 0.835 | 0.797 | 0.563 |
| gemini-3.8-flash | 0.852 | 0.589 | 0.396 | 0.835 | 0.829 | 0.700 |

## Cleaning F1 (lenient, Cocoon's rules)

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.824 | 0.065 | 0.867 | 0.046 | 0.797 | 0.520 |
| gemini-3.8-flash | 0.852 | 0.591 | 0.896 | 0.046 | 0.829 | 0.643 |

## Detection F1

| Configuration | hospital | flights | beers | movies | hospital_json | Mean |
|---|---|---|---|---|---|---|
| gpt-6.1-sol | 0.890 | 0.176 | 0.857 | 0.900 | 0.918 | 0.748 |
| gemini-3.8-flash | 0.920 | 0.730 | 0.989 | 0.885 | 0.913 | 0.888 |

## Precision and recall (strict), cost

| Configuration | Dataset | Precision | Recall | Changed | Wrong cells | Cost (USD) | Call errors |
|---|---|---|---|---|---|---|---|
| gpt-6.1-sol | hospital | 0.847 | 0.802 | 287 | 303 | 0.751 | 0 |
| gpt-6.1-sol | flights | 0.457 | 0.035 | 94 | 1240 | 0.196 | 0 |
| gpt-6.1-sol | beers | 0.390 | 0.236 | 651 | 1077 | 0.226 | 0 |
| gpt-6.1-sol | movies | 0.942 | 0.749 | 482 | 606 | 0.301 | 0 |
| gpt-6.1-sol | hospital_json | 0.839 | 0.759 | 274 | 303 | 0.755 | 0 |
| gemini-3.8-flash | hospital | 0.857 | 0.848 | 300 | 303 | 0.655 | 0 |
| gemini-3.8-flash | flights | 0.781 | 0.473 | 752 | 1240 | 0.178 | 0 |
| gemini-3.8-flash | beers | 0.399 | 0.394 | 1064 | 1077 | 0.194 | 0 |
| gemini-3.8-flash | movies | 0.944 | 0.749 | 481 | 606 | 0.269 | 0 |
| gemini-3.8-flash | hospital_json | 0.843 | 0.815 | 293 | 303 | 0.747 | 0 |

Records evaluated per dataset: [600].
