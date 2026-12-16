"""A.2b — Yedek arşivini yeni parolayla yeniden paketleme."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import yedek_yeniden_paketle as yp  # noqa: E402
from ui import backup_crypto as bc  # noqa: E402
from ui import backup_recovery as br  # noqa: E402

ESKI = "eski-yedek-parola-1"
YENI = "yeni-yedek-parola-2"


def _yedek(tmp_path, parola=ESKI):
    users = tmp_path / "users"
    users.mkdir()
    (users / "accounts_vault.json.enc").write_bytes(b"GIZLI-KASA")
    (users / "decision_ledger.jsonl").write_text('{"a":1}\n', encoding="utf-8")
    r = br.create_backup(user_dir=users, root=tmp_path / "backups", password=parola)
    assert r["ok"] is True
    return pathlib.Path(r["path"])


def test_yeni_parolayla_yeniden_paketleme(tmp_path):
    src = _yedek(tmp_path)
    r = yp.yeniden_paketle(src, eski_parola=ESKI, yeni_parola=YENI,
                           gecmis=tmp_path / "g.jsonl")
    assert r["ok"] and r["dogrulandi"] and r["sir_yeniden_siflendi"]
    yeni = pathlib.Path(r["hedef"])
    duz = bc.zarf_ac((yeni / br.SECRETS_ENVELOPE).read_bytes(), YENI, baglam=yeni.name)
    assert b"R0laTEktS0FTQQ==" in duz
    try:
        bc.zarf_ac((yeni / br.SECRETS_ENVELOPE).read_bytes(), ESKI, baglam=yeni.name)
        assert False, "eski parola hala acmamali"
    except bc.SifreHatasi:
        pass
    m = json.loads((yeni / br.MANIFEST).read_text(encoding="utf-8"))
    assert m["secrets_encrypted"] and m["repacked_from"] == src.name
    assert bc.zarf_ac((src / br.SECRETS_ENVELOPE).read_bytes(), ESKI, baglam=src.name)


def test_yanlis_eski_parola_hedef_olusturmaz(tmp_path):
    src = _yedek(tmp_path)
    once = set(p.name for p in (tmp_path / "backups").iterdir())
    r = yp.yeniden_paketle(src, eski_parola="yanlis", yeni_parola=YENI)
    assert r["ok"] is False and r["reason"] == "eski_parola_yanlis"
    assert set(p.name for p in (tmp_path / "backups").iterdir()) == once


def test_parola_yoksa_red(tmp_path):
    src = _yedek(tmp_path)
    assert yp.yeniden_paketle(src, eski_parola=None, yeni_parola=YENI)["reason"] == "parola_yok"
    assert yp.yeniden_paketle(src, eski_parola=ESKI, yeni_parola=None)["reason"] == "parola_yok"


def test_parola_ciktida_gorunmez(tmp_path):
    src = _yedek(tmp_path)
    r = yp.yeniden_paketle(src, eski_parola=ESKI, yeni_parola=YENI)
    assert ESKI not in repr(r) and YENI not in repr(r)


def test_zarfsiz_yedek_kopyalanir(tmp_path):
    users = tmp_path / "users"
    users.mkdir()
    (users / "decision_ledger.jsonl").write_text('{"a":1}\n', encoding="utf-8")
    r0 = br.create_backup(user_dir=users, root=tmp_path / "b", include_secrets=False)
    r = yp.yeniden_paketle(pathlib.Path(r0["path"]), yeni_parola=None,
                           gecmis=tmp_path / "g.jsonl")
    assert r["ok"] and r["sir_yeniden_siflendi"] is False
    assert (pathlib.Path(r["hedef"]) / "decision_ledger.jsonl").is_file()
    assert not (pathlib.Path(r["hedef"]) / br.SECRETS_ENVELOPE).exists()
