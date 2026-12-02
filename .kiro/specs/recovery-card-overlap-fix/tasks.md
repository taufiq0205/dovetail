# Implementation Plan

- [x] 1. Create the bug-fix branch
  - Run `git checkout main && git pull --rebase`, then `git checkout -b fix/recovery-card-overlap`
  - Per AGENTS.md, every bug fix gets its own branch; do all following work and commits here
  - _Requirements: none (process, AGENTS.md Git standard practices)_

- [x] 2. Write bug condition exploration test
  - **Property 1: Bug Condition** - Recovery card overlap and clipping
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: Scope the property to the concrete failing render: expanded `RecoveryCard` with the example run (baseline 0.932, degraded 0.929, transplanted 0.930, reconstructed 0.930, majority baseline 0.058)
  - Create `frontend/src/components/panels/recovery-card.test.tsx` (or extend it if present)
  - Assert for isBugCondition inputs (expanded, width <= 480, majority/gap metrics present):
    - labels "Majority prediction agreement" and "Gap recovery" are shown, and raw `Majority_Prediction_Agreement` / `Gap_Recovery` are not
    - the `Vital signs` list is not a single non-wrapping flex row, and all five labels and values are in the DOM
    - the sparkline SVG width equals the card inner width when expanded (not the hard-coded 296)
    - the `ReferenceLine` label does not use `insideTopRight`
  - Run on UNFIXED code: `pnpm --dir frontend vitest --run recovery-card`
  - **EXPECTED OUTCOME**: Test FAILS (this is correct - it proves the bug exists)
  - Document counterexamples (raw snake_case keys in DOM, single-row flex vitals, 296px sparkline in the expanded card, `insideTopRight` label)
  - Mark task complete when the test is written, run, and the failure is documented
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4_

- [x] 3. Write preservation property tests (BEFORE implementing fix)
  - **Property 2: Preservation** - Values, structure, and non-buggy renders unchanged
  - **IMPORTANT**: Follow observation-first methodology
  - Observe on UNFIXED code: "n/a" for missing metrics, "undefined" for undefined gap recovery, Meets/Below threshold badge, collapsed-card delta and four stage tiles, empty-state message, `aria-expanded` and `aria-controls="recovery-details"` on the Details toggle, `RunComparison` in the event panel (stage table, majority description, chart)
  - Write property-based tests (fast-check, if already installed; otherwise table-driven cases):
    - random combinations of agreement, majority agreement, gap recovery (null, number, undefined flag), threshold: displayed values match the formatter
    - random vital signs: every field's value text appears in full
    - random stage metric subsets: chart renders without error at fixed size in jsdom
    - collapsed card and no-comparison renders keep the same content
  - Assert on values and structure, not on the changed label text
  - Run on UNFIXED code: `pnpm --dir frontend vitest --run recovery-card event-panel`
  - **EXPECTED OUTCOME**: Tests PASS (confirms baseline behavior to preserve)
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_

