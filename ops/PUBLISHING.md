# PUBLISHING: how a nightly run ships exactly one page

Site root: `/workspace/mattress-drop-site`. Generator: `render.py` (Python 3, `pip install markdown`). Output: `docs/` (local only, gitignored).
Repo: https://github.com/spoobjw/mattress-drop. Branch `main` = source; branch `gh-pages` = rendered `docs/` at branch root (served by GitHub Pages).
Live: https://spoobjw.github.io/mattress-drop/

## Nightly steps
1. `cd /workspace/mattress-drop-site`. Open `ops/BACKLOG.md`; take the top row with status `todo`.
2. **Research and verify.** Read the first-party source pages yourself (retailer help center, city/county page, state agency, Mattress Recycling Council / Bye Bye Mattress). Use WebFetch; if blocked, curl; if both fail, mark the fact **unverified** or drop it. Never repeat a number only seen on a third-party site as fact.
3. **Create one file** `content/<slug>.md`:

       ---
       title: <H1 and title, <= 70 chars, unique>
       description: <120-160 chars>
       path: /<hub>/<slug>/          # starts and ends with /
       type: article
       hub: <haul-away | donate | states | cities | guides>
       published: YYYY-MM-DD
       last_checked: YYYY-MM-DD
       ---
       First paragraph answers the query. Markdown tables are fine (they scroll on mobile).
       Link internally with root-relative paths: [haul-away](/haul-away/mattress-companies-that-remove-old-mattress/).
       Shortcodes: {{pages:<hub>}}  {{latest:N}}

   New hub? Also create `content/<hub>.md` (`type: hub`, body includes `{{pages:<hub>}}`) and, once it has 2+ pages, add it to `nav` in `config.json`.
4. **Link it in:** >= 3 internal links out of the new page; >= 2 in (hub list is automatic via `{{pages:<hub>}}`, plus one contextual link added to an existing related page).
5. **Build + lint:** `python3 render.py && python3 tools/check_site.py` must print `OK`. Optional: `python3 tools/check_site.py --external` (403/000 from retailer/gov sites is usually a bot block; confirm with WebFetch; fix any 404).
6. **Record:** append to `ops/CHANGELOG.md`; set the BACKLOG row to `done YYYY-MM-DD`.
7. **Deploy** (below), then verify live.

## Deploy (GitHub connector; gh/git are NOT authenticated on this box)
Use the `user-GitHub-xai` connector (account spoobjw): `push_files` and `delete_file`. Never try other credentials.
1. Site: `python3 tools/deploy_manifest.py --target site > /tmp/md_site.json` (diffs `docs/` vs live `gh-pages` via the public GitHub API). For each chunk in `chunks`, call `push_files` with `owner: spoobjw`, `repo: mattress-drop`, `branch: gh-pages`, `message: "Publish: <title> (n/N)"`, `files` = the chunk exactly (each `content` is a `$file:/abs/path` reference; max 4 per call). For each path in `deleted`, call `delete_file` on `gh-pages`.
2. Source: same with `--target source` and `branch: main`.
3. Calls on the same branch must be **sequential** (parallel pushes fail "not a fast forward").
4. Re-run both manifest commands; each must report `0 to push ... 0 to delete`.
5. Verify (Pages rebuild takes 1-2 min): `curl -s -o /dev/null -w '%{http_code}' https://spoobjw.github.io/mattress-drop/<path>/` = 200, and `curl -s https://spoobjw.github.io/mattress-drop/sitemap.xml | grep <slug>`.
If a push fails, stop and report the exact error.

## Quality checklist
- [ ] Every price, rule, date and condition links to the first-party page it came from; quote key wording.
- [ ] Unconfirmed items say **unverified**; pages we couldn't read are not cited as if read.
- [ ] `last_checked` = date sources were read.
- [ ] No health, legal or safety advice beyond quoting the agency.
- [ ] No affiliate link unless the program is approved, Brian approved it, `content/affiliate-disclosure.md` updated, link has `rel="sponsored"` and a disclosure next to it.
- [ ] Unique title <= 70, description 120-160, one H1, answer in first paragraph.
- [ ] `tools/check_site.py` prints OK; page in sitemap.
- [ ] Mobile: tables scroll inside their container (`.tablewrap`), no horizontal page scroll.
- [ ] CHANGELOG + BACKLOG updated, deployed, live URL 200.

## Do-not list
Never buy domains, sign up for programs, submit forms, or send email without Brian's approval of that specific action. Log all outreach in `ops/OUTREACH_LOG.md`. Contact/outreach inbox: mattressdrop@agentmail.to.
