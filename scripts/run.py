"""Source-tree CLI entry point; works without editable installation."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mmagent.cli import main

if len(sys.argv) > 1:
    main()
else:
    sys.argv.append("run")
    main()
