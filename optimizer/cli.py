"""Command line: check, run."""
import argparse
from pathlib import Path

from . import load, report


def main(argv=None):
    ap = argparse.ArgumentParser(prog="optimizer", description="Find waste, creative winners and budget moves in your ad results.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check the file and say what it can and cannot be used for")
    c.add_argument("file")
    c.add_argument("--settings")
    r = sub.add_parser("run", help="analyze the file and write the Excel workbook, Word report and findings CSV")
    r.add_argument("file")
    r.add_argument("--settings")
    r.add_argument("--out", default="my-output")
    a = ap.parse_args(argv)
    try:
        s = load.read_settings(a.settings)
        rows, mode, notes = load.read_ads(a.file, s)
    except load.InputError as e:
        print(f"Problem: {e}")
        return 2
    periods = sorted({x["period"] for x in rows})
    if a.cmd == "check":
        print(f"File: {a.file}\nShape: {mode}\nRows: {len(rows)}  Periods: {len(periods)} ({periods[0]} to {periods[-1]})")
        for obj in load.OBJECTIVES:
            k = {(x["channel"], x["ad"]) for x in rows if x["objective"] == obj}
            print(f"{obj}: {len(k)} ad(s)")
        for n_ in notes:
            print("Note:", n_)
        if len(periods) < 4:
            print("Note: fewer than 4 periods, so the creative fatigue check is skipped.")
        return 0
    res = report.summarize(rows, s, mode, notes)
    paths = report.write_all(res, a.out)
    print(f"{len(res['actions'])} action(s) for {periods[0]} to {periods[-1]}")
    for ac in res["actions"]:
        print(f"  {ac[0]}: {ac[1]}")
    for x in res["notes"]:
        print("  Data note:", x)
    for k, p in paths.items():
        print(f"Wrote {p}")
    return 0
