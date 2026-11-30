"""Build the GitHub Pages site in _site/ from the signed exhibit, without re-running or re-signing anything.

python scripts/build_site.py [--out _site] [--expected-key FINGERPRINT]

Layout:
  index.html          the bilingual introduction (site/landing.html); it re-verifies the signed results itself
  exhibit/index.html  the combined exhibit (reports/demo/MIZAN_Demo.html)
  report/index.html   the evaluation report (reports/evaluation/index.html)
  report/models.html  the Hugging Face model comparison (reports/evaluation/models.html)
  sanad/, basira/, rasid/   the three product Spaces (spaces/*/index.html)
  og.png              the link-preview image (site/og.png)
  OFL-ReadexPro.txt   the SIL Open Font License of the embedded Readex Pro typeface

Before writing anything, the script refuses to build unless:
  1. every signed result in reports/demo/demo_results.json verifies against the pinned key;
  2. the exhibit and the three Spaces are exactly the pages that scripts/build_exhibit.py and
     scripts/build_spaces.py generate from that signed packet;
  3. every number on the introduction is read from reports/ (a missing value stops the build), the
     wording "resolved" / "not resolved" matches the sign of the reported 95% intervals (cost differences from
     the evaluation files, forecast-accuracy differences from reports/hf/rasid_intervals.json, which must have been
     derived from the evidence files as they are now), every comparison the Foundation models block states in
     words still holds in reports/hf/, and the test counts and where the skipped tests ran match
     reports/application-tests.txt;
  4. no page loads a script, stylesheet, font or image from another origin.
Exhibit pages are copied byte for byte. The introduction embeds the same signed packet and the exhibit's own
verification code, copied from mizan/web/template.html.
"""
import argparse
import base64
import hashlib
import html
import json
import math
import re
import shutil
import sys
import tempfile
import tomllib

import numpy as np
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from mizan.core.contract import Refused, strict_load  # noqa: E402
from mizan.demos import exhibit_html  # noqa: E402
from mizan.receipts import verify_exhibit  # noqa: E402
from mizan.visa import SEALED_DIGEST  # noqa: E402
from build_spaces import SPACES, build as build_spaces  # noqa: E402

PINNED_KEY = "9a627609771982875b75b6b28ff59091f40c5a116df11c1fffb94f37a51df436"
PACKET = ROOT / "reports/demo/demo_results.json"
TEMPLATE = ROOT / "mizan/web/template.html"
FONT = ROOT / "mizan/web/fonts/ReadexPro-subset.woff2"
LANDING = ROOT / "site/landing.html"
COPIED = {
    "exhibit/index.html": "reports/demo/MIZAN_Demo.html",
    "report/index.html": "reports/evaluation/index.html",
    "report/models.html": "reports/evaluation/models.html",
    "report/visa/index.html": "reports/visa/index.html",       # BASIRA on real images (scripts/build_visa_report.py)
    "report/visa/classes.html": "reports/visa/classes.html",
    "report/opsd/index.html": "reports/opsd/index.html",
    **{f"{kind}/index.html": f"spaces/{kind}/index.html" for kind in SPACES},
    "og.png": "site/og.png",
    "OFL-ReadexPro.txt": "mizan/web/fonts/OFL-ReadexPro.txt",  # the licence of the typeface every page embeds
}
# Anything that would make the browser fetch from another origin. Plain links (<a href>) are navigation, not loads.
EXTERNAL = [
    re.compile(r"""<(?:script|img|iframe|link|source|video|audio|embed|object|track)\b[^>]*\b(?:src|href|data|srcset)\s*=\s*["']?\s*(?:https?:)?//""", re.I),
    re.compile(r"""url\(\s*["']?\s*(?:https?:)?//""", re.I),
    re.compile(r"""@import\s""", re.I),
    re.compile(r"""<form\b[^>]*\baction\s*=\s*["']?\s*(?:https?:)?//""", re.I),
]


def fail(message):
    raise SystemExit("build_site: " + message)


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def check_sources(expected_key):
    packet = strict_load(PACKET.read_bytes())
    try:
        verified = verify_exhibit(packet, expected_key)
    except Refused as exc:
        fail(f"signed packet refused ({exc.code}): {exc}")
    exhibit = (ROOT / COPIED["exhibit/index.html"]).read_text(encoding="utf-8")
    if exhibit_html(packet) != exhibit:
        fail("reports/demo/MIZAN_Demo.html is not the page generated from the signed packet")
    with tempfile.TemporaryDirectory() as tmp:
        build_spaces(PACKET, tmp)
        for kind in SPACES:
            expected = (Path(tmp) / kind / "index.html").read_text(encoding="utf-8")
            if expected != (ROOT / "spaces" / kind / "index.html").read_text(encoding="utf-8"):
                fail(f"spaces/{kind}/index.html is not the page generated from the signed packet")
    return packet, verified


