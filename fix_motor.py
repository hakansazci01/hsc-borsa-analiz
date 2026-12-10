#!python
with open("ui/olasilik_motor.py", "r", encoding="utf-8") as f:
    c = f.read()
c = c.replace("reason=f\"kismi_kar_alimi ({_kari_pct:.1f}% kâr, %50)\",\n                        \n                    if _rs_pp.get(\"ok\"):", "reason=f\"kismi_kar_alimi ({_kari_pct:.1f}% kâr, %50)\")\n                    if _rs_pp.get(\"ok\"):")
with open("ui/olasilik_motor.py", "w", encoding="utf-8") as f:
    f.write(c)
print("done")

