"""Scan for hardcoded secrets / API keys in the project (excluding venv, git, caches)."""
import re, pathlib, sys

pat = re.compile(
    r"""(api_key|api_secret|secret_key|secret_token|private_key|hmac_key|password|passwd|auth_token)
        \s*[:=]\s*
        ['"]([^'"]{8,})['"]""",
    re.I | re.X,
)
skip = re.compile(r"\.venv|__pycache__|node_modules|\.git/|\.streamlit|secrets\.toml|\.cache|\.ruff|\.mypy|\.pytest|firecrawl-main|Deep-Research|/archives|/dist|/build|\.whl$")

root = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(".")
exts = {".py", ".yaml", ".yml", ".toml", ".json", ".bat", ".ps1", ".vbs",
        ".env", ".txt", ".ini", ".cfg", ".conf", ".spec", ".iss"}

hits = []
for p in root.rglob("*"):
    if not p.is_file() or p.suffix not in exts:
        continue
    if skip.search(str(p)):
        continue
    try:
        txt = p.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        continue
    for m in pat.finditer(txt):
        line = txt.count("\n", 0, m.start()) + 1
        val = m.group(2)
        # filter obvious placeholders
        if any(x in val.lower() for x in ("placeholder", "example", "your-", "xxx", "changeme", "dummy", "test", "bot_token_buraya", "chat_id_buraya")):
            continue
        hits.append(f"{p}:{line}: {m.group(1)} = {val[:20]}... ({len(val)} chars)")

if hits:
    print(f"{len(hits)} potential hardcoded secrets:")
    for h in hits:
        print(" ", h)
else:
    print("No hardcoded secrets found.")

# Also scan for common sensitive file contents
print("\n--- .env / .env.example check ---")
for env in root.glob(".env*"):
    print(f"  {env} ({env.stat().st_size} bytes)")
    try:
        for line in env.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, _, v = line.partition("=")
                print(f"    {k.strip()} = ({len(v.strip())} chars, {'SET' if v.strip() else 'empty'})")
    except Exception as e:
        print(f"    read error: {e}")
