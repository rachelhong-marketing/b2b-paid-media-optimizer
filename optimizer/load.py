"""Read the ad file and the settings. Two file shapes are accepted:
1. Ad-level weekly file (ads-weekly.csv): week, channel, campaign, ad, objective, spend, ...
2. The Reporting Agent's source_table.csv: month, channel, asset, spend, ... (no ad or frequency detail)
"""
import csv
import json
from pathlib import Path

DEFAULTS = {
    "target_cost_per_mql": 400,
    "flag_above_multiple": 1.5,
    "min_spend_multiple": 2,
    "min_mqls_to_pick_winner": 5,
    "max_budget_shift_pct": 20,
    "max_increase_pct": 100,
    "expected_efficiency_low": 0.5,
    "expected_efficiency_high": 0.8,
    "protect_from_scaling": ["brand"],
    "target_cpm": {},
    "min_ctr_pct": 0.3,
    "cpm_flag_multiple": 1.2,
    "max_weekly_frequency": 4,
    "fatigue_drop_pct": 40,
    "fatigue_ctr_drop_pct": 20,
    "default_objective": "lead_gen",
    "objective_by_channel": {},
}
NUMERIC = ["spend", "impressions", "clicks", "leads", "mqls", "sqls", "frequency"]
OBJECTIVES = ("lead_gen", "awareness")


class InputError(Exception):
    pass


def read_settings(path=None):
    s = json.loads(json.dumps(DEFAULTS))
    if path:
        p = Path(path)
        if not p.exists():
            raise InputError(f"Settings file not found: {p}")
        user = json.loads(p.read_text(encoding="utf-8"))
        unknown = [k for k in user if k not in DEFAULTS]
        if unknown:
            raise InputError("Unknown setting(s): " + ", ".join(unknown))
        s.update(user)
    if s["target_cost_per_mql"] <= 0:
        raise InputError("target_cost_per_mql must be more than 0")
    return s


def _num(x):
    x = (x or "").strip().replace(",", "").replace("$", "")
    if x == "":
        return None
    try:
        return float(x)
    except ValueError:
        raise InputError(f"Not a number: {x!r}")


def read_ads(path, settings):
    """Return (rows, notes). Every row has period, channel, campaign, ad, objective and the numeric fields."""
    p = Path(path)
    if not p.exists():
        raise InputError(f"File not found: {p}")
    with open(p, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        cols = [c.strip().lower() for c in (rd.fieldnames or [])]
        raw = [{(k or "").strip().lower(): (v or "") for k, v in r.items()} for r in rd]
    notes = []
    if "week" in cols and "ad" in cols:
        mode, pcol = "ad-level weekly file", "week"
    elif "month" in cols and "asset" in cols:
        mode, pcol = "Reporting Agent source table (month by channel by asset)", "month"
        notes.append("This file has no ad-level or frequency detail, so creative ranking, fatigue and frequency checks are skipped.")
    else:
        raise InputError("The file needs either the columns week and ad (ad-level file) or month and asset (Reporting Agent source table). See docs/inputs.md.")
    missing = [c for c in ("channel", "spend") if c not in cols]
    if missing:
        raise InputError("Missing column(s): " + ", ".join(missing))
    rows = []
    for r in raw:
        if not r.get("channel", "").strip():
            continue
        ch = r["channel"].strip()
        obj = r.get("objective", "").strip().lower() or settings["objective_by_channel"].get(ch) or settings["objective_by_channel"].get(ch.lower()) or settings["default_objective"]
        if obj not in OBJECTIVES:
            raise InputError(f"Objective must be lead_gen or awareness, not {obj!r}")
        row = {
            "period": r[pcol].strip(),
            "channel": ch,
            "campaign": r.get("campaign", "").strip() or r.get("asset", "").strip(),
            "ad": r.get("ad", "").strip() or r.get("asset", "").strip(),
            "objective": obj,
        }
        for k in NUMERIC:
            row[k] = _num(r.get(k, ""))
        if row["spend"] is None:
            raise InputError(f"Spend is blank for {row['channel']} / {row['ad']} in {row['period']}")
        rows.append(row)
    if not rows:
        raise InputError("The file has no data rows.")
    if mode.startswith("Reporting") and not any(r["campaign"] for r in rows):
        raise InputError("No assets found.")
    return rows, mode, notes
