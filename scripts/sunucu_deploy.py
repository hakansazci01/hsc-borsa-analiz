#!/usr/bin/env python3
"""AWS sunucu senkron betiği — VARSAYILAN KURU ÇALIŞMA.

Sunucu: ubuntu@13.60.38.51 · dizin: /home/ubuntu/hsc-borsa-analiz · dal: p0-edge-gate.
Yöntem: git bundle + scp + ssh (push yok, rsync yok; users/, .env, .streamlit, keys/ korunur).

Bu betik normalde hiçbir bağlantı açmaz; yalnız planı yazdırır. Gerçek senkron için
açık `--gercek` (eş anlamlı: `--execute`, `--uygula`) bayrağı gerekir.

Sırlar: SSH anahtarının yalnız YOLU kullanılır; içeriği okunmaz/yazdırılmaz.
Uzak yedekte users/, keys/, .env, .streamlit/ arşive alınmaz. Sunucuda
KILL_SWITCH/HALT oluşturulmaz, users/aktif_parametreler.json'a dokunulmaz.
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Sequence

ROOT = Path(__file__).resolve().parent.parent

SUNUCU = "13.60.38.51"
KULLANICI = "ubuntu"
DIZIN = "/home/ubuntu/hsc-borsa-analiz"
DAL = "p0-edge-gate"
YEDEK_KOK = "/home/ubuntu/hsc-borsa-yedek"
SSH_ANAHTAR = "~/.ssh/hsc_aws"
HEALTH_URL = "http://127.0.0.1:8010/health"
PANEL_URL = "http://127.0.0.1:8501/"

_HOST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]*$")
_USER_RE = re.compile(r"^[a-z_][a-z0-9_-]*$")
_PATH_RE = re.compile(r"^/[A-Za-z0-9._/-]+$")
_REF_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
_SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
_KEY_RE = re.compile(r"^[A-Za-z0-9._~/:\-]+$")


@dataclass
class Result:
    returncode: int
    stdout: str = ""
    stderr: str = ""


@dataclass
class Ayarlar:
    sunucu: str = SUNUCU
    kullanici: str = KULLANICI
    dizin: str = DIZIN
    dal: str = DAL
    yedek_kok: str = YEDEK_KOK
    ssh_anahtar: str = SSH_ANAHTAR
    port: int = 22
    zaman_asimi: int = 120
    bekleme: int = 30
    hedef_sha: str | None = None
    gercek: bool = False
    geri_donus: bool = False
    yedek_dizini: str | None = None

    @property
    def hedef_adres(self) -> str:
        return f"{self.kullanici}@{self.sunucu}"


def _ssh_temel(a: Ayarlar) -> list[str]:
    return ["ssh", "-i", a.ssh_anahtar, "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=10", "-p", str(a.port), a.hedef_adres]


def _scp_temel(a: Ayarlar) -> list[str]:
    return ["scp", "-i", a.ssh_anahtar, "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=10", "-P", str(a.port)]


def _git_temel(a: Ayarlar) -> list[str]:
    return ["git", "-C", str(ROOT)]


def _uzak(script: str, a: Ayarlar) -> list[str]:
    """Uzak kabuk betiğini ssh komutuna ekle (tek argüman, yerel kabuk yok)."""
    return [*_ssh_temel(a), "bash -c " + shlex.quote(script)]


def _deploy_uzak_script(a: Ayarlar, hedef_tam: str, uzak_bundle: str) -> str:
    return """set -euo pipefail
umask 077
cd @DIZIN@
DAL=@DAL@
BUNDLE=@BUNDLE@
HEDEF=@HEDEF@
BRANCH=$(git rev-parse --abbrev-ref HEAD)
if [ "$BRANCH" != "$DAL" ]; then echo "HATA: dal $BRANCH, beklenen $DAL" >&2; exit 3; fi
ESKI=$(git rev-parse HEAD)
B="@YEDEK@/$(date +%Y%m%d-%H%M%S)-${ESKI:0:7}"
mkdir -p "$B"
chmod 700 "$B"
printf '%s\n' "$ESKI" > "$B/eski-sha.txt"
echo "ESKI_SHA=$ESKI"
echo "YEDEK=$B"
git status --porcelain > "$B/durum.txt"
git diff > "$B/calisma.patch"
cp backend/config.yaml "$B/backend-config.yaml"
tar --exclude=.git --exclude=.venv --exclude=users --exclude=__pycache__ \
    --exclude=dist_windows --exclude=build --exclude=backups --exclude=.cache \
    --exclude=.env --exclude=.streamlit --exclude=keys \
    -czf "$B/kod.tar.gz" .