def group(n):
    return f"{n:,}"


def signed(v, places=2):
    return ("+" if v >= 0 else "−") + f"{abs(v):.{places}f}"


def percent(v):
    return str((Decimal(str(v)) * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)) + "%"


INTERVALS = "reports/hf/rasid_intervals.json"


def interval_keys(prefix, c):
    """Value, 95% interval and phrase keys for one derived paired comparison (scripts/derive_hf_intervals.py)."""
    lo, hi = c["interval_95"]
    resolved = lo > 0 or hi < 0
    if resolved != c["resolved"]:
        fail(f"{INTERVALS}: {c['comparison']} says resolved={c['resolved']} for the interval {lo} to {hi}")
    return {prefix: signed(c["mean_difference"], 3), prefix + "_lo": signed(lo, 3), prefix + "_hi": signed(hi, 3),
            prefix + "_phrase_en": "resolved" if resolved else "not resolved", prefix + "_phrase_ar": "مؤكد" if resolved else "غير مؤكد"}


def comparisons(intervals):
    return {c["comparison"]: c for c in intervals["comparisons"]}


def check_derived(intervals, root=ROOT):
    """The derived intervals must have been computed from the evidence files as they are now."""
    for path, sha in intervals["source"]["files"].items():
        if hashlib.sha256((Path(root) / path).read_bytes()).hexdigest() != sha:
            fail(f"{INTERVALS} was derived from another {path}; run python scripts/derive_hf_intervals.py")


