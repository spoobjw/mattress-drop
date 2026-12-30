#!/usr/bin/env python3
"""Static site generator for MattressDrop. Only dependency: `markdown`.

  python3 render.py              # production build -> docs/ (base_url from config.json)
  python3 render.py --preview    # local build -> local-preview/ with http://localhost:8000/ base

Content: content/*.md with front matter. See ops/PUBLISHING.md.
Shortcodes in Markdown: {{pages:<hub>}} lists articles whose `hub` matches; {{latest:N}} lists newest N articles.
Internal links: write root-relative paths (/haul-away/); they are rewritten to the site's base path.
"""
import argparse, datetime, html, json, re, shutil, sys
from pathlib import Path
from urllib.parse import urlparse
import markdown

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / "config.json").read_text())
TODAY = datetime.date.today().isoformat()
REQUIRED = ["title", "description", "path", "last_checked"]
esc = html.escape


def parse_front(text, name):
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        sys.exit(f"{name}: missing front matter")
    meta = {}
    for line in m.group(1).splitlines():
        if line.strip() and not line.startswith("#"):
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip().strip("'\"")
    for r in REQUIRED:
        if not meta.get(r):
            sys.exit(f"{name}: front matter needs '{r}'")
    if not (meta["path"].startswith("/") and meta["path"].endswith("/")):
        sys.exit(f"{name}: path must start and end with /")
    return meta, m.group(2)


