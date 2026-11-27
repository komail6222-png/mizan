# Landing page redesign for the 3.2 launch

Date: 2026-11-27. Branch: `landing-redesign`, cut from `main` at f60e11a (release 3.2.0).

## Intent

The owner is launching MIZAN 3.2 on LinkedIn; the post links to the site's introduction (`site/landing.html`, built into `_site/index.html` and mirrored on the Hugging Face Space). The owner's brief, in their words: when an AI engineer or a senior executive arrives from LinkedIn, they should be impressed by the size of the work and understand the idea without effort; the design should be modern, strong and clear. The owner handed over every design and build decision.

Two readers, one page:

- **The executive** needs the idea in one screen: what MIZAN does, why it matters, and proof that it is real.
- **The AI engineer** needs the architecture, the rigour (sealed protocols, intervals, repeats, tests, simulation) and honest results on real data, with links to the evidence and the code.

## What is wrong today

Measured on the built page (`_site/index.html` at f60e11a), 1440 px and 390 px wide:

- The 3.2 news, real public data, starts at about 70% of a 10,098 px page (15,597 px on a phone). Nothing above the fold mentions it.
- The page reads like a report: the Foundation models rows are 8 to 10 lines of prose each.
- The idea is stated as three questions, but the page never answers them side by side, so a quick reader has to assemble the answer.
- Visual defects: the step labels "Independent verifier" and "Signed publication" touch at desktop width; the "289" evidence row's text column is out of line with the rows above (each row's grid sizes its own source column); the RASID chart's last axis label, "24:00", is clipped.
- The meta description still says "generated data", and the link-preview image is the 3.0 one.

## Goals

1. The idea is understood from the first screen: a sharper headline block naming the three systems, plus a proof strip of headline figures.
2. The real-data results come second, right after the idea, drawn as charts with their 95% intervals, showing what worked and what did not.
3. The architecture reads as a pipeline at a glance, still interactive.
4. The page is shorter and scannable: long prose is folded behind a disclosure, never reworded.
5. A modern, confident visual system that stays MIZAN's: the same palette, the embedded Readex Pro, the scale.
6. The three visual defects are fixed; the meta description and the link-preview image describe 3.2.
7. The Hugging Face Space is rebuilt reproducibly from `_site`, with its card's figures read from `reports/`.
8. New LinkedIn images for the 3.2 post, English and Arabic.

## Non-goals

- No change to engines, store, verification code, signed data or the exhibit pages (`reports/demo/*`, `mizan/web/index.html`, `spaces/*`).
- No new claims. Every figure comes from `reports/` through `scripts/build_site.py`; every new sentence restates something the page, the reports or the release notes already say.
- No external requests, no web fonts beyond the embedded subset, no JavaScript framework.

## Anti-goals (a failure even if it works)

- A figure on the page that is not read from `reports/`, or a phrase whose direction ("resolved", "costs more") is typed by hand.
- A teaser that shows only the good numbers. The shipped RASID plan capturing less value than the seasonal baseline, and BASIRA missing most defects at a 5% false-alert target, stay as visible as the wins.
- Marketing tone: no superlatives, no "revolutionary". The voice stays plain and exact.
- Breaking the browser checks: weighing in the browser, tamper and restore, Arabic RTL, focus kept on the step rail, WCAG AA contrast on every text element, no overflow at 390 px and 1280 px.

## Constraints

- `CLAUDE.md` invariants: signed data frozen; figures from `reports/`; VisA and OPSD named, attributed (CC BY 4.0) and never presented as MIZAN's own; OPSD load described as reconstructed (grid import plus solar), costs in illustrative tariff units with no currency; the `/*VERIFY:BEGIN*/…/*VERIFY:END*/` code unchanged; zero external requests.
- The contracts in `scripts/check_exhibits.py` (`check_landing`) and `tests/test_site.py`: the ids `#instrument`, `#scale-status`, `#tamper`, `#ledger`, `#lang`, `#rail` (six buttons with `aria-pressed`), `#models` with its `report/models.html` link, the blocks `<div class="models" id="visa">…<!-- /visa -->` and `id="opsd"` with their headings, the RASID `case`, the tests row ending in `application-tests.txt`, the `limits` section naming VisA and OPSD, and signed figures and percentages in Arabic prose inside `<bdi dir="ltr">`. Tests may be extended; existing assertions are kept unless a structure they pin moves, and then they follow it.
- The embedded font is a subset: new symbols (arrows, bullets) are drawn in CSS or SVG, not typed as characters the subset may lack.

## Approaches considered

