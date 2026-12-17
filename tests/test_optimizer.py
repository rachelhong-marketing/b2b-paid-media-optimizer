import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from optimizer import checks, cli, load, report

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "sample-data" / "ads-weekly.csv"
SETTINGS = ROOT / "sample-data" / "settings.json"


def run_sample(**override):
    s = load.read_settings(SETTINGS)
    s.update(override)
    rows, mode, notes = load.read_ads(SAMPLE, s)
    return report.summarize(rows, s, mode, notes), s


def make_rows(**kw):
    base = dict(period="2026-12-01", channel="LinkedIn", campaign="C", ad="A", objective="lead_gen", spend=1000.0, impressions=50000.0,
                clicks=400.0, leads=5.0, mqls=0.0, sqls=0.0, frequency=None)
    base.update(kw)
    return base


def judge(rows, **override):
    s = load.read_settings()
    s.update(override)
    return checks.lead_gen(rows, s, {})


class LeadGen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res, cls.s = run_sample()
        cls.by = {r["ad"]: r for r in cls.res["lead"]}

    def test_zero_mqls_after_enough_spend_is_cut(self):
        r = self.by["Webinar invite"]
        self.assertEqual(r["status"], "CUT")
        self.assertEqual(r["spend"], 3200)

    def test_zero_mqls_before_enough_spend_is_only_watched(self):
        r = judge([make_rows(spend=300.0)])[0]
        self.assertEqual(r["status"], "WATCH")
        self.assertIn("Too early", r["note"])

    def test_cost_above_multiple_is_reduced(self):
        self.assertEqual(self.by["Competitor terms"]["status"], "REDUCE")
        self.assertAlmostEqual(self.by["Competitor terms"]["cost_per_mql"], 800)

    def test_cost_between_target_and_multiple_is_watched(self):
        self.assertEqual(self.by["Benchmark report carousel"]["status"], "WATCH")

    def test_winner_needs_enough_mqls(self):
        self.assertEqual(self.by["Retargeting demo CTA"]["status"], "STRONG")
        r = judge([make_rows(spend=500.0, mqls=2.0)])[0]
        self.assertEqual(r["status"], "STRONG (small sample)")

    def test_confidence_drops_with_few_mqls(self):
        self.assertEqual(self.by["Lookalike ebook"]["confidence"], "Low")
        self.assertEqual(self.by["Webinar invite"]["confidence"], "High")

    def test_no_spend_is_not_judged(self):
        r = judge([make_rows(spend=0.0, mqls=3.0)])[0]
        self.assertEqual(r["status"], "NO SPEND")

    def test_setting_changes_the_verdict(self):
        r = judge([make_rows(spend=900.0, mqls=2.0)], target_cost_per_mql=600)[0]
        self.assertEqual(r["status"], "STRONG (small sample)")
        r = judge([make_rows(spend=900.0, mqls=2.0)], target_cost_per_mql=200)[0]
        self.assertEqual(r["status"], "REDUCE")


class Awareness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res, cls.s = run_sample()
        cls.by = {r["ad"]: r for r in cls.res["aware"]}

    def test_awareness_is_never_judged_on_leads(self):
        self.assertFalse(any(r["ad"] in self.by for r in self.res["lead"]))
        self.assertNotIn("CUT", {r["status"] for r in self.by.values()})

    def test_high_frequency_and_cpm_are_flagged(self):
        r = self.by["Brand video 30s"]
        self.assertEqual(r["status"], "FIX")
        self.assertTrue(any("frequency" in i for i in r["issues"]))
        self.assertTrue(any("CPM" in i for i in r["issues"]))

    def test_low_click_rate_is_flagged(self):
        r = self.by["Display banners"]
        self.assertEqual(r["status"], "FIX")
        self.assertTrue(any("click rate" in i for i in r["issues"]))

    def test_good_awareness_is_strong(self):
        self.assertEqual(self.by["Brand reach short video"]["status"], "STRONG")

    def test_zero_lead_awareness_ad_is_not_held_by_trust_check(self):
        held, _, _ = checks.trust(self.res["lead"] and [make_rows(objective="awareness", leads=0.0)])
        self.assertEqual(held, {})


class Fatigue(unittest.TestCase):
    def test_flat_spend_falling_results_is_flagged(self):
        res, _ = run_sample()
        f = {r["ad"]: r["fatigue"] for r in res["lead"]}
        self.assertIsNotNone(f["Benchmark report carousel"])
        self.assertAlmostEqual(f["Benchmark report carousel"]["drop"], 42.3, places=0)
        self.assertIsNone(f["Checklist single image"])

    def test_needs_four_periods(self):
        rows = [make_rows(period=f"2026-12-0{i}", leads=l) for i, l in zip((1, 2, 3), (20.0, 10.0, 4.0))]
        self.assertIsNone(checks.fatigue(rows, load.read_settings()))


