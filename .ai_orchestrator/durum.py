# -*- coding: utf-8 -*-
"""OpenCode aktivite ibaresi — CLI.

  python .ai_orchestrator/durum.py                 # durum oku
  python .ai_orchestrator/durum.py --set "mesaj"  # yeni eylem yaz
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ui import agent_status  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="", dest="set_message")
    ap.add_argument("--status", default="working")
    args = ap.parse_args(argv)
    if args.set_message:
        agent_status.log(args.set_message, status=args.status)
    print(json.dumps(agent_status.status(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
