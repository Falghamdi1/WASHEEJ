"""Post-process the Arabic deck: RTL on layout text, Arabic font on chart text.
Usage: python3 -I post_ar.py <deck.pptx>"""
import re, shutil, sys, tempfile, zipfile, os

src = sys.argv[1]
FONT = "IBM Plex Sans Arabic"
tmp = tempfile.mkdtemp()
with zipfile.ZipFile(src) as z:
    names = z.namelist()
    z.extractall(tmp)
changed = 0
for n in names:
    p = os.path.join(tmp, n)
    if n.startswith("ppt/slideLayouts/") and n.endswith(".xml"):
        t = open(p, encoding="utf-8").read()
        t2 = re.sub(r"<a:lvl1pPr(?![^>]*rtl=)", '<a:lvl1pPr rtl="1"', t)
        if t2 != t: open(p, "w", encoding="utf-8").write(t2); changed += 1
    if n.startswith("ppt/charts/chart") and n.endswith(".xml"):
        t = open(p, encoding="utf-8").read()
        t2 = re.sub(r'<a:latin typeface="(?:Arial|%s)"/>(?!\s*<a:(?:ea|cs))' % re.escape(FONT),
                    '<a:latin typeface="%s"/><a:cs typeface="%s"/>' % (FONT, FONT), t)
        if t2 != t: open(p, "w", encoding="utf-8").write(t2); changed += 1
out = src + ".tmp"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for n in names:  # keep original part order
        if not n.endswith("/"): z.write(os.path.join(tmp, n), n)
shutil.move(out, src); shutil.rmtree(tmp)
print("post-processed parts:", changed)