def hf_facts(basira, rasid, sanad, intervals):
    """The Foundation models block, read from reports/hf/: each model's figure next to the current component's.

    The block's fixed wording is checked against the files here; a statement that no longer holds stops the build.
    Accuracy differences are stated only with their paired 95% intervals from reports/hf/rasid_intervals.json."""
    for name, r in (("basira", basira), ("rasid", rasid), ("sanad", sanad)):
        if not (r["gate"]["passed"] and r["repeat_run"]["identical"] and r["fixture_only"]):
            fail(f"reports/hf/{name}.json: the block publishes only runs on generated data whose gate passed and whose repeat run was identical")
    # BASIRA: the frozen test, then the repeated-calibration study the block calls "roughly equal" within its stated precision.
    side = {k: basira[k]["frozen_test"] for k in ("baseline", "model")}
    intact = {k: sum(row["condition"] == "intact" for row in t["rows"]) for k, t in side.items()}
    if side["model"]["detected"] != side["baseline"]["detected"] or intact["model"] != intact["baseline"]:
        fail("BASIRA: the block says both sides detect the same defects on the same frozen items")
    study = [{row["m"]: row["marginal_mean_false_alert"] for row in basira[k]["calibration_study"]["rows"]} for k in ("baseline", "model")]
    if not study[0] or study[0].keys() != study[1].keys():
        fail("BASIRA: the two calibration studies no longer cover the same calibration sizes")
    gap = max(abs(study[0][m] - study[1][m]) for m in study[0]) * 100
    stated = re.search(r"±([0-9.]+) percentage points", basira["baseline"]["calibration_study"]["scope"])
    if not stated:
        fail("BASIRA: the study's scope no longer states the precision the block's 'roughly equal' is measured against")
    precision = float(stated.group(1))
    if not gap <= precision:
        fail("BASIRA: the study's mean false-alert rates are no longer within its stated precision; the block calls them roughly equal")
    # RASID: each accuracy difference with its paired interval, then the forecast value and the risk-weighted plan.
    fb, fm = rasid["baseline"]["forecast"], rasid["model"]["forecast"]
    acc = comparisons(intervals)
    for key, a, b in (("load_mae", fm["chronos_mae_kw"], fb["ridge_mae_kw"]), ("mean_pinball", fm["chronos_mean_pinball"], fb["ridge_mean_pinball"]),
                      ("truncated_crps", fm["chronos_truncated_crps"], fb["ridge_truncated_crps"]),
                      ("coverage_80_load", fm["chronos_coverage_80_load"], fb["ridge_coverage_80_load"])):
        c = acc["chronos_minus_ridge_" + key]
        if abs(c["mean_a"] - a) > 1e-9 or abs(c["mean_b"] - b) > 1e-9:
            fail(f"RASID: {INTERVALS} was not derived from this reports/hf/rasid.json ({key})")
    if any(acc["chronos_minus_ridge_" + k]["resolved"] for k in ("mean_pinball", "truncated_crps")):
        fail("RASID: the block says the pinball-loss and CRPS differences are not resolved")
    coverage = acc["chronos_minus_ridge_coverage_80_load"]
    if not coverage["interval_95"][1] < 0:
        fail("RASID: the block says Chronos's 80% ranges cover the load in fewer hours, a resolved difference")
    pairs = {(p["policy"], p["reference"]): p for p in rasid["model"]["paired_comparisons"]}
    weighted = pairs[("chronos", "candidate")]
    if not weighted["mean_daily_difference_95ci"][0] > 0:
        fail("RASID: the block says the risk-weighted Chronos plan costs more than the ridge one, a resolved difference")
    value = pairs[("chronos_risk_neutral", "candidate_risk_neutral")]
    lo, hi = value["mean_daily_difference_95ci"]
    resolved = lo > 0 or hi < 0
    # SANAD: E5 behind on the engine's bilingual query (the ceiling), ahead with either label alone, and that gain is
    # cross-lingual: ahead on datasheets in the other language, behind on datasheets in the query's own language.
    r1 = {k: {kind: sanad[k]["metrics"][kind]["all"]["recall_at_1"] for kind in ("bilingual", "en", "ar")} for k in ("baseline", "model")}
    if not (r1["model"]["bilingual"] < r1["baseline"]["bilingual"] and r1["model"]["en"] > r1["baseline"]["en"] and r1["model"]["ar"] > r1["baseline"]["ar"]):
        fail("SANAD: the block says E5 ranks the claim line first less often with the bilingual query and more often with each label alone")
    by = {k: {(q, d): sanad[k]["metrics"][q][d]["recall_at_1"] for q in ("en", "ar") for d in ("en", "ar")} for k in ("baseline", "model")}
    if not all(by["model"][q, q] < by["baseline"][q, q] for q in ("en", "ar")):
        fail("SANAD: the block says E5 ranks the claim line first less often on datasheets in the query's own language")
    if not all(by["model"][q, d] > by["baseline"][q, d] for q, d in (("en", "ar"), ("ar", "en"))):
        fail("SANAD: the block says E5's one-label gain comes from datasheets in the other language")
    return {
        "hf_basira_false": str(side["model"]["false_alerts"]),
        "hf_basira_false_base": str(side["baseline"]["false_alerts"]),
        "hf_basira_intact": str(intact["model"]),
        "hf_basira_detected": str(side["model"]["detected"]),
        "hf_basira_defects": str(side["model"]["test_items"] - intact["model"]),
        "hf_basira_m": str(side["model"]["calibration_m"]),
        "hf_basira_draws": group(basira["settings"]["draws"]),
        "hf_rasid_mae": f"{fm['chronos_mae_kw']:.3f}",
        "hf_rasid_mae_ridge": f"{fb['ridge_mae_kw']:.3f}",
        **interval_keys("hf_rasid_mae_gap", acc["chronos_minus_ridge_load_mae"]),
        "hf_rasid_cov": percent(coverage["mean_a"]),
        "hf_rasid_cov_ridge": percent(coverage["mean_b"]),
        "hf_rasid_days": str(rasid["model"]["target_days"]),
        "hf_rasid_value": signed(value["mean_daily_difference"], 3),
        "hf_rasid_lo": signed(lo, 3),
        "hf_rasid_hi": signed(hi, 3),
        "hf_rasid_phrase_en": "resolved" if resolved else "not resolved",
        "hf_rasid_phrase_ar": "مؤكد" if resolved else "غير مؤكد",
        "hf_rasid_weighted": signed(weighted["mean_daily_difference"], 3),
        "hf_rasid_weighted_lo": signed(weighted["mean_daily_difference_95ci"][0], 3),
        "hf_rasid_weighted_hi": signed(weighted["mean_daily_difference_95ci"][1], 3),
        "hf_sanad_lexical_r1": percent(r1["baseline"]["bilingual"]),
        "hf_sanad_e5_r1": percent(r1["model"]["bilingual"]),
        "hf_sanad_lexical_r1_en": percent(r1["baseline"]["en"]),
        "hf_sanad_e5_r1_en": percent(r1["model"]["en"]),
        "hf_sanad_lexical_r1_ar": percent(r1["baseline"]["ar"]),
        "hf_sanad_e5_r1_ar": percent(r1["model"]["ar"]),
        # recall@1 by (query label, datasheet language)
        **{f"hf_sanad_{side}_r1_{q}_{d}": percent(by[k][q, d]) for side, k in (("lexical", "baseline"), ("e5", "model"))
           for q in ("en", "ar") for d in ("en", "ar")},
    }


VISA = "reports/visa/basira.json"
# The pooled false-alert count of the shipped descriptor, full configuration, against the exact range the
# calibration promise implies (mizan.visa_evaluation.exchangeability).
VISA_EXCH = {
    "consistent": ("within the exact range the calibration promise implies", "ضمن المدى الدقيق الذي يقتضيه وعد المعايرة"),
    "more": ("above the exact range the calibration promise implies", "أعلى من المدى الدقيق الذي يقتضيه وعد المعايرة"),
    "fewer": ("below the exact range the calibration promise implies", "أدنى من المدى الدقيق الذي يقتضيه وعد المعايرة"),
}


