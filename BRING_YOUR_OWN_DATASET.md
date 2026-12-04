# Bring your own dataset

Run the Dovetail demo on your own CSV instead of Dry Bean. Time: about 10 minutes.

Everything below was tested on the wine dataset (178 rows, 13 features, 3 classes) and a synthetic one (2,000 rows, 5 classes).

## 1. Prepare your CSV

Your file must meet this checklist:

- One header row, one row per example.
- One label column (text or numbers both work, any number of classes).
- Every other column you use as a feature is a number. No text, no empty cells.
- At least a few hundred rows. The CSV is cut into four parts (train 50%, validation 10%, test 20%, history 20%). The smallest file verified to work has 178 rows.

**Not sure it does?** Save this as `prep.py` next to your raw file, edit the three names on the first line, and run `python3 prep.py` (needs pandas). It cleans the file and prints the two config lines you need in step 3.

```python
import json, re
import pandas as pd

RAW, LABEL, OUT = "raw.csv", "Kind", "my_data.csv"   # <- edit these three

df = pd.read_csv(RAW)
df.columns = [re.sub(r"\W+", "_", c.strip()) for c in df.columns]  # no spaces or symbols
label = re.sub(r"\W+", "_", LABEL.strip())
df = df.dropna(subset=[label])                                     # every row needs a label
X = df.drop(columns=[label])
text = X.select_dtypes(exclude="number").columns
X = pd.get_dummies(X, columns=list(text), dummy_na=False, dtype=float)  # text -> 0/1 columns
X = X.fillna(X.median())                                           # empty numbers -> median
out = pd.concat([X, df[label]], axis=1)
out.to_csv(OUT, index=False)

print(f"{len(out)} rows, {X.shape[1]} features")
print(out[label].value_counts().to_string())
if len(out) < 178: print("WARNING: fewer than 178 rows; the demo may fail")
if out[label].value_counts().min() < 10: print("WARNING: a class has under 10 rows")
print("Paste into scenario_config.json:")
print(f'"label_column": {json.dumps(label)},')
print(f'"feature_columns": {json.dumps(list(X.columns))},')
```

What it does, in order: renames columns to plain names, drops rows with no label, turns text columns into 0/1 columns, fills empty numbers with the column median, and saves `my_data.csv`. It was run on a messy sample (text columns, empty cells, a column named `Size cm`). I have not run it through the demo itself.

Then use `my_data.csv` as the file in step 2. The column names in step 3 are the ones the script printed, not your original ones.

## 2. Copy the scenario folder

```sh
mkdir -p ~/my-data
cp -r data/scenario ~/my-data/scenario
cp /path/to/my_data.csv ~/my-data/scenario/my_data.csv
rm ~/my-data/scenario/dry_bean.csv
```

The folder must be named `scenario`, and it must sit inside the data directory you set in step 4.

## 3. Edit `~/my-data/scenario/scenario_config.json`

| Field | What to put | Safe default |
|---|---|---|
| `dataset_id` | Any name. Required, but only used as a label. | `"my-data"` |
| `dataset_file` | Your CSV file name, inside the `scenario` folder. | `"my_data.csv"` |
| `feature_columns` | List of the numeric column names to learn from, spelled exactly as in the CSV header. | all columns except the label |
| `label_column` | Name of the column to predict. | (yours) |
| `random_seed` | Any whole number. Same seed gives the same split. | `42` |
| `split_proportions` | Keep the four keys `train`, `validation`, `test`, `history`. They must add up to exactly 1. | `0.5, 0.1, 0.2, 0.2` |
| `primary_metric` | `"accuracy"` or `"macro_f1"`. | `"macro_f1"` |
| `transplant_threshold` | Minimum score for the replacement model to be accepted. | `0.8` |
| `min_history_records` | Minimum recorded predictions needed to rebuild the lost model. It must be at most `history share × rows`. For 1,000 rows that is 200 at most. | about half of that number |
| `recovery_threshold` | Fraction of the lost accuracy the rebuilt model should win back (only reported, does not stop the demo). | `0.7` |

Do not rename the base models (`logreg`, `randforest`, `histgb`). They are fixed in the code, not in this file.

## 4. Start the backend on your data

From the repo root:

```sh
cd backend
uv sync
DOVETAIL_DATA_DIR=~/my-data uv run dovetail-api
```

The backend stores its own database files in that directory too. Use `DOVETAIL_PORT=8011` to change the port. If you use the UI on a different port, start it with `NEXT_PUBLIC_API_URL=http://127.0.0.1:8011 pnpm dev` (from `frontend/`).

## 5. Run the demo

In a second terminal:

```sh
curl -X POST http://127.0.0.1:8000/demo/run
curl http://127.0.0.1:8000/comparison
```

Or click **Run demo** in the UI (`cd frontend && pnpm dev`, then open http://localhost:3000).

Success: `/demo/run` returns HTTP 200 with five steps (baseline, failure, fallback, transplant, reconstruction).

To try another dataset, stop the backend and use a new data directory. The API keeps the first scenario it loads until restart.

## If something goes wrong

| What you see | Cause | Fix |
|---|---|---|
| 422 `Invalid scenario config field: feature_columns` | A feature or the label column name is not in the CSV header. | Fix the spelling in the config. |
| 422 `... field: dataset_file` | The CSV is missing, misnamed, or not in `scenario/`. | Match `dataset_file` to the file name. |
| 422 `... field: split_proportions` | Keys are not the four expected, or they do not add up to 1. | Fix the numbers. |
| 422 `... field: dataset_id` (or another field name) | That field is missing or has the wrong type. | Add it. |
| 500 `Internal Server Error`, backend log `could not convert string to float: 'red'` | A feature column holds text. | Remove it from `feature_columns` or convert it to numbers. |
| 500 `Internal Server Error`, backend log `Input X contains NaN.` | An empty cell in a feature column. | Fill or delete those rows. |
| 409 `reconstruction: measured 36.0 vs threshold 500.0` | History split has fewer rows than `min_history_records`. | Lower `min_history_records` or add rows. |
| 409 `fallback: measured 0.33 vs threshold 0.33` (numbers vary) | After the demo disables `logreg`, the score did not drop. | Use a bigger dataset or one where the three models differ more. See Limits. |
| `/comparison` returns 409 `No scenario loaded` | The demo has not run, or it failed before loading. | Fix the error above, then run `/demo/run` again. |

## Limits

- **Fixed models.** The demo always trains `logreg`, `randforest` and `histgb`, and always damages `logreg`. Code, not config, decides this.
- **The demo can fail on a dataset, not only on a mistake.** It requires that losing `logreg` lowers the score. My synthetic 5-class set (2,000 rows) failed this check (`fallback: measured 0.78 vs threshold 0.76`, the score went up). A 12-row wine sample failed it on a tie.
- **Numeric features only, no missing values.** Not handled; see the 500 errors above.
- **Class names are not hardcoded.** Label text, label numbers and 3 or 5 classes all loaded. I found no Dry Bean column or class names in the backend or frontend source.
- **Not tested:** CSVs over 13,611 rows, label values that appear in only one split, columns with spaces or odd characters.
