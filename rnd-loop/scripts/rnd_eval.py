"""Helpers for rnd-loop evaluators. Stdlib only.

`rnd.py init` copies this file to <project>/rnd/_lib/rnd_eval.py, so a project's evaluators keep working without the
skill installed and stay reproducible when the skill changes. Update the copy with `rnd.py init <task> --refresh-lib`.

An evaluator writes ONE metrics file (path from env RND_METRICS_FILE, set by `rnd.py run`):

    {"cases": {"<case>": {"<metric>": number}}, "aggregate": {"<metric>": number}, "invalid": "<reason>"?}

Typical use:

    from rnd_eval import Metrics, require, classification, errors
    m = Metrics()
    why = require(paths=["data/case1.ifc"], modules=["ifcopenshell"])
    if why: m.invalid(why); m.write(); raise SystemExit(0)      # measurement impossible != result bad
    m.add("case1", **classification(truth, pred, positive="editable"))
    m.write()
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import shutil
import subprocess
from pathlib import Path


class Metrics:
    """Collects per-case metrics and writes the file rnd.py grades."""

    def __init__(self) -> None:
        self.cases: dict[str, dict[str, float]] = {}
        self.aggregate: dict[str, float] = {}
        self.notes: dict[str, object] = {}         # free-form context kept in the run snapshot (not graded)
        self._invalid: str | None = None

    def add(self, case: str, **metrics: float) -> None:
        clean = {k: _num(v) for k, v in metrics.items() if _num(v) is not None}
        self.cases.setdefault(case, {}).update(clean)

    def agg(self, **metrics: float) -> None:
        self.aggregate.update({k: _num(v) for k, v in metrics.items() if _num(v) is not None})

    def mean(self, *names: str) -> None:
        """aggregate[name] = mean over cases that have it (an unweighted mean: say so in the report)."""
        for n in names:
            vals = [c[n] for c in self.cases.values() if n in c]
            if vals:
                self.aggregate[n] = sum(vals) / len(vals)

    def invalid(self, reason: str) -> None:
        """The measurement itself failed (crash, missing data, out of memory): rnd.py records it as invalid."""
        self._invalid = reason

    def write(self, path: str | os.PathLike | None = None) -> Path:
        out = Path(path or os.environ.get("RND_METRICS_FILE") or "last_metrics.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        data: dict = {"cases": self.cases, "aggregate": self.aggregate}
        if self.notes:
            data["notes"] = self.notes
        if self._invalid:
            data["invalid"] = self._invalid
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        return out


def _num(v):
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)) and math.isfinite(v):
        return v
    return None


def require(paths=(), modules=(), commands=(), min_free_gb: float | None = None, where: str = ".") -> str | None:
    """Check resources BEFORE measuring. Returns the reason the run cannot be measured, or None."""
    missing = [str(p) for p in paths if not Path(p).exists()]
    if missing:
        return "missing files: " + ", ".join(missing[:5])
    mods = [m for m in modules if importlib.util.find_spec(m) is None]
    if mods:
        return "missing python modules: " + ", ".join(mods)
    cmds = [c for c in commands if shutil.which(c) is None]
    if cmds:
        return "missing commands: " + ", ".join(cmds)
    if min_free_gb is not None:
        free = shutil.disk_usage(where).free / 1e9
        if free < min_free_gb:
            return f"only {free:.1f} GB free, need {min_free_gb} GB"
    return None


def classification(truth: dict, pred: dict, positive=None, labels=None) -> dict[str, float]:
    """Labels predicted for items (ids) against confirmed labels.

    Counts only items present in `truth` (the oracle decides what is graded). Items the tool did not label count as
    wrong and are reported in n_missing. With `positive`, also precision / recall / f1 of that label, and
    false_positive / false_negative counts: decide in the charter which one is worse (a wrong "ok" usually is).
    """
    ids = list(truth)
    n = len(ids)
    ok = sum(1 for i in ids if pred.get(i) == truth[i])
    out = {"n": n, "correct": ok, "accuracy": ok / n if n else 0.0, "n_missing": sum(1 for i in ids if i not in pred)}
    for lab in labels or sorted({truth[i] for i in ids} | {pred[i] for i in ids if i in pred}, key=str):
        tp = sum(1 for i in ids if truth[i] == lab and pred.get(i) == lab)
        out[f"recall_{lab}"] = tp / max(1, sum(1 for i in ids if truth[i] == lab))
    if positive is not None:
        tp = sum(1 for i in ids if truth[i] == positive and pred.get(i) == positive)
        fp = sum(1 for i in ids if truth[i] != positive and pred.get(i) == positive)
        fn = sum(1 for i in ids if truth[i] == positive and pred.get(i) != positive)
        p, r = tp / max(1, tp + fp), tp / max(1, tp + fn)
        out.update(precision=p, recall=r, f1=2 * p * r / (p + r) if p + r else 0.0, false_positive=fp, false_negative=fn)
    return out


def confusion(truth: dict, pred: dict) -> dict[str, dict[str, int]]:
    """{truth_label: {predicted_label: count}} for the report (not graded)."""
    out: dict[str, dict[str, int]] = {}
    for i, t in truth.items():
        p = str(pred.get(i, "(none)"))
        out.setdefault(str(t), {}).setdefault(p, 0)
        out[str(t)][p] += 1
    return out


def errors(truth: dict, pred: dict) -> dict[str, float]:
    """Numeric errors pred - truth over ids in truth: n, n_missing, mean, mae, rmse, p50/p95 of |error|, max_abs."""
    d = [float(pred[i]) - float(truth[i]) for i in truth if i in pred and _num(pred[i]) is not None]
    a = sorted(abs(x) for x in d)
    if not a:
        return {"n": 0, "n_missing": len(truth)}

    def q(p):
        k = (len(a) - 1) * p
        lo, hi = math.floor(k), math.ceil(k)
        return a[lo] + (a[hi] - a[lo]) * (k - lo)
    return {"n": len(a), "n_missing": len(truth) - len(a), "mean": sum(d) / len(d), "mae": sum(a) / len(a),
            "rmse": math.sqrt(sum(x * x for x in d) / len(d)), "p50_abs": q(0.5), "p95_abs": q(0.95), "max_abs": a[-1]}


def run(cmd, cwd=None, timeout: float = 3600) -> subprocess.CompletedProcess:
    """Run a command of the system under test; output captured as text (UTF-8, also on Windows)."""
    return subprocess.run(cmd, cwd=cwd, shell=isinstance(cmd, str), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout)


def load_json(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
