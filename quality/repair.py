# quality/repair.py
"""Data repair - re-fetch data for specific dates using existing syncers."""

import logging
import sys
from datetime import datetime, timedelta

from pymongo import MongoClient
from tqdm import tqdm

from quality.inspector import DataQualityInspector, collect_stats

logger = logging.getLogger('quality.repair')
if not logger.handlers:
    logger.addHandler(logging.StreamHandler(sys.stdout))
    logger.setLevel(logging.INFO)


# ── Syncer mapping ─────────────────────────────────────────────

SYNCER_MAP = {
    "longhu_history": (
        "analyzer.kaipanla.longhu_hist_syncer.LonghuHisSync",
        {"concurrency": 5, "verbose": False},
    ),
    "concept_history": (
        "analyzer.kaipanla.concept_hist_syncer.ConceptHisSync",
        {"concurrency": 5, "verbose": False},
    ),
    "concept_plate_history": (
        "analyzer.kaipanla.concept_plate_hist_syncer.ConceptPlateHisSync",
        {"concurrency": 5, "verbose": False},
    ),
    "concept": (
        "analyzer.kaipanla.concept_dict_syncer.ConceptSync",
        {"concurrency": 1, "verbose": False},
    ),
    "concept_plate": (
        "analyzer.kaipanla.concept_plate_dict_syncer.ConceptPlateSync",
        {"concurrency": 1, "verbose": False},
    ),
    "plate_stock": (
        "analyzer.kaipanla.plate_stock_dict_syncer.PlateStockSync",
        {"concurrency": 1, "verbose": False},
    ),
    "market_hist": (
        "analyzer.kaipanla.market_hist_syncer.MarketHisSync",
        {"concurrency": 1, "verbose": False},
    ),
}


class RepairEntry:
    """Record of a repair operation."""
    def __init__(self, table: str, date: str, status: str, message: str,
                 pre_stats: dict | None = None, post_stats: dict | None = None):
        self.table = table
        self.date = date
        self.status = status
        self.message = message
        self.pre_stats = pre_stats
        self.post_stats = post_stats
        self.timestamp = datetime.now()


class DataRepairer:
    """Repair data for specific tables and dates using existing syncers."""

    def __init__(self, mongo_uri: str = "mongodb://localhost:27017/"):
        self.client = MongoClient(mongo_uri)
        self.db = self.client["kaipanla"]
        self.history_collection = self.client["quant"]["repair_history"]
        self.inspector = DataQualityInspector(mongo_uri)

    def _import_syncer(self, table: str):
        """Dynamically import the syncer class for a table."""
        import importlib
        entry = SYNCER_MAP.get(table)
        if not entry:
            raise ValueError(f"No syncer configured for table: {table}")
        module_path, class_name = entry[0].rsplit(".", 1)
        module = importlib.import_module(module_path)
        return getattr(module, class_name)

    def repair_date(self, table: str, target_date: str, concurrency: int = 5) -> RepairEntry:
        """Repair (re-fetch) data for a single table on a single date."""
        logger.info(f"Repairing {table} for {target_date}")

        day = datetime.strptime(target_date, "%Y%m%d")
        day_start = day
        day_end = day + timedelta(days=1)

        pre_stats = collect_stats(self.db, table, day_start, day_end)
        syncer = None

        try:
            if table == "limit_up_hist":
                from analyzer.kaipanla.limit_up_hist_syncer import LimitUpHisAllSync
                syncer = None  # LimitUpHisAllSync has no close()
                limit_syncer = LimitUpHisAllSync()
                limit_syncer.sync_all(start_date=target_date, verbose=False, concurrency=concurrency)
            else:
                syncer_class = self._import_syncer(table)
                syncer = syncer_class()
                syncer.sync(start_date=target_date, verbose=False,
                           concurrency=concurrency, forced_date=True)
        except Exception as e:
            logger.error(f"Repair failed for {table} {target_date}: {e}")
            entry = RepairEntry(table, target_date, "failed", str(e), pre_stats)
            self._save_history(entry)
            return entry
        finally:
            if syncer is not None:
                try:
                    syncer.close()
                except Exception:
                    pass

        # Post-repair stats
        post_stats = collect_stats(self.db, table, day_start, day_end)

        # Determine if repair improved data
        pre_ok = all(v > 0 for k, v in pre_stats.items() if k != "anomaly_count")
        post_ok = all(v > 0 for k, v in post_stats.items() if k != "anomaly_count")

        if post_ok:
            status = "success"
            message = f"Repaired: {post_stats}"
        elif pre_ok and not post_ok:
            status = "warning"
            message = f"Repair did not improve data: pre={pre_stats} post={post_stats}"
        else:
            status = "partial"
            message = f"Partial improvement: pre={pre_stats} post={post_stats}"

        entry = RepairEntry(table, target_date, status, message, pre_stats, post_stats)
        self._save_history(entry)
        return entry

    def repair_range(self, table: str, start_date: str, end_date: str,
                     concurrency: int = 5, dry_run: bool = False) -> list[RepairEntry]:
        """Repair a date range for a given table."""
        from utils.price import get_trade_date_list
        trade_dates = get_trade_date_list(start_date)
        trade_dates = [d for d in trade_dates if d.strftime("%Y%m%d") <= end_date]

        # First, inspect to find failing dates
        results = self.inspector.inspect(start_date, end_date, tables=[table])
        bad_dates = set()
        for r in results:
            if r.status == "fail":
                bad_dates.add(r.date)

        if not bad_dates:
            logger.info(f"No failing dates found for {table} in range {start_date}-{end_date}")
            return []

        logger.info(f"Found {len(bad_dates)} failing dates for {table}")
        if dry_run:
            for d in sorted(bad_dates):
                logger.info(f"  Would repair: {table} {d}")
            return []

        entries = []
        for date_str in tqdm(sorted(bad_dates), desc=f"Repairing {table}"):
            entry = self.repair_date(table, date_str, concurrency)
            entries.append(entry)

        return entries

    def _save_history(self, entry: RepairEntry):
        doc = {
            "table": entry.table,
            "date": entry.date,
            "status": entry.status,
            "message": entry.message,
            "pre_stats": entry.pre_stats,
            "post_stats": entry.post_stats,
            "timestamp": entry.timestamp,
        }
        self.history_collection.insert_one(doc)

    def get_repair_history(self, table: str | None = None, limit: int = 50) -> list[dict]:
        query = {}
        if table:
            query["table"] = table
        cursor = self.history_collection.find(query, {"_id": 0}).sort("timestamp", -1).limit(limit)
        return list(cursor)

    def close(self):
        self.client.close()
        self.inspector.close()
