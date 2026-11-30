"""The introduction page (scripts/build_site.py): every figure is read from reports/, and the wording it fills is guarded."""
import copy
import json
import re
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from mizan.core.contract import strict_load
from scripts import build_hf_space, build_site

ROOT = Path(__file__).resolve().parents[1]
HF = {k: json.loads((ROOT / f"reports/hf/{k}.json").read_bytes()) for k in ("basira", "rasid", "sanad")}
INTERVALS = json.loads((ROOT / "reports/hf/rasid_intervals.json").read_bytes())


def hf_facts(basira=None, rasid=None, sanad=None, intervals=None):
    return build_site.hf_facts(basira or HF["basira"], rasid or HF["rasid"], sanad or HF["sanad"], intervals or INTERVALS)


def with_derived(name, **fields):
    """The derived intervals with one comparison changed."""
    intervals = copy.deepcopy(INTERVALS)
    for c in intervals["comparisons"]:
        if c["comparison"] == name:
            c.update(fields)
    return intervals


def with_interval(lo, hi):
    rasid = copy.deepcopy(HF["rasid"])
    for p in rasid["model"]["paired_comparisons"]:
        if (p["policy"], p["reference"]) == ("chronos_risk_neutral", "candidate_risk_neutral"):
            p["mean_daily_difference_95ci"] = [lo, hi]
    return rasid


class FoundationModelFactsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = strict_load((ROOT / "reports/demo/demo_results.json").read_bytes())
        cls.figures = build_site.facts(cls.packet)

    def test_facts_read_each_model_next_to_the_current_component(self):
        expected = {  # the stored values in reports/hf/, as the report page rounds them
            "hf_basira_false": "1", "hf_basira_false_base": "8", "hf_basira_intact": "40",
            "hf_basira_detected": "40", "hf_basira_defects": "40", "hf_basira_m": "24", "hf_basira_draws": "400",
            "hf_rasid_mae": "2.572", "hf_rasid_mae_ridge": "2.794", "hf_rasid_days": "60",
            # Accuracy differences, each with its paired interval from reports/hf/rasid_intervals.json
            "hf_rasid_mae_gap": "−0.221", "hf_rasid_mae_gap_lo": "−0.698", "hf_rasid_mae_gap_hi": "+0.118",
            "hf_rasid_mae_gap_phrase_en": "not resolved", "hf_rasid_mae_gap_phrase_ar": "غير مؤكد",
            "hf_rasid_cov": "65.1%", "hf_rasid_cov_ridge": "74.7%",
            "mae_gap": "−0.274", "mae_gap_lo": "−0.559", "mae_gap_hi": "+0.056",
            "mae_gap_phrase_en": "not resolved", "mae_gap_phrase_ar": "غير مؤكد", "rasid_days": "60",
            # SANAD recall@1 by (query label, datasheet language)
            "hf_sanad_e5_r1_en_en": "85.8%", "hf_sanad_lexical_r1_en_en": "100.0%",
            "hf_sanad_e5_r1_ar_ar": "77.5%", "hf_sanad_lexical_r1_ar_ar": "94.0%",
            "hf_sanad_e5_r1_en_ar": "69.9%", "hf_sanad_lexical_r1_en_ar": "23.7%",
            "hf_sanad_e5_r1_ar_en": "67.4%", "hf_sanad_lexical_r1_ar_en": "25.1%",
            "hf_rasid_value": "−0.135", "hf_rasid_lo": "−0.507", "hf_rasid_hi": "+0.154",
            "hf_rasid_phrase_en": "not resolved", "hf_rasid_phrase_ar": "غير مؤكد",
            "hf_rasid_weighted": "+1.060", "hf_rasid_weighted_lo": "+0.328", "hf_rasid_weighted_hi": "+1.641",
            "hf_sanad_lexical_r1": "96.9%", "hf_sanad_e5_r1": "80.5%",
            "hf_sanad_lexical_r1_en": "61.1%", "hf_sanad_e5_r1_en": "77.7%",
            "hf_sanad_lexical_r1_ar": "60.2%", "hf_sanad_e5_r1_ar": "72.5%",
        }
        self.assertEqual({k: self.figures.get(k) for k in expected}, expected)
        self.assertEqual(hf_facts(), {k: v for k, v in self.figures.items() if k.startswith("hf_")})
        # Study rows are paired by calibration size, not by position.
        basira = copy.deepcopy(HF["basira"])
        basira["model"]["calibration_study"]["rows"].reverse()
        self.assertEqual(hf_facts(basira=basira), hf_facts())

    def test_test_counts_are_read_from_the_record_and_fail_closed(self):
        record = (ROOT / "reports/application-tests.txt").read_text(encoding="utf-8")
        counts = build_site.recorded_tests(record)
        self.assertEqual({k: v for k, v in self.figures.items() if k.startswith("tests")}, counts)
        total, skipped = int(re.search(r"^Ran (\d+) tests", record, re.M).group(1)), int(re.search(r"^OK \(skipped=(\d+)\)$", record, re.M).group(1))
        self.assertEqual(counts, {"tests": str(total), "tests_run": str(total - skipped), "tests_skipped": str(skipped), "tests_hf": str(skipped)})
        hf_line = re.search(r"^# \.venv-hf result: .*$", record, re.M).group(0)
        py313_line = re.search(r"^# Python 3\.13\.\d+ result.*$", record, re.M).group(0)
        broken = {  # each record the introduction's sentence would misdescribe
            "the main run failed": record.replace(f"\nOK (skipped={skipped})\n", f"\nFAILED (failures=1, skipped={skipped})\n"),
            "a skip that is not a model-loader test": record.replace(" ... skipped 'optional HF runtime'", " ... skipped 'FastAPI missing'", 1),
            "the skipped tests were not run elsewhere": record.replace(hf_line + "\n", ""),
            "fewer tests passed in the HF environment than were skipped": record.replace(hf_line, hf_line.replace(f"Ran {skipped} tests", f"Ran {skipped - 1} tests")),
            "the HF environment run failed": record.replace(hf_line, hf_line.replace(": OK", ": FAILED")),
            "no Python 3.13 run": record.replace(py313_line + "\n", ""),
            "a different suite on Python 3.13": record.replace(py313_line, py313_line.replace(f"Ran {total} tests", f"Ran {total - 1} tests")),
        }
        for name, text in broken.items():
            with self.subTest(name), self.assertRaises(SystemExit):
                self.assertNotEqual(text, record)
                build_site.recorded_tests(text)

    def test_rasid_phrase_follows_the_sign_of_the_interval(self):
        for (lo, hi), en, ar in [((-0.5, 0.2), "not resolved", "غير مؤكد"), ((0.1, 0.4), "resolved", "مؤكد"),
                                 ((-0.4, -0.1), "resolved", "مؤكد"), ((0.0, 0.3), "not resolved", "غير مؤكد")]:
            with self.subTest(interval=(lo, hi)):
                f = hf_facts(rasid=with_interval(lo, hi))
                self.assertEqual((f["hf_rasid_phrase_en"], f["hf_rasid_phrase_ar"]), (en, ar))
                self.assertEqual((f["hf_rasid_lo"], f["hf_rasid_hi"]), (("+" if lo >= 0 else "−") + f"{abs(lo):.3f}", ("+" if hi >= 0 else "−") + f"{abs(hi):.3f}"))

    def test_accuracy_phrases_follow_the_sign_of_the_derived_interval(self):
        for (lo, hi), en, ar in [((-0.7, 0.1), "not resolved", "غير مؤكد"), ((-0.7, -0.1), "resolved", "مؤكد"),
                                 ((0.1, 0.4), "resolved", "مؤكد"), ((-0.3, 0.0), "not resolved", "غير مؤكد")]:
            with self.subTest(interval=(lo, hi)):
                f = hf_facts(intervals=with_derived("chronos_minus_ridge_load_mae", interval_95=[lo, hi], resolved=lo > 0 or hi < 0))
                self.assertEqual((f["hf_rasid_mae_gap_phrase_en"], f["hf_rasid_mae_gap_phrase_ar"]), (en, ar))
                self.assertEqual((f["hf_rasid_mae_gap_lo"], f["hf_rasid_mae_gap_hi"]), (build_site.signed(lo, 3), build_site.signed(hi, 3)))
        # A derived file whose "resolved" flag disagrees with its own interval is refused.
        with self.assertRaisesRegex(SystemExit, "resolved=True"):
            hf_facts(intervals=with_derived("chronos_minus_ridge_load_mae", resolved=True))

    def test_derived_intervals_must_come_from_the_evidence_as_it_is(self):
        build_site.check_derived(INTERVALS)   # the committed file
        stale = copy.deepcopy(INTERVALS)
        stale["source"]["files"]["reports/hf/rasid.json"] = "0" * 64
        with self.assertRaisesRegex(SystemExit, "derive_hf_intervals"):
            build_site.check_derived(stale)

    def test_the_3_0_error_interval_must_be_that_of_the_shipped_errors(self):
        real = build_site.load

        def load(path):  # the derived ridge and seasonal-naive errors no longer match reports/evaluation/rasid.json
            data = real(path)
            if path == build_site.INTERVALS:
                for c in data["comparisons"]:
                    if c["comparison"] == "ridge_minus_seasonal_naive_load_mae":
                        c["mean_a"] += 0.01
            return data
        with mock.patch.object(build_site, "load", load), mock.patch.object(build_site, "check_derived", lambda intervals: None), \
                self.assertRaisesRegex(SystemExit, "ridge and seasonal-naive errors"):
            build_site.facts(self.packet)

    def test_wording_that_no_longer_matches_the_evidence_stops_the_build(self):
        def change(kind, path, value):
            data = copy.deepcopy(HF[kind])
            node = data
            for key in path[:-1]:
                node = node[key]
            node[path[-1]] = value
            return {kind: data}
        cases = {  # each change must trip its own guard
            "E5 no longer ahead with the English label": (change("sanad", ["model", "metrics", "en", "all", "recall_at_1"], 0.5), "SANAD"),
            "E5 no longer behind with the bilingual query": (change("sanad", ["model", "metrics", "bilingual", "all", "recall_at_1"], 0.99), "SANAD"),
            "study means further apart than the stated precision": (change("basira", ["model", "calibration_study", "rows", 1, "marginal_mean_false_alert"], 0.045), "roughly equal"),
            "the two sides no longer detect the same defects": (change("basira", ["model", "frozen_test", "detected"], 39), "same defects"),
            "the two sides no longer have the same intact count": (change("basira", ["model", "frozen_test", "rows", 0, "condition"],
                                                                        "defect" if HF["basira"]["model"]["frozen_test"]["rows"][0]["condition"] == "intact" else "intact"), "same frozen items"),
            # RASID accuracy: stated only with the derived intervals, which must belong to this rasid.json.
            "a rasid.json the intervals were not derived from (MAE)": (change("rasid", ["model", "forecast", "chronos_mae_kw"], 2.9), "not derived from this"),
            "a rasid.json the intervals were not derived from (CRPS)": (change("rasid", ["model", "forecast", "chronos_truncated_crps"], 1.2), "not derived from this"),
            "a rasid.json the intervals were not derived from (coverage)": (change("rasid", ["baseline", "forecast", "ridge_coverage_80_load"], 0.8), "not derived from this"),
            "pinball difference now resolved": ({"intervals": with_derived("chronos_minus_ridge_mean_pinball", interval_95=[0.01, 0.13], resolved=True)}, "pinball-loss and CRPS"),
            "CRPS difference now resolved": ({"intervals": with_derived("chronos_minus_ridge_truncated_crps", interval_95=[-0.3, -0.01], resolved=True)}, "pinball-loss and CRPS"),
            "coverage difference no longer resolved": ({"intervals": with_derived("chronos_minus_ridge_coverage_80_load", interval_95=[-0.16, 0.01], resolved=False)}, "fewer hours|less often"),
            "coverage now resolved higher": ({"intervals": with_derived("chronos_minus_ridge_coverage_80_load", interval_95=[0.01, 0.1], resolved=True)}, "fewer hours|less often"),
            "risk-weighted Chronos plan no longer resolved costlier": (change("rasid", ["model", "paired_comparisons", 2, "mean_daily_difference_95ci"], [-0.1, 1.6]), "risk-weighted"),
            # SANAD by datasheet language: behind in the query's own language, ahead only across languages.
            "E5 no longer behind on English datasheets with the English label": (change("sanad", ["model", "metrics", "en", "en", "recall_at_1"], 1.0), "own language"),
            "E5 no longer behind on Arabic datasheets with the Arabic label": (change("sanad", ["model", "metrics", "ar", "ar", "recall_at_1"], 0.95), "own language"),
            "E5 no longer ahead with the English label on Arabic datasheets": (change("sanad", ["model", "metrics", "en", "ar", "recall_at_1"], 0.2), "other language"),
            "E5 no longer ahead with the Arabic label on English datasheets": (change("sanad", ["model", "metrics", "ar", "en", "recall_at_1"], 0.25), "other language"),
            "a gate that did not pass": (change("rasid", ["gate", "passed"], False), "rasid.json: .*gate passed"),
            "a repeat run that was not identical": (change("sanad", ["repeat_run", "identical"], False), "sanad.json: .*repeat run was identical"),
            "a study scope without its stated precision": (change("basira", ["baseline", "calibration_study", "scope"], "Generated rings only."), "precision"),
            "study sizes that no longer match": (change("basira", ["model", "calibration_study", "rows", 2, "m"], 200), "calibration sizes"),
        }
        for name, (changed, message) in cases.items():
            with self.subTest(name), self.assertRaisesRegex(SystemExit, message):
                hf_facts(**changed)

    def test_landing_shows_the_block_with_both_sides_in_both_languages(self):
        page, _ = build_site.landing_html(self.packet, self.figures)
        block = re.search(r'<div class="models" id="models">(.*?)<!-- /models -->', page, re.S)
        self.assertIsNotNone(block, "the Foundation models block is missing")
        for lang, heading in [("en", "Foundation models, measured honestly"), ("ar", "نماذج تأسيسية، قيست بأمانة")]:
            spans = "".join(re.findall(rf'<span data-l="{lang}">(.*?)</span>', block.group(1), re.S))
            with self.subTest(lang=lang):
                self.assertIn(heading, spans)
                # Every model figure stands next to its current-component counterpart, in each language.
                for model, current in [("hf_basira_false", "hf_basira_false_base"), ("hf_rasid_mae", "hf_rasid_mae_ridge"),
                                       ("hf_sanad_e5_r1", "hf_sanad_lexical_r1"), ("hf_sanad_e5_r1_en", "hf_sanad_lexical_r1_en"),
                                       ("hf_sanad_e5_r1_ar", "hf_sanad_lexical_r1_ar")]:
                    figures = block.group(1) if model in ("hf_basira_false", "hf_rasid_mae", "hf_sanad_e5_r1") else spans
                    self.assertIn(self.figures[model], figures, model)
                    self.assertIn(self.figures[current], figures, current)
                for key in ("hf_rasid_value", "hf_rasid_lo", "hf_rasid_hi", f"hf_rasid_phrase_{lang}",
                            "hf_rasid_weighted", "hf_rasid_weighted_lo", "hf_rasid_weighted_hi",
                            # every accuracy difference stands with its interval and its phrase
                            "hf_rasid_mae_gap", "hf_rasid_mae_gap_lo", "hf_rasid_mae_gap_hi", f"hf_rasid_mae_gap_phrase_{lang}",
                            "hf_rasid_cov", "hf_rasid_cov_ridge"):
                    self.assertIn(self.figures[key], spans, key)
                # SANAD: the one-label gain is shown by datasheet language, with both sides of each pair.
                for q, d in (("en", "en"), ("ar", "ar"), ("en", "ar"), ("ar", "en")):
                    for side in ("e5", "lexical"):
                        self.assertIn(self.figures[f"hf_sanad_{side}_r1_{q}_{d}"], spans, (side, q, d))
                self.assertNotRegex(spans, r"more accurate|score worse|better forecast|built on them")
        self.assertIn('href="report/models.html"', block.group(1))
        self.assertNotIn("#hf-section", page, "the Hugging Face comparison moved to its own page")
        models = (ROOT / "reports/evaluation/models.html").read_text(encoding="utf-8")
        self.assertIn('<section id="hf-section"', models, "the link's target exists on the models page")
        self.assertIn("report/models.html", build_site.COPIED, "the site serves the models page where the link points")

    def test_the_3_0_forecast_line_states_its_interval(self):
        page, _ = build_site.landing_html(self.packet, self.figures)
        case = re.search(r'<div class="case"><h4>RASID</h4>(.*?)</div>', page, re.S).group(1)
        for lang in ("en", "ar"):
            spans = "".join(re.findall(rf'<span data-l="{lang}">(.*?)</span>', case, re.S))
            with self.subTest(lang=lang):
                for key in ("mae_ridge", "mae_naive", "mae_gap", "mae_gap_lo", "mae_gap_hi", f"mae_gap_phrase_{lang}", "rasid_days"):
                    self.assertIn(self.figures[key], spans, key)
        self.assertNotIn("A better forecast", case)
        self.assertNotIn("تنبؤ أدق", case)

    def test_landing_states_the_test_counts_and_keeps_arabic_figures_left_to_right(self):
        page, _ = build_site.landing_html(self.packet, self.figures)
        row = re.search(r"<li>((?:(?!</li>).)*application-tests\.txt</a></li>)", page, re.S).group(1)
        for lang in ("en", "ar"):
            spans = "".join(re.findall(rf'<span data-l="{lang}">(.*?)</span>', row, re.S))
            with self.subTest(lang=lang):
                self.assertIn(self.figures["tests_run"], spans)
                self.assertIn(self.figures["tests_hf"], spans)
        # In Arabic prose a signed figure or a percentage sits in a left-to-right isolate, so its sign stays left of
        # the digits and its % on the right, wherever the line breaks.
        arabic = "".join(re.findall(r'<span data-l="ar">(.*?)</span>', page, re.S))
        loose = re.sub(r'<bdi dir="ltr">[^<]*</bdi>', "", arabic)
        self.assertEqual(re.findall(r"[+−]\d[\d.,]*|\d[\d.,]*%", loose), [])
        self.assertIn('<bdi dir="ltr">', arabic)


