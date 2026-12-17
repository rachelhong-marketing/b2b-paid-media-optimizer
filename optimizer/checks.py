"""Every check and every number. Python does the counting; nothing is estimated by hand."""
from collections import defaultdict


def n(x):
    return x or 0.0


def group(rows):
    g = defaultdict(list)
    for r in rows:
        g[(r["channel"], r["campaign"], r["ad"], r["objective"])].append(r)
    for k in g:
        g[k].sort(key=lambda r: r["period"])
    return g


def confidence(mqls, spend, target):
    if mqls >= 5 or (mqls == 0 and spend >= 4 * target):
        return "High"
    if mqls >= 2 or (mqls == 0 and spend >= 2 * target):
        return "Medium"
    return "Low"


def trust(rows):
    """Data problems that must be fixed before anyone cuts anything. Returns {channel: reason} and notes."""
    held, notes = {}, []
    ch = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        if r["objective"] == "lead_gen":
            ch[r["channel"]][0] += n(r["spend"])
            ch[r["channel"]][1] += n(r["leads"])
    for c, (sp, ld) in ch.items():
        if sp > 0 and ld == 0:
            held[c] = f"{c} has spend but no leads at all. That usually means a tracking or mapping problem, not a performance problem."
    unmapped = sorted({f"{r['channel']} / {r['ad']}" for r in rows if "[UNMAPPED]" in (r["ad"] + r["campaign"])})
    for u in unmapped:
        notes.append(f"{u} is marked [UNMAPPED] in the source table. Fix the mapping in the Reporting Agent first.")
    return held, unmapped, notes


def lead_gen(rows, s, held):
    t = s["target_cost_per_mql"]
    out = []
    for (ch, camp, ad, obj), rs in group([r for r in rows if r["objective"] == "lead_gen"]).items():
        spend = sum(n(r["spend"]) for r in rs)
        leads = sum(n(r["leads"]) for r in rs)
        mqls = sum(n(r["mqls"]) for r in rs)
        sqls = sum(n(r["sqls"]) for r in rs)
        cpm = spend / mqls if mqls else None
        rec = dict(channel=ch, campaign=camp, ad=ad, spend=spend, week_spend=n(rs[-1]["spend"]), leads=leads, mqls=mqls, sqls=sqls,
                   cost_per_mql=cpm, status="OK", note="", confidence=confidence(mqls, spend, t), periods=len(rs), fatigue=None)
        if spend == 0:
            rec.update(status="NO SPEND", note="No spend in this period, nothing to judge", confidence="")
        elif ch in held or "[UNMAPPED]" in (ad + camp):
            rec.update(status="HOLD", note="Fix the data first. " + held.get(ch, "Unmapped in the source table."), confidence="")
        elif mqls == 0 and spend >= s["min_spend_multiple"] * t:
            rec.update(status="CUT", note=f"${spend:,.0f} spent, {leads:.0f} {'lead' if leads == 1 else 'leads'}, 0 MQLs")
        elif mqls == 0:
            rec.update(status="WATCH", note=f"${spend:,.0f} spent and no MQLs yet. Too early: judging starts at ${s['min_spend_multiple'] * t:,.0f}", confidence="Low")
        elif cpm > s["flag_above_multiple"] * t and spend >= s["min_spend_multiple"] * t:
            rec.update(status="REDUCE", note=f"${cpm:,.0f} per MQL is {cpm / t:.1f}x your ${t:,.0f} target")
        elif cpm <= t and mqls >= s["min_mqls_to_pick_winner"]:
            rec.update(status="STRONG", note=f"${cpm:,.0f} per MQL, under your ${t:,.0f} target")
        elif cpm <= t:
            rec.update(status="STRONG (small sample)", note=f"${cpm:,.0f} per MQL but only {mqls:.0f} {'MQL' if mqls == 1 else 'MQLs'}, too few to call a winner")
        elif cpm > s["flag_above_multiple"] * t:
            rec.update(status="WATCH", note=f"${cpm:,.0f} per MQL is above target, but spend is under ${s['min_spend_multiple'] * t:,.0f}, so it is too early to cut")
        else:
            rec.update(status="WATCH", note=f"${cpm:,.0f} per MQL, above your ${t:,.0f} target but within {s['flag_above_multiple']}x")
        rec["fatigue"] = fatigue(rs, s) if rec["status"] not in ("HOLD", "NO SPEND") else None
        out.append(rec)
    return out


