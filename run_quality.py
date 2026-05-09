#!/usr/bin/env python
"""
Data quality CLI - inspect, report, and repair data.

Usage:
    python run_quality.py inspect --start 20250102 --end 20250509
    python run_quality.py report --start 20250102 --end 20250509 --format csv -o report.csv
    python run_quality.py repair --table longhu_history --date 20250401
    python run_quality.py repair --table longhu_history --start 20250102 --end 20250509 --dry-run
    python run_quality.py summary --start 20250102
    python run_quality.py history --table longhu_history
"""

import argparse
import sys
from datetime import datetime, timedelta

from quality.inspector import DataQualityInspector
from quality.reporter import ReportGenerator
from quality.repair import DataRepairer


def cmd_inspect(args):
    insp = DataQualityInspector()
    try:
        results = insp.inspect(args.start, args.end, tables=args.tables)
        passed = sum(1 for r in results if r.status == "pass")
        failed = sum(1 for r in results if r.status == "fail")
        errors = sum(1 for r in results if r.status == "error")

        print(f"\n{'=' * 50}")
        print(f"Inspection complete: {args.start} ~ {args.end or 'yesterday'}")
        print(f"{'=' * 50}")
        print(f"  Total checks: {len(results)}")
        print(f"  Passed:       {passed}")
        print(f"  Failed:       {failed}")
        print(f"  Errors:       {errors}")

        if failed > 0:
            print(f"\n  Failed rules:")
            for r in results:
                if r.status == "fail":
                    print(f"    [{r.severity.upper()}] {r.date} {r.table}.{r.rule_name}")
                    print(f"      {r.message}")
    finally:
        insp.close()

    return 1 if failed > 0 else 0


def cmd_report(args):
    insp = DataQualityInspector()
    try:
        reporter = ReportGenerator(insp)
        end = args.end or (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")

        if args.format == "json":
            n = reporter.export_json(args.start, end, args.output)
        elif args.format == "csv":
            n = reporter.export_csv(args.start, end, args.output)
        elif args.format == "html":
            n = reporter.export_html_summary(args.start, end, args.output)
        else:
            print(f"Unknown format: {args.format}")
            return 1

        print(f"Report written to {args.output} ({n} records)")
    finally:
        insp.close()
    return 0


def cmd_summary(args):
    insp = DataQualityInspector()
    try:
        summary = insp.get_summary(args.start, args.end)
        print(f"\n{'=' * 50}")
        print(f"Quality Summary: {args.start} ~ {args.end or 'now'}")
        print(f"{'=' * 50}")
        print(f"  Days inspected: {summary['total_days']}")
        print(f"  Days passed:    {summary['pass_days']}")
        print(f"  Days failed:    {summary['fail_days']}")
        print(f"  Pass rate:      {summary['pass_rate']}%")
        print(f"  Rule failures:  {summary['total_failures']}")
    finally:
        insp.close()
    return 0


def cmd_repair(args):
    repairer = DataRepairer()
    failed_count = 0
    try:
        if args.date:
            entry = repairer.repair_date(args.table, args.date, args.concurrency)
            print(f"\nRepair {entry.table} {entry.date}: {entry.status}")
            print(f"  {entry.message}")
            return 0 if entry.status == "success" else 1

        if args.dry_run:
            entries = repairer.repair_range(args.table, args.start, args.end,
                                            args.concurrency, dry_run=True)
            return 0

        entries = repairer.repair_range(args.table, args.start, args.end, args.concurrency)
        success = sum(1 for e in entries if e.status == "success")
        failed_count = sum(1 for e in entries if e.status != "success")

        print(f"\nRepair complete for {args.table}: {args.start} ~ {args.end}")
        print(f"  Success: {success}")
        print(f"  Failed:  {failed_count}")

        for e in entries:
            print(f"  [{e.status}] {e.date}: {e.message}")

    finally:
        repairer.close()
    return 0 if failed_count == 0 else 1


def cmd_history(args):
    repairer = DataRepairer()
    try:
        records = repairer.get_repair_history(args.table, args.limit)
        if not records:
            print("No repair history found")
            return 0
        print(f"\nRepair History (last {len(records)}):")
        print(f"{'Date':<12} {'Table':<20} {'Status':<10} {'Timestamp':<22} Message")
        print("-" * 80)
        for r in records:
            print(f"{r['date']:<12} {r['table']:<20} {r['status']:<10} "
                  f"{r['timestamp'].strftime('%Y-%m-%d %H:%M:%S'):<22} {r['message'][:50]}")
    finally:
        repairer.close()
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Alpha Data Quality Management System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # inspect
    p_inspect = sub.add_parser("inspect", help="Run quality checks on date range")
    p_inspect.add_argument("--start", default="20250102", help="Start date YYYYMMDD")
    p_inspect.add_argument("--end", help="End date YYYYMMDD (default: yesterday)")
    p_inspect.add_argument("--tables", nargs="+", help="Tables to check (default: all)")

    # report
    p_report = sub.add_parser("report", help="Generate quality report")
    p_report.add_argument("--start", default="20250102", help="Start date")
    p_report.add_argument("--end", help="End date")
    p_report.add_argument("--format", default="html", choices=["json", "csv", "html"])
    p_report.add_argument("-o", "--output", default="quality_report.html", help="Output file")

    # summary
    p_summary = sub.add_parser("summary", help="Show quality summary")
    p_summary.add_argument("--start", default="20250102")
    p_summary.add_argument("--end")

    # repair
    p_repair = sub.add_parser("repair", help="Repair data for table/date")
    p_repair.add_argument("--table", required=True, help="Collection name")
    p_repair.add_argument("--date", help="Single date YYYYMMDD")
    p_repair.add_argument("--start", help="Start date for range repair")
    p_repair.add_argument("--end", help="End date for range repair")
    p_repair.add_argument("--concurrency", type=int, default=5, help="API concurrency")
    p_repair.add_argument("--dry-run", action="store_true", help="Preview only")

    # history
    p_history = sub.add_parser("history", help="Show repair history")
    p_history.add_argument("--table", help="Filter by table")
    p_history.add_argument("--limit", type=int, default=50)

    args = parser.parse_args()

    commands = {
        "inspect": cmd_inspect,
        "report": cmd_report,
        "summary": cmd_summary,
        "repair": cmd_repair,
        "history": cmd_history,
    }

    sys.exit(commands[args.command](args))


if __name__ == "__main__":
    main()