- [x] 4. Fix recovery card overlap and clipping

  - [x] 4.1 Implement the fix
    - `frontend/src/components/panels/event-panel.tsx`, `ReconstructionMetrics`: change `dt` text to "Agreement", "Majority prediction agreement", "Gap recovery"; add `break-words`; use `grid-cols-[repeat(auto-fit,minmax(8rem,1fr))]`; change the undefined-gap sentence to "Gap recovery is undefined" with `col-span-full`
    - `event-panel.tsx`, `RunComparison`: set the `ReferenceLine` label `position: "top"`, raise chart `margin.top` to about 20, adjust fixed height slightly; keep `CHART_WIDTH`/`CHART_HEIGHT` fixed
    - `frontend/src/components/panels/recovery-card.tsx`, `VitalSignsList`: replace `flex items-center gap-4` with `grid grid-cols-2 gap-x-4 gap-y-2`; in `Field` use `break-words` instead of `truncate` and add `title={value}`
    - `recovery-card.tsx`, `RecoveryCard`: measure the sparkline wrapper with a `ref` and `ResizeObserver` (guard when `ResizeObserver` is undefined); fall back to 296 collapsed / 456 expanded; pass the result as `width`
    - _Bug_Condition: isBugCondition(input) where input.expanded = true AND input.cardWidthPx <= 480 AND (majority_prediction_agreement, gap_recovery, or majority_class_baseline is not null)_
    - _Expected_Behavior: readable_labels(result) AND vitals_wrap_without_clipping(result) AND reference_label_clear_of_axis(result) AND sparkline_width(result) = card_inner_width(result)_
    - _Preservation: metric values and formatting, collapsed card, Details toggle wiring, standalone RunComparison, fixed-size charts in jsdom_
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 3.3, 3.4, 3.5_

  - [x] 4.2 Update event-panel.test.tsx queries
    - In `frontend/src/components/panels/event-panel.test.tsx`, replace text queries `Majority_Prediction_Agreement` with "Majority prediction agreement" and `Gap_Recovery` with "Gap recovery"
    - Update any assertion on the sentence "Gap_Recovery is undefined" to "Gap recovery is undefined"
    - Grep the frontend for other uses: `grep -rn "Majority_Prediction_Agreement\|Gap_Recovery" frontend/src`
    - Do not change value or badge assertions
    - _Requirements: 2.1, 3.1, 3.4_

  - [x] 4.3 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - Recovery card text is readable and the sparkline fills the card
    - **IMPORTANT**: Re-run the SAME test from task 2 - do NOT write a new test
    - Run: `pnpm --dir frontend vitest --run recovery-card`
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

  - [x] 4.4 Verify preservation tests still pass
    - **Property 2: Preservation** - Values, structure, and non-buggy renders unchanged
    - **IMPORTANT**: Re-run the SAME tests from task 3 - do NOT write new tests
    - Run: `pnpm --dir frontend vitest --run recovery-card event-panel`
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_

- [x] 5. Checkpoint - Ensure all tests pass
  - Run the full frontend suite, lint, and type check (for example `pnpm --dir frontend test --run`, `pnpm --dir frontend lint`, `pnpm --dir frontend exec tsc --noEmit`; use the scripts defined in `frontend/package.json`)
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. Manual visual check at ~700px viewport
  - Start the dev server yourself (`pnpm --dir frontend dev`) and open the app in a browser
  - Resize the viewport to about 700px wide (browser devtools responsive mode)
  - Load a completed run (baseline 0.932, degraded 0.929, transplanted 0.930, reconstructed 0.930) and expand the Recovery card with Details
  - Confirm: reconstruction labels wrap with no overlap; the "Majority 0.058" reference label is above the plot and clear of the "baseline" axis label; all five vital signs show full labels and values; the sparkline spans the full card width in both collapsed and expanded states
  - Open the event panel and confirm the Run comparison (table, description, chart) is legible
  - Record the result (pass or the defects seen) in the PR description
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 3.4_

- [x] 7. Commit and open the pull request
  - Run `git status` and `git diff`; stage files by name (tests, `event-panel.tsx`, `recovery-card.tsx`, `event-panel.test.tsx`, and the spec files); do not stage build output or `.env`
  - Commit in small, imperative-mood commits (subject of 72 characters or fewer), for example "Fix recovery card label, vitals, and chart overlap"
  - Run `git pull --rebase`, re-run tests and lint, then `git push -u origin fix/recovery-card-overlap`
  - Open the PR into `main`: `gh pr create --base main --head fix/recovery-card-overlap`, with the bug summary, the fix list, test results, and the ~700px manual check result
  - Ask the user to approve the PR; do not merge it yourself
  - After the PR is merged: delete the branch locally and on the remote, `git checkout main`, `git pull`
  - _Requirements: none (process, AGENTS.md Git standard practices)_
