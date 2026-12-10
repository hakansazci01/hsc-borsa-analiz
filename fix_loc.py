with open("ui/localization_audit.py", "r", encoding="utf-8") as f:
    c = f.read()
c = c.replace("low = str(lang)", "lang_code = str(lang)")
c = c.replace("if l not in (\"tr\", \"en\"):", "if lang_code not in (\"tr\", \"en\"):")
c = c.replace("return {\"ok\": True, \"key\": key, \"lang\": l, \"value\": t[l], \"live_allowed\": False}", "return {\"ok\": True, \"key\": key, \"lang\": lang_code, \"value\": t[lang_code], \"live_allowed\": False}")
with open("ui/localization_audit.py", "w", encoding="utf-8") as f:
    f.write(c)
print("done")
