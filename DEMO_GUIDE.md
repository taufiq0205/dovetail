# Demo Dovetail with real Dry Bean data

Use the bundled UCI Dry Bean dataset to show how a classifier ensemble handles a model failure and how two repairs compare. The CSV has 13,611 samples, 16 numeric features, and 7 bean varieties. [Dataset and license](data/scenario/README.md)

Allow 2 minutes to present the demo after setup. The first backend run took about 6 seconds in rehearsal.

## Start Dovetail

1. From the project root, start the backend in Terminal 1. Use a temporary data directory so the demo can reset its own history and model state.

   ```sh
   demo_dir=$(mktemp -d /tmp/dovetail-demo.XXXXXX)
   cp -R data/scenario "$demo_dir/scenario"
   cd backend
   DOVETAIL_DATA_DIR="$demo_dir" uv run dovetail-api
   ```

2. From the project root, start the frontend in Terminal 2. Install dependencies on the first setup.

   ```sh
   cd frontend
   pnpm install --frozen-lockfile
   pnpm dev
   ```

3. Open [localhost:3000](http://localhost:3000). Check for the green **Live** indicator next to the revision in the top left.
4. Open **Event history** from the left canvas toolbar. Select **Actions → Run demo** in the top right. Dovetail runs all five stages in one pass.
5. After the run, open **Recovery → Details**. Use the **Event log** for stage order and **Run comparison** for scores and prediction counts.

## Walk through the five stages

The event log lists the newest event first. Look for the `demo_step` entries and use the table to walk through them in order.

| Stage | What to point at | What to say |
| --- | --- | --- |
| 1. Baseline | **Baseline** in **Run comparison** | Three classifiers combine their predictions. The ensemble scores **0.9321 macro-F1** on the held-out test split. Always predicting the most common class scores **0.0576**. |
| 2. Failure | The **failure** step and injection events for `logreg` | The demo records healthy model outputs, then disables the logistic regression node and makes its saved model unavailable. |
| 3. Fallback | **Degraded** and **Predictions** | The remaining classifiers still produce predictions for all **2,722** test rows. Macro-F1 drops to **0.9290**. |
| 4. Transplant | **Transplanted** and its new revision | Dovetail checks a separately trained model for compatibility and scores it on validation data before activation. On the held-out test split, the repaired ensemble scores **0.9302**. |
| 5. Reconstruction | **Reconstructed**, its new revision, and **Gap recovery** | A student model learns from archived predictions of the unavailable classifier. The repaired ensemble scores **0.9300** and recovers **32.8%** of the lost macro-F1. |

Both repairs start from the same degraded revision and use the same held-out test rows. The table rounds both repair scores to `0.930`. The four-decimal values above come from the API rehearsal.

**Below threshold** is expected in **Recovery → Details**. Reconstruction recovered 32.8% of the baseline-to-degraded gap against a configured 70% target. The demo completes and reports that outcome.

## Replay and troubleshoot

1. On the isolated demo instance, select **Actions → Reset demo** to restore the baseline and clear the recorded history.
2. Select **Actions → Run demo** to repeat the experiment.

| If you see | Do this |
| --- | --- |
| A disconnected event stream | Confirm the API is running on `127.0.0.1:8000` and the frontend is open at `http://localhost:3000`. |
| No graph before the first run | Select **Actions → Run demo**. The first run creates the baseline graph. |
| A demo check failure | Read the stage, measured value, and threshold in **Event history**. Check the backend terminal for the corresponding error. |

If you need the scores in the terminal, run this after the demo.

```sh
curl -fsS http://127.0.0.1:8000/comparison | python3 -m json.tool
```
