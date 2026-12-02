import re
from pathlib import Path

root = Path(__file__).resolve().parent.parent
pages = sorted(p.stem for p in (root / "app_pages").glob("*.py") if not p.name.startswith("__"))
tests = list((root / "tests").glob("test_*.py"))
blob = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in tests)
print(f"PAGES={len(pages)} TESTFILES={len(tests)}")
for name in pages:
    src = (root / "app_pages" / f"{name}.py").read_text(encoding="utf-8", errors="ignore")
    mods = re.findall(r"from ui import ([A-Za-z0-9_, ]+)", src)
    modnames = [m.strip() for part in mods for m in part.split(",")]
    covered = [m for m in modnames if f"import {m}" in blob or f", {m}" in blob or m in blob]
    status = "OK" if covered or len(modnames) == 0 else "CHECK"
    print(f"{name}|{status}|{','.join(modnames[:4])}")