VISA = json.loads((ROOT / "reports/visa/basira.json").read_bytes())


def visa_changed(*edits):
    """The VisA record with each (path, value) edit applied; a path step may be a paired comparison's name."""
    record = copy.deepcopy(VISA)
    for path, value in edits:
        node = record
        for key in path[:-1]:
            node = next(c for c in node if c["comparison"] == key) if isinstance(node, list) else node[key]
        node[path[-1]] = value
    return record


class RealImageFactsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = strict_load((ROOT / "reports/demo/demo_results.json").read_bytes())
        cls.figures = build_site.facts(cls.packet)

    def test_facts_read_the_real_image_evaluation(self):
        expected = {  # the stored values in reports/visa/basira.json, as the results page rounds them
            "visa_classes": "12", "visa_test_normals": "962", "visa_test_anomalies": "1,200",
            "visa_alpha": "5%", "visa_full_reference": "30", "visa_full_calibration": "100",
            "visa_desc_detect": "26.8%", "visa_desc_detect_lo": "24.3%", "visa_desc_detect_hi": "29.4%",
            "visa_desc_fa": "5.6%", "visa_desc_fa_lo": "4.2%", "visa_desc_fa_hi": "7.3%",
            "visa_native_detect": "38.6%", "visa_native_detect_lo": "35.8%", "visa_native_detect_hi": "41.4%",
            "visa_exch_en": "within the exact range the calibration promise implies",
            "visa_exch_ar": "ضمن المدى الدقيق الذي يقتضيه وعد المعايرة",
            "visa_auroc_desc": "0.717", "visa_auroc_desc_lo": "0.696", "visa_auroc_desc_hi": "0.736",
            "visa_auroc_native": "0.831", "visa_auroc_native_lo": "0.814", "visa_auroc_native_hi": "0.847",
            # what MIZAN ships: the descriptor with the shipped bank sizes
            "visa_shipped_reference": "10", "visa_shipped_calibration": "24",
            "visa_shipped_detect": "20.7%", "visa_shipped_detect_lo": "18.4%", "visa_shipped_detect_hi": "23.1%",
            # the exact check on each bank: false alerts, and the counts that read consistent
            "visa_shipped_fa": "4.3%", "visa_shipped_fa_count": "41", "visa_shipped_fa_min": "17", "visa_shipped_fa_max": "66",
            "visa_full_fa_count": "54", "visa_full_fa_min": "31", "visa_full_fa_max": "67",
        }
        self.assertEqual({k: v for k, v in self.figures.items() if k.startswith("visa_")}, expected)
        # The same figures, computed here from the record itself.
        full = {s: VISA["pooled"][s]["full"] for s in ("descriptor", "dinov2-native")}
        computed = {
            "visa_classes": str(len(VISA["splits"])),
            "visa_test_normals": build_site.group(sum(s["test_normal"] for s in VISA["splits"].values())),
            "visa_test_anomalies": build_site.group(sum(s["test_anomaly"] for s in VISA["splits"].values())),
            **{f"visa_{k}_{m}{suffix}": build_site.percent(v) for k, s, m in (("desc", "descriptor", "detect"), ("desc", "descriptor", "fa"),
                                                                             ("native", "dinov2-native", "detect"))
               for suffix, v in zip(("", "_lo", "_hi"), (lambda p: (p["rate"], *p["ci95"]))(full[s]["detection" if m == "detect" else "false_alert"]))},
            **{f"visa_auroc_{k}{suffix}": f"{v:.3f}" for k, s in (("desc", "descriptor"), ("native", "dinov2-native"))
               for suffix, v in zip(("", "_lo", "_hi"), (VISA["auroc"][s]["mean"], *VISA["auroc"][s]["mean_ci95"]))},
        }
        self.assertEqual({k: self.figures[k] for k in computed}, computed)

    def test_exchangeability_phrase_follows_the_verdict(self):
        path = ["exchangeability", "descriptor", "full", "pooled"]
        lo, hi = VISA["exchangeability"]["descriptor"]["full"]["pooled"]["range95"]
        for observed, verdict, en in [(hi + 1, "more", "above"), (lo - 1, "fewer", "below"), (lo, "consistent", "within")]:
            with self.subTest(verdict=verdict):
                f = build_site.visa_facts(visa_changed((path + ["observed"], observed), (path + ["verdict"], verdict),
                                                       (["pooled", "descriptor", "full", "false_alert", "x"], observed)))
                self.assertTrue(f["visa_exch_en"].startswith(en), f["visa_exch_en"])
                self.assertNotEqual(f["visa_exch_ar"], "")
        with self.assertRaisesRegex(SystemExit, "verdict"):  # a verdict that disagrees with its own range
            build_site.visa_facts(visa_changed((path + ["observed"], hi + 1)))
        for bank in ("as_shipped", "full"):  # a checked count that is not the bank's own false-alert count
            with self.subTest(bank=bank), self.assertRaisesRegex(SystemExit, f"{bank} bank's exchangeability check"):
                build_site.visa_facts(visa_changed((["pooled", "descriptor", bank, "false_alert", "x"], 40)))

    def test_wording_that_no_longer_matches_the_record_stops_the_build(self):
        engine, native = "dinov2-engine - descriptor", "dinov2-native - dinov2-engine"
        cases = {  # each change must trip its own guard
            "a gate that did not pass": (visa_changed((["gate", "passed"], False)), "gate passed"),
            "a repeat run that was not identical": (visa_changed((["repeat_run", "identical"], False)), "repeat run was identical"),
            "a repeat run in the same process": (visa_changed((["repeat_run", "process"], "the same process (injected scorers)")), "second process"),
            "stand-in scorers": (visa_changed((["identity", "dinov2", "note"], "injected scorers")), "second process"),
            "a quick run": (visa_changed((["quick"], True)), "full run"),
            "another protocol": (visa_changed((["protocol_digest"], "0" * 64)), "sealed"),
            "no seal commit": (visa_changed((["seal_commit"], None)), "sealed"),
            "a scorer scored on other images": (visa_changed((["pooled", "dinov2-engine", "full", "false_alert", "n"], 961)), "same official test images"),
            "most defects caught": (visa_changed((["pooled", "dinov2-native", "full", "detection", "rate"], 0.5)), "most defects pass"),
            "a detection step no longer resolved": (visa_changed(
                (["paired", engine, "detection", "ci95"], [-0.01, 0.12]), (["paired", engine, "detection", "reading"], "not resolved")), "catches more"),
            "an AUROC step no longer resolved": (visa_changed(
                (["paired", native, "auroc", "ci95"], [-0.001, 0.04]), (["paired", native, "auroc", "reading"], "not resolved")), "catches more"),
            "a reading that disagrees with its interval": (visa_changed((["paired", native, "detection", "ci95"], [-0.001, 0.04])), "reads 'higher'"),
            "a false-alert step now resolved": (visa_changed(
                (["paired", engine, "false_alert", "ci95"], [0.001, 0.02]), (["paired", engine, "false_alert", "reading"], "higher")), "false-alert differences"),
            "a comparison at another setting": (visa_changed((["paired", engine, "at"], "as_shipped, marginal")), "full configuration"),
            "an unknown verdict": (visa_changed((["exchangeability", "descriptor", "full", "pooled", "verdict"], "odd")), "verdict"),
        }
        for name, (record, message) in cases.items():
            with self.subTest(name), self.assertRaisesRegex(SystemExit, message):
                build_site.visa_facts(record)

    def test_landing_shows_the_real_image_block_in_both_languages(self):
        page, _ = build_site.landing_html(self.packet, self.figures)
        block = re.search(r'<div class="models" id="visa">(.*?)<!-- /visa -->', page, re.S)
        self.assertIsNotNone(block, "the Real images block is missing")
        keys = [k for k in self.figures if k.startswith("visa_") and not k.startswith("visa_exch_")]
        for lang, heading in [("en", "Real images: BASIRA on VisA"), ("ar", "صور حقيقية: بصيرة على VisA")]:
            spans = "".join(re.findall(rf'<span data-l="{lang}">(.*?)</span>', block.group(1), re.S))
            with self.subTest(lang=lang):
                self.assertIn(heading, spans)
                for key in keys + [f"visa_exch_{lang}"]:
                    self.assertIn(self.figures[key], block.group(1) if key.endswith(("_detect", "_auroc_desc", "_auroc_native", "_fa")) else spans, key)
                self.assertIn("Zou et al., 2022", spans)
                self.assertIn("CC BY 4.0", spans)
                # The pooled false-alert interval is labelled as describing these fitted thresholds only (the spec).
                self.assertIn({"en": "fitted thresholds only", "ar": "العتبات المعايَرة هذه فقط"}[lang], spans)
                self.assertNotRegex(spans, r"promise held|وعد الإنذار الكاذب صمد")
        self.assertIn('href="report/visa/"', block.group(1))
        for path in ("report/visa/index.html", "report/visa/classes.html"):
            self.assertIn(path, build_site.COPIED, "the site serves the results pages where the link points")
        # The page no longer says that all its data is generated.
        self.assertNotRegex(page, r"All data is generated\.|كل البيانات مولّدة،? ولا شيء")
        limits = re.search(r'<section class="band" id="limits">(.*?)</section>', page, re.S).group(1)
        self.assertIn("VisA", limits)