1. **Fixes and a teaser band.** Fix the three defects, add a short "new in 3.2" band of four figures under the hero, leave the rest. Cheap, but the page stays long and report-like and the idea still has to be assembled by the reader.
2. **Restructure and restyle within the existing page (chosen).** Keep the single static page, its builder and its verifier; reorder the sections around the two readers, add a proof strip, answer the three questions directly, draw the real-data results as interval charts, turn the step rail into a pipeline, fold long prose, and refresh the visual system. Every contract stays testable, every figure keeps its source.
3. **A new multi-page site or a framework rebuild.** Most freedom, but it throws away a page whose every figure is guarded, re-opens the zero-external-request and verifier contracts, and costs the launch window.

Approach 2 gives the strongest result the launch can carry safely: the owner asked for the strongest thing, and the strongest page here is one where every claim still verifies.

## The design

### Page order

1. **Hero.** Eyebrow: "Open source · Release {version} · tested on real public data" (version read from `pyproject.toml`). Headline kept: "Decisions you can check." Lead names the three systems concretely (tender review, visual inspection, battery planning) and the rule. Buttons: live exhibit, code. The instrument (scale, tamper, ledger) unchanged in behaviour.
2. **Proof strip** directly under the hero: five tiles, each a figure and a short label, each linking to its evidence: real days and verified plans (OPSD), real images and product lines (VisA), false approvals in tender cases, simulation steps with safety violations, automated tests.
3. **01 The idea.** The three questions, each with MIZAN's answer under it (evidence quoted from its source; only a person approves; signed results and a hash-linked log, with a pointer to the tamper button above).
4. **02 Real data (new in 3.2).** A dark band. Two panels, BASIRA on VisA and RASID on OPSD, each with: one sentence on what was run; a horizontal bar chart with 95% interval whiskers; the takeaway, good and bad; attribution; the report link. The existing detailed blocks (`#visa`, `#opsd`, unchanged text) move here, folded inside a "Full reading" disclosure under each panel.
   - BASIRA chart: defective images caught at the 5% false-alert target, shipped descriptor, DINOv2-small on the engine's greyscale input, DINOv2-small at native colour input. Takeaway: false alerts and the exchangeability phrase; most defects pass at this level.
   - RASID charts: forecast error as a share of mean load (shipped ridge, Chronos-Bolt-tiny), then share of the battery's achievable value (Chronos without the risk weight, seasonal baseline, shipped plan). Takeaway: plans verified; the shipped plan's comparison with the baseline in the interval's own words.
5. **03 How it works.** The six steps as a pipeline of connected cards across the full width (two rows of three on a phone), the chosen step's detail beneath. Same `#rail` buttons and behaviour.
6. **04 Three systems.** As today, tightened.
7. **05 Agents can ask. They can't approve.** As today.
8. **06 Engineering evidence.** The four generated-data figures as a stat grid; "what didn't work" kept; Foundation models with each row's figure pair and a short measure label visible and its full text in a disclosure (text unchanged).
9. **07 Limits.** As today.
10. **Footer.** Credit as today; links add the Hugging Face Space and the release notes.

### Charts

Built in Python by `build_site.py` as plain HTML (bars are elements with widths in percent), so they follow RTL and the language toggle like the rest of the page. Each bar carries its value label; whiskers mark the 95% interval where the record has one. The chart values come from the same records as the text, through new facts functions with tests that compare them to the records. Colour does not rank: the shipped component in ink, the alternatives in verdigris and graphite, with labels on every bar.

### Visual system

Same tokens (paper, sheet, ink, brass, verdigris, breach), Readex Pro. Additions: numbered section eyebrows in brass; a dark ink band for the real-data section; stat tiles; pipeline cards; tighter vertical rhythm (bands 72 to 88 px instead of 96); consistent 12-column grid. Motion stays as it is and respects reduced motion.

### Fixes

The step labels are fixed by the pipeline layout; the facts rows get a fixed source column; the RASID axis labels are anchored inside the chart. The meta description names the real public data.

### Hugging Face Space

`scripts/build_hf_space.py` builds the Space from `_site`: every `href` to a folder (`report/visa/`, `exhibit/?product=…`) becomes an explicit `…/index.html`, because static Spaces do not serve folder indexes; the card (`site/hf-space.md`) has placeholders filled from the same facts. A test pins both. Uploading stays a manual, approved step.

### LinkedIn images (launch-kit, not committed)

A new builder in `launch-kit/_build/` renders, from HTML with the embedded font, a six-slide carousel (1080×1350) in English and in Arabic, a PDF of each, and a 1200×627 preview; the same preview replaces `site/og.png`. Every figure is read through `build_site.facts`, never typed. Slides: the hook; verified in your browser; real images; real load; what didn't work; agents can't approve, with the links.

## Left to the builder

Exact spacing, breakpoints and copy lengths within the constraints above; how the facts for the charts are factored; the slide layouts.
