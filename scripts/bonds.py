"""Research calculator for fixed-rate bonds. Prints a JSON report."""
import argparse
from datetime import date
import json
from pathlib import Path

from src.valuation.credit import corporate_bond, credit_report
from src.valuation.curves import curve_on, load_table
from src.valuation.pricing import BondPV, treasury_catalog
from src.valuation.risk import risk
from src.valuation.scenarios import scenarios
from src.valuation.scan import scan


def run(args):
    source = "cmt" if args.cmt else "fed"
    table = load_table(args.cmt or args.fed, source)
    curve = curve_on(table, args.as_of, source)
    result = {"as_of": str(args.as_of), "curve": type(curve).__name__,
              "notice": "Research model value. No live quotes or trading."}
    if args.action == "corporate":
        bond = corporate_bond(curve, args.issued, args.maturity, args.coupon, args.face, args.day_count)
        result["day_count"] = args.day_count
        result.update(credit_report(bond, curve, spread_bp=args.z_bp, clean=args.clean,
                                    hazard_pct=args.hazard_pct, recovery_pct=args.recovery_pct))
        return result
    notes = treasury_catalog(args.catalog, args.as_of)
    if args.action == "scan":
        result["ranked_by_absolute_residual_bp_dv01"] = scan(notes, curve, args.quotes)
        return result
    key = args.cusip.upper().strip()
    if key not in notes:
        raise ValueError(f"Unknown CUSIP {key}. Supply a dated --catalog with this security.")
    bond = BondPV.build(notes[key], curve, args.face)
    result.update(bond.summary())
    if args.action == "risk":
        result["risk"] = risk(bond)
    if args.action == "scenario":
        result.update(scenarios(bond, table, source, args.bp, None if args.no_pca else args.window))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("price", "risk", "scenario", "scan", "corporate"):
        p = commands.add_parser(name)
        p.add_argument("--as-of", type=date.fromisoformat, required=True)
        source = p.add_mutually_exclusive_group()
        source.add_argument("--fed", type=Path, default=Path("feds200628.csv"))
        source.add_argument("--cmt", type=Path, help="Treasury daily par CSV")
        if name != "scan":
            p.add_argument("--face", type=float, default=1000)
        if name == "corporate":
            p.add_argument("--issued", type=date.fromisoformat, required=True)
            p.add_argument("--maturity", type=date.fromisoformat, required=True)
            p.add_argument("--coupon", type=float, required=True, help="Annual percent")
            p.add_argument("--day-count", choices=("30e-360", "act-act"), default="30e-360")
            mode = p.add_mutually_exclusive_group(required=True)
            mode.add_argument("--z-bp", type=float)
            mode.add_argument("--clean", type=float, help="Market clean price per $100")
            mode.add_argument("--hazard-pct", type=float)
            p.add_argument("--recovery-pct", type=float)
            continue
        p.add_argument("--catalog", type=Path, help="Auction JSON. Built-in example is 91282CJJ1.")
        if name == "scan":
            p.add_argument("--quotes", type=Path, required=True)
            continue
        p.add_argument("--cusip", required=True)
        if name == "scenario":
            p.add_argument("--bp", type=float, default=25)
            p.add_argument("--window", type=int, default=252)
            p.add_argument("--no-pca", action="store_true")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(run(args), indent=2, allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, ArithmeticError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
