"""Run the four host scenarios and check the recorded model behaviour."""
from pathlib import Path
import runpy

bench = runpy.run_path(str(Path(__file__).resolve().parent / "tools/bench_z50.py"), run_name="__main__")
first, second, third, reset = [bench["b" + str(i)] for i in range(1, 5)]
stalls = first.hangs + second.hangs + reset.hangs
if stalls != 3 or first.s.status != 0 or third.s.expose_status or reset.s.frames != 0:
    raise SystemExit("FAIL: compare polling, stop state and GOP reset with the recorded trace")
print("H264-MODEL-PASS 4 scenarios, 3 expected polling stalls, stopped and reset")
