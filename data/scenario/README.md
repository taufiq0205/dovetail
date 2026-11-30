# Dry Bean scenario data

`dry_bean.csv` is the UCI Dry Bean Dataset (13,611 rows, 16 numeric features, `Class` label with 7 bean types), converted from the original `.xlsx` by `backend/scripts/fetch_dry_bean.py`.

- Source: https://archive.ics.uci.edu/dataset/602/dry+bean+dataset
- Citation: Koklu, M. and Ozkan, I.A., 2020. Multiclass classification of dry beans using computer vision and machine learning techniques. Computers and Electronics in Agriculture, 174, 105507. https://doi.org/10.1016/j.compag.2020.105507
- License: Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/. The only change is the xlsx-to-CSV format conversion.

`scenario_config.json` declares the splits, seed, metric, and thresholds. The column name `AspectRation` is spelled as in the source.