class Reallocation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res, cls.s = run_sample()
        cls.plan = cls.res["plan"]

    def test_moves_stay_under_the_cap(self):
        self.assertLessEqual(self.plan["pool"], self.plan["cap"] + 0.01)
        self.assertAlmostEqual(self.plan["cap"], 1740)

    def test_money_comes_from_weak_ads_only(self):
        self.assertEqual({r["ad"] for r, _ in self.plan["moves"]}, {"Webinar invite", "Lookalike ebook"})

    def test_brand_search_never_gets_new_budget(self):
        self.assertNotIn("Brand terms", {r["ad"] for r, _ in self.plan["adds"]})

    def test_winner_increase_is_capped(self):
        adds = {r["ad"]: a for r, a in self.plan["adds"]}
        self.assertLessEqual(adds["Retargeting demo CTA"], 500)
        self.assertAlmostEqual(sum(adds.values()), self.plan["moved"])

    def test_expected_change_is_a_range(self):
        self.assertLess(self.plan["low"], self.plan["high"])

    def test_small_sample_ad_does_not_receive_money(self):
        res, s = run_sample()
        self.assertNotIn("STRONG (small sample)", {r["status"] for r, _ in res["plan"]["adds"]})


class DataTrust(unittest.TestCase):
    def test_channel_with_spend_and_no_leads_is_held(self):
        rows = [make_rows(channel="Meta", ad="M", leads=0.0, spend=5000.0), make_rows(channel="Google", ad="G", leads=9.0, mqls=5.0)]
        held, _, _ = checks.trust(rows)
        s = load.read_settings()
        lead = checks.lead_gen(rows, s, held)
        self.assertEqual({r["channel"]: r["status"] for r in lead}["Meta"], "HOLD")
        plan = checks.reallocate(lead, s)
        self.assertEqual(plan["moves"], [])

    def test_unmapped_rows_are_held(self):
        rows = [make_rows(ad="[UNMAPPED] test", spend=5000.0)]
        held, unmapped, notes = checks.trust(rows)
        self.assertEqual(len(unmapped), 1)
        self.assertEqual(checks.lead_gen(rows, load.read_settings(), held)[0]["status"], "HOLD")


class Inputs(unittest.TestCase):
    def write(self, text):
        f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
        f.write(text)
        f.close()
        return f.name

    def test_missing_columns_are_explained(self):
        with self.assertRaises(load.InputError) as cm:
            load.read_ads(self.write("channel,spend\nMeta,10\n"), load.read_settings())
        self.assertIn("week and ad", str(cm.exception))

    def test_bad_number_is_explained(self):
        with self.assertRaises(load.InputError):
            load.read_ads(self.write("week,channel,campaign,ad,spend\n2026-12-01,Meta,C,A,abc\n"), load.read_settings())

    def test_bad_objective_is_explained(self):
        with self.assertRaises(load.InputError):
            load.read_ads(self.write("week,channel,campaign,ad,objective,spend\n2026-12-01,Meta,C,A,sales,10\n"), load.read_settings())

    def test_unknown_setting_is_refused(self):
        p = self.write(json.dumps({"target_cost_per_lead": 5}))
        with self.assertRaises(load.InputError):
            load.read_settings(p)

    def test_source_table_shape_is_accepted(self):
        s = load.read_settings(ROOT / "sample-data" / "settings-source-table.json")
        rows, mode, notes = load.read_ads(ROOT / "sample-data" / "reporting-agent-source-table.csv", s)
        self.assertIn("source table", mode)
        self.assertEqual({r["objective"] for r in rows if r["channel"] == "Display"}, {"awareness"})
        self.assertTrue(notes)

    def test_dollar_signs_and_commas_are_read(self):
        rows, _, _ = load.read_ads(self.write("week,channel,campaign,ad,spend\n2026-12-01,Meta,C,A,\"$1,200\"\n"), load.read_settings())
        self.assertEqual(rows[0]["spend"], 1200)


class Outputs(unittest.TestCase):
    def test_files_are_written(self):
        res, _ = run_sample()
        with tempfile.TemporaryDirectory() as d:
            paths = report.write_all(res, d)
            for p in paths.values():
                self.assertTrue(Path(p).exists())
            from openpyxl import load_workbook
            wb = load_workbook(paths["xlsx"])
            self.assertEqual(wb.sheetnames[0], "This week's actions")
            self.assertEqual(wb["This week's actions"].max_row, len(res["actions"]) + 1)

    def test_cli_runs_and_reports_problems(self):
        buf = io.StringIO()
        with redirect_stdout(buf), tempfile.TemporaryDirectory() as d:
            self.assertEqual(cli.main(["run", str(SAMPLE), "--settings", str(SETTINGS), "--out", d]), 0)
            self.assertEqual(cli.main(["run", "nope.csv"]), 2)
        self.assertIn("action(s)", buf.getvalue())
        self.assertIn("Problem:", buf.getvalue())


class Hygiene(unittest.TestCase):
    def test_no_employer_name_in_any_file(self):
        banned = "ep" + "silon"
        hits = []
        for p in ROOT.rglob("*"):
            if p.is_file() and ".git" not in p.parts and p.suffix in {".md", ".py", ".csv", ".json", ".txt", ""}:
                if banned in p.read_text(encoding="utf-8", errors="ignore").lower():
                    hits.append(str(p.relative_to(ROOT)))
        self.assertEqual(hits, [])

    def test_sample_domains_are_fictional(self):
        text = SAMPLE.read_text()
        self.assertNotIn("@", text)


if __name__ == "__main__":
    unittest.main()
