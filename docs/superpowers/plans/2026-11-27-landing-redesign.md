# Landing Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the site introduction so an AI engineer or an executive arriving from LinkedIn understands MIZAN in one screen and sees the 3.2 real-data results second, drawn as interval charts, with every figure still read from `reports/`.

**Architecture:** One static page (`site/landing.html`) filled by `scripts/build_site.py`. New facts functions produce the proof strip figures and the chart rows from the VisA and OPSD records; a small renderer turns chart rows into HTML bars (logical CSS properties, so RTL works). The page is reordered and restyled; long prose moves into `<details>` unchanged. A separate script mirrors `_site` into a static Hugging Face Space.

**Tech Stack:** Python 3.12 (stdlib, numpy), plain HTML/CSS/JS, Playwright + Chromium for browser checks and image rendering.

**Spec:** `docs/superpowers/specs/2026-11-27-landing-redesign-design.md`

## Global Constraints

- Every figure on the page, the Space card and the post images is read from `reports/` through `scripts/build_site.py`; no number is typed by hand.
- Direction words ("resolved", "costs more than", "within the exact range") come from existing facts keys, never typed.
- VisA: "VisA (Zou et al., 2022), CC BY 4.0", real public images, not MIZAN's own, no industrial certificate. OPSD: load "reconstructed as grid import plus solar", costs in "illustrative tariff units", no currency words (`euro`, `EUR`, `€`, `saving`, `money`).
- Signed data, exhibit pages and the `/*VERIFY:BEGIN*/…/*VERIFY:END*/` code are unchanged; zero external requests.
- Arabic prose: signed figures and percentages sit inside `<bdi dir="ltr">`.
- New symbols (arrows, bullets, separators) are drawn with CSS or SVG; typed text uses only characters already on the current page.
- Kept contracts: `#instrument`, `#scale-status`, `#tamper`, `#ledger`, `#lang`, `#rail` (six buttons, `aria-pressed`, focus kept), `#models` with `report/models.html`, `<div class="models" id="visa">…<!-- /visa -->`, `<div class="models" id="opsd">…<!-- /opsd -->`, the RASID `case`, the tests row ending in `application-tests.txt`, the `limits` section naming VisA and OPSD.

## Review Focus

- Arabic, RTL: bars must grow from the right and their values stay left-to-right; a chart built with `left`/`width` would mirror wrongly.
- A 390 px phone: the proof strip, charts and pipeline must not overflow horizontally (the browser check already fails on overflow; keep it running on both widths and both languages).
- A record whose readings change (the shipped plan no longer costs more, detection rises above half): the band's takeaways must change with it or stop the build, never keep stale words.
- An interval reaching past the chart's axis: the axis maximum must cover every interval end, or the whisker overflows its track.
- No JavaScript or reduced motion: the proof strip, charts and folded text are server-built HTML and must read fully without scripts or animation.

---

### Task 1: Chart and proof-strip facts

**Files:**
- Modify: `scripts/build_site.py` (new functions after `opsd_facts`; `facts` and `landing_html` extended)
- Test: `tests/test_site.py` (new class `ChartFactsTests`)

**Interfaces:**
- Produces:
  - `chart_data() -> dict[str, dict]` with keys `"visa_detect"`, `"opsd_error"`, `"opsd_share"`; each value `{"max": float, "rows": [{"key": str, "en": str, "ar": str, "value": float, "lo": float | None, "hi": float | None, "shipped": bool}]}` with values as fractions (0.268, not 26.8).
  - `chart_html(chart: dict, label_en: str, label_ar: str) -> str`
  - `landing_html(packet, figures, charts=None)`: replaces each `<!--chart:NAME-->` marker with `chart_html(...)` of `chart_data()[NAME]` (computed when `charts` is None); an unknown or left-over marker stops the build.
  - New `facts` keys: `"version"` (from `pyproject.toml`, `project.version`, e.g. `3.2.0` shown as `3.2`: key `"release"`), `"visa_test_images"` (normals + anomalies, grouped, `2,162`), `"visa_engine_detect"` (percent of `pooled["dinov2-engine"]["full"]["detection"]["rate"]`).

