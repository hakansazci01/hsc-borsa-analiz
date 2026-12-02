"""Rapor dışa aktarımı testleri — canlı YOK."""

from __future__ import annotations

import csv
import io
import json

from ui import report_export as re


def _controls():
    return [{"name": "hac", "verdict": "NO-GO", "evidence": "p=0.052"},
            {"name": "maliyet", "verdict": "NO-GO", "evidence": "225 bp"}]


def test_markdown_csv():
    md = re.markdown(_controls())
    assert "DENETİM RAPORU" in md and "NO-GO" in md and "225 bp" in md
    txt = re.csv_text(_controls())
    rows = list(csv.DictReader(io.StringIO(txt)))
    assert len(rows) == 2 and rows[0]["kontrol"] == "hac"
    assert rows[0]["canli"] == "hayir"


def test_bundle_and_audit(tmp_path):
    b = re.export_bundle(_controls(), tmp_path / "bundle")
    assert b["ok"] is True and len(b["files"]) == 3
    manifest = json.loads((tmp_path / "bundle" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["verdict"] == "NO-GO" and manifest["controls"] == 2
    assert len(manifest["files"]) == 2
    a = re.audit(_controls())
    assert a["verdict"] == "NO-GO" and a["go"] is False
    assert a["live_allowed"] is False
