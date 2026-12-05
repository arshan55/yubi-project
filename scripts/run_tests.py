"""Run the project’s plain assertion tests when pytest cannot be installed."""

import importlib.util
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
spec = importlib.util.spec_from_file_location("test_core", ROOT / "tests" / "test_core.py")
if spec is None or spec.loader is None:
    raise SystemExit("could not load tests/test_core.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
tests = [
    (name, value)
    for name, value in vars(module).items()
    if name.startswith("test_") and callable(value)
]
started = time.perf_counter()
for name, test in tests:
    test()
    print(f"PASS {name}")
print(
    f"{len(tests)} tests passed in {time.perf_counter() - started:.3f}s (assertion runner; pytest unavailable)"
)