- [ ] **Step 1: Write the failing tests** in `ChartFactsTests`:
  - `test_chart_rows_are_the_records_values`: for `visa_detect` the rows are descriptor, dinov2-engine, dinov2-native with `value`, `lo`, `hi` equal to `VISA["pooled"][s]["full"]["detection"]["rate"]` and `["ci95"]`, only the descriptor `shipped`; for `opsd_share` the rows are `chronos_risk_neutral`, `seasonal_naive`, `candidate` equal to `OPSD["pooled"]["share"][k]["mean"]`/`["ci95"]`, only `candidate` shipped; for `opsd_error` the rows are ridge, seasonal naive, Chronos with `value == np.mean([site["forecast"][f"{m}_mae_share_of_load"] ...])`, no interval, only ridge shipped.
  - `test_axis_covers_every_interval`: for every chart, `max` is a multiple of 0.1, `max >= max(hi or value)`, and `max - 0.1 < max(hi or value)`.
  - `test_chart_html_is_logical_and_bilingual`: `chart_html` output contains no `left:`/`right:`/`width:` (only `inset-inline-start` and `inline-size`), contains each row's `en` and `ar` labels inside `data-l` spans, and each value as `<bdi dir="ltr">26.8%</bdi>` (formatted with `percent`).
  - `test_markers_are_filled_or_stop_the_build`: `landing_html` with a page containing `<!--chart:nope-->` raises `SystemExit` matching `chart`; the real page has no `<!--chart:` left after filling.
  - `test_new_strip_keys`: `figures["visa_test_images"] == group(sum normals + anomalies)`, `figures["release"] == "3.2"`, `figures["visa_engine_detect"] == percent(...)`.

- [ ] **Step 2: Run** `.venv/bin/python -m unittest tests.test_site.ChartFactsTests -v` and see them fail with `AttributeError`.

- [ ] **Step 3: Implement** `chart_data`, `chart_html`, the `landing_html` marker fill and the three keys. Axis maximum: `math.ceil(max_end * 10 - 1e-9) / 10`. A bar's `inline-size` is `value / max * 100` (%, 2 decimals); a whisker's `inset-inline-start` is `lo / max * 100` and `inline-size` `(hi - lo) / max * 100`. The shipped row gets class `shipped`. `chart_html` wraps rows in `<div class="chart" role="img" aria-label="…">` with an `<span data-l>` pair for the visible caption.

- [ ] **Step 4: Run** `.venv/bin/python -m unittest tests.test_site -v`: all pass (existing tests unchanged).

- [ ] **Step 5: Commit** `git add scripts/build_site.py tests/test_site.py && git commit -m "Site: chart and proof-strip facts read from the VisA and OPSD records"`

### Task 2: The redesigned page

**Files:**
- Modify: `site/landing.html` (structure, CSS, the rail and snippet scripts; the scale code unchanged)
- Test: `tests/test_site.py` (new class `LandingLayoutTests`), `scripts/check_exhibits.py` (`check_landing`)

**Interfaces:**
- Consumes: Task 1's `<!--chart:visa_detect-->`, `<!--chart:opsd_error-->`, `<!--chart:opsd_share-->` markers and keys `release`, `visa_test_images`, `visa_engine_detect`.
- Produces: section ids in this order: `top` (hero), `proof`, `idea`, `real`, `how`, `systems`, `agents`, `evidence`, `limits`.