cp "$BUNDLE" "$B/"
restore() { cp "$B/backend-config.yaml" backend/config.yaml 2>/dev/null || true; }
trap 'rc=$?; if [ $rc -ne 0 ]; then restore; fi' EXIT
if ! git diff --quiet -- backend/config.yaml; then
    git stash push -m "pre-sync-$(date +%s)" -- backend/config.yaml >/dev/null
fi
git fetch "$BUNDLE" "$DAL"
git merge --ff-only FETCH_HEAD
restore
ACTUAL=$(git rev-parse HEAD)
if [ "$ACTUAL" != "$HEDEF" ]; then echo "HATA: merge sonrası SHA $ACTUAL, beklenen $HEDEF" >&2; exit 4; fi
.venv/bin/python -c "import backend.app.main as m; print('APP_VERSION=' + str(m.APP_VERSION))"
TUR_ONCE=""
if [ -f users/koruma_surucusu.json ]; then
    TUR_ONCE=$(.venv/bin/python -c "import json; d=json.load(open('users/koruma_surucusu.json')); print(d.get('tur',''))" 2>/dev/null || true)
fi
if [ -f /tmp/streamlit.pid ]; then kill "$(cat /tmp/streamlit.pid)" 2>/dev/null || true; sleep 2; fi
nohup .venv/bin/python launch_all.py > /tmp/launch_sync.out 2>&1 &
echo "TUR_ONCE=$TUR_ONCE"
echo "YENI_SHA=$ACTUAL"
echo "SENKRON_TAMAM=$B"
""".replace("@DIZIN@", shlex.quote(a.dizin)).replace(
        "@DAL@", shlex.quote(a.dal)).replace(
        "@BUNDLE@", shlex.quote(uzak_bundle)).replace(
        "@HEDEF@", shlex.quote(hedef_tam)).replace(
        "@YEDEK@", shlex.quote(a.yedek_kok))


def _rollback_uzak_script(a: Ayarlar, yedek: str) -> str:
    return """set -euo pipefail
