"""Source-tree CLI entry point; works without editable installation."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mmagent.cli import main  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) > 1:
        main()
    else:
        sys.argv.append("run")
        main()
