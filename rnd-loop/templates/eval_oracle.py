"""Evaluator for R&D task "{{task}}" (type: oracle). Run by `rnd.py run {{task}}` from the project root.

For a tool that PREDICTS a label per item (element, file, record) and an answer that only a person or an outside
system can give: a user or expert checked the real outcome (e.g. opened the file in the target software).

- Store each confirmed answer in rnd/{{task}}/oracle/<case>.json as {"item_id": "label", ...} and record who
  confirmed it, when and how in charter [oracle] (provenance is part of the evidence).
- When you cannot run the target system yourself, prepare variant inputs that change ONE thing and ask the person
  who can to try them; their answers become new cases (playbook P18).
- Never write the oracle from the tool's own output: that grades the tool with itself.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rnd" / "_lib"))
from rnd_eval import Metrics, classification, confusion, load_json, require  # noqa: E402

ORACLE = ROOT / "rnd" / "{{task}}" / "oracle"
POSITIVE = None          # e.g. "editable": the label whose false positives / negatives the charter cares about

# case name -> input of the system under test; the case name is also the oracle file name (oracle/<case>.json)
CASES = {
    # "file_v8": "data/fixtures/ExportV8.ifc",
}


def predict(name: str, path: str) -> dict:
    """Run the system on one input and return {item_id: predicted_label}."""
    raise NotImplementedError("fill predict() for this task")


def main() -> None:
    m = Metrics()
    why = require(paths=list(CASES.values()) + [str(ORACLE / f"{c}.json") for c in CASES]) if CASES else "no cases defined"
    if why:
        m.invalid(why)
        print("[eval] invalid:", why)
        m.write()
        return
    conf = {}
    for name, path in CASES.items():
        truth = load_json(ORACLE / f"{name}.json")
        try:
            pred = predict(name, path)
        except Exception as e:
            m.invalid(f"{name}: {type(e).__name__}: {e}")
            break
        m.add(name, **classification(truth, pred, positive=POSITIVE))
        conf[name] = confusion(truth, pred)
        wrong = [i for i in truth if pred.get(i) != truth[i]]
        if wrong:
            print(f"[eval] {name}: {len(wrong)} wrong, e.g. {wrong[:5]}")
    m.notes["confusion"] = conf
    m.mean("accuracy")
    m.agg(correct=sum(c.get("correct", 0) for c in m.cases.values()), n=sum(c.get("n", 0) for c in m.cases.values()))
    print("[eval] wrote", m.write())


if __name__ == "__main__":
    main()
