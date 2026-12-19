"""scripts/sunucu_deploy.py — kuru çalışma ve argüman doğrulama testleri.

Gerçek SSH/scp/ağ YOKTUR: kuru çalışma hiçbir komut çalıştırmaz; gerçek mod
sahte runner ile sınanır. Bu dosya sunucuya bağlanmaz.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_SRC = ROOT / "scripts" / "sunucu_deploy.py"
FULL = "abcdef1234567890abcdef1234567890abcdef12"
SHORT = FULL[:7]
OLD = "1111111222222222222222222222222222222222"
YEDEK = "/home/ubuntu/hsc-borsa-yedek/20261219-105500-1111111"


def _modul():
    spec = importlib.util.spec_from_file_location("sunucu_deploy", _SRC)
    mod = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class FakeRunner:
    def __init__(self, handler=None):
        self.calls: list[list[str]] = []
        self.handler = handler

    def __call__(self, cmd, **kw):
        self.calls.append(list(cmd))
        if self.handler is not None:
            return self.handler(list(cmd))
        return mod.Result(0, "", "")  # type: ignore[name-defined]


mod = _modul()


def _saglik(version=SHORT, paper=True, live=False):
    return ('{"ok": true, "status": "ok", "paper_only": %s, '
            '"live_allowed": %s, "version": "%s"}'
            % (str(paper).lower(), str(live).lower(), version))


def _basarili_handler(health_text=None, panel="200\n", guard="11\n"):
    def h(cmd):
        joined = " ".join(cmd)
        if "rev-parse --abbrev-ref HEAD" in joined:
            return mod.Result(0, "p0-edge-gate\n", "")
        if "rev-parse --verify" in joined:
            return mod.Result(0, FULL + "\n", "")
        if "bundle create" in joined or "bundle verify" in joined:
            return mod.Result(0, "", "")
        if cmd[0] == "scp":
            return mod.Result(0, "", "")
        if cmd[0] == "ssh":
            if "git fetch" in joined and "merge --ff-only" in joined:
                return mod.Result(0,
                    f"ESKI_SHA={OLD}\nYEDEK={YEDEK}\nAPP_VERSION={SHORT}\n"
                    f"TUR_ONCE=10\nYENI_SHA={FULL}\nSENKRON_TAMAM={YEDEK}\n", "")
            if "curl -fsS" in joined and "/health" in joined:
                return mod.Result(0, health_text or _saglik(), "")
            if "curl -sS" in joined and "8501" in joined:
                return mod.Result(0, panel, "")
            if "koruma_surucusu.json" in joined:
                return mod.Result(0, guard, "")
        return mod.Result(0, "", "")
    return h


# --------------------------------------------------------------- kuru çalışma
def test_varsayilan_kuru_calisma_runner_cagirmaz(capsys):
    fake = FakeRunner()
    rc = mod.main([], runner=fake, sleep_fn=lambda s: None)
    assert rc == 0
    assert fake.calls == []  # hiçbir SSH/scp/git komutu çalıştırılmadı
    out = capsys.readouterr().out
    assert "KURU ÇALIŞMA" in out
    for parca in ("ubuntu@13.60.38.51", "/home/ubuntu/hsc-borsa-analiz",
                  "p0-edge-gate", "git bundle create", "scp -i ~/.ssh/hsc_aws",
                  "git merge --ff-only FETCH_HEAD", "backend/config.yaml",
                  "launch_all.py", "http://127.0.0.1:8010/health",
                  "http://127.0.0.1:8501/", "users/koruma_surucusu.json",
                  "git reset --hard", "users/aktif_parametreler.json",
                  "KILL_SWITCH", "--gercek"):
        assert parca in out, parca
    for sir in ("PRIVATE KEY", "BEGIN OPENSSH", "password=", "token="):
        assert sir not in out


def test_kuru_calisma_acik_bayrak_ile_ayni(capsys):
    fake = FakeRunner()
    rc = mod.main(["--dry-run"], runner=fake, sleep_fn=lambda s: None)
    assert rc == 0 and fake.calls == []
    assert "KURU ÇALIŞMA" in capsys.readouterr().out


# --------------------------------------------------------- argüman doğrulama
@pytest.mark.parametrize("argv", [
    ["--sunucu", "13.60.38.51;rm -rf /"],
    ["--kullanici", "Ubuntu"],
    ["--dizin", "home/ubuntu/hsc-borsa-analiz"],
    ["--dizin", "/home/ubuntu/../etc"],
    ["--dal", "bad branch"],
    ["--dal", "-x"],
    ["--hedef-sha", "xyz"],
    ["--port", "0"],
    ["--zaman-asimi", "0"],
    ["--bekleme", "-1"],
    ["--dry-run", "--gercek"],
    ["--geri-donus"],
    ["--geri-donus", "--yedek-dizini", "/tmp/x"],
    ["--yedek-dizini", YEDEK],
])
def test_gecersiz_arguman_reddedilir(argv):
    fake = FakeRunner()
    with pytest.raises(SystemExit) as ei:
        mod.main(argv, runner=fake, sleep_fn=lambda s: None)
    assert ei.value.code == 2
    assert fake.calls == []


# ------------------------------------------------------------ sağlık saf test
def test_saglik_degerlendirme():
    assert mod._saglik_degerlendir(_saglik(), FULL) == []
    assert mod._saglik_degerlendir(_saglik(version=OLD), FULL)
    assert mod._saglik_degerlendir(_saglik(paper=False), FULL)
    assert mod._saglik_degerlendir(_saglik(live=True), FULL)
    assert mod._saglik_degerlendir("bozuk-json", FULL)
    assert mod._saglik_degerlendir('{"ok": false}', FULL)


# ------------------------------------------------------------ gerçek mod (sahte runner)
def test_gercek_mod_basarili_akis(capsys):
    fake = FakeRunner(_basarili_handler())
    rc = mod.main(["--gercek", "--bekleme", "0"], runner=fake,
                  sleep_fn=lambda s: None)
    assert rc == 0
    ci = [" ".join(c) for c in fake.calls]
    # Yerel git -> bundle -> scp -> ssh (senkron, health, panel, tur)
    assert any("git -C" in c and "bundle create" in c for c in ci)
    assert any("bundle verify" in c for c in ci)
    scp = next(c for c in fake.calls if c[0] == "scp")
    assert scp[-1] == f"ubuntu@13.60.38.51:/tmp/hsc-deploy-{SHORT}.bundle"
    uzak = [c for c in ci if c.startswith("ssh")]
    assert len(uzak) >= 4
    deploy = "\n".join(uzak)
    for parca in ("git fetch", "git merge --ff-only FETCH_HEAD",
                  "backend/config.yaml", "launch_all.py", ".venv/bin/python",
                  "--exclude=users", "--exclude=keys", "--exclude=.env",
                  "--exclude=.streamlit", "users/koruma_surucusu.json",
                  "chmod 700", "eski-sha.txt", "stash push"):
        assert parca in deploy, parca
    assert "git push" not in deploy and "rsync" not in deploy
    assert "KILL_SWITCH" not in deploy and "aktif_parametreler" not in deploy
    assert "Senkron tamam" in capsys.readouterr().out


def test_gercek_mod_saglik_hatasinda_geri_doner(capsys):
    state = {"health": 0}
    def h(cmd):
        joined = " ".join(cmd)
        if "git reset --hard" in joined:
            return mod.Result(0, f"ESKI_SHA={OLD}\nGERI_DONUS_TAMAM={YEDEK}\n", "")
        if "curl -fsS" in joined and "/health" in joined:
            state["health"] += 1
            # İlk sağlık yanlış sürüm; geri dönüş sonrası eski sürüm sağlıklı.
            return mod.Result(0, _saglik(version=("badbeef" if state["health"] == 1 else OLD)), "")
        return _basarili_handler()(cmd)
    fake = FakeRunner(h)
    rc = mod.main(["--gercek", "--bekleme", "0"], runner=fake,
                  sleep_fn=lambda s: None)
    assert rc == 1
    calls = [" ".join(c) for c in fake.calls]
    assert any("git reset --hard" in c for c in calls)
    assert any("backend-config.yaml" in c and "launch_rollback.out" in c for c in calls)
    assert state["health"] >= 2
    out = capsys.readouterr()
    assert "geri" in (out.out + out.err).lower()


def test_geri_donus_kuru_ve_gercek():
    fake = FakeRunner()
    rc = mod.main(["--geri-donus", "--yedek-dizini", YEDEK], runner=fake,
                  sleep_fn=lambda s: None)
    assert rc == 0 and fake.calls == []
    assert "git reset --hard" in mod._kuru_geri_donus_plan(mod._ayarlari_oku(
        ["--geri-donus", "--yedek-dizini", YEDEK])[1])

    def h(cmd):
        joined = " ".join(cmd)
        if "git reset --hard" in joined:
            return mod.Result(0, f"ESKI_SHA={OLD}\nGERI_DONUS_TAMAM={YEDEK}\n", "")
        if "curl -fsS" in joined:
            return mod.Result(0, _saglik(version=OLD), "")
        return mod.Result(0, "", "")
    fake2 = FakeRunner(h)
    rc = mod.main(["--geri-donus", "--yedek-dizini", YEDEK, "--gercek"],
                  runner=fake2, sleep_fn=lambda s: None)
    assert rc == 0
    calls = [" ".join(c) for c in fake2.calls]
    assert any("git reset --hard" in c for c in calls)
    assert any("launch_all.py" in c and "launch_rollback.out" in c for c in calls)
    assert not any("git fetch" in c for c in calls)


def test_yerel_dal_ve_hedef_sha_uyusmazligi_sunucuya_dokunmaz():
    def wrong_branch(cmd):
        if "rev-parse --abbrev-ref HEAD" in " ".join(cmd):
            return mod.Result(0, "other-branch\n", "")
        return mod.Result(0, "", "")
    fake = FakeRunner(wrong_branch)
    assert mod.main(["--gercek", "--bekleme", "0"], runner=fake,
                    sleep_fn=lambda s: None) == 2
    assert not any(c[0] in ("scp", "ssh") for c in fake.calls)

    fake2 = FakeRunner(_basarili_handler())
    rc = mod.main(["--gercek", "--bekleme", "0", "--hedef-sha", "1234567"],
                  runner=fake2, sleep_fn=lambda s: None)
    assert rc == 2
    assert not any(c[0] in ("scp", "ssh") for c in fake2.calls)


def test_kaynakta_sir_ve_yasak_eylem_yok():
    src = _SRC.read_text(encoding="utf-8")
    assert "PRIVATE KEY" not in src
    assert "admin_master.key" not in src
    a = mod._ayarlari_oku([])[1]
    uzak = mod._deploy_uzak_script(a, FULL, "/tmp/b.bundle") + mod._rollback_uzak_script(a, YEDEK)
    assert "aktif_parametreler" not in uzak
    assert "KILL_SWITCH" not in uzak and "HALT" not in uzak
