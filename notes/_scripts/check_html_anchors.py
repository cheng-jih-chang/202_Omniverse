# -*- coding: utf-8 -*-
import re
from pathlib import Path

root = Path("notes/openusd-omniverse")
for name in [
    "02_OpenUSD-Formats-and-Omniverse-Loading.html",
    "03_USDA-Format-Guide.html",
]:
    html = (root / name).read_text(encoding="utf-8")
    ids = re.findall(r'<section id="([^"]+)">', html)
    toc = re.findall(r'href="#([^"]+)"', html)
    missing = sorted({x for x in toc if x not in ids and x != "main"})
    print(name)
    print("  sections", len(ids), ids[:3], "...", ids[-2:])
    print("  toc missing", missing)
    print("  usda-1", 'id="usda-1"' in html)
    print("  cross02", "02_OpenUSD-Formats-and-Omniverse-Loading.html" in html)
    print("  cross03", "03_USDA-Format-Guide.html" in html)
    # first toc label sample
    m = re.search(r'toc-desktop.*?<ol>(.*?)</ol>', html, re.S)
    if m:
        first = re.findall(r'href="#([^"]+)".*?lang-zh">([^<]+)', m.group(1))[:3]
        print("  toc sample", first)
