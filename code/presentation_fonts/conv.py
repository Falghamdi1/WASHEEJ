import sys, os
from fontTools.ttLib import TTFont
from fontTools.merge import Merger
src = "node_modules/@fontsource/ibm-plex-sans-arabic/files"
out = os.path.expanduser("~/.fonts"); os.makedirs(out, exist_ok=True)
names = {400: "Regular", 600: "SemiBold", 700: "Bold"}
for w, style in names.items():
    parts = []
    for sub in ("arabic", "latin"):
        p = f"{src}/ibm-plex-sans-arabic-{sub}-{w}-normal.woff"
        f = TTFont(p); f.flavor = None
        t = f"/tmp/plex-{sub}-{w}.ttf"; f.save(t); parts.append(t)
    try:
        m = Merger().merge(parts)
        m.save(f"{out}/IBMPlexSansArabic-{style}.ttf")
        cm = m.getBestCmap()
        print(w, "merged glyphs", len(m.getGlyphOrder()), "has alef", 0x0627 in cm, "has A", 0x41 in cm, "has 5", 0x35 in cm, "has %", 0x25 in cm)
    except Exception as e:
        print(w, "merge failed:", repr(e)[:200])
