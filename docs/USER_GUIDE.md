# How to use the app

This guide walks through one cleaning session in the app (`app.py`). The tool only suggests; nothing in your
data changes until you approve it and click Apply.

## 1. Start

- **Online:** https://dasc795-fm-cleaner.streamlit.app runs Gemini 3.8 Flash, the default model, on files of up
  to 2,000 records. If a session uses its share of the model, the offline demo model takes over.
- **On your computer:** follow *Try it* in the [README](../README.md), then `streamlit run app.py`.

To use a real model, copy `.env.example` to `.env` and add the API keys you have. Without keys the app runs
the offline demo model, a rule-based stand-in for trying the interface.

## 2. Load data (sidebar)

1. Upload a file (CSV, TSV, Excel, JSON or JSON Lines; HTML and plain text load too but are not evaluated) or
   pick a sample.
2. Optional: under **Knowledge for the model**, add documentation of the data (what each field means, codes,
   units, valid values). It helps the model read the fields; it should not list the errors to find.
3. Optional: under **Advanced settings**, choose the model. The online version offers `gemini-3.8-flash`, the
   default, and the offline demo model. On your own computer the app also offers `claude-haiku-5-5`,
   `claude-opus-5-5`, `gpt-6-luna` (each when its API key is set) and `llama-3.1-8b` (local, with Ollama);
   `claude-haiku-5-5` is cheaper and faster than the default, and slightly lower in quality.
   **Learn from my decisions** (on by default) gives the values you accept, edit or reject to the model as
   examples.

The sidebar shows the number of records and fields, the current stage, and the model calls and cost so far.

A JSON file that does not parse is offered a repair first: the model fixes one error at a time, and the app
tells you whether every word and number was kept. Click **Use the repaired file** to continue.

## 3. Find issues

Click **Find issues**. The model reads what each field means, judges the values that statistics flag and may
add its own issues; every issue is then checked on the full data, and issues whose evidence does not exist are
dropped (see the **Dropped** tab). A typical analysis takes a few minutes.

The top of the page shows the issues found, the values affected, the issues dropped by verification, and how
many you have reviewed.

## 4. Review (Review tab)

Each issue shows the field, the explanation, example values and the proposed fix. For each one:

| Button | What it does |
|---|---|
| **Accept** | approve the proposed fix |
| **Modify** | edit the fix (for example the target value), then **Save and approve** |
| **Reject** | leave these values as they are; you can write a reason |
| **Why?** / **Ask** | ask the model to explain, or ask your own question in the note box |

Reasons and questions are kept as feedback for the rest of the session. If you give feedback while some
issues are still unreviewed, **Update suggestions** reruns their fixes with it; **Analyse again with my
feedback** reruns the whole analysis.

## 5. Apply

Click **Apply N approved change(s)**. Only now does the data change. Then you can:

- **Undo last apply**, which restores the data before the last apply;
- **Download cleaned data** and **Download change log** (every changed cell, old and new value);
- **Check the cleaned data again**, which runs Find issues on the cleaned data for another round. Each round
  usually finds fewer issues.

## 6. Group categories (Group categories tab)

For free-text fields that hold categories, such as breeds or drug names. You do not need to review issues
first. The table at the top lists the fields that could be grouped and their status.

1. Pick a **Field** and click **Propose categories**. The model proposes a list of categories, each with a
   short description.
2. **Edit the list** (table "1. Categories"): rename, delete, or add rows at the bottom. Add a catch-all row
   (for example *Other dog breed*) for values the list does not cover; otherwise they go to *Unknown*.
3. Click **Map all values to these categories**. Spelling variants are merged first; the model maps the rest in
   batches.
   If some values could not be sent or mapped (for example the provider returned an error), a red note says
   how many, and **Map the N unmapped values again** maps just those, keeping your list and the other mappings.
4. Check the result: **2. Result by category** shows how many values each category got (look at *Unknown*
   first), and in **3. Check the mappings** you can change any value's category.
5. Choose where to write the result (a new column, `<field>_standardized`, or in place) and click **Apply
   grouping**. A green note confirms it. The model may also add attribute columns, for example whether a breed
   is a mix.

To redo a field, edit the list or the mappings and apply again; to start over, click **Propose categories**.

## 7. Standardise formats (Standardise formats tab)

For dates, times, phone numbers, e-mail and web addresses, numbers and yes/no answers. Click **Suggest
standardisers**: the model picks a standardiser and a target format per field, and code rewrites every value.
Values it cannot read are left unchanged and listed. For each field, check the preview, then click **Apply to N
value(s)**, **Rebuild** with another format, or **Skip**.

## 8. Other tabs

- **Feedback:** everything you decided, asked or said in this session, and a box (**Tell the model
  something**, then **Add**) for notes about a field or the whole dataset, for example "map mixes to their main
  breed". It is given to the model with its next suggestions; *What the model receives* shows the exact text.
  Feedback is kept for this session only.
- **What the model understood:** the meaning the model gave each field (Stage A). Check it if suggestions look
  off.
- **Dropped:** issues the model reported that failed verification.
- **Data:** the current data, with any new columns at the right.

## Tips

- Values do not change until you apply: approving an issue is not enough.
- A new round (**Check the cleaned data again**) or a new analysis clears the current review.
- Answers are cached, so repeating the same request is free and instant.
- Use your own data's documentation in *Knowledge*, never a list of the errors.
