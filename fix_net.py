with open("ui/net_profit_engine.py", "r", encoding="utf-8") as f:
    c = f.read()
c = c.replace("st[\"position\"] = None; _save(st)", "st[\"position\"] = None\n            _save(st)")
with open("ui/net_profit_engine.py", "w", encoding="utf-8") as f:
    f.write(c)
print("done")
