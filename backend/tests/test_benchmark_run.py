import json
from dovetail.benchmark.cli import main
STAGES = {"baseline", "degraded", "transplant", "reconstruction", "gap_recovery"}
def test_breast_cancer_seed_3_writes_both_results_files(tmp_path):
    assert main(["--dataset", "breast_cancer", "--seed", "3", "--out", str(tmp_path)]) == 0
    data = json.loads((tmp_path / "benchmark_results.json").read_text())
    assert {"command", "seeds", "versions"} <= data.keys()
    assert data["seeds"] == [3]
    (run,) = data["runs"]
    assert run["status"] == "completed"
    assert set(run["scores"]) == STAGES
    rows = (tmp_path / "benchmark_results.md").read_text().splitlines()
    row = next(r for r in rows if r.startswith("| breast_cancer |"))
    assert row.split("|")[2].strip() == "1/1"