def fatigue(rs, s):
    """Same spend, falling results. Needs at least four periods."""
    if len(rs) < 4:
        return None
    h = len(rs) // 2
    a, b = rs[:h], rs[h:]
    sp1, sp2 = sum(n(r["spend"]) for r in a), sum(n(r["spend"]) for r in b)
    l1, l2 = sum(n(r["leads"]) for r in a), sum(n(r["leads"]) for r in b)
    i1, i2 = sum(n(r["impressions"]) for r in a), sum(n(r["impressions"]) for r in b)
    k1, k2 = sum(n(r["clicks"]) for r in a), sum(n(r["clicks"]) for r in b)
    if not (sp1 and l1 and i1 and i2):
        return None
    c1, c2 = k1 / i1, k2 / i2
    drop, cdrop = (1 - l2 / l1) * 100, ((1 - c2 / c1) * 100 if c1 else 0)
    if abs(sp2 / sp1 - 1) <= 0.10 and drop >= s["fatigue_drop_pct"] and cdrop >= s["fatigue_ctr_drop_pct"]:
        return dict(drop=drop, ctr_drop=cdrop)
    return None


def awareness(rows, s):
    out = []
    for (ch, camp, ad, obj), rs in group([r for r in rows if r["objective"] == "awareness"]).items():
        spend = sum(n(r["spend"]) for r in rs)
        imp = sum(n(r["impressions"]) for r in rs)
        clk = sum(n(r["clicks"]) for r in rs)
        cpm = spend / imp * 1000 if imp else None
        ctr = clk / imp * 100 if imp else None
        fr = rs[-1]["frequency"]
        tgt = s["target_cpm"].get(ch) or s["target_cpm"].get(ch.lower())
        issues = []
        if spend == 0:
            out.append(dict(channel=ch, campaign=camp, ad=ad, spend=0, week_spend=0, impressions=imp, cpm=None, target_cpm=tgt, ctr=None, frequency=fr, status="NO SPEND", note="No spend in this period", issues=[]))
            continue
        if not imp:
            out.append(dict(channel=ch, campaign=camp, ad=ad, spend=spend, week_spend=n(rs[-1]["spend"]), impressions=0, cpm=None, target_cpm=tgt, ctr=None, frequency=fr, status="HOLD", note="Spend but no impressions in the file. Check the export.", issues=[]))
            continue
        if tgt and cpm > s["cpm_flag_multiple"] * tgt:
            issues.append(f"CPM ${cpm:,.0f} is {cpm / tgt:.1f}x the ${tgt:g} target")
        if ctr is not None and ctr < s["min_ctr_pct"]:
            issues.append(f"click rate {ctr:.2f}% is under the {s['min_ctr_pct']:g}% floor")
        if fr is not None and fr > s["max_weekly_frequency"]:
            issues.append(f"frequency {fr:.1f} is over {s['max_weekly_frequency']:g}")
        if issues:
            status, note = "FIX", "; ".join(issues)
        elif tgt and cpm <= tgt:
            status, note = "STRONG", f"CPM ${cpm:,.0f} vs ${tgt:g} target, click rate {ctr:.2f}%"
        else:
            status, note = "OK", f"CPM ${cpm:,.0f}" + (f" vs ${tgt:g} target" if tgt else " (no target set)") + f", click rate {ctr:.2f}%"
        out.append(dict(channel=ch, campaign=camp, ad=ad, spend=spend, week_spend=n(rs[-1]["spend"]), impressions=imp, cpm=cpm, target_cpm=tgt, ctr=ctr, frequency=fr, status=status, note=note, issues=issues))
    return out


def protected(rec, s):
    text = (rec["campaign"] + " " + rec["ad"]).lower()
    return any(w.lower() in text for w in s["protect_from_scaling"])