OPSD = json.loads((ROOT / "reports/opsd/rasid.json").read_bytes())
FORBIDDEN = ("euro", "EUR", "€", "saving", "money")


def opsd_changed(*edits):
    """The OPSD record with each (path, value) edit applied."""
    record = copy.deepcopy(OPSD)
    for path, value in edits:
        node = record
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
    return record


class RealLoadFactsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = strict_load((ROOT / "reports/demo/demo_results.json").read_bytes())
        cls.figures = build_site.facts(cls.packet)

    def test_facts_read_the_real_load_evaluation(self):
        f = build_site.opsd_facts(OPSD)
        self.assertEqual({k: v for k, v in self.figures.items() if k.startswith("opsd_")}, f)
        s, p = OPSD["sites"], OPSD["pooled"]
        accuracy = {a["a"]: a for a in p["accuracy"]}
        computed = {
            "opsd_sites": str(len(s)),
            "opsd_days": build_site.group(sum(x["counts"]["target_days"] for x in s.values())),
            "opsd_days_wh": build_site.group(s["industrial1"]["counts"]["target_days"]),
            "opsd_days_rb": build_site.group(s["industrial3"]["counts"]["target_days"]),
            "opsd_err_chronos": build_site.percent(np.mean([x["forecast"]["chronos_mae_share_of_load"] for x in s.values()])),
            "opsd_err_ridge": build_site.percent(np.mean([x["forecast"]["ridge_mae_share_of_load"] for x in s.values()])),
            "opsd_share_best": build_site.percent(p["share"]["chronos_risk_neutral"]["mean"]),
            "opsd_share_cand": build_site.percent(p["share"]["candidate"]["mean"]),
            "opsd_share_naive": build_site.percent(p["share"]["seasonal_naive"]["mean"]),
            "opsd_verified": build_site.group(sum(pl["verified_feasible"] for x in s.values() for pl in x["plans"].values())),
            "opsd_shipped_verified": build_site.group(sum(x["plans"]["candidate"]["verified_feasible"] for x in s.values())),
            "opsd_policies": str(len(s["industrial1"]["plans"])),
            "opsd_dropped": str(sum(len({d["date"] for d in x["counts"]["planning_refused"]}) for x in s.values())),
            "opsd_plans": build_site.group(sum(pl["kept_days"] + pl["rejected"] + pl["no_plan"] for x in s.values() for pl in x["plans"].values())),
        }
        self.assertEqual({k: f[k] for k in computed}, computed)
        gap = next(a for a in p["accuracy"] if (a["a"], a["b"]) == ("chronos_mae", "ridge_mae"))
        self.assertEqual((f["opsd_err_gap"], f["opsd_err_gap_lo"], f["opsd_err_gap_hi"]),
                         tuple(build_site.signed(v * 100, 1) for v in (gap["mean"], *gap["ci95"])))
        naive = next(a for a in p["accuracy"] if (a["a"], a["b"]) == ("ridge_mae", "naive_mae"))
        self.assertEqual((f["opsd_naive_gap"], f["opsd_naive_gap_lo"], f["opsd_naive_gap_hi"]),
                         tuple(build_site.signed(v * 100, 1) for v in (naive["mean"], *naive["ci95"])))
        cand = next(c for c in p["paired"] if (c["a"], c["b"]) == ("candidate", "seasonal_naive"))
        self.assertEqual(f["opsd_cand_naive"], build_site.signed(cand["mean"] * 100, 1) + "%")
        self.assertEqual(set(accuracy), {"ridge_mae", "chronos_mae"})

    def test_ridge_against_the_baseline_names_its_direction_when_resolved(self):
        path = ["pooled", "accuracy", 0]
        for (lo, hi), en in [((-0.02, -0.01), "resolved, with ridge lower"), ((0.01, 0.02), "resolved, with ridge higher"),
                             ((-0.01, 0.01), "not resolved")]:
            with self.subTest(interval=(lo, hi)):
                reading = "higher" if lo > 0 else "lower" if hi < 0 else "not resolved"
                f = build_site.opsd_facts(opsd_changed((path + ["ci95"], [lo, hi]), (path + ["reading"], reading)))
                self.assertEqual(f["opsd_ridge_naive_en"], en)

    def test_phrases_follow_the_interval(self):
        path = ["pooled", "paired", 0]
        for (lo, hi), en in [((0.01, 0.02), "costs more than"), ((-0.02, -0.01), "costs less than"), ((-0.01, 0.01), "cannot be told apart from")]:
            with self.subTest(interval=(lo, hi)):
                reading = "higher" if lo > 0 else "lower" if hi < 0 else "not resolved"
                f = build_site.opsd_facts(opsd_changed((path + ["ci95"], [lo, hi]), (path + ["reading"], reading),
                                                       (path + ["mean"], (lo + hi) / 2)))
                self.assertEqual(f["opsd_cand_naive_en"], en)
                self.assertNotEqual(f["opsd_cand_naive_ar"], "")

    def test_wording_that_no_longer_matches_the_record_stops_the_build(self):
        cases = {
            "a gate that did not pass": (opsd_changed((["gate", "passed"], False)), "gate passed"),
            "a repeat that was not identical": (opsd_changed((["repeat_run", "identical"], False)), "repeat"),
            "a repeat in the same process": (opsd_changed((["repeat_run", "process"], "the same process (injected forecaster)")), "second process"),
            "an injected forecaster": (opsd_changed((["identity", "chronos"], {"note": "injected forecaster"})), "second process"),
            "a quick run": (opsd_changed((["quick"], {"days_per_site": 10, "draws": 50})), "full run"),
            "another protocol": (opsd_changed((["protocol_digest"], "0" * 64)), "sealed"),
            "no seal commit": (opsd_changed((["seal_commit"], None)), "sealed"),
            "a day count that disagrees with the rows": (opsd_changed((["sites", "industrial1", "counts", "target_days"], 1)), "days"),
            "another set of sites": (opsd_changed((["sites"], {"industrial1": OPSD["sites"]["industrial1"]})), "two business sites"),
            "a reading that disagrees with its interval": (opsd_changed((["pooled", "paired", 0, "reading"], "lower")), "reads"),
            "a dropped day that no refusal explains": (opsd_changed((["sites", "industrial1", "counts", "evaluated_candidates"], 548)), "dropped"),
            "a day dropped for another reason": (opsd_changed((["sites", "industrial1", "counts", "planning_refused", 0, "policy"], "candidate")), "dropped"),
            "sites with different policies": (opsd_changed((["sites", "industrial1", "plans"], {
                k: v for k, v in OPSD["sites"]["industrial1"]["plans"].items() if k != "chronos"})), "policies"),
            "an accuracy reading that disagrees with its interval": (opsd_changed((["pooled", "accuracy", 1, "reading"], "higher")), "reads"),
        }
        for name, (record, message) in cases.items():
            with self.subTest(name), self.assertRaisesRegex(SystemExit, message):
                build_site.opsd_facts(record)

    def test_landing_shows_the_real_load_block_in_both_languages(self):
        page, _ = build_site.landing_html(self.packet, self.figures)
        block = re.search(r'<div class="models" id="opsd">(.*?)<!-- /opsd -->', page, re.S)
        self.assertIsNotNone(block, "the Real load block is missing")
        keys = [k for k in self.figures if k.startswith("opsd_") and not k.endswith(("_en", "_ar"))]
        for lang, heading in [("en", "Real load: RASID on two business sites"), ("ar", "أحمال حقيقية: راصد في موقعين تجاريين")]:
            spans = "".join(re.findall(rf'<span data-l="{lang}">(.*?)</span>', block.group(1), re.S))
            with self.subTest(lang=lang):
                self.assertIn(heading, spans)
                for key in keys + [f"opsd_err_phrase_{lang}", f"opsd_ridge_naive_{lang}", f"opsd_cand_naive_{lang}"]:
                    self.assertIn(self.figures[key], block.group(1), key)
                self.assertIn("CC BY 4.0", spans)
        text = block.group(1).replace("Europe", "")
        for word in FORBIDDEN:
            self.assertNotIn(word, text)
        self.assertIn('href="report/opsd/"', block.group(1))
        self.assertIn("report/opsd/index.html", build_site.COPIED)
        limits = re.search(r'<section class="band" id="limits">(.*?)</section>', page, re.S).group(1)
        self.assertIn("OPSD", limits)


