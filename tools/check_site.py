#!/usr/bin/env python3
"""Lint the rendered docs/: internal links/anchors resolve, titles unique and <=70 chars (H1),
descriptions 120-160 chars, exactly one <h1>, every page in sitemap, sponsored links disclosed.
  python3 tools/check_site.py             # prints OK or a list of problems (exit 1)
  python3 tools/check_site.py --external  # also HEAD-checks external links (403/000 often = bot block)
"""
import json, re, sys, urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text())
OUT = ROOT / CFG["output_dir"]
BASE = urlparse(CFG["base_url"]).path


class P(HTMLParser):
    def __init__(self):
        super().__init__(); self.links = []; self.ids = set(); self.h1 = 0; self.title = ""; self.desc = None; self._t = False; self.h1text = ""; self._h = False; self.sponsored = 0
    def handle_starttag(self, tag, a):
        a = dict(a)
        if "id" in a: self.ids.add(a["id"])
        if tag == "a" and a.get("href"): self.links.append(a["href"]); self.sponsored += "sponsored" in (a.get("rel") or "")
        if tag == "link" and a.get("rel") == "stylesheet": self.links.append(a["href"])
        if tag == "h1": self.h1 += 1; self._h = True
        if tag == "title": self._t = True
        if tag == "meta" and a.get("name") == "description": self.desc = a.get("content", "")
    def handle_endtag(self, tag):
        if tag == "title": self._t = False
        if tag == "h1": self._h = False
    def handle_data(self, d):
        if self._t: self.title += d
        if self._h: self.h1text += d


errs, pages, titles, ext = [], {}, {}, set()
for f in OUT.rglob("*.html"):
    p = P(); p.feed(f.read_text()); pages[f] = p
sitemap = (OUT / "sitemap.xml").read_text()
for f, p in pages.items():
    rel = f.relative_to(OUT).as_posix()
    if rel == "404.html":
        continue
    if p.h1 != 1: errs.append(f"{rel}: {p.h1} <h1>")
    if len(p.h1text.strip()) > 70: errs.append(f"{rel}: h1/title {len(p.h1text.strip())} chars (>70)")
    if p.title in titles: errs.append(f"{rel}: duplicate title with {titles[p.title]}")
    titles[p.title] = rel
    if p.desc is None or not 120 <= len(p.desc) <= 160: errs.append(f"{rel}: description {len(p.desc or '')} chars (want 120-160)")
    url = CFG["base_url"] + rel.removesuffix("index.html")
    if f"<loc>{url}</loc>" not in sitemap: errs.append(f"{rel}: not in sitemap ({url})")
    if p.sponsored and "affiliate" not in f.read_text().lower(): errs.append(f"{rel}: sponsored link without disclosure text")
    for h in p.links:
        u = urlparse(h)
        if u.scheme in ("http", "https") and u.netloc and not h.startswith(CFG["base_url"]):
            ext.add(h); continue
        if u.scheme in ("mailto", "tel"): continue
        path = unquote(u.path)
        if not path and u.fragment:  # same-page anchor
            path = BASE + rel.removesuffix("index.html")
        if h.startswith(CFG["base_url"]): path = urlparse(h).path
        if not path.startswith(BASE): errs.append(f"{rel}: link outside base path: {h}"); continue
        target = OUT / path[len(BASE):]
        if path.endswith("/") or target.is_dir(): target = target / "index.html"
        if not target.exists(): errs.append(f"{rel}: broken link {h}"); continue
        if u.fragment and target.suffix == ".html":
            tp = pages.get(target)
            if tp and u.fragment not in tp.ids: errs.append(f"{rel}: missing anchor {h}")
if "--external" in sys.argv:
    for h in sorted(ext):
        try:
            r = urllib.request.urlopen(urllib.request.Request(h, method="GET", headers={"User-Agent": "Mozilla/5.0"}), timeout=20); code = r.status
        except urllib.error.HTTPError as e: code = e.code
        except Exception: code = 0
        print(code, h)
print("\n".join(errs) if errs else f"OK ({len(pages)} html files, {len(ext)} external links)")
sys.exit(1 if errs else 0)