class Site:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/") + "/"
        self.base_path = urlparse(self.base_url).path  # e.g. /mattress-drop/
        self.pages = []

    def href(self, path):
        return self.base_path + path.lstrip("/")

    def abs(self, path):
        return self.base_url + path.lstrip("/")

    def articles(self, hub=None):
        arts = [p for p in self.pages if p["meta"].get("type") == "article" and (hub is None or p["meta"].get("hub") == hub)]
        return sorted(arts, key=lambda p: (p["meta"].get("published", ""), p["meta"]["title"]), reverse=True)

    def listing(self, arts):
        if not arts:
            return "<p><em>No pages here yet. New guides are added regularly.</em></p>"
        items = "".join(f'<li><a href="{p["meta"]["path"]}">{esc(p["meta"]["title"])}</a>'
                        f'<br><span class="small">{esc(p["meta"]["description"])}</span></li>' for p in arts)
        return f'<ul class="pagelist">{items}</ul>'

    def expand(self, body):
        body = re.sub(r"\{\{pages:([\w-]+)\}\}", lambda m: self.listing(self.articles(m.group(1))), body)
        body = re.sub(r"\{\{latest:(\d+)\}\}", lambda m: self.listing(self.articles()[: int(m.group(1))]), body)
        return body

    def rewrite(self, h):
        return re.sub(r'(href|src)="/(?!/)', lambda m: f'{m.group(1)}="{self.base_path}', h)

    def layout(self, meta, inner):
        path = meta["path"]
        nav = "".join(f'<a href="{self.href(n["path"])}"' + (' aria-current="page"' if path.startswith(n["path"]) else "") + f'>{esc(n["label"])}</a>' for n in CFG["nav"])
        foot = "".join(f'<li><a href="{self.href(n["path"])}">{esc(n["label"])}</a></li>' for n in CFG["footer"])
        title = meta["title"] if meta.get("type") == "home" else f'{meta["title"]} | {CFG["site_name"]}'
        canon = self.abs(path)
        ld = ""
        if meta.get("type") == "article":
            ld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": meta["title"],
                             "description": meta["description"], "datePublished": meta.get("published", meta["last_checked"]),
                             "dateModified": meta["last_checked"], "mainEntityOfPage": canon,
                             "publisher": {"@type": "Organization", "name": CFG["site_name"]}})
            ld = f'<script type="application/ld+json">{ld}</script>\n'
        return f"""<!doctype html>
<html lang="{CFG['language']}"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="google-site-verification" content="VYibUb2d_oRki-tbta0fGyeeZkVCE4tI4tvmCPYPnlQ" />
<title>{esc(title)}</title>
<meta name="description" content="{esc(meta['description'])}">
<meta name="robots" content="index,follow">
<link rel="canonical" href="{esc(canon)}">
<meta property="og:title" content="{esc(meta['title'])}">
<meta property="og:description" content="{esc(meta['description'])}">
<meta property="og:url" content="{esc(canon)}">
<meta property="og:type" content="{'article' if meta.get('type') == 'article' else 'website'}">
<link rel="stylesheet" href="{self.href('/style.css')}">
{ld}</head><body>
<header class="site"><div class="wrap"><a class="brand" href="{self.href('/')}">Mattress<span>Drop</span></a><nav class="main">{nav}</nav></div></header>
{inner[0]}<main><div class="wrap">{inner[1]}</div></main>
<footer class="site"><div class="wrap"><div class="cols">
<div><strong>{esc(CFG['site_name'])}</strong><br>{esc(CFG['tagline'])}<br>Independent. No pay-for-placement.<br>Contact: <a href="mailto:{CFG['contact_email']}">{CFG['contact_email']}</a></div>
<ul style="list-style:none;padding:0;margin:0">{foot}</ul>
</div>
<p class="small">General information only. Policies and fees change; confirm with the retailer, your city or your state program before you rely on them. &copy; {CFG['copyright_year']} {esc(CFG['site_name'])}.</p></div></footer>
</body></html>
"""

    def build_page(self, p):
        meta, body = p["meta"], p["body"]
        md = markdown.markdown(self.expand(body), extensions=["extra", "sane_lists", "toc"], output_format="html5")
        md = md.replace("<table>", '<div class="tablewrap"><table class="plain">').replace("</table>", "</table></div>")
        md = self.rewrite(md)
        kind = meta.get("type", "page")
        if kind == "home":
            hero = (f'<div class="hero"><div class="wrap"><h1>{esc(meta["title"])}</h1><p class="lede">{esc(meta["description"])}</p>'
                    f'<a class="btn" href="{self.href("/haul-away/mattress-companies-that-remove-old-mattress/")}">Compare retailer haul-away</a></div></div>')
            return self.layout(meta, (hero, md))
        lc = esc(meta["last_checked"])
        label = "Last checked" if kind in ("article", "hub") else "Last updated"
        crumbs = ""
        if kind == "article" and meta.get("hub"):
            hub = next((x for x in self.pages if x["meta"]["path"] == f'/{meta["hub"]}/'), None)
            if hub:
                crumbs = f'<p class="crumbs"><a href="{self.href("/")}">Home</a> / <a href="{self.href(hub["meta"]["path"])}">{esc(hub["meta"]["title"])}</a></p>'
        return self.layout(meta, ("", f'{crumbs}<h1>{esc(meta["title"])}</h1><p class="meta">{label}: <time datetime="{lc}">{lc}</time></p>{md}'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--base-url")
    a = ap.parse_args()
    site = Site(a.base_url or ("http://localhost:8000/" if a.preview else CFG["base_url"]))
    for f in sorted((ROOT / "content").glob("*.md")):
        meta, body = parse_front(f.read_text(), f.name)
        site.pages.append({"meta": meta, "body": body, "file": f.name})
    paths = [p["meta"]["path"] for p in site.pages]
    if len(paths) != len(set(paths)):
        sys.exit("duplicate paths")
    out = ROOT / ("local-preview" if a.preview else CFG["output_dir"])
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for p in site.pages:
        d = out / p["meta"]["path"].strip("/")
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(site.build_page(p), encoding="utf8")
    shutil.copy(ROOT / "static" / "style.css", out / "style.css")
    (out / ".nojekyll").write_text("\n")
    m404 = {"title": "Page not found", "description": "That page does not exist.", "path": "/404/", "last_checked": TODAY}
    h = site.layout(m404, ("", f'<h1>Page not found</h1><p>Try the <a href="{site.href("/")}">home page</a> or <a href="{site.href("/haul-away/")}">retailer haul-away</a>.</p>'))
    h = h.replace('content="index,follow"', 'content="noindex"')
    h = re.sub(r'<link rel="canonical"[^>]*>\n|<meta property="og:url"[^>]*>\n', "", h)
    (out / "404.html").write_text(h, encoding="utf8")
    urls = "".join(f"<url><loc>{esc(site.abs(p['meta']['path']))}</loc><lastmod>{esc(p['meta']['last_checked'])}</lastmod></url>" for p in site.pages)
    (out / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {site.abs('/sitemap.xml')}\n")
    print(f"Rendered {len(site.pages)} pages -> {out} (base {site.base_url})")


if __name__ == "__main__":
    main()
