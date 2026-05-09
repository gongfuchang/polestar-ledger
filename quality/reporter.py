# quality/reporter.py
"""Report generation - JSON, CSV, HTML from inspection results."""

import csv
import json
import os
from datetime import datetime

from quality.inspector import DataQualityInspector


class ReportGenerator:
    """Generate quality reports in multiple formats."""

    def __init__(self, inspector: DataQualityInspector):
        self.inspector = inspector
        self.db = inspector.client["quant"]

    def export_json(self, start_date: str, end_date: str, output_path: str) -> int:
        """Export all results as JSON."""
        query = {"date": {"$gte": start_date, "$lte": end_date}}
        results = list(self.db["quality_reports"].find(query, {"_id": 0}).sort("date", 1))
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2, default=str)
        return len(results)

    def export_csv(self, start_date: str, end_date: str, output_path: str) -> int:
        """Export all results as CSV (one row per rule per date)."""
        query = {"date": {"$gte": start_date, "$lte": end_date}}
        reports = list(self.db["quality_reports"].find(query).sort("date", 1))

        row_count = 0
        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["date", "table", "rule", "status", "measured", "threshold", "message", "severity"])
            for report in reports:
                date_str = report["date"]
                for detail in report.get("details", []):
                    writer.writerow([
                        date_str,
                        detail["table"],
                        detail["rule_name"],
                        detail["status"],
                        detail["measured"],
                        detail["threshold"],
                        detail["message"],
                        detail["severity"],
                    ])
                    row_count += 1
        return row_count

    def export_html_summary(self, start_date: str, end_date: str, output_path: str) -> int:
        """Generate a static HTML summary report."""
        query = {"date": {"$gte": start_date, "$lte": end_date}}
        reports = list(self.db["quality_reports"].find(query).sort("date", 1))

        pass_days = sum(1 for r in reports if r.get("overall_pass"))
        total_days = len(reports)
        total_failures = sum(r.get("failed", 0) for r in reports)

        # Build per-table summary
        table_stats: dict[str, dict] = {}
        for report in reports:
            for d in report.get("details", []):
                tbl = d["table"]
                if tbl not in table_stats:
                    table_stats[tbl] = {"total": 0, "pass": 0, "fail": 0}
                table_stats[tbl]["total"] += 1
                if d["status"] == "pass":
                    table_stats[tbl]["pass"] += 1
                else:
                    table_stats[tbl]["fail"] += 1

        rows_html = ""
        for tbl, st in sorted(table_stats.items()):
            pct = round(st["pass"] / max(st["total"], 1) * 100, 1)
            rows_html += f"""
            <tr>
                <td>{tbl}</td>
                <td>{st['total']}</td>
                <td>{st['pass']}</td>
                <td>{st['fail']}</td>
                <td>{pct}%</td>
            </tr>"""

        html = f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8">
<title>Data Quality Report {start_date} - {end_date}</title>
<style>
body {{ font-family: 'Microsoft YaHei', Arial, sans-serif; margin: 20px; }}
h1 {{ color: #333; border-bottom: 2px solid #2196F3; padding-bottom: 10px; }}
.summary {{ display: flex; gap: 20px; margin: 20px 0; }}
.card {{ padding: 20px; border-radius: 8px; color: white; text-align: center; flex: 1; }}
.card.green {{ background: #4CAF50; }}
.card.red {{ background: #f44336; }}
.card.blue {{ background: #2196F3; }}
.card .num {{ font-size: 32px; font-weight: bold; }}
table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
th, td {{ padding: 10px; text-align: left; border-bottom: 1px solid #ddd; }}
th {{ background: #2196F3; color: white; }}
tr:hover {{ background: #f5f5f5; }}
.fail {{ color: #f44336; }}
.pass {{ color: #4CAF50; }}
</style></head><body>
<h1>Data Quality Report</h1>
<p>Period: {start_date} ~ {end_date} | Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>
<div class="summary">
    <div class="card green"><div class="num">{pass_days}/{total_days}</div>Days Pass</div>
    <div class="card red"><div class="num">{total_failures}</div>Rule Failures</div>
    <div class="card blue"><div class="num">{round(pass_days/max(total_days,1)*100,1)}%</div>Pass Rate</div>
</div>
<h2>Per-Table Summary</h2>
<table><thead><tr><th>Table</th><th>Checks</th><th>Pass</th><th>Fail</th><th>Rate</th></tr></thead>
<tbody>{rows_html}</tbody></table>
<p class="footer">Alpha Data Quality System</p>
</body></html>"""

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)
        return len(reports)