def visa_facts(r):
    """The Real images block, read from reports/visa/basira.json: BASIRA's unchanged engine on VisA (CC BY 4.0) under
    the sealed protocol. The block's fixed wording is checked against the record; a statement that no longer holds
    stops the build."""
    if not (r["gate"]["passed"] and r["repeat_run"]["identical"] and r["quick"] is False):
        fail(f"{VISA}: the block publishes only a full run whose gate passed and whose repeat run was identical")
    if r["repeat_run"]["process"] != "a second Python process" or "note" in r["identity"]["dinov2"]:
        fail(f"{VISA}: the block says the run, with the pinned models, repeated identically in a second process")
    if not (r["seal_commit"] and r["protocol_digest"] == SEALED_DIGEST):
        fail(f"{VISA}: the block says the run followed the protocol sealed before any test image was scored")
    normals = sum(s["test_normal"] for s in r["splits"].values())
    anomalies = sum(s["test_anomaly"] for s in r["splits"].values())
    if any((p["false_alert"]["n"], p["detection"]["n"]) != (normals, anomalies) for rules in r["pooled"].values() for p in rules.values()):
        fail(f"{VISA}: the block says every scorer was scored on the same official test images")
    full = {s: rules["full"] for s, rules in r["pooled"].items()}
    if not all(p["detection"]["rate"] < 0.5 for p in full.values()):
        fail(f"{VISA}: the block says most defects pass at this false-alert level")
    # Each step on the same images: DINOv2-small on the engine's input against the descriptor, then at native input.
    paired = {c["comparison"]: c for c in r["paired"]}
    for name in ("dinov2-engine - descriptor", "dinov2-native - dinov2-engine"):
        c = paired[name]
        if c["at"] != "full, marginal":
            fail(f"{VISA}: the block states {name} at the full configuration, marginal rule")
        for measure in ("detection", "auroc", "false_alert"):
            lo, hi = c[measure]["ci95"]
            if c[measure]["reading"] != ("higher" if lo > 0 else "lower" if hi < 0 else "not resolved"):
                fail(f"{VISA}: {name} {measure} reads {c[measure]['reading']!r} for the interval {lo} to {hi}")
        if not (c["detection"]["ci95"][0] > 0 and c["auroc"]["ci95"][0] > 0):
            fail(f"{VISA}: the block says each step towards DINOv2 at native input catches more defects and ranks them better, a resolved difference")
        lo, hi = c["false_alert"]["ci95"]
        if not lo <= 0 <= hi:
            fail(f"{VISA}: the block says neither step's false-alert differences are resolved")
    e = r["exchangeability"]["descriptor"]["full"]["pooled"]
    lo, hi = e["range95"]
    if e["verdict"] not in VISA_EXCH or e["verdict"] != ("more" if e["observed"] > hi else "fewer" if e["observed"] < lo else "consistent"):
        fail(f"{VISA}: the exchangeability verdict {e['verdict']!r} disagrees with its range {lo} to {hi}")
    bank = r["settings"]["configurations"]["full"]

    def rate(prefix, p):
        return {prefix: percent(p["rate"]), prefix + "_lo": percent(p["ci95"][0]), prefix + "_hi": percent(p["ci95"][1])}

    def auroc(prefix, a):
        return {prefix: f"{a['mean']:.3f}", prefix + "_lo": f"{a['mean_ci95'][0]:.3f}", prefix + "_hi": f"{a['mean_ci95'][1]:.3f}"}
    return {
        "visa_classes": str(len(r["splits"])),
        "visa_test_normals": group(normals),
        "visa_test_anomalies": group(anomalies),
        "visa_alpha": f"{float(Fraction(r['settings']['alpha']) * 100):g}%",
        "visa_full_reference": str(bank["reference"]),
        "visa_full_calibration": str(bank["calibration"]),
        **rate("visa_desc_detect", full["descriptor"]["detection"]),
        **rate("visa_desc_fa", full["descriptor"]["false_alert"]),
        **rate("visa_native_detect", full["dinov2-native"]["detection"]),
        "visa_exch_en": VISA_EXCH[e["verdict"]][0],
        "visa_exch_ar": VISA_EXCH[e["verdict"]][1],
        **auroc("visa_auroc_desc", r["auroc"]["descriptor"]),
        **auroc("visa_auroc_native", r["auroc"]["dinov2-native"]),
    }


OPSD = "reports/opsd/rasid.json"
# The pooled comparison of the shipped risk-aware ridge plan with the seasonal-baseline plan, by its interval's sign.
OPSD_COMPARE = {"higher": ("costs more than", "أعلى كلفة من"), "lower": ("costs less than", "أقل كلفة من"),
                "not resolved": ("cannot be told apart from", "لا يتميز بفرق مؤكد عن")}
