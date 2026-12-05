from pathlib import Path
import re

text = Path("SUBMISSION.md").read_text(encoding="utf-8")
words = re.findall(r"\b[\w’'-]+\b", text)
print(f"SUBMISSION.md word count: {len(words)} / 800")
if len(words) > 800:
    raise SystemExit(1)
