# quality/inspector.py
"""Data quality inspector - scans date ranges using MongoDB aggregation."""

import logging
from datetime import datetime, timedelta
from typing import Callable

from pymongo import MongoClient
from tqdm import tqdm

from quality.rules import RuleResult, get_rules
from utils.price import get_trade_date_list

logger = logging.getLogger('quality.inspector')


# ── Aggregation pipelines ──────────────────────────────────────

def _build_daily_count_pipeline(day_start, day_end):
    return [
        {"$match": {"cal_date": {"$gte": day_start, "$lt": day_end}}},
        {"$group": {"_id": None, "total_records": {"$sum": 1}}},
    ]


def _build_unique_codes_pipeline(day_start, day_end):
    return [
        {"$match": {"cal_date": {"$gte": day_start, "$lt": day_end}}},
        {"$group": {"_id": "$代码", "records": {"$sum": 1}}},
        {"$group": {
            "_id": None,
            "unique_codes": {"$sum": 1},
            "total_records": {"$sum": "$records"},
        }},
    ]


def _build_interval_count_pipeline(day_start, day_end):
    return [
        {"$match": {"cal_date": {"$gte": day_start, "$lt": day_end}}},
        {"$group": {"_id": {"start": "$start_time", "end": "$end_time"}, "count": {"$sum": 1}}},
        {"$group": {"_id": None, "intervals": {"$sum": 1}}},
    ]


def _build_anomaly_pipeline(day_start, day_end, field: str, anomaly_value):
    return [
        {"$match": {"cal_date": {"$gte": day_start, "$lt": day_end}}},
        {"$group": {
            "_id": None,
            "total_records": {"$sum": 1},
            "anomaly_count": {"$sum": {"$cond": [{"$eq": [f"${field}", anomaly_value]}, 1, 0]}},
        }},
    ]


# ── Stats collector for each table ─────────────────────────────

TABLE_CONFIG = {
    "longhu_history": {
        "check_types": ["unique_codes", "interval_count", "anomaly_pct"],
        "anomaly_field": "人气值",
        "anomaly_value": 2000,
    },
    "concept_history": {
        "check_types": ["daily_count"],
    },
    "concept_plate_history": {
        "check_types": ["daily_count"],
    },
    "concept": {
        "check_types": ["daily_count"],
    },
    "concept_plate": {
        "check_types": ["daily_count"],
    },
    "plate_stock": {
        "check_types": ["daily_count"],
    },
    "limit_up_hist": {
        "check_types": ["daily_count"],
    },
    "market_hist": {
        "check_types": ["daily_count"],
    },
}


def collect_stats(db, table: str, day_start: datetime, day_end: datetime) -> dict:
    """Run aggregation pipelines for a table-date and return stats dict."""
    config = TABLE_CONFIG.get(table)
    if not config:
        return {"total_records": 0}

    stats = {}

    for check_type in config["check_types"]:
        if check_type == "unique_codes":
            result = list(db[table].aggregate(_build_unique_codes_pipeline(day_start, day_end)))
            if result:
                stats["unique_codes"] = result[0].get("unique_codes", 0)
                stats["total_records"] = result[0].get("total_records", 0)

        elif check_type == "interval_count":
            result = list(db[table].aggregate(_build_interval_count_pipeline(day_start, day_end)))
            if result:
                stats["intervals"] = result[0].get("intervals", 0)

        elif check_type == "anomaly_pct":
            field = config.get("anomaly_field")
            value = config.get("anomaly_value")
            result = list(db[table].aggregate(_build_anomaly_pipeline(day_start, day_end, field, value)))
            if result:
                stats["total_records"] = result[0].get("total_records", 0)
                stats["anomaly_count"] = result[0].get("anomaly_count", 0)

        elif check_type == "daily_count":
            result = list(db[table].aggregate(_build_daily_count_pipeline(day_start, day_end)))
            if result:
                stats["total_records"] = result[0].get("total_records", 0)
            else:
                stats["total_records"] = 0

    return stats


# ── Inspector ──────────────────────────────────────────────────

class DataQualityInspector:
    """Scan date range and check quality rules against all tables."""

    def __init__(self, mongo_uri: str = "mongodb://localhost:27017/"):
        self.client = MongoClient(mongo_uri)
        self.db = self.client["kaipanla"]
        self.results_collection = self.client["quant"]["quality_reports"]

    def inspect(self,
                start_date: str,
                end_date: str | None = None,
                tables: list[str] | None = None,
                progress_callback: Callable | None = None) -> list[RuleResult]:
        """Run all quality checks over a date range.

        Args:
            start_date: YYYYMMDD
            end_date: YYYYMMDD, defaults to yesterday
            tables: subset of tables, defaults to all

        Returns:
            List of RuleResult for every (date, table, rule) combination.
        """
        if end_date is None:
            end_date = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")

        trade_dates = get_trade_date_list(start_date)
        trade_dates = [d for d in trade_dates if d.strftime("%Y%m%d") <= end_date]

        active_tables = tables or list(TABLE_CONFIG.keys())
        all_results: list[RuleResult] = []

        pbar = tqdm(total=len(trade_dates) * len(active_tables),
                     desc="Inspecting data quality")

        for day in trade_dates:
            date_str = day.strftime("%Y%m%d")
            day_start = datetime(day.year, day.month, day.day)
            day_end = day_start + timedelta(days=1)

            for table in active_tables:
                stats = collect_stats(self.db, table, day_start, day_end)
                rules = get_rules(table)

                for rule in rules:
                    result = rule.check(stats, date_str)
                    all_results.append(result)

                pbar.update(1)
                if progress_callback:
                    progress_callback(date_str, table, stats)

        pbar.close()
        self._save_results(all_results)
        return all_results

    def _save_results(self, results: list[RuleResult]):
        """Persist inspection results to MongoDB."""
        if not results:
            return

        from collections import defaultdict
        by_date: dict[str, list[RuleResult]] = defaultdict(list)
        for r in results:
            by_date[r.date].append(r)

        for date_str, day_results in by_date.items():
            doc = {
                "date": date_str,
                "inspected_at": datetime.now(),
                "total_rules": len(day_results),
                "passed": sum(1 for r in day_results if r.status == "pass"),
                "failed": sum(1 for r in day_results if r.status == "fail"),
                "errors": sum(1 for r in day_results if r.status == "error"),
                "overall_pass": all(r.status == "pass" for r in day_results),
                "details": [
                    {
                        "table": r.table,
                        "rule_name": r.rule_name,
                        "status": r.status,
                        "measured": r.measured,
                        "threshold": r.threshold,
                        "message": r.message,
                        "severity": r.severity,
                    }
                    for r in day_results
                ],
            }
            self.results_collection.replace_one(
                {"date": date_str},
                doc,
                upsert=True,
            )

    def get_summary(self, start_date: str, end_date: str | None = None) -> dict:
        """Get quality summary from stored reports."""
        query = {}
        if start_date:
            query["date"] = {"$gte": start_date}
        if end_date:
            end_query = query.get("date", {})
            end_query["$lte"] = end_date
            query["date"] = end_query

        cursor = self.results_collection.find(query).sort("date", 1)
        results = list(cursor)

        total_days = len(results)
        pass_days = sum(1 for r in results if r.get("overall_pass"))
        total_failures = sum(r.get("failed", 0) for r in results)

        return {
            "total_days": total_days,
            "pass_days": pass_days,
            "fail_days": total_days - pass_days,
            "pass_rate": round(pass_days / max(total_days, 1) * 100, 1),
            "total_failures": total_failures,
        }

    def close(self):
        self.client.close()