# A difference's status, by its interval's sign.
OPSD_STATUS = {True: ("a resolved difference", "وهو فرق مؤكد"), False: ("not resolved", "وهو فرق غير مؤكد")}


def opsd_facts(r):
    """The Real load block, read from reports/opsd/rasid.json: RASID's unchanged forecaster, planner and verifier on two
    real business sites (OPSD household package, CC BY 4.0) under the sealed protocol. Every phrase comes from an
    interval's sign; a record that is not the sealed, gated, repeated full run, or whose readings or day counts
    disagree with themselves, stops the build."""
    from mizan import opsd
    if not (r["gate"]["passed"] and (r.get("repeat_run") or {}).get("identical") and r["quick"] is False):
        fail(f"{OPSD}: the block publishes only a full run whose gate passed and whose repeat run was identical")
    if r["repeat_run"]["process"] != "a second Python process" or "note" in r["identity"]["chronos"]:
        fail(f"{OPSD}: the block says the run, with the pinned Chronos model, repeated identically in a second process")
    if not (r["seal_commit"] and r["protocol_digest"] == opsd.SEALED_DIGEST):
        fail(f"{OPSD}: the block says the run followed the protocol sealed before any site day was forecast")
    sites, pooled = r["sites"], r["pooled"]
    if set(sites) != {"industrial1", "industrial3"}:
        fail(f"{OPSD}: the block says two business sites, a warehouse and a research-institute building")
    for site, s in sites.items():
        if s["counts"]["target_days"] != len(s["rows"]) or sum(s["run_lengths"]) != len(s["rows"]):
            fail(f"{OPSD}: {site}'s planned days disagree with its rows")
    for c in pooled["paired"] + pooled["accuracy"] + [p for s in sites.values() for p in s["paired"] + s["accuracy"]]:
        lo, hi = c["ci95"]
        if c["reading"] != ("higher" if lo > 0 else "lower" if hi < 0 else "not resolved"):
            fail(f"{OPSD}: {c['a']} - {c['b']} reads {c['reading']!r} for the interval {lo} to {hi}")
    pair = {(c["a"], c["b"]): c for c in pooled["paired"]}
    acc = {(c["a"], c["b"]): c for c in pooled["accuracy"]}
    gap, naive_gap, cand = acc[("chronos_mae", "ridge_mae")], acc[("ridge_mae", "naive_mae")], pair[("candidate", "seasonal_naive")]
    plans = [pl for s in sites.values() for pl in s["plans"].values()]
    share = pooled["share"]

    def points(v):
        return signed(v * 100, 1)

    def interval(prefix, x, fmt):
        return {prefix: fmt(x["mean"]), prefix + "_lo": fmt(x["ci95"][0]), prefix + "_hi": fmt(x["ci95"][1])}
    return {
        "opsd_sites": str(len(sites)),
        "opsd_days": group(sum(s["counts"]["target_days"] for s in sites.values())),
        "opsd_days_wh": group(sites["industrial1"]["counts"]["target_days"]),
        "opsd_days_rb": group(sites["industrial3"]["counts"]["target_days"]),
        "opsd_err_chronos": percent(float(np.mean([s["forecast"]["chronos_mae_share_of_load"] for s in sites.values()]))),
        "opsd_err_ridge": percent(float(np.mean([s["forecast"]["ridge_mae_share_of_load"] for s in sites.values()]))),
        **interval("opsd_err_gap", gap, points),
        "opsd_err_phrase_en": OPSD_STATUS[gap["reading"] != "not resolved"][0],
        "opsd_err_phrase_ar": OPSD_STATUS[gap["reading"] != "not resolved"][1],
        "opsd_ridge_naive_en": {"lower": "resolved, with ridge lower", "higher": "resolved, with ridge higher",
                                "not resolved": "not resolved"}[naive_gap["reading"]],
        "opsd_ridge_naive_ar": {"lower": "مؤكد، وخطأ ridge أقل", "higher": "مؤكد، وخطأ ridge أعلى",
                                "not resolved": "غير مؤكد"}[naive_gap["reading"]],
        **interval("opsd_share_best", share["chronos_risk_neutral"], percent),
        **interval("opsd_share_cand", share["candidate"], percent),
        **interval("opsd_share_naive", share["seasonal_naive"], percent),
        **interval("opsd_cand_naive", cand, lambda v: points(v) + "%"),
        "opsd_cand_naive_en": OPSD_COMPARE[cand["reading"]][0],
        "opsd_cand_naive_ar": OPSD_COMPARE[cand["reading"]][1],
        "opsd_verified": group(sum(pl["verified_feasible"] for pl in plans)),
        "opsd_plans": group(sum(pl["kept_days"] + pl["rejected"] + pl["no_plan"] for pl in plans)),
    }


