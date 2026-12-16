"""4.4 — API dokümanı: mevcut FastAPI uçları koddan (uydurma uç yok, sır yok)."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAIN = ROOT / "backend" / "app" / "main.py"
METOTLAR = {"get", "post", "put", "delete", "patch", "websocket"}


def uclar() -> list[dict[str, object]]:
    tree = ast.parse(MAIN.read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
                continue
            if dec.func.attr not in METOTLAR:
                continue
            if dec.args and isinstance(dec.args[0], ast.Constant) and isinstance(dec.args[0].value, str):
                yol = dec.args[0].value
            else:
                continue
            giris = [a.arg for a in node.args.args if a.arg not in ("self", "cls")]
            hatalar = sorted({n.args[0].value for n in ast.walk(node)
                              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                              and n.func.id == "HTTPException" and n.args
                              and isinstance(n.args[0], ast.Constant)
                              and isinstance(n.args[0].value, int)})
            yanit = sorted({k.value for n in ast.walk(node) if isinstance(n, ast.Return)
                            and isinstance(n.value, ast.Dict)
                            for k in n.value.keys
                            if isinstance(k, ast.Constant) and isinstance(k.value, str)})
            doc = ((ast.get_docstring(node) or "").strip().splitlines() or [""])[0][:120]
            out.append({"yol": yol, "yontem": dec.func.attr.upper(), "fonksiyon": node.name,
                        "giris": giris, "yanit": yanit, "hatalar": hatalar, "aciklama": doc})
    return sorted(out, key=lambda x: (str(x["yol"]), str(x["yontem"])))


def markdown() -> str:
    s = ["# API dokümanı", "",
         "Kaynak: `backend/app/main.py` dekoratörleri (otomatik çıkarım). Yalnız gerçek uçlar vardır.",
         "Kimlik: uzak erişimde token zorunlu; yerel ağda serbest (main.py ara katmanı).",
         "Gerçek emir uçları yok; `live_allowed` daima `false`.", "",
         f"Toplam uç: {len(uclar())}", "",
         "| Yöntem | Yol | Fonksiyon | Giriş alanları | Başarılı yanıt alanları | Hata kodları | Açıklama |",
         "|---|---|---|---|---|---|---|"]
    for u in uclar():
        s.append(f"| {u['yontem']} | `{u['yol']}` | `{u['fonksiyon']}` | "
                 f"{', '.join(f'`{x}`' for x in u['giris']) or '—'} | "
                 f"{', '.join(f'`{x}`' for x in u['yanit']) or '—'} | "
                 f"{', '.join(str(x) for x in u['hatalar']) or '—'} | {u['aciklama'] or '—'} |")
    return "\n".join(s) + "\n"


if __name__ == "__main__":
    (ROOT / "docs" / "API_DOKUMANI.md").write_text(markdown(), encoding="utf-8")
    print("yazıldı: docs/API_DOKUMANI.md", len(uclar()), "uç")
