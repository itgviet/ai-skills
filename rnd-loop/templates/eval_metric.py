"""Evaluator for R&D task "{{task}}" (type: metric). Run by `rnd.py run {{task}}` from the project root.

Fill CASES and measure(). Rules (rnd-loop playbook):
- cases are independent of each other and of the data the method was tuned on (P1);
- a case without ground truth gives a relative baseline only, say so in the notebook (P2);
- a measurement that could not be made is `invalid`, never a bad score (P7);
- measure the number the system really shows or decides with, not a convenient proxy (P8).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]                 # project root (rnd/{{task}}/eval.py)
sys.path.insert(0, str(ROOT / "rnd" / "_lib"))
from rnd_eval import Metrics, errors, require  # noqa: E402,F401  (errors: see measure())

# case name -> its inputs and its reference (ground truth). Keep the reference outside the method's own output.
CASES = {
    # "site_a": {"input": "data/site_a.las", "reference": "data/site_a_reference.json"},
}


def measure(name: str, case: dict) -> dict:
    """Run the system on one case and return {metric: number}. Example with numeric errors against a reference:
        pred = run_my_tool(case["input"])                    # {item_id: value}
        truth = load_json(case["reference"])                 # {item_id: value}
        return errors(truth, pred)                           # n, mae, rmse, p95_abs, max_abs ...
    """
    raise NotImplementedError("fill measure() for this task")


def main() -> None:
    m = Metrics()
    why = require(paths=[p for c in CASES.values() for p in c.values() if isinstance(p, str)])
    if not CASES:
        why = "no cases defined in rnd/{{task}}/eval.py"
    if why:
        m.invalid(why)
        print("[eval] invalid:", why)
        m.write()
        return
    for name, case in CASES.items():
        try:
            m.add(name, **measure(name, case))
        except Exception as e:                              # one broken case invalidates the run: never grade a partial measurement
            m.invalid(f"{name}: {type(e).__name__}: {e}")
            break
    m.mean(*{k for c in m.cases.values() for k in c})
    out = m.write()
    print("[eval] wrote", out)


if __name__ == "__main__":
    main()
