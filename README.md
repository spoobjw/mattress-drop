# MattressDrop

Static guide to getting rid of an old mattress: retailer haul-away, state recycling programs, city rules. Source: `content/*.md` (front matter + Markdown). Rendered site: `docs/` (local, gitignored), deployed to the `gh-pages` branch and served by GitHub Pages at https://spoobjw.github.io/mattress-drop/.

    python3 render.py && python3 tools/check_site.py     # build + lint (must print OK)
    python3 render.py --preview && python3 -m http.server 8000 -d local-preview

Requires Python 3 and `pip install markdown`. Site name, base URL, nav: `config.json`. Nightly workflow: `ops/PUBLISHING.md`.
