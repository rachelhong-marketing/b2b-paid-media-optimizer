"""Writes the weekly Excel workbook, the Word report and a findings CSV."""
import csv
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from docx import Document
from docx.shared import Pt

from . import checks

FILL = {"CUT": "F8D7DA", "REDUCE": "FDE9C9", "FIX": "FDE9C9", "HOLD": "E2E3E5", "WATCH": "FFF6D6", "STRONG": "D9EAD3", "STRONG (small sample)": "E8F1DC"}
HEAD = PatternFill("solid", fgColor="0F2245")


def _sheet(ws, head, data, widths, status_col=None):
    ws.append(head)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for r in data:
        ws.append(r)
    for i, w in enumerate(widths):
        ws.column_dimensions[chr(65 + i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        if status_col is not None and row[status_col].value in FILL:
            row[status_col].fill = PatternFill("solid", fgColor=FILL[row[status_col].value])
    ws.freeze_panes = "A2"


def summarize(rows, s, mode, notes):
    held, unmapped, trust_notes = checks.trust(rows)
    lead = checks.lead_gen(rows, s, held)
    aware = checks.awareness(rows, s)
    plan = checks.reallocate(lead, s)
    A = checks.actions(lead, aware, plan, s)
    T = checks.test_ideas(lead, aware, s)
    periods = sorted({r["period"] for r in rows})
    data_notes = list(notes) + trust_notes + list(held.values())
    return dict(lead=lead, aware=aware, plan=plan, actions=A, tests=T, periods=periods, notes=data_notes, mode=mode, settings=s)


def write_all(res, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    s, lead, aware, plan, A, T = res["settings"], res["lead"], res["aware"], res["plan"], res["actions"], res["tests"]
    last = res["periods"][-1]
    span = f"{res['periods'][0]} to {last}" if len(res["periods"]) > 1 else last
    tag = last.replace("/", "-")
    paths = {}

    # Excel
    wb = Workbook()
    ws = wb.active
    ws.title = "This week's actions"
    _sheet(ws, ["#", "Action", "Where", "Why", "What it does", "Confidence"], [[i + 1, *a] for i, a in enumerate(A)] or [["", "Nothing to change", "", "", "", ""]], [5, 20, 34, 72, 28, 12])
    ws2 = wb.create_sheet("Lead gen scorecard")
    order = sorted(lead, key=lambda r: (r["cost_per_mql"] is None, -(r["cost_per_mql"] or 0)))
    _sheet(ws2, ["Channel", "Campaign", "Ad", "Spend", "Leads", "MQLs", "SQLs", "Cost per MQL", "Status", "Why", "Confidence"],
           [[r["channel"], r["campaign"], r["ad"], round(r["spend"], 2), r["leads"], r["mqls"], r["sqls"], round(r["cost_per_mql"]) if r["cost_per_mql"] else "none", r["status"], r["note"], r["confidence"]] for r in order],
           [10, 28, 28, 12, 8, 8, 8, 13, 20, 52, 12], status_col=8)
    ws3 = wb.create_sheet("Awareness scorecard")
    _sheet(ws3, ["Channel", "Campaign", "Ad", "Spend", "Impressions", "CPM", "Target CPM", "Click rate %", "Frequency (latest)", "Status", "Why"],
           [[r["channel"], r["campaign"], r["ad"], round(r["spend"], 2), int(r["impressions"]), round(r["cpm"], 1) if r["cpm"] else "", r["target_cpm"] or "", round(r["ctr"], 2) if r["ctr"] is not None else "", r["frequency"] if r["frequency"] is not None else "", r["status"], r["note"]] for r in aware],
           [10, 26, 26, 12, 13, 8, 11, 12, 14, 10, 58], status_col=9)
    ws4 = wb.create_sheet("Budget moves")
    mv = [["Take from", checks.label(r), -m] for r, m in plan["moves"]] + [["Give to", checks.label(r), a] for r, a in plan["adds"]]
    _sheet(ws4, ["", "Ad", "Weekly $"], mv or [["No moves", "", ""]], [12, 44, 12])
    ws4.append([])
    ws4.append(["Cap", f"{s['max_budget_shift_pct']}% of lead gen spend (${plan['cap']:,.0f} of ${plan['total']:,.0f})"])
    if plan["adds"]:
        ws4.append(["Expected change in MQLs a week", f"{plan['low']:+.1f} to {plan['high']:+.1f}", f"Low case: new money works {s['expected_efficiency_low']:.0%} as well as past results. High case: {s['expected_efficiency_high']:.0%}."])
    if plan["left"] > 1:
        ws4.append(["Not placed", f"${plan['left']:,.0f}", "No clear winner can take it. Hold it until one can."])
    ws5 = wb.create_sheet("Test ideas")
    _sheet(ws5, ["Where", "What to test", "Why", "Read it by"], [list(t) for t in T] or [["", "No test ideas this week", "", ""]], [34, 48, 50, 24])
    ws6 = wb.create_sheet("Data notes and settings")
    _sheet(ws6, ["Note"], [[x] for x in (res["notes"] or ["No data problems found."])] + [[""], ["Settings used"]] + [[f"{k}: {json.dumps(v)}"] for k, v in s.items()], [110])
    paths["xlsx"] = out / f"optimizer-actions-{tag}.xlsx"
    wb.save(paths["xlsx"])

    # CSV of every finding
    paths["csv"] = out / "findings.csv"
    with open(paths["csv"], "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["objective", "channel", "campaign", "ad", "spend", "mqls", "cost_per_mql", "status", "why", "confidence"])
        for r in lead:
            w.writerow(["lead_gen", r["channel"], r["campaign"], r["ad"], round(r["spend"], 2), r["mqls"], round(r["cost_per_mql"], 2) if r["cost_per_mql"] else "", r["status"], r["note"], r["confidence"]])
        for r in aware:
            w.writerow(["awareness", r["channel"], r["campaign"], r["ad"], round(r["spend"], 2), "", round(r["cpm"], 2) if r["cpm"] else "", r["status"], r["note"], ""])

    # Word
    d = Document()
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(11)
    d.add_heading(f"Paid Media Optimizer: actions for {span}", 1)
    d.add_paragraph(f"Input: {res['mode']}. Lead gen ads are judged on cost per MQL (marketing qualified lead) against your ${s['target_cost_per_mql']:,.0f} target. Awareness ads are judged on cost per thousand impressions (CPM), click rate and how often one person sees the ad. These are recommendations. Nothing in your ad accounts is changed.")
    if res["notes"]:
        d.add_heading("Fix the data first", 2)
        for x in res["notes"]:
            d.add_paragraph(x, style="List Bullet")
    main = [a for a in A if not a[0].startswith("Fix (awareness)")]
    aw = [a for a in A if a[0].startswith("Fix (awareness)")]
    d.add_heading("Lead gen: do these first", 2)
    if not main:
        d.add_paragraph("Nothing needs to change this week.")
    for a in main:
        p = d.add_paragraph(style="List Number")
        p.add_run(f"{a[0]}: {a[1]}. ").bold = True
        p.add_run(f"{a[2]} ({a[3]}. Confidence: {a[4] or 'n/a'}.)")
    if aw:
        d.add_heading("Awareness campaigns", 2)
        for a in aw:
            p = d.add_paragraph(style="List Bullet")
            p.add_run(f"{a[1]}. ").bold = True
            p.add_run(a[2])
    d.add_heading("Budget moves", 2)
    if plan["moves"] or plan["adds"]:
        d.add_paragraph(f"Cap: {s['max_budget_shift_pct']}% of lead gen spend (${plan['cap']:,.0f} of ${plan['total']:,.0f}). Take ${plan['pool']:,.0f}, place ${plan['moved']:,.0f}." + (f" Expected change: {plan['low']:+.1f} to {plan['high']:+.1f} MQLs a week." if plan["adds"] else ""))
        if plan["left"] > 1:
            d.add_paragraph(f"${plan['left']:,.0f} has no clear winner to go to, so hold it.")
    else:
        d.add_paragraph("No budget moves this week.")
    if T:
        d.add_heading("Test ideas for the Test Planner", 2)
        for t in T:
            d.add_paragraph(f"{t[0]}: {t[1]}. Why: {t[2]}. Read it by {t[3]}.", style="List Bullet")
    d.add_heading("What this did not judge", 2)
    prot = [checks.label(r) for r in lead if r["status"].startswith("STRONG") and checks.protected(r, s)]
    d.add_paragraph("Awareness ads are never marked as wasted for having no leads." + (f" {', '.join(prot)} looks cheap, but searches like these come from people who already know you, so it is not a reason to add budget." if prot else ""))
    small = [checks.label(r) for r in lead if r["status"] == "STRONG (small sample)"]
    if small:
        d.add_paragraph("Too few MQLs to call a winner: " + ", ".join(small) + ".")
    d.add_paragraph("Before acting, confirm the Reporting Agent's tracking checks were clean for this period.")
    paths["docx"] = out / f"optimizer-report-{tag}.docx"
    d.save(paths["docx"])
    return paths