def reallocate(lead, s):
    """Move money only among lead gen ads, within a cap. Receivers must be a clear winner and not protected."""
    live = [r for r in lead if r["status"] not in ("HOLD", "NO SPEND")]
    total = sum(r["week_spend"] for r in live)
    cap = total * s["max_budget_shift_pct"] / 100
    srcs = sorted([r for r in live if r["status"] == "CUT"], key=lambda r: -r["week_spend"]) + \
           sorted([r for r in live if r["status"] == "REDUCE"], key=lambda r: -(r["cost_per_mql"] or 0))
    moves, pool, skipped = [], 0.0, []
    for r in srcs:
        take = min(r["week_spend"], cap - pool)
        if take < 100:
            skipped.append(r)
            continue
        moves.append((r, take))
        pool += take
    dests = sorted([r for r in live if r["status"] == "STRONG" and not protected(r, s)], key=lambda r: r["cost_per_mql"])
    adds, left = [], pool
    for r in dests:
        add = min(r["week_spend"] * s["max_increase_pct"] / 100, left)
        if add < 1:
            continue
        adds.append((r, add))
        left -= add
    lost = sum(m / r["cost_per_mql"] for r, m in moves if r["cost_per_mql"])
    gain = lambda f: sum(a / r["cost_per_mql"] * f for r, a in adds)
    return dict(total=total, cap=cap, pool=pool, moved=pool - left, left=left, moves=moves, adds=adds, skipped=skipped,
                low=gain(s["expected_efficiency_low"]) - lost, high=gain(s["expected_efficiency_high"]) - lost)


NAMES = {"linkedin": "LinkedIn", "google": "Google", "meta": "Meta", "display": "Display", "bing": "Bing"}


def label(r):
    ch = NAMES.get(r["channel"].lower(), r["channel"])
    return f"{ch}: {r['ad']}"


def actions(lead, aware, plan, s):
    """Plain-English actions, most important first. Each is (action, where, why, effect, confidence)."""
    t = s["target_cost_per_mql"]
    A = []
    for r in sorted([r for r in lead if r["status"] == "CUT"], key=lambda r: -r["spend"]):
        A.append(("Pause", label(r), f"{r['note']}. That is {r['spend'] / t:.0f}x what one MQL should cost.", f"Frees ${r['week_spend']:,.0f} a week", r["confidence"]))
    for r in sorted([r for r in lead if r["status"] == "REDUCE"], key=lambda r: -(r["cost_per_mql"] or 0)):
        moved = any(x is r for x, _ in plan["moves"])
        if moved:
            extra = " Only 1 MQL, so treat the exact cost as rough." if r["mqls"] <= 1 else ""
            A.append(("Cut" if r["cost_per_mql"] > 3 * s["flag_above_multiple"] * t else "Reduce", label(r), r["note"] + "." + extra, f"Frees ${dict((id(x), m) for x, m in plan['moves'])[id(r)]:,.0f} a week", r["confidence"]))
        else:
            A.append(("Reduce next week", label(r), r["note"] + f". Not moved this week: the {s['max_budget_shift_pct']}% move cap leaves no room for it.", "Review next week", r["confidence"]))
    for r in lead:
        if r["fatigue"]:
            f = r["fatigue"]
            A.append(("Refresh the creative", label(r), f"Spend held steady, but leads fell {f['drop']:.0f}% and click rate fell {f['ctr_drop']:.0f}% between the first and second half of the period. Swap in a new version of the creative.", "Stops a slow decline", "Medium"))
    for r, a in plan["adds"]:
        A.append(("Add budget", label(r), f"${r['cost_per_mql']:,.0f} per MQL against a ${t:,.0f} target. Add ${a:,.0f} a week.", "More MQLs at a good cost", r["confidence"]))
    for r in aware:
        if r["status"] == "FIX":
            fix = []
            if any("frequency" in i for i in r["issues"]):
                fix.append("People are seeing it too often. Narrow how often it shows, widen the audience, or add a second creative.")
            if any("click rate" in i for i in r["issues"]):
                fix.append("Test a new creative.")
            if any("CPM" in i for i in r["issues"]):
                fix.append("Check the audience size and bid.")
            A.append(("Fix (awareness)", label(r), r["note"] + ". " + " ".join(fix), "Better reach for the money", "High" if len(r["issues"]) > 1 else "Medium"))
    return A


def test_ideas(lead, aware, s):
    """Ideas to hand to the Test Planner (step 6). Each is a change, a reason and what to read."""
    T = []
    for r in lead:
        if r["fatigue"]:
            T.append((label(r), "New creative against the current one, same audience", "Results fell while spend stayed flat", "cost per MQL"))
    for r in lead:
        if r["status"] == "CUT":
            T.append((label(r), "A different offer or a smaller audience", r["note"], "cost per MQL"))
    for r in aware:
        if r["status"] == "FIX" and any("frequency" in i for i in r["issues"]):
            T.append((label(r), "A second video, same audience", "Frequency is high, so people may be tired of one video", "click rate and frequency"))
        elif r["status"] == "FIX" and any("click rate" in i for i in r["issues"]):
            T.append((label(r), "A new banner or headline", "Click rate is under the floor", "click rate"))
    return T[:5]
