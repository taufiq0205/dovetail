# Dovetail hackathon quick-spec handoff

Write a one- to two-page Markdown spec for a hackathon upgrade to the completed Dovetail MVP. The goal is a two-minute walkthrough where a judge sees the canvas reroute around a failed model, compares two repairs, and inspects what the reconstructed model learned. This handoff requests a spec only.

## Read first

1. [Demo guide](DEMO_GUIDE.md) for the current setup, five-stage walkthrough, rehearsal results, and reset procedure.
2. [Project specification](DOVETAIL.md) for the architecture, CPU-first scope, and evaluation rules.
3. [Demo runner](backend/src/dovetail/services/demo.py), [comparison API](backend/src/dovetail/api/routers/runs.py), and [run comparison UI](frontend/src/components/panels/event-panel.tsx) to verify what the proposed flow can reuse. Check the [reconstruction service](backend/src/dovetail/services/reconstruction.py) and history storage before specifying example-level data.

## Recommended scope

1. **Step-through demo.** Let the presenter advance from Baseline through Failure and Fallback, then inspect Transplant and Reconstruction. Make the failed node and surviving routes visible on the canvas. Put held-out macro-F1 to four decimal places and completed predictions beside the canvas. If reporting time to recover, define its start and end events. Preserve the existing one-click demo and reset flow.
2. **Prediction comparison.** Show the original model's archived probabilities beside the student's probabilities for the same held-out examples, including an uncertain prediction and a disagreement if the data contains them. Use the same class order and a deterministic selection rule. Specify the smallest API change needed after checking what is already recorded.

If time permits, propose one stretch feature. Compare students trained on full probability vectors versus recorded class labels using the same archive split, or add a donor rejection walkthrough that explains the mismatch and shows fallback continuing to serve predictions.

## Evaluation to carry forward

- The documented rehearsal scored **0.9321** at baseline, **0.9290** after fallback, **0.9302** after transplant, and **0.9300** after reconstruction. Fallback predicted all **2,722** test rows. Reconstruction recovered **32.8%** of the lost macro-F1 against a **70%** target. Use these as rehearsal values and have the UI display the current run's results. [Demo guide](DEMO_GUIDE.md#walk-through-the-five-stages)
- Start both repairs from the same degraded graph revision and evaluate on the same untouched labeled test rows. Use a separate archived holdout for student agreement and example inspection. Keep the failed artifact unavailable during reconstruction.
- Surface a below-target result as an outcome the walkthrough can finish and explain. Keep the demo local, CPU-only, and replayable with the bundled Dry Bean scenario.

## Quick spec deliverable

Include the judge-facing flow, scope and stretch option, UI and API changes, and an ordered implementation checklist with estimated effort. Give observable acceptance checks for the route change, same-start repair comparison, held-out example provenance, below-target outcome, and reset/replay. Call out any data or event gaps found in the current implementation and include a two-minute rehearsal script.