def takeaway_checks(visa, opsd):
    """The real-data band files one line per system under "What worked" and one under "What fell short"; a record that
    no longer supports where a line is filed stops the build."""
    e = visa["exchangeability"]["descriptor"]["full"]["pooled"]
    if e["verdict"] != "consistent":
        fail(f"{VISA}: the band files the false-alert rate under what worked; the exchangeability verdict is {e['verdict']!r}")
    acc = {(c["a"], c["b"]): c for c in opsd["pooled"]["accuracy"]}
    if acc[("chronos_mae", "ridge_mae")]["reading"] != "lower":
        fail(f"{OPSD}: the band files Chronos's lower forecast error under what worked; it no longer reads lower")
    plans = [pl for s in opsd["sites"].values() for pl in s["plans"].values()]
    if sum(pl["verified_feasible"] for pl in plans) != sum(pl["kept_days"] + pl["rejected"] + pl["no_plan"] for pl in plans):
        fail(f"{OPSD}: the band files the verified plans under what worked; not every plan was accepted")
    pair = {(c["a"], c["b"]): c for c in opsd["pooled"]["paired"]}
    share = opsd["pooled"]["share"]
    if pair[("candidate", "seasonal_naive")]["reading"] != "higher" or not share["candidate"]["mean"] < share["seasonal_naive"]["mean"]:
        fail(f"{OPSD}: the band files the shipped plan under what fell short; it no longer costs more than the seasonal-baseline plan")


# The real-data charts: (record key, English label, Arabic label), in the order they are drawn.
VISA_ROWS = [("descriptor", "Shipped descriptor", "الواصف المرفق"),
             ("dinov2-engine", "DINOv2-small, engine’s greyscale input", "DINOv2-small، دخل المحرّك الرمادي"),
             ("dinov2-native", "DINOv2-small, native colour input", "DINOv2-small، الدخل الأصلي الملوّن")]
ERROR_ROWS = [("ridge", "Shipped ridge forecaster", "متنبئ ridge المرفق"),
              ("seasonal_naive", "Seasonal baseline (last week’s load)", "خط أساسي موسمي (حمل الأسبوع الماضي)"),
              ("chronos", "Chronos-Bolt-tiny", "Chronos-Bolt-tiny")]
SHARE_ROWS = [("chronos_risk_neutral", "Chronos, without the risk weight", "Chronos دون وزن المخاطرة"),
              ("seasonal_naive", "Seasonal baseline", "الخط الأساسي الموسمي"),
              ("candidate", "Shipped plan (ridge, risk-aware)", "الخطة المرفقة (ridge مع وزن المخاطرة)")]


def chart_row(key, en, ar, value, ci=None, shipped=False):
    return {"key": key, "en": en, "ar": ar, "value": value, "lo": ci[0] if ci else None, "hi": ci[1] if ci else None,
            "shipped": shipped}


def chart_data():
    """The real-data charts, read from the VisA and OPSD records: each bar's value and 95% interval as fractions, which
    bar is the shipped component, and the axis, which ends at the first tenth that covers every interval."""
    visa, opsd = load(VISA), load(OPSD)
    pooled, sites, share = visa["pooled"], list(opsd["sites"].values()), opsd["pooled"]["share"]
    alpha = f"{float(Fraction(visa['settings']['alpha']) * 100):g}%"
    charts = {
        "visa_detect": ([chart_row(s, en, ar, pooled[s]["full"]["detection"]["rate"], pooled[s]["full"]["detection"]["ci95"],
                                   s == "descriptor") for s, en, ar in VISA_ROWS],
                        f"Defective images caught at a {alpha} false-alert target (higher is better)",
                        f'الصور المعيبة التي اكتُشفت عند هدف إنذارات كاذبة <bdi dir="ltr">{alpha}</bdi> (الأعلى أفضل)'),
        "opsd_error": ([chart_row(m, en, ar, float(np.mean([s["forecast"][f"{m}_mae_share_of_load"] for s in sites])),
                                  shipped=m == "ridge") for m, en, ar in ERROR_ROWS],
                       "Day-ahead load forecast error, as a share of mean load (lower is better)",
                       "خطأ تنبؤ الحمل لليوم التالي كنسبة من متوسط الحمل (الأقل أفضل)"),
        "opsd_share": ([chart_row(p, en, ar, share[p]["mean"], share[p]["ci95"], p == "candidate") for p, en, ar in SHARE_ROWS],
                       "Share of the battery’s achievable value captured (higher is better)",
                       "حصة القيمة الممكنة للبطارية التي تحققت (الأعلى أفضل)"),
    }
    out = {}
    for name, (rows, en, ar) in charts.items():
        top = max(r["hi"] if r["hi"] is not None else r["value"] for r in rows)
        out[name] = {"max": math.ceil(top * 10 - 1e-9) / 10, "rows": rows, "en": en, "ar": ar}
    return out


