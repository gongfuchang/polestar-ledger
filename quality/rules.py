# quality/rules.py
from dataclasses import dataclass
from typing import Any


@dataclass
class RuleResult:
    """Result of checking a single rule for a single date."""
    date: str               # YYYYMMDD
    table: str              # collection name
    rule_name: str          # unique rule identifier
    status: str             # "pass" | "fail" | "error"
    measured: Any           # value measured
    threshold: Any          # expected threshold
    message: str            # human-readable
    severity: str           # "critical" | "warning" | "info"


@dataclass
class QualityRule:
    """Definition of a quality check rule."""
    name: str
    table: str
    description: str
    check_type: str          # "daily_count" | "unique_codes" | "interval_count" | "anomaly_pct" | "exact_count"
    threshold: Any
    comparison: str          # "gte" | "lte" | "eq" | "pct_lte"
    severity: str            # "critical" | "warning" | "info"
    enabled: bool = True

    def check(self, stats: dict, target_date: str) -> RuleResult:
        """Evaluate this rule against per-day collection stats."""
        measured = stats.get('total_records', 0)
        passed = False
        message = ""

        try:
            if self.check_type == 'daily_count':
                measured = stats.get('total_records', 0)
                if self.comparison == 'gte':
                    passed = measured >= self.threshold
                elif self.comparison == 'eq':
                    passed = measured == self.threshold
                message = f"{measured} records (threshold: {self.comparison} {self.threshold})"

            elif self.check_type == 'unique_codes':
                measured = stats.get('unique_codes', 0)
                if self.comparison == 'gte':
                    passed = measured >= self.threshold
                message = f"{measured} unique codes (threshold: {self.comparison} {self.threshold})"

            elif self.check_type == 'interval_count':
                measured = stats.get('intervals', 0)
                if self.comparison == 'eq':
                    passed = measured == self.threshold
                elif self.comparison == 'gte':
                    passed = measured >= self.threshold
                message = f"{measured} intervals (threshold: {self.comparison} {self.threshold})"

            elif self.check_type == 'anomaly_pct':
                total = stats.get('total_records', 0)
                anomaly = stats.get('anomaly_count', 0)
                measured = round(anomaly / max(total, 1) * 100, 2)
                if self.comparison == 'pct_lte':
                    passed = measured <= self.threshold
                message = f"{anomaly}/{total} records anomalous ({measured}%, threshold: <= {self.threshold}%)"

            elif self.check_type == 'exact_count':
                measured = stats.get('total_records', 0)
                passed = measured == self.threshold
                if not passed:
                    message = f"Expected exactly {self.threshold} records, got {measured}"
                else:
                    message = f"Exactly {self.threshold} records"

        except Exception as e:
            return RuleResult(
                date=target_date, table=self.table, rule_name=self.name,
                status="error", measured=str(e), threshold=self.threshold,
                message=str(e), severity=self.severity,
            )

        status = "pass" if passed else "fail"
        return RuleResult(
            date=target_date, table=self.table, rule_name=self.name,
            status=status, measured=measured, threshold=self.threshold,
            message=message, severity=self.severity,
        )


# ── Rule Registry ──────────────────────────────────────────────

ALL_RULES: list[QualityRule] = [
    # longhu_history
    QualityRule("longhu.unique_codes", "longhu_history",
                "每日去重代码数不低于5000", "unique_codes", 5000, "gte", "critical"),
    QualityRule("longhu.intervals", "longhu_history",
                "每日5分钟区间数等于49", "interval_count", 49, "eq", "critical"),
    QualityRule("longhu.popularity_anomaly", "longhu_history",
                "人气值=2000的异常记录占比不超过1%", "anomaly_pct", 1.0, "pct_lte", "critical"),

    # concept_history
    QualityRule("concept_hist.total_records", "concept_history",
                "每日记录数不低于10000", "daily_count", 10000, "gte", "warning"),

    # concept_plate_history
    QualityRule("concept_plate_hist.total_records", "concept_plate_history",
                "每日记录数不低于20000", "daily_count", 20000, "gte", "warning"),

    # concept (dictionary)
    QualityRule("concept.total_records", "concept",
                "每日概念记录数不低于200", "daily_count", 200, "gte", "warning"),

    # concept_plate (dictionary)
    QualityRule("concept_plate.total_records", "concept_plate",
                "每日子板块记录数不低于400", "daily_count", 400, "gte", "warning"),

    # plate_stock (dictionary)
    QualityRule("plate_stock.total_records", "plate_stock",
                "每日板块成分股记录数不低于60000", "daily_count", 60000, "gte", "critical"),

    # limit_up_hist
    QualityRule("limit_up_hist.total_records", "limit_up_hist",
                "每日涨停记录数不低于30", "daily_count", 30, "gte", "warning"),

    # market_hist
    QualityRule("market_hist.exact_one", "market_hist",
                "每日市场概况必须有且仅有1条", "exact_count", 1, "eq", "critical"),
]


def get_rules(table: str | None = None) -> list[QualityRule]:
    """Get rules, optionally filtered by table name."""
    if table:
        return [r for r in ALL_RULES if r.table == table and r.enabled]
    return [r for r in ALL_RULES if r.enabled]
