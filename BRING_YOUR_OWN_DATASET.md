# Bring your own dataset

Run the Dovetail demo on your own CSV instead of Dry Bean. Time: about 10 minutes.

Ready-made datasets that work: see [Datasets that fit Dovetail](#datasets-that-fit-dovetail).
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

## Datasets that fit Dovetail
Four public datasets, each run through `/demo/run` and `/comparison` on its own data directory (seed 42, default splits, backend on port 8012). All are UCI, license CC BY 4.0. Features are numeric, no empty cells, every class appears in every split (the split is a seeded shuffle, not stratified, so this is checked by the run, not guaranteed).

| Dataset | Domain | Rows x features | Classes | Download | Label column | Result |
|---|---|---|---|---|---|---|
| Statlog (Heart) | Medicine | 270 x 13 | 2 | [zip](https://archive.ics.uci.edu/static/public/145/statlog+heart.zip) | `disease` | HTTP 200, macro-F1 0.792 |
| Yeast | Biology | 1,484 x 8 | 10 | [zip](https://archive.ics.uci.edu/static/public/110/yeast.zip) | `site` | HTTP 200, macro-F1 0.586 |
| Rice (Cammeo, Osmancik) | Agriculture | 3,810 x 7 | 2 | [zip](https://archive.ics.uci.edu/static/public/545/rice+cammeo+and+osmancik.zip) | `Class` | HTTP 200, macro-F1 0.926 |
| Wine Quality (red) | Food chemistry | 1,599 x 11 | 6 | [zip](https://archive.ics.uci.edu/static/public/186/wine+quality.zip) | `quality` | HTTP 200, accuracy 0.634 |

Result is the baseline score. The five steps all passed, and `/comparison` returned 200. Wine Quality (white, 4,898 x 11, 7 classes) also passed with the same settings as red, but its smallest class has 5 rows, so another seed can drop a class from a split.

Conversion (run in the folder holding the unzipped files; it writes the four CSVs used above):
```python
import io, pandas as pd
d = pd.read_csv("heart.dat", sep=" ", header=None)  # statlog heart
d.columns = ["age","sex","chest_pain","resting_bp","cholesterol","fasting_sugar","rest_ecg","max_hr","exang","oldpeak","slope","vessels","thal","disease"]
d.to_csv("heart.csv", index=False)
d = pd.read_csv("yeast.data", sep=r"\s+", header=None).drop(columns=0)  # drop the protein name
d.columns = ["mcg","gvh","alm","mit","erl","pox","vac","nuc","site"]
d.to_csv("yeast.csv", index=False)
t = open("Rice_Cammeo_Osmancik.arff").read().split("@DATA")[1]
d = pd.read_csv(io.StringIO(t.strip()), header=None, names=["Area","Perimeter","Major_Axis_Length","Minor_Axis_Length","Eccentricity","Convex_Area","Extent","Class"])
d.to_csv("rice.csv", index=False)
d = pd.read_csv("winequality-red.csv", sep=";")  # semicolon separated
d.columns = [c.replace(" ", "_") for c in d.columns]
d.to_csv("wine_red.csv", index=False)
```
Then use the CSV as in steps 2 to 5, with `feature_columns` set to every column except the label.

**How to use**
- Heart: `"label_column": "disease"`, `"min_history_records": 27`, `"primary_metric": "macro_f1"`, `"transplant_threshold": 0.8` (default).
- Yeast: `"label_column": "site"`, `"min_history_records": 148`, `"primary_metric": "macro_f1"`, `"transplant_threshold": 0.3`. The default 0.8 would reject the replacement model.
- Rice: `"label_column": "Class"`, `"min_history_records": 381`, `"primary_metric": "macro_f1"`, `"transplant_threshold": 0.8` (default).
- Wine red: `"label_column": "quality"`, `"min_history_records": 159`, `"primary_metric": "accuracy"`, `"transplant_threshold": 0.5`. With macro-F1 the score is about 0.30 and the demo needs a threshold of 0.3.

`min_history_records` is half of the history split (20% of rows). Reconstruction gap recovery (reported, not a pass condition): Heart 2.02, Rice 1.16, Yeast 0.02 and Wine red 0.0, so only Heart and Rice meet the 0.7 `recovery_threshold`.

**Many datasets fail the demo, even clean ones.** The demo needs two things beyond a valid file: the score must drop when `logreg` is removed, and the transplanted model must score strictly above the degraded one. Datasets where the tree models already beat `logreg`, or where every model scores about the same, fail with a tie or a rise. Each failed with both macro-F1 and accuracy (threshold 0.8) on Breast Cancer Wisconsin (`transplant`, tie), Banknote Authentication (`fallback`, tie), Seeds (`transplant`), Letter Recognition, Optical Digits, Satimage, Spambase, MAGIC Telescope, HTRU2, Pima Diabetes, Ionosphere, Glass, Raisin (`fallback`), Vehicle (`transplant`) and Blood Transfusion (`baseline` or `transplant`). Do not expect a file to work only because it passes the checklist in step 1.

These datasets were chosen for the current limits (three fixed models, one scenario). Larger and different datasets will fit as Dovetail grows.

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