class ChartFactsTests(unittest.TestCase):
    """The real-data charts and the proof strip: every bar and whisker is the record's own value."""

    @classmethod
    def setUpClass(cls):
        cls.packet = strict_load((ROOT / "reports/demo/demo_results.json").read_bytes())
        cls.figures = build_site.facts(cls.packet)
        cls.charts = build_site.chart_data()

    def rows(self, name):
        return {r["key"]: r for r in self.charts[name]["rows"]}

    def test_chart_rows_are_the_records_values(self):
        visa = self.rows("visa_detect")
        self.assertEqual(list(visa), ["shipped", "descriptor", "dinov2-engine", "dinov2-native"])
        for key, row in visa.items():
            scorer, bank = ("descriptor", "as_shipped") if key == "shipped" else (key, "full")
            p = VISA["pooled"][scorer][bank]["detection"]
            self.assertEqual((row["value"], row["lo"], row["hi"]), (p["rate"], *p["ci95"]))
        # Gold marks only what ships: the descriptor with the shipped bank sizes, never with the larger bank.
        self.assertEqual([k for k, r in visa.items() if r["shipped"]], ["shipped"])
        self.assertEqual(build_site.percent(visa["shipped"]["value"]), self.figures["visa_shipped_detect"])
        for lang in ("en", "ar"):  # the caption says which bank is which
            for key in ("visa_shipped_reference", "visa_shipped_calibration", "visa_full_reference", "visa_full_calibration"):
                self.assertIn(self.figures[key], self.charts["visa_detect"][lang], key)
        share = self.rows("opsd_share")
        self.assertEqual(list(share), ["chronos_risk_neutral", "seasonal_naive", "candidate"])
        for policy, row in share.items():
            s = OPSD["pooled"]["share"][policy]
            self.assertEqual((row["value"], row["lo"], row["hi"]), (s["mean"], *s["ci95"]))
        self.assertEqual([k for k, r in share.items() if r["shipped"]], ["candidate"])
        error = self.rows("opsd_error")
        self.assertEqual(list(error), ["ridge", "seasonal_naive", "chronos"])
        for model, row in error.items():
            mean = float(np.mean([s["forecast"][f"{model}_mae_share_of_load"] for s in OPSD["sites"].values()]))
            self.assertEqual((row["value"], row["lo"], row["hi"]), (mean, None, None))
        self.assertEqual([k for k, r in error.items() if r["shipped"]], ["ridge"])
        # The bars the text names carry the text's own figures.
        self.assertEqual(build_site.percent(error["chronos"]["value"]), self.figures["opsd_err_chronos"])
        self.assertEqual(build_site.percent(error["ridge"]["value"]), self.figures["opsd_err_ridge"])
        self.assertEqual(build_site.percent(share["candidate"]["value"]), self.figures["opsd_share_cand"])
        self.assertEqual(build_site.percent(visa["descriptor"]["value"]), self.figures["visa_desc_detect"])

    def test_axis_covers_every_interval(self):
        for name, chart in self.charts.items():
            top = max(r["hi"] if r["hi"] is not None else r["value"] for r in chart["rows"])
            with self.subTest(name):
                self.assertAlmostEqual(chart["max"] * 10, round(chart["max"] * 10))
                self.assertGreaterEqual(chart["max"], top)
                self.assertLess(chart["max"] - 0.1, top)

    def test_chart_html_is_logical_and_bilingual(self):
        for name, chart in self.charts.items():
            out = build_site.chart_html(chart, "Caption", "تعليق")
            with self.subTest(name):
                self.assertNotRegex(out, r"(?<![-\w])(left|right|width)\s*:")
                self.assertIn("inline-size:", out)
                for row in chart["rows"]:
                    self.assertIn(f'<span data-l="en">{row["en"]}</span>', out)
                    self.assertIn(f'<span data-l="ar">{row["ar"]}</span>', out)
                    self.assertIn(f'<bdi dir="ltr">{build_site.percent(row["value"])}</bdi>', out)
                    if row["lo"] is not None:  # every whisker also stands as text
                        lo, hi = build_site.percent(row["lo"]), build_site.percent(row["hi"])
                        self.assertIn(f"{lo} to {hi}</span>", out)
                        self.assertIn(f'من <bdi dir="ltr">{lo}</bdi> إلى <bdi dir="ltr">{hi}</bdi></span>', out)
                self.assertEqual(out.count("inset-inline-start:"), sum(r["lo"] is not None for r in chart["rows"]))
                self.assertIn('<span data-l="ar">تعليق</span>', out)

    def test_markers_are_filled_or_stop_the_build(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "landing.html"
            for marker in ("<!--chart:nope-->", "<!--chart:visa-detect-->", "<!-- chart:visa_detect -->", "<!--chart:-->"):
                page.write_text("%%DEMO_DATA%%" + marker, encoding="utf-8")
                with self.subTest(marker), mock.patch.object(build_site, "LANDING", page), self.assertRaisesRegex(SystemExit, "chart"):
                    build_site.landing_html(self.packet, self.figures)
            page.write_text("%%DEMO_DATA%%<!--chart:visa_detect-->", encoding="utf-8")
            with mock.patch.object(build_site, "LANDING", page):
                filled, _ = build_site.landing_html(self.packet, self.figures)
            self.assertNotIn("<!--chart:", filled)
            self.assertIn('class="chart"', filled)

    def test_strip_keys(self):
        import tomllib
        version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
        self.assertEqual(self.figures["release"], ".".join(version.split(".")[:2]))
        self.assertEqual(self.figures["real_images"],
                         build_site.group(sum(s["test_normal"] + s["test_anomaly"] for s in VISA["splits"].values())))


def section(page, ident):
    return re.search(rf'<section[^>]*\bid="{ident}"[^>]*>(.*?)</section>', page, re.S).group(1)


def spans(block, lang):
    return "".join(re.findall(rf'<span data-l="{lang}">(.*?)</span>', block, re.S))


class LandingLayoutTests(unittest.TestCase):
    """The redesigned introduction: the idea first, the real-data results second, everything else as before."""

    @classmethod
    def setUpClass(cls):
        cls.packet = strict_load((ROOT / "reports/demo/demo_results.json").read_bytes())
        cls.figures = build_site.facts(cls.packet)
        cls.page, _ = build_site.landing_html(cls.packet, cls.figures)

    def test_sections_come_in_reading_order(self):
        self.assertEqual(re.findall(r'<section[^>]*\bid="(\w+)"', self.page),
                         ["top", "proof", "idea", "real", "how", "systems", "agents", "evidence", "limits"])
        nav = re.search(r'<nav aria-label="Sections">(.*?)</nav>', self.page, re.S).group(1)
        for target in ("#idea", "#real", "#how", "#evidence"):
            self.assertIn(f'href="{target}"', nav)

    def test_proof_strip_reads_the_evidence(self):
        block = section(self.page, "proof")
        for key in ("opsd_days", "opsd_shipped_verified", "real_images", "visa_classes", "sanad_false", "sanad_cases",
                    "sim_steps", "sim_viol", "tests"):
            self.assertIn(self.figures[key], block, key)
        for lang in ("en", "ar"):
            self.assertGreater(len(spans(block, lang)), 100, lang)
        for href in ('href="report/opsd/"', 'href="report/visa/"', "reports/evaluation/sanad.json",
                     "reports/safety/safety.json", "reports/application-tests.txt"):
            self.assertIn(href, block)

    def test_real_data_band_shows_both_sides(self):
        block = section(self.page, "real")
        self.assertEqual(block.count('<figure class="chart">'), 3)
        visible = re.sub(r"<details.*?</details>", "", block, flags=re.S)
        for ident in ("visa", "opsd"):  # each block's full list of figures is folded, not dropped
            panel = re.search(rf'<div class="models" id="{ident}">(.*?)<!-- /{ident} -->', block, re.S).group(1)
            self.assertRegex(panel, r'<details class="full">\s*<summary>.*?<ul class="facts">', ident)
        for lang in ("en", "ar"):
            text = spans(visible, lang)
            with self.subTest(lang=lang):
                for key in ("visa_alpha", "visa_desc_detect", "visa_shipped_detect", "visa_shipped_detect_lo", "visa_shipped_detect_hi",
                            # both banks' false alerts, with the counts that would still read consistent
                            "visa_shipped_fa", "visa_shipped_fa_count", "visa_shipped_fa_min", "visa_shipped_fa_max",
                            "visa_desc_fa", "visa_full_fa_count", "visa_full_fa_min", "visa_full_fa_max", "visa_test_normals",
                            # which plans were verified, and the days that were dropped
                            "opsd_shipped_verified", "opsd_days", "opsd_verified", "opsd_plans", "opsd_policies", "opsd_dropped",
                            "opsd_err_gap", "opsd_err_gap_lo", "opsd_err_gap_hi", f"opsd_err_phrase_{lang}",
                            # the shortfall stands next to the baseline it is measured against, with its interval
                            "opsd_share_cand", "opsd_share_naive", f"opsd_cand_naive_{lang}", "opsd_cand_naive", "opsd_cand_naive_lo",
                            "opsd_cand_naive_hi", "opsd_naive_gap", "opsd_naive_gap_lo", "opsd_naive_gap_hi", f"opsd_ridge_naive_{lang}",
                            "copies_wh", "copies_rb"):
                    self.assertIn(self.figures[key], text, key)
                for phrase in {"en": ("What worked", "What fell short", "Compared with a pretrained model", "most defects pass",
                                      "off the engine’s path", "changes no reading", "Zou et al., 2022", "CC BY 4.0",
                                      "grid import plus solar", "illustrative tariff units"),
                               "ar": ("ما نجح", "ما قصّر", "مقارنةً بنموذج مدرَّب مسبقًا", "أغلب العيوب تمرّ",
                                      "خارج مسار المحرّك", "لا يغيّر أي قراءة", "Zou et al., 2022", "CC BY 4.0",
                                      "السحب من الشبكة والطاقة الشمسية", "وحدات تعرفة توضيحية")}[lang]:
                    self.assertIn(phrase, text, phrase)
        for word in FORBIDDEN:
            self.assertNotIn(word, block.replace("Europe", ""))
        self.assertNotIn("error against that baseline is", block)  # a difference is resolved or not, never an error
        self.assertNotIn("Every figure, with its interval", self.page)  # the folded lists do not hold every figure
        # Pretrained models are not MIZAN's defaults: their gains are neither MIZAN's success nor its shortfall.
        for item in re.findall(r'<li class="(?:good|bad)">.*?</li>', block, re.S):
            self.assertNotRegex(item, "DINOv2|Chronos-Bolt")

    def test_protocol_card_links_the_run_logs(self):
        card = re.search(r'<div class="protocol">(.*?)</div>', section(self.page, "real"), re.S).group(1)
        steps = re.findall(r"<li>(.*?)</li>", card, re.S)
        self.assertEqual(len(steps), 4)
        # It speaks of the two published runs: VisA's earlier dry run had no seal and no gate, and is in the log.
        for lang, said in (("en", ("published run", "dry run", "not the code", "generated data")),
                           ("ar", ("التشغيلين المنشورين", "تشغيلًا تجريبيًا", "لا الكود", "بيانات مولّدة"))):
            for phrase in said:
                self.assertIn(phrase, spans(card, lang), phrase)
        self.assertNotRegex(card, "Every run|each run|كل تشغيل على")
        for step in steps:
            for lang in ("en", "ar"):
                self.assertTrue(spans(step, lang).strip(), lang)
        for log in ("reports/visa/runs.json", "reports/opsd/runs.json"):
            self.assertIn(log, card)
            self.assertTrue(json.loads((ROOT / log).read_text(encoding="utf-8")), log)

    def test_generated_cases_are_never_shown_as_real(self):
        # The tender cases stand next to real-data figures, so their tile says that they are generated.
        tile = next(x for x in re.findall(r'<a class="tile".*?</a>', section(self.page, "proof"), re.S) if "sanad.json" in x)
        self.assertIn("generated", spans(tile, "en"))
        self.assertIn("مولّدة", spans(tile, "ar"))

    def test_tiles_claim_no_more_than_the_record(self):
        tiles = {re.search(r'href="([^"]*)"', x).group(1): x for x in re.findall(r'<a class="tile".*?</a>', section(self.page, "proof"), re.S)}
        visa, opsd = tiles["report/visa/"], tiles["report/opsd/"]
        self.assertIn("product types", spans(visa, "en"))
        self.assertIn("نوعًا من المنتجات", spans(visa, "ar"))
        self.assertNotRegex(visa, "product lines|خط إنتاج")  # VisA has product types; a "line" is only how the test treats each
        self.assertIn("shipped plans accepted", spans(opsd, "en"))
        self.assertIn("خطة مرفقة", spans(opsd, "ar"))

    def test_the_real_data_release_does_not_follow_the_version(self):
        notes = (ROOT / f"docs/RELEASE_{build_site.REAL_DATA_RELEASE}.md").read_text(encoding="utf-8")
        self.assertRegex(notes.split("\n", 1)[0], rf"MIZAN {re.escape(build_site.REAL_DATA_RELEASE)} \| Real data")
        self.assertEqual(self.figures["real_release"], build_site.REAL_DATA_RELEASE)
        later, _ = build_site.landing_html(self.packet, {**self.figures, "release": "LATER-RELEASE"})
        self.assertIn("LATER-RELEASE", section(later, "top"))  # the hero names the current release
        self.assertNotIn("LATER-RELEASE", later.replace(section(later, "top"), ""))
        self.assertNotIn("LATER-RELEASE", build_hf_space.space_card({**self.figures, "release": "LATER-RELEASE"}))

    def test_model_rows_show_their_caveat_beside_the_figures(self):
        block = re.search(r'<div class="models" id="models">(.*?)<!-- /models -->', self.page, re.S).group(1)
        visible = re.sub(r"<details.*?</details>", "", block, flags=re.S)
        for lang, said in (("en", ("no evidence about DINOv2 itself", "No interval is reported")),
                           ("ar", ("دليلًا على DINOv2 نفسه", "لا تُذكر فترة ثقة"))):
            for phrase in (*said, self.figures[f"hf_rasid_mae_gap_phrase_{lang}"], self.figures["hf_rasid_days"], self.figures["hf_basira_m"]):
                self.assertIn(phrase, spans(visible, lang), phrase)

    def test_approval_and_headline_claims_match_the_code_and_the_evidence(self):
        idea = section(self.page, "idea")
        self.assertNotRegex(idea, "Only a person|الإنسان وحده")  # an approval is logged as the local operator's, not a person's
        self.assertIn("local operator", spans(idea, "en"))
        self.assertIn("المشغّل المحلي", spans(idea, "ar"))
        self.assertNotRegex(self.page, "Most automated decisions|معظم القرارات الآلية")  # no evidence counts other systems

    def test_copied_days_are_disclosed_only_while_they_change_no_reading(self):
        import hashlib
        copies = json.loads((ROOT / "reports/opsd/copies.json").read_bytes())
        sha = hashlib.sha256((ROOT / "reports/opsd/rasid.json").read_bytes()).hexdigest()
        f = build_site.copies_facts(OPSD, copies, sha)
        self.assertEqual(f, {"copies_wh": "69", "copies_rb": "4", "copies_all": "73"})
        self.assertEqual({k: self.figures[k] for k in f}, f)
        changed = copy.deepcopy(copies)
        changed["pooled"]["paired"][0]["reading"] = "not resolved"
        for name, args, message in (("a changed reading", (OPSD, changed, sha), "reading"), ("another record", (OPSD, copies, "0" * 64), "another")):
            with self.subTest(name), self.assertRaisesRegex(SystemExit, message):
                build_site.copies_facts(*args)

    def test_live_label_is_hidden_until_the_browser_checks(self):
        self.assertIn('<p class="live" id="live" hidden>', self.page)
        note = re.search(r"<noscript>(.*?)</noscript>", section(self.page, "top"), re.S).group(1)
        for lang in ("en", "ar"):
            self.assertTrue(spans(note, lang).strip(), lang)

    def test_only_two_systems_are_said_to_be_tested_on_real_data(self):
        chip = re.search(r'<li class="new">(.*?)</li>', self.page, re.S).group(1)
        self.assertIn("Two systems", spans(chip, "en"))
        self.assertIn("نظامان", spans(chip, "ar"))
        for name in ('name="description"', 'property="og:description"'):
            content = re.search(rf'<meta {name} content="([^"]*)"', self.page).group(1)
            self.assertRegex(content, r"\b[Tt]wo systems", name)

    def test_the_opsd_tile_does_not_call_reconstructed_load_measured(self):
        tile = next(x for x in re.findall(r'<a class="tile".*?</a>', section(self.page, "proof"), re.S) if 'href="report/opsd/"' in x)
        for lang, load, how in (("en", "load", "grid import plus solar"), ("ar", "الأحمال", "السحب من الشبكة والطاقة الشمسية")):
            text = spans(tile, lang)
            self.assertIn("OPSD", text)
            self.assertTrue(load not in text or how in text, text)

    def test_takeaway_labels_stop_the_build_when_the_record_turns(self):
        visa, opsd = VISA, OPSD
        build_site.takeaway_checks(visa, opsd)
        cases = {
            "false alerts above the promised range": (
                visa_changed((["exchangeability", "descriptor", "full", "pooled", "verdict"], "more")), opsd, "worked"),
            "Chronos no longer lower": (visa, opsd_changed((["pooled", "accuracy", 1, "reading"], "not resolved")), "worked"),
            "a plan the verifier did not accept": (visa, opsd_changed(
                (["sites", "industrial1", "plans", "candidate", "verified_feasible"],
                 OPSD["sites"]["industrial1"]["plans"]["candidate"]["verified_feasible"] - 1)), "worked"),
            "the shipped plan no longer costs more": (visa, opsd_changed((["pooled", "paired", 0, "reading"], "not resolved")), "fell short"),
            "ridge clearly better than the baseline": (visa, opsd_changed((["pooled", "accuracy", 0, "reading"], "lower")), "fell short"),
            "the shipped bank's false alerts depart": (
                visa_changed((["exchangeability", "descriptor", "as_shipped", "pooled", "verdict"], "more")), opsd, "worked"),
            "the shipped bank catches most defects": (
                visa_changed((["pooled", "descriptor", "as_shipped", "detection", "rate"], 0.6)), opsd, "fell short"),
        }
        for name, (v, o, message) in cases.items():
            with self.subTest(name), self.assertRaisesRegex(SystemExit, message):
                build_site.takeaway_checks(v, o)

    def test_idea_answers_each_question(self):
        items = re.findall(r'<li class="qa">(.*?)</li>', section(self.page, "idea"), re.S)
        self.assertEqual(len(items), 3)
        for item in items:
            for part in ("q", "a"):
                body = re.search(rf'<(\w+) class="{part}">(.*?)</\1>', item, re.S).group(2)
                for lang in ("en", "ar"):
                    self.assertTrue(spans(body, lang).strip(), (part, lang))

    def test_long_prose_is_folded_not_rewritten(self):
        # The 3.2.0 wording is a fixture, because CI's shallow checkout has no history. Change it only with reviewed text.
        fixture = json.loads((ROOT / "tests/landing_readings_3_2_0.json").read_text(encoding="utf-8"))
        new = (ROOT / "site/landing.html").read_text(encoding="utf-8")
        for ident, texts in fixture.items():
            after = re.search(rf'<div class="models" id="{ident}">(.*?)<!-- /{ident} -->', new, re.S).group(1)
            folded = re.findall(r"<details.*?</details>", after, re.S)
            self.assertGreaterEqual(sum(x["fold"] for x in texts), 4, ident)
            with self.subTest(ident):
                for x in texts:
                    self.assertIn(x["text"], after)
                    if x["fold"]:  # the long readings of the figure rows sit behind a disclosure
                        self.assertTrue(any(x["text"] in d for d in folded), x["text"][:60])

    def test_meta_describes_real_data(self):
        description = re.search(r'<meta name="description" content="([^"]*)"', self.page).group(1)
        for word in ("VisA", "OPSD"):
            self.assertIn(word, description)
        self.assertNotIn("generated data.", description)



class HfSpaceTests(unittest.TestCase):
    """The Hugging Face Space: the site's own files, with links that static hosting can open and a card read from reports/."""

    def test_folder_links_name_their_index(self):
        for href, expected in {
            "report/visa/": "report/visa/index.html", "exhibit/?product=SANAD": "exhibit/index.html?product=SANAD",
            "report/#top": "report/index.html#top", "../": "../index.html",
        }.items():
            self.assertEqual(build_hf_space.explicit_index(f'<a class="x" href="{href}">'), f'<a class="x" href="{expected}">')
        for href in ("https://github.com/x/", "http://x/", "//x/y/", "mailto:a@b/", "data:image/svg+xml,x/", "#idea", "/",
                     "report/models.html", "../index.html", "report/models.html?from=report/"):
            self.assertEqual(build_hf_space.explicit_index(f'<a href="{href}">'), f'<a href="{href}">')

    def test_card_reads_its_figures_from_the_reports(self):
        figures = build_site.facts(strict_load((ROOT / "reports/demo/demo_results.json").read_bytes()))
        card = build_hf_space.space_card(figures)
        front = re.match(r"---\n(.*?)\n---\n", card, re.S).group(1)
        for line in ("sdk: static", "app_file: index.html", "license: apache-2.0"):
            self.assertIn(line, front.splitlines())
        # Hugging Face refuses a card whose short description is longer than 60 characters.
        self.assertLessEqual(len(re.search(r"^short_description: (.*)$", front, re.M).group(1)), 60)
        self.assertIn("each published run was repeated", card)
        self.assertNotIn("Every figure on these pages", card)  # the pages hold typed figures too
        for key in ("real_release", "receipts", "visa_classes", "real_images", "opsd_days"):
            self.assertIn(figures[key], card, key)
        for phrase in ("Zou et al., 2022", "CC BY 4.0", "grid import plus solar", "illustrative tariff units"):
            self.assertIn(phrase, card)
        self.assertNotIn("{{", card)
        for word in FORBIDDEN:
            self.assertNotIn(word, card)
        # No figure is typed by hand: the template's own digits are versions, licences, years and links.
        template = (ROOT / "site/hf-space.md").read_text(encoding="utf-8")
        loose = re.sub(r"https?://\S+|\{\{\w+\}\}|apache-2\.0|Apache-2\.0|CC BY 4\.0|License 1\.1|et al\., 2022", "", template)
        self.assertEqual(re.findall(r"\d+", loose), [])

    def test_build_copies_the_site_and_every_link_opens(self):
        import contextlib
        import io
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            out = Path(tmp) / "space"
            build_hf_space.build(out)
            self.assertFalse((out / ".nojekyll").exists())
            self.assertTrue((out / "README.md").read_text(encoding="utf-8").startswith("---\n"))
            for target, source in build_site.COPIED.items():  # the signed pages and the reports, byte for byte
                self.assertEqual((out / target).read_bytes(), (ROOT / source).read_bytes(), target)
            checked = 0
            for page in out.rglob("*.html"):
                for href in re.findall(r'<a\b[^>]*?\bhref="([^"]*)"', page.read_text(encoding="utf-8")):
                    if re.match(r"[a-z][a-z0-9+.-]*:|//|#|/", href, re.I) or "'" in href or "+" in href:
                        continue
                    target = page.parent / re.split(r"[?#]", href)[0]
                    self.assertTrue(target.is_file(), f"{page.relative_to(out)} links to {href}")
                    checked += 1
            self.assertGreaterEqual(checked, 10)


if __name__ == "__main__":
    unittest.main()
