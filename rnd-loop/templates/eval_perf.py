"""Evaluator for R&D task "{{task}}" (type: perf). Run by `rnd.py run {{task}}` from the project root.

Speed / memory with the output held fixed. Playbook P13 / P14:
- run once with no change to measure the noise BEFORE setting tolerance;
- on a shared machine, record the load during each measurement and compare quiet runs only;
- multi-threaded code in a container limited by quota: check how many threads it really starts.
The output must stay the same (checksum or a quality metric as a constraint), or the speed-up is not a speed-up.
"""
import hashlib
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rnd" / "_lib"))
from rnd_eval import Metrics, require, run  # noqa: E402

REPEAT = 3               # take the median of REPEAT runs per case
CASES = {
    # "small": {"cmd": "python tools/process.py data/small.las out/small.ply", "output": "out/small.ply"},
}


def load_avg() -> float | None:
    try:
        return os.getloadavg()[0]                          # Linux / macOS
    except (AttributeError, OSError):
        return None                                        # Windows: record nothing rather than a wrong number


def main() -> None:
    m = Metrics()
    why = require() if CASES else "no cases defined"
    if why:
        m.invalid(why)
        m.write()
        return
    for name, c in CASES.items():
        times, loads = [], []
        for _ in range(REPEAT):
            loads.append(load_avg())
            t0 = time.perf_counter()
            p = run(c["cmd"], cwd=ROOT)
            times.append(time.perf_counter() - t0)
            if p.returncode != 0:
                m.invalid(f"{name}: exit {p.returncode}: {p.stderr[-300:]}")
                m.write()
                return
        times.sort()
        out = ROOT / c["output"]
        digest = int(hashlib.sha256(out.read_bytes()).hexdigest()[:12], 16) if out.is_file() else 0
        m.add(name, time_s=times[len(times) // 2], time_spread_s=times[-1] - times[0], output_hash=digest,
              load=max((x for x in loads if x is not None), default=-1))
    print("[eval] wrote", m.write())


if __name__ == "__main__":
    main()
