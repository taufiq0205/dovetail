# Benchmark results

Mean ± population standard deviation over completed Runs only.

| Dataset | Runs | Baseline | Degraded | Transplant | Reconstruction | Gap recovery |
| --- | --- | --- | --- | --- | --- | --- |
| dry_bean | 1/10 | 0.93 ± 0.00 | 0.93 ± 0.00 | 0.93 ± 0.00 | 0.93 ± 0.00 | 0.50 ± 0.00 |
| wine | 0/10 | stopped: fallback: measured 0.9458333333333333 vs threshold 0.9458333333333333 |  |  |  |  |
| breast_cancer | 2/10 | 0.96 ± 0.03 | 0.93 ± 0.04 | 0.95 ± 0.04 | 0.95 ± 0.04 | 0.49 ± 0.01 |
| digits | 0/10 | stopped: 64 features; the limit is 60. This is a CPU-friendly limit for the demo. |  |  |  |  |

## Stopped and errored runs

- dry_bean seed 0 (stopped): fallback: measured 0.9416550395626474 vs threshold 0.9416105029878235
- dry_bean seed 1 (stopped): transplant: measured 0.9419589163943198 vs threshold 0.9433770965134355
- dry_bean seed 2 (stopped): transplant: measured 0.9367329124406877 vs threshold 0.9387929567428376
- dry_bean seed 3 (stopped): fallback: measured 0.9296685006214412 vs threshold 0.9294475905613406
- dry_bean seed 4 (stopped): transplant: measured 0.9410201407044252 vs threshold 0.9413789918511564
- dry_bean seed 5 (stopped): transplant: measured 0.9344406960692874 vs threshold 0.9350847169071346
- dry_bean seed 6 (stopped): fallback: measured 0.9376997368894241 vs threshold 0.9370016899328891
- dry_bean seed 7 (stopped): transplant: measured 0.9398745759207925 vs threshold 0.9399707976582363
- dry_bean seed 8 (stopped): transplant: measured 0.931886407028626 vs threshold 0.9328665037311437
- wine seed 0 (stopped): fallback: measured 0.9458333333333333 vs threshold 0.9458333333333333
- wine seed 1 (stopped): fallback: measured 1.0 vs threshold 1.0
- wine seed 2 (stopped): fallback: measured 0.9424054522093739 vs threshold 0.9424054522093739
- wine seed 3 (stopped): fallback: measured 1.0 vs threshold 1.0
- wine seed 4 (stopped): fallback: measured 0.90678955453149 vs threshold 0.90678955453149
- wine seed 5 (stopped): transplant: measured 0.9487179487179488 vs threshold 0.9487179487179488
- wine seed 6 (stopped): fallback: measured 1.0 vs threshold 1.0
- wine seed 7 (stopped): fallback: measured 0.9717813051146384 vs threshold 0.9717813051146384
- wine seed 8 (stopped): transplant: measured 0.9165826330532214 vs threshold 0.9165826330532214
- wine seed 9 (stopped): fallback: measured 0.9754062362758015 vs threshold 0.9754062362758015
- breast_cancer seed 0 (stopped): transplant: measured 0.9802631578947368 vs threshold 0.9802631578947368
- breast_cancer seed 1 (stopped): transplant: measured 0.9725675784069945 vs threshold 0.9725675784069945
- breast_cancer seed 2 (stopped): transplant: measured 0.9629870129870131 vs threshold 0.9629870129870131
- breast_cancer seed 4 (stopped): fallback: measured 0.9824507389162561 vs threshold 0.9824507389162561
- breast_cancer seed 5 (stopped): fallback: measured 0.9553676297862345 vs threshold 0.9553676297862345
- breast_cancer seed 6 (stopped): fallback: measured 0.9605263157894737 vs threshold 0.9605263157894737
- breast_cancer seed 7 (stopped): fallback: measured 0.9629870129870131 vs threshold 0.9629870129870131
- breast_cancer seed 9 (stopped): transplant: measured 0.942866688940862 vs threshold 0.942866688940862
- digits seed 0 (stopped): 64 features; the limit is 60. This is a CPU-friendly limit for the demo.
- digits seed 1 (stopped): 64 features; the limit is 60. This is a CPU-friendly limit for the demo.
- digits seed 2 (stopped): 64 features; the limit is 60. This is a CPU-friendly limit for the demo.
- digits seed 3 (stopped): 64 features; the limit is 60. This is a CPU-friendly limit for the demo.
- digits seed 4 (stopped): 64 features; the limit is 60. This is a CPU-friendly limit for the demo.
- digits seed 5 (stopped): 64 features; the limit is 60. This is a CPU-friendly limit for the demo.
- digits seed 6 (stopped): 64 features; the limit is 60. This is a CPU-friendly limit for the demo.
- digits seed 7 (stopped): 64 features; the limit is 60. This is a CPU-friendly limit for the demo.
- digits seed 8 (stopped): 64 features; the limit is 60. This is a CPU-friendly limit for the demo.
- digits seed 9 (stopped): 64 features; the limit is 60. This is a CPU-friendly limit for the demo.