umask 077
cd @DIZIN@
YEDEK=@YEDEK@
if [ ! -f "$YEDEK/eski-sha.txt" ]; then echo "HATA: eski-sha.txt yok" >&2; exit 5; fi
ESKI=$(cat "$YEDEK/eski-sha.txt")
case "$ESKI" in (*[!0-9a-fA-F]*) echo "HATA: geçersiz eski SHA" >&2; exit 6;; esac
if [ ${#ESKI} -lt 7 ] || [ ${#ESKI} -gt 40 ]; then echo "HATA: eski SHA uzunluğu" >&2; exit 6; fi
git reset --hard "$ESKI"
cp "$YEDEK/backend-config.yaml" backend/config.yaml
nohup .venv/bin/python launch_all.py > /tmp/launch_rollback.out 2>&1 &
echo "ESKI_SHA=$ESKI"
echo "GERI_DONUS_TAMAM=$YEDEK"
""".replace("@DIZIN@", shlex.quote(a.dizin)).replace(
        "@YEDEK@", shlex.quote(yedek))


def _git_sha(hedef_tam: str) -> str:
    return hedef_tam[:7]


def _saglik_degerlendir(metin: str, hedef_tam: str,
                        beklenen_eski: bool = False) -> list[str]:
    """Sağlık JSON'unu doğrula; hata listesi döndür (boş = iyi)."""
    hata: list[str] = []
    try:
        d = json.loads(metin.strip())
    except (ValueError, TypeError):
        return ["/health yanıtı JSON değil"]
    if not isinstance(d, dict):
        return ["/health yanıtı nesne değil"]
    if d.get("ok") is not True:
        hata.append("/health ok=true değil")
    if d.get("paper_only") is not True:
        hata.append("/health paper_only=true değil")
    if d.get("live_allowed") is not False:
        hata.append("/health live_allowed=false değil")
    v = str(d.get("version") or "").strip()
    kisa = _git_sha(hedef_tam)
    if not v:
        hata.append("/health version boş")
    elif not (v == hedef_tam or v == kisa or hedef_tam.startswith(v)
              or v.startswith(kisa)):
        hata.append(f"/health version {v!r} != {kisa!r}")
    return hata


def _kosul_stdout(metin: str, anahtar: str) -> str:
    for satir in metin.splitlines():
        if satir.startswith(anahtar + "="):
            return satir.split("=", 1)[1].strip()
    return ""


def _bundle_yolu(kisa: str | None = None) -> str:
    etiket = kisa or "<KISA_SHA>"
    return str(Path(tempfile.gettempdir()) / f"hsc-deploy-{etiket}.bundle")


def _uzak_bundle_yolu(kisa: str | None = None) -> str:
    etiket = kisa or "<KISA_SHA>"
    return f"/tmp/hsc-deploy-{etiket}.bundle"


def _kuru_plan(a: Ayarlar) -> str:
    hedef = a.hedef_sha or "<YEREL_DAL_HEAD>"
    kisa = a.hedef_sha[:7] if a.hedef_sha else "<KISA_SHA>"
    bundle = _bundle_yolu(kisa if a.hedef_sha else None)
    uzak_bundle = _uzak_bundle_yolu(kisa if a.hedef_sha else None)
    satir = [
        "KURU ÇALIŞMA — hiçbir komut çalıştırılmadı; SSH/scp bağlantısı açılmadı.",
        f"Hedef: {a.hedef_adres}:{a.dizin} (dal {a.dal})",
        f"SSH anahtar yolu: {a.ssh_anahtar} (içerik okunmaz/yazılmaz)",
        "",
        "1) Yerel hazırlık (push yok):",
        f"   git -C {ROOT} rev-parse --abbrev-ref HEAD",
        f"   git -C {ROOT} rev-parse --verify refs/heads/{a.dal}^{{commit}}",
        f"   git bundle create {bundle} {a.dal}  # yerel repo: {ROOT}",
        f"   git bundle verify {bundle}",
        f"   scp -i {a.ssh_anahtar} -P {a.port} <bundle> {a.hedef_adres}:{uzak_bundle}",
        "",
        "2) Sunucuda senkron (git bundle; push/rsync yok):",
        f"   ssh -i {a.ssh_anahtar} -p {a.port} {a.hedef_adres} bash -s -- <senkron-betiği>",
        f"   # cd {a.dizin}; dal kontrolü: {a.dal}; hedef SHA: {hedef}",
        f"   # yedek dizini: {a.yedek_kok}/<zaman>-<eski-sha> (chmod 700; users/.env/.streamlit/keys hariç)",
        "   # git stash push ... -- backend/config.yaml (varsa); git fetch <bundle> " + a.dal,
        "   git merge --ff-only FETCH_HEAD",
        "   cp <yedek>/backend-config.yaml backend/config.yaml",
        "   .venv/bin/python -c \"import backend.app.main as m; print('APP_VERSION=' + str(m.APP_VERSION))\"",
        "   nohup .venv/bin/python launch_all.py > /tmp/launch_sync.out 2>&1 &",
        f"   # (varsa /tmp/streamlit.pid kapatılır; bekleme: {a.bekleme} sn)",
        "",
        "3) Sağlık kontrolü (sunucuda):",
        f"   curl -fsS {HEALTH_URL}  # ok=true, version={hedef}, paper_only=true, live_allowed=false",
        f"   curl -sS -o /dev/null -w '%{{http_code}}' {PANEL_URL}  # 200 beklenir",
        "   .venv/bin/python -c \"import json; d=json.load(open('users/koruma_surucusu.json')); print(d.get('tur',''))\"",
        "",
        "4) Gerekirse geri dönüş (otomatik veya --geri-donus --yedek-dizini <YEDEK>):",
        f"   ssh -i {a.ssh_anahtar} -p {a.port} {a.hedef_adres} bash -s -- <geri-donus-betiği>",
        f"   # cd {a.dizin}; ESKI=$(cat {a.yedek_kok}/<YEDEK>/eski-sha.txt)",
        "   git reset --hard \"$ESKI\"",
        f"   cp {a.yedek_kok}/<YEDEK>/backend-config.yaml backend/config.yaml",
        "   nohup .venv/bin/python launch_all.py > /tmp/launch_rollback.out 2>&1 &",
        f"   curl -fsS {HEALTH_URL}  # version == ESKI, paper_only=true, live_allowed=false",
        "",
        "Not: users/, .env, .streamlit/secrets.toml, keys/ ve mevcut stash/yedekler korunur;",
        "KILL_SWITCH/HALT veya users/aktif_parametreler.json oluşturulmaz.",
        "Gerçek çalıştırma için açık --gercek bayrağı gerekir (bu çıktıda bağlantı açılmadı).",
    ]
    return "\n".join(satir)


def _kuru_geri_donus_plan(a: Ayarlar) -> str:
    yedek = a.yedek_dizini or "<YEDEK_DIZINI>"
    return "\n".join([
        "KURU ÇALIŞMA (GERİ DÖNÜŞ) — hiçbir komut çalıştırılmadı; SSH/scp bağlantısı açılmadı.",
        f"Hedef: {a.hedef_adres}:{a.dizin}",
        f"Yedek dizini: {yedek}",
        f"1) ssh -i {a.ssh_anahtar} -p {a.port} {a.hedef_adres} bash -s -- <geri-donus-betiği>",
        f"2) cd {a.dizin}; ESKI=$(cat {yedek}/eski-sha.txt)",
        "3) git reset --hard \"$ESKI\"",
        f"4) cp {yedek}/backend-config.yaml backend/config.yaml",
        "5) nohup .venv/bin/python launch_all.py > /tmp/launch_rollback.out 2>&1 &",
        f"6) curl -fsS {HEALTH_URL}  # version == ESKI, paper_only=true, live_allowed=false",
        "Gerçek geri dönüş için açık --gercek bayrağı gerekir.",
    ])


def _varsayilan_runner(cmd: Sequence[str], *, timeout: int = 120) -> Result:
    try:
        p = subprocess.run(list(cmd), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        return Result(p.returncode, p.stdout or "", p.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as exc:
        return Result(127, "", str(exc))


def _uzak_calistir(runner: Callable[..., Result], a: Ayarlar, script: str,
                   *, timeout: int | None = None) -> Result:
    return runner(_uzak(script, a), timeout=timeout or a.zaman_asimi)


def _geri_donus_uygula(runner: Callable[..., Result], a: Ayarlar, yedek: str,
                       *, eski_beklenen: str | None = None,
                       sleep_fn: Callable[[float], Any] | None = None
                       ) -> tuple[bool, str]:
    r = _uzak_calistir(runner, a, _rollback_uzak_script(a, yedek))
    eski = _kosul_stdout(r.stdout, "ESKI_SHA") or (eski_beklenen or "")
    if r.returncode != 0:
        print(f"HATA: geri dönüş komutu başarısız (rc={r.returncode})", file=sys.stderr)
        return False, eski
    print(f"Geri dönüş başlatıldı: ESKI_SHA={eski}; yedek={yedek}")
    uyu = sleep_fn or (lambda _s: None)
    for i in range(3):
        h = _uzak_calistir(runner, a,
                           f"curl -fsS --max-time 10 {shlex.quote(HEALTH_URL)}")
        if h.returncode == 0 and _saglik_degerlendir(h.stdout, eski) == []:
            print(f"Geri dönüş sağlıklı: version={_git_sha(eski)}")
            return True, eski
        if i < 2:
            uyu(3)
    print("HATA: geri dönüş sonrası /health doğrulanamadı", file=sys.stderr)
    return False, eski


def _arguman_dogrula(a: Ayarlar, parser: argparse.ArgumentParser) -> None:
    if a.gercek and getattr(a, "dry_run_flag", False):
        parser.error("--dry-run ile --gercek birlikte kullanılamaz")
    if not _HOST_RE.fullmatch(a.sunucu):
        parser.error("geçersiz --sunucu")
    if not _USER_RE.fullmatch(a.kullanici):
        parser.error("geçersiz --kullanici")
    if (not _PATH_RE.fullmatch(a.dizin) or ".." in a.dizin.split("/")
            or a.dizin in ("/", "/home", "/home/ubuntu")):
        parser.error("geçersiz --dizin (mutlak ve güvenli olmalı)")
    if not _REF_RE.fullmatch(a.dal) or a.dal.startswith("-") or ".." in a.dal:
        parser.error("geçersiz --dal")
    if not _KEY_RE.fullmatch(a.ssh_anahtar):
        parser.error("geçersiz --ssh-anahtar yolu")
    if not (1 <= a.port <= 65535):
        parser.error("geçersiz --port")
    if not (5 <= a.zaman_asimi <= 900):
        parser.error("geçersiz --zaman-asimi (5..900)")
    if not (0 <= a.bekleme <= 600):
        parser.error("geçersiz --bekleme (0..600)")
    if a.hedef_sha is not None and not _SHA_RE.fullmatch(a.hedef_sha):
        parser.error("geçersiz --hedef-sha (7-40 hex)")
    if a.geri_donus:
        if not a.yedek_dizini:
            parser.error("--geri-donus için --yedek-dizini zorunlu")
        y = a.yedek_dizini
        if (not _PATH_RE.fullmatch(y) or ".." in y.split("/")
                or not y.startswith(a.yedek_kok + "/") or y == a.yedek_kok + "/"):
            parser.error("geçersiz --yedek-dizini (yedek kökü altında olmalı)")
    elif a.yedek_dizini:
        parser.error("--yedek-dizini yalnız --geri-donus ile kullanılır")


def _ayarlari_oku(argv: Sequence[str] | None = None
                  ) -> tuple[argparse.Namespace, Ayarlar, argparse.ArgumentParser]:
    p = argparse.ArgumentParser(
        description="AWS sunucu kod senkronu (varsayılan KURU ÇALIŞMA; --gercek ile uygular)")
    p.add_argument("--sunucu", default=SUNUCU)
    p.add_argument("--kullanici", default=KULLANICI)
    p.add_argument("--dizin", default=DIZIN)
    p.add_argument("--dal", default=DAL)
    p.add_argument("--ssh-anahtar", default=SSH_ANAHTAR)
    p.add_argument("--port", type=int, default=22)
    p.add_argument("--zaman-asimi", type=int, default=120)
    p.add_argument("--bekleme", type=int, default=30)
    p.add_argument("--hedef-sha", default=None)
    p.add_argument("--dry-run", dest="dry_run_flag", action="store_true",
                   help="kuru çalışma (varsayılan)")
    p.add_argument("--gercek", "--execute", "--uygula", dest="gercek",
                   action="store_true", help="gerçekten bağlan ve uygula (açık bayrak)")
    p.add_argument("--geri-donus", dest="geri_donus", action="store_true",
                   help="yedekteki eski SHA'ya geri dön")
    p.add_argument("--yedek-dizini", default=None,
                   help="geri dönüş için sunucudaki yedek dizini")
    ns = p.parse_args(argv)
    a = Ayarlar(
        sunucu=ns.sunucu, kullanici=ns.kullanici, dizin=ns.dizin, dal=ns.dal,
        ssh_anahtar=ns.ssh_anahtar, port=ns.port, zaman_asimi=ns.zaman_asimi,
        bekleme=ns.bekleme, hedef_sha=ns.hedef_sha, gercek=ns.gercek,
        geri_donus=ns.geri_donus, yedek_dizini=ns.yedek_dizini,
    )
    a.dry_run_flag = bool(ns.dry_run_flag)  # type: ignore[attr-defined]
    _arguman_dogrula(a, p)
    return ns, a, p


def main(argv: Sequence[str] | None = None, *,
         runner: Callable[..., Result] | None = None,
         sleep_fn: Callable[[float], Any] | None = None) -> int:
    ns, a, _parser = _ayarlari_oku(argv)
    calistir = runner or _varsayilan_runner
    uyu = sleep_fn or time.sleep

    # Varsayılan her zaman kuru çalışma; yalnız --gercek açar.
    if not a.gercek:
        print(_kuru_geri_donus_plan(a) if a.geri_donus else _kuru_plan(a))
        return 0

    if a.geri_donus:
        assert a.yedek_dizini is not None
        ok, _ = _geri_donus_uygula(calistir, a, a.yedek_dizini, sleep_fn=uyu)
        return 0 if ok else 1

    # 1) Yerel git doğrulama ve bundle
    br = calistir(_git_temel(a) + ["rev-parse", "--abbrev-ref", "HEAD"],
                  timeout=a.zaman_asimi)
    if br.returncode != 0 or br.stdout.strip() != a.dal:
        print(f"HATA: yerel dal {br.stdout.strip()!r}, beklenen {a.dal!r}; "
              "senkron durduruldu.", file=sys.stderr)
        return 2
    rv = calistir(_git_temel(a) + ["rev-parse", "--verify",
                                   f"refs/heads/{a.dal}^{{commit}}"],
                  timeout=a.zaman_asimi)
    if rv.returncode != 0 or not _SHA_RE.fullmatch(rv.stdout.strip()):
        print("HATA: yerel dal SHA'sı okunamadı; senkron durduruldu.", file=sys.stderr)
        return 2
    hedef_tam = rv.stdout.strip()
    if a.hedef_sha and not hedef_tam.lower().startswith(a.hedef_sha.lower()):
        print(f"HATA: --hedef-sha {a.hedef_sha} yerel {a.dal} "
              f"({hedef_tam[:7]}) ile uyuşmuyor.", file=sys.stderr)
        return 2
    kisa = _git_sha(hedef_tam)
    bundle = _bundle_yolu(kisa)
    uzak_bundle = _uzak_bundle_yolu(kisa)
    try:
        r = calistir(_git_temel(a) + ["bundle", "create", bundle, a.dal],
                     timeout=a.zaman_asimi)
        if r.returncode != 0:
            print("HATA: git bundle create başarısız.", file=sys.stderr)
            return 1
        r = calistir(_git_temel(a) + ["bundle", "verify", bundle],
                     timeout=a.zaman_asimi)
        if r.returncode != 0:
            print("HATA: git bundle verify başarısız.", file=sys.stderr)
            return 1
        r = calistir([*_scp_temel(a), bundle, f"{a.hedef_adres}:{uzak_bundle}"],
                     timeout=a.zaman_asimi)
        if r.returncode != 0:
            print("HATA: scp başarısız; sunucuya dokunulmadı.", file=sys.stderr)
            return 1

        # 2) Sunucuda yedek + fetch + merge --ff-only + config geri + launch
        r = _uzak_calistir(calistir, a,
                           _deploy_uzak_script(a, hedef_tam, uzak_bundle))
        eski = _kosul_stdout(r.stdout, "ESKI_SHA")
        yedek = _kosul_stdout(r.stdout, "YEDEK")
        tur_once = _kosul_stdout(r.stdout, "TUR_ONCE")
        if r.returncode != 0:
            print(f"HATA: sunucu senkronu başarısız (rc={r.returncode}).", file=sys.stderr)
            if eski and yedek:
                _geri_donus_uygula(calistir, a, yedek, eski_beklenen=eski,
                                   sleep_fn=uyu)
            return 1

        if a.bekleme:
            uyu(a.bekleme)

        # 3) Sağlık: /health, panel 8501, koruma turu
        hata: list[str] = []
        h = _uzak_calistir(calistir, a,
                           f"curl -fsS --max-time 10 {shlex.quote(HEALTH_URL)}")
        if h.returncode != 0:
            hata.append("/health isteği başarısız")
        else:
            hata.extend(_saglik_degerlendir(h.stdout, hedef_tam))

        p = _uzak_calistir(
            calistir, a,
            "curl -sS --max-time 10 -o /dev/null -w '%{http_code}' "
            + shlex.quote(PANEL_URL))
        if p.returncode != 0 or p.stdout.strip() != "200":
            hata.append(f"panel 8501 HTTP {p.stdout.strip() or 'yanıt yok'}")

        g = _uzak_calistir(
            calistir, a,
            ".venv/bin/python -c \"import json; d=json.load(open("
            "'users/koruma_surucusu.json')); print(d.get('tur',''))\"")
        tur_sonra = g.stdout.strip()
        if g.returncode != 0 or not tur_sonra.isdigit():
            hata.append("koruma turu okunamadı")
        elif tur_once.isdigit() and int(tur_sonra) <= int(tur_once):
            hata.append(f"koruma turu artmadı ({tur_once} -> {tur_sonra})")

        if hata:
            print("HATA: sağlık kontrolü başarısız: " + "; ".join(hata),
                  file=sys.stderr)
            _geri_donus_uygula(calistir, a, yedek, eski_beklenen=eski,
                               sleep_fn=uyu)
            return 1

        print(f"Senkron tamam: {a.hedef_adres}:{a.dizin} "
              f"{eski[:7]} -> {kisa}; /health={kisa}; panel=200; "
              f"koruma turu={tur_once or '?'}->{tur_sonra}; yedek={yedek}")
        return 0
    finally:
        try:
            if Path(bundle).exists():
                Path(bundle).unlink()
        except OSError:
            pass


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