def chart_html(chart, label_en, label_ar):
    """One chart as plain HTML: bars sized with logical properties, so the chart mirrors in Arabic; values left to right."""
    top = chart["max"]

    def share(v):
        return f"{v / top * 100:.2f}%"
    rows = []
    for r in chart["rows"]:
        ci = "" if r["lo"] is None else \
            f'<span class="ci" style="inset-inline-start:{share(r["lo"])};inline-size:{share(r["hi"] - r["lo"])}"></span>'
        rows.append(f'<div class="row{" shipped" if r["shipped"] else ""}"><span class="name"><span data-l="en">{r["en"]}</span>'
                    f'<span data-l="ar">{r["ar"]}</span></span><span class="track"><span class="bar" style="inline-size:'
                    f'{share(r["value"])}"></span>{ci}</span><span class="val"><bdi dir="ltr">{percent(r["value"])}</bdi></span></div>')
    axis = f'<div class="axis" aria-hidden="true"><bdi dir="ltr">0%</bdi><bdi dir="ltr">{round(top * 100)}%</bdi></div>'
    return (f'<figure class="chart"><figcaption><span data-l="en">{label_en}</span><span data-l="ar">{label_ar}</span>'
            f'</figcaption><div class="rows">{"".join(rows)}</div>{axis}</figure>')


def recorded_tests(text):
    """The test counts the introduction states, from reports/application-tests.txt. It says that the main run passed,
    that every test it skipped is a Hugging Face loader test, that those passed in the optional environment, and that
    the same suite passed on Python 3.13; a record that does not show all of this stops the build."""
    ran = re.findall(r"^Ran (\d+) tests in [0-9.]+s$", text, re.M)
    ok = re.findall(r"^OK(?: \(skipped=(\d+)\))?$", text, re.M)
    if len(ran) != 1 or len(ok) != 1:
        fail("reports/application-tests.txt does not record exactly one passing run")
    total, skipped = int(ran[0]), int(ok[0] or 0)
    loader_skips = len(re.findall(r" \.\.\. skipped 'optional HF runtime'$", text, re.M))
    hf = re.search(r"^# \.venv-hf result: Ran (\d+) tests in [0-9.]+s: OK\b", text, re.M)
    if not skipped or loader_skips != skipped or not hf or int(hf.group(1)) != skipped:
        fail("reports/application-tests.txt: the introduction says every skipped test is a model-loader test that "
             "passed in the optional Hugging Face environment")
    py313 = re.search(r"^# Python 3\.13\.\d+ result\b.*: Ran (\d+) tests in [0-9.]+s: OK \(skipped=(\d+)\)$", text, re.M)
    if not py313 or (int(py313.group(1)), int(py313.group(2))) != (total, skipped):
        fail("reports/application-tests.txt: the introduction says the same tests pass on Python 3.13")
    return {"tests": str(total), "tests_run": str(total - skipped), "tests_skipped": str(skipped), "tests_hf": hf.group(1)}


