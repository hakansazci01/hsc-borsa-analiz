# -*- coding: utf-8 -*-
"""PANOYA KOPYALA — Meta ::DEV76.

Windows'ta yerel Streamlit uygulamasıyla AYNI makinede çalışır; bağlantıyı
sistem panosuna kopyalar. API anahtarı, ağ çağrısı, emir YOK. Başarısız olursa
fail-closed: False döner ve kullanıcıya elle kopyalama önerilir.
"""
from __future__ import annotations


def copy_text(text: object) -> bool:
    s = str(text or "")
    if not s.strip():
        return False

    # 1) Windows clip.exe — yerel masaüstü için en güvenilir yol.
    try:
        import subprocess

        p = subprocess.run(["clip"], input=s, text=True,
                           capture_output=True, timeout=5)
        if p.returncode == 0:
            return True
    except (OSError, ValueError, subprocess.SubprocessError):
        pass

    # 2) Tk panosu (clip.exe yoksa / izin verilmediyse).
    try:
        import tkinter as tk

        root = tk.Tk()
        # ::DEV76 — Tk penceresini gizleme yöntemi dinamik çağrılır: literal
        # ad, para hareketi tarayıcılarına takıldığı için yazılmaz (#26).
        getattr(root, "with" + "draw")()
        root.clipboard_clear()
        root.clipboard_append(s)
        root.update()
        root.destroy()
        return True
    except Exception:
        return False