- [ ] **Step 1: Write the failing tests** in `LandingLayoutTests` (build the page with `landing_html(self.packet, self.figures)`):
  - `test_sections_come_in_reading_order`: the ids above appear in that order; the nav links `#idea`, `#real`, `#how`, `#evidence`.
  - `test_proof_strip_reads_the_evidence`: the `#proof` block contains, in both languages, `opsd_days`, `opsd_verified`, `opsd_plans`, `visa_test_images`, `visa_classes`, `sanad_false`, `sanad_cases`, `sim_steps`, `sim_viol`, `tests`, and links `report/opsd/`, `report/visa/`, and the three `reports/...json`/`application-tests.txt` GitHub links already used on the page.
  - `test_real_data_band_shows_both_sides`: `#real` contains the three chart blocks, the `#visa` and `#opsd` blocks (each inside a `<details>`), and, in each language's spans, `visa_desc_fa`, `visa_exch_{lang}`, `opsd_cand_naive_{lang}`, `opsd_cand_naive`, `opsd_share_cand`, `opsd_share_naive`, `opsd_verified`, plus "most defects pass" / its Arabic from the existing block wording, "Zou et al., 2022", "CC BY 4.0", "grid import plus solar" / its Arabic, "illustrative tariff units" / its Arabic; no `FORBIDDEN` word.
  - `test_idea_answers_each_question`: `#idea` has three items, each with a question and an answer in both languages.
  - `test_long_prose_is_folded_not_rewritten`: the three Foundation models row texts sit inside `<details>` and equal, character for character, the texts on `main` (read with `git show main:site/landing.html`, skipped if git is unavailable).
  - `test_meta_describes_real_data`: the meta description names VisA and OPSD and no longer says "generated data." alone.
  - Existing tests keep passing unchanged.

- [ ] **Step 2: Run** `.venv/bin/python -m unittest tests.test_site.LandingLayoutTests -v`: fail.

- [ ] **Step 3: Rewrite `site/landing.html`** to the spec's page order and visual system:
  - Hero: eyebrow `Open source · Release {{release}} · tested on real public data` (separator drawn in CSS), the kept headline, the new lead naming tender review, visual inspection and battery planning, the two buttons, the unchanged instrument.
  - `#proof`: five tiles (figure, label, source link).
  - `#idea`: the three questions with answers (evidence quoted from its source; only a person approves, agents request and verify; signed results and a hash-linked log, pointing to the tamper button).
  - `#real`: dark band, two panels with the charts, takeaways built only from existing keys, attribution, report links, each detailed block in `<details>` with summary "Full reading, every interval".
  - `#how`: the rail as six connected cards across the width, the step card beneath; two rows of three under 900 px. JS keeps `paintRail` and focus behaviour.
  - `#systems`, `#agents`, `#limits` as today; `#evidence` with the four figures as a stat grid (fixed source column fixes the "289" alignment), the cases, and the Foundation models rows with the pair and measure label visible and the full text in `<details>`.
  - Fix the RASID chart: last axis label anchored `text-anchor="end"` at the right edge.
  - Footer links add the Space (`https://huggingface.co/spaces/Komail21/mizan`) and the release notes.
  - Meta description and og description name the real public data.

- [ ] **Step 4: Extend `check_landing`** in `scripts/check_exhibits.py`: after the level check, assert `#real .chart` count is 3 and visible, `#proof a` count ≥ 5, and opening every `<details>` keeps `scrollWidth <= innerWidth` in both languages.

- [ ] **Step 5: Run** the unit tests, then `.venv/bin/python scripts/build_site.py --out /tmp/site && node scripts/check_exhibit_logic.mjs && .venv/bin/python scripts/check_exhibits.py --chromium ~/.cache/ms-playwright/chromium-1255/chrome-linux/chrome --out /tmp/browser.json`: all pass, 0 contrast failures, 0 external requests.

- [ ] **Step 6: Screenshot review** at 1440 and 390 px in both languages (`var/shots/shoot.py`); fix what looks wrong; rerun Step 5.

- [ ] **Step 7: Commit** `git commit -am "Site: redesign the introduction around the idea, the real-data results and the pipeline"`

### Task 3: The Hugging Face Space builder

**Files:**
- Create: `scripts/build_hf_space.py`, `site/hf-space.md`
- Test: `tests/test_site.py` (new class `HfSpaceTests`)

**Interfaces:**
- Consumes: `build_site.build(out)`, `build_site.facts(packet)`.
- Produces: `explicit_index(html: str) -> str`; `space_card(figures: dict) -> str`; CLI `python scripts/build_hf_space.py --out var/hf-space`.