def facts(packet):
    """Every figure the introduction states, read from reports/. Missing keys raise KeyError and stop the build."""
    sanad = load("reports/evaluation/sanad.json")
    suites = [sanad, sanad["grammar_2_extension"], sanad["grammar_3_tables"]]
    basira = load("reports/evaluation/basira.json")
    rasid = load("reports/evaluation/rasid.json")
    safety = load("reports/safety/safety.json")["summary"]
    tests = recorded_tests((ROOT / "reports/application-tests.txt").read_text(encoding="utf-8"))
    pairs = {(p["policy"], p["reference"]): p for p in rasid["paired_comparisons"]}
    premium = pairs[("candidate", "candidate_risk_neutral")]
    forecast = pairs[("candidate_risk_neutral", "seasonal_naive")]
    lo, hi = premium["mean_daily_difference_95ci"]
    if not lo > 0:
        fail("the risk premium interval no longer excludes zero; the introduction calls it resolved")
    lo, hi = forecast["mean_daily_difference_95ci"]
    if not lo < 0 < hi:
        fail("the forecast-value interval no longer includes zero; the introduction calls it not resolved")
    intervals = load(INTERVALS)
    check_derived(intervals)
    mae_gap = comparisons(intervals)["ridge_minus_seasonal_naive_load_mae"]
    if abs(mae_gap["mean_a"] - rasid["ridge_mae_kw"]) > 1e-9 or abs(mae_gap["mean_b"] - rasid["seasonal_naive_mae_kw"]) > 1e-9:
        fail(f"{INTERVALS}: the ridge and seasonal-naive errors are not those of reports/evaluation/rasid.json")
    passed, total = (int(x) for x in safety["rasid_invalid_mutations_rejected"].split("/"))
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    visa_splits = load(VISA)["splits"].values()
    takeaway_checks(load(VISA), load(OPSD))
    return {
        "release": ".".join(version.split(".")[:2]),
        "real_images": group(sum(s["test_normal"] + s["test_anomaly"] for s in visa_splits)),
        "receipts": str(len(packet["run"]["receipts"])),
        "sanad_false": str(sum(s["false_meets"] for s in suites)),
        "sanad_cases": str(sum(s["fixture_rows"] for s in suites)),
        "sim_steps": group(safety["simulation_steps"]),
        "sim_viol": str(safety["simulation_violations"]),
        "sim_mut": safety["simulation_mutants_caught"],
        "rasid_rejected": group(passed),
        "rasid_invalid": group(total),
        **tests,
        "basira_far": percent(basira["calibration_study"]["shipped_calibration"]["long_run_false_alert_estimate"]),
        "pac_min": str(basira["calibration_study"]["minimum_m_for_pac"]),
        "mae_ridge": f"{rasid['ridge_mae_kw']:.3f}",
        "mae_naive": f"{rasid['seasonal_naive_mae_kw']:.3f}",
        **interval_keys("mae_gap", mae_gap),
        "rasid_days": str(rasid["target_days"]),
        "premium": signed(premium["total_difference"]),
        "forecast_value": signed(forecast["total_difference"]),
        **hf_facts(*(load(f"reports/hf/{k}.json") for k in ("basira", "rasid", "sanad")), intervals),
        **visa_facts(load(VISA)),
        **opsd_facts(load(OPSD)),
    }


def verification_code():
    text = TEMPLATE.read_text(encoding="utf-8")
    match = re.search(r"/\*VERIFY:BEGIN\*/(.*?)/\*VERIFY:END\*/", text, re.S)
    if not match:
        fail("mizan/web/template.html has no VERIFY block")
    return match.group(1)


def landing_html(packet, figures, charts=None):
    page = LANDING.read_text(encoding="utf-8")
    page = page.replace("%%FONT_WOFF2%%", base64.b64encode(FONT.read_bytes()).decode())
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: html.escape(figures[m.group(1)]), page)
    page = page.replace("/*%%VERIFY%%*/", verification_code())
    if charts is None and "<!--chart:" in page:
        charts = chart_data()

    def chart(m):
        if m.group(1) not in (charts or {}):
            fail(f"site/landing.html names an unknown chart {m.group(1)!r}")
        c = charts[m.group(1)]
        return chart_html(c, c["en"], c["ar"])
    page = re.sub(r"<!--chart:(\w+)-->", chart, page)
    if "{{" in page or "%%VERIFY%%" in page or "%%FONT" in page:
        fail("site/landing.html has an unfilled placeholder")
    # Same encoding as mizan.demos.exhibit_html, so the embedded packet is identical to the exhibit's.
    encoded = json.dumps(packet, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    encoded = encoded.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    if page.count("%%DEMO_DATA%%") != 1:
        fail("site/landing.html must embed the signed packet exactly once")
    return page.replace("%%DEMO_DATA%%", encoded), encoded


def check_external(name, text):
    for rule in EXTERNAL:
        hit = rule.search(text)
        if hit:
            fail(f"{name} loads from another origin: {hit.group(0)[:80]}")


def build(out, expected_key=PINNED_KEY):
    packet, verified = check_sources(expected_key)
    figures = facts(packet)
    landing, encoded = landing_html(packet, figures)
    if encoded not in (ROOT / COPIED["exhibit/index.html"]).read_text(encoding="utf-8"):
        fail("the introduction does not embed the same signed packet as the exhibit")
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    check_external("site/landing.html", landing)
    (out / "index.html").write_text(landing, encoding="utf-8")
    print(f"{'index.html':20} <- site/landing.html (generated)  sha256 {hashlib.sha256(landing.encode()).hexdigest()[:16]}")
    for target, source in COPIED.items():
        data = (ROOT / source).read_bytes()
        if target.endswith(".html"):
            check_external(source, data.decode("utf-8"))
        dest = out / target
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        print(f"{target:20} <- {source}  sha256 {hashlib.sha256(data).hexdigest()[:16]}")
    (out / ".nojekyll").write_text("")
    print("figures: " + ", ".join(f"{k}={v}" for k, v in figures.items()))
    print(f"{verified} signed results verified against key {packet['run']['key_fingerprint']}; site written to {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=ROOT / "_site")
    parser.add_argument("--expected-key", default=PINNED_KEY,
                        help="SHA-256 fingerprint of the publisher key (default: the pinned exhibit key)")
    args = parser.parse_args()
    build(args.out, args.expected_key)