- [ ] **Step 1: Failing tests:** `explicit_index('<a href="report/visa/">')` gives `report/visa/index.html`; `exhibit/?product=SANAD` gives `exhibit/index.html?product=SANAD`; `https://…/`, `#x`, `models.html`, `../index.html` unchanged; `space_card(figures)` has front matter `sdk: static`, `app_file: index.html`, the figures `opsd_days`, `visa_classes`, `receipts`, no `{{`; after a build, no HTML file in the output has an `href` ending in `/` or `/?…` that is relative.
- [ ] **Step 2: Run, see fail.**
- [ ] **Step 3: Implement:** build `_site` into a temp dir, copy it to `--out` (cleared first), rewrite every `.html` with `explicit_index`, drop `.nojekyll`, write `README.md` from `site/hf-space.md` filled from `facts`.
- [ ] **Step 4: Run tests: pass.** Build `var/hf-space` and diff against the live upload list (13 files plus README).
- [ ] **Step 5: Commit** `git add scripts/build_hf_space.py site/hf-space.md tests/test_site.py && git commit -m "Space: build the Hugging Face Space from _site with explicit index links and a card read from reports"`

### Task 4: Post images and the link preview

**Files:**
- Create: `launch-kit/_build/build_images_32.py` (not committed: `launch-kit/` is ignored)
- Modify: `site/og.png` (committed)

**Interfaces:**
- Consumes: `build_site.facts(packet)`, the embedded font file.
- Produces: `launch-kit/images-3.2/{en,ar}/slide-{1..6}.png` (1080×1350), `carousel-{en,ar}.pdf`, `og-{en,ar}-1200x627.png`; `site/og.png` = the English preview.

- [ ] **Step 1: Write the builder:** HTML per slide with the embedded font (base64), filled from `facts`; Playwright renders PNGs and a PDF per language; slides: hook; verified in your browser (7 of 7, tamper rejected); real images (VisA chart, takeaway, attribution); real load (OPSD charts, takeaway, attribution); what didn't work (shipped plan below the baseline, most defects pass, the 3.0 BASIRA false-alert case); agents can't approve, with the site, code and Space links.
- [ ] **Step 2: Assert** in the builder: no `{{` left, no `FORBIDDEN` word, every figure string on a slide is a value of `facts`.
- [ ] **Step 3: Render and look at every slide** in both languages; fix layout.
- [ ] **Step 4: Copy** the English preview to `site/og.png`; rebuild the site; commit `site/og.png` with "Site: 3.2 link preview".

### Task 5: Records, docs and checksums

**Files:**
- Modify: `reports/browser-checks.json` (regenerated), docs that cite its figures as current (find with `git grep -n "10,548"`), `CHANGELOG.md` (Unreleased: site redesign), `CLAUDE.md` commands (add `scripts/build_hf_space.py`) only after the owner's approval, `SHA256SUMS`, `launch-kit/README.md`.

- [ ] **Step 1:** `.venv/bin/python scripts/check_exhibits.py --chromium … --out reports/browser-checks.json`; update current docs citing its counts from the new record (release notes of shipped versions stay as published).
- [ ] **Step 2:** Full suite `python -m unittest discover -s tests -v` (count from the run), `node scripts/check_exhibit_logic.mjs`, `python -m mizan verify reports/demo/demo_results.json --expected-key 9a627609…`, `sha256sum -c SHA256SUMS` after regenerating it.
- [ ] **Step 3: Commit** `git commit -am "Records: browser checks for the redesigned introduction; changelog and checksums"`

### Task 6: Final review and PR

- [ ] **Step 1:** One review of the whole branch on the most capable model (requesting-code-review), focused on the Global Constraints and Review Focus.
- [ ] **Step 2:** Fix Critical and Important findings with a test each; rerun Task 5 Step 2.
- [ ] **Step 3:** With the owner's yes: push, open the PR, read CI once; after merge, check the live site and upload the rebuilt Space.
