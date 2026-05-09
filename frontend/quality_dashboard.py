# frontend/quality_dashboard.py
"""
Streamlit dashboard for data quality monitoring.

Run: streamlit run frontend/quality_dashboard.py
"""

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
from pymongo import MongoClient

from quality.inspector import DataQualityInspector
from quality.reporter import ReportGenerator
from quality.repair import DataRepairer

st.set_page_config(page_title="Alpha Data Quality", layout="wide")
st.title("Data Quality Dashboard")
st.markdown(f"*Last data refresh: {datetime.now().strftime('%Y-%m-%d %H:%M')}*")


@st.cache_resource
def get_client():
    return MongoClient("localhost", 27017)


client = get_client()
inspector = DataQualityInspector()
reporter = ReportGenerator(inspector)
repairer = DataRepairer()


# ── Sidebar ─────────────────────────────────────────────────────
st.sidebar.header("Controls")
start_date = st.sidebar.text_input("Start Date", value="20250102")
end_date = st.sidebar.text_input("End Date", value=(datetime.now() - timedelta(days=1)).strftime("%Y%m%d"))

table_filter = st.sidebar.multiselect(
    "Tables",
    ["longhu_history", "concept_history", "concept_plate_history",
     "concept", "concept_plate", "plate_stock", "limit_up_hist", "market_hist"],
    default=["longhu_history"],
)

if st.sidebar.button("Run Inspection"):
    with st.spinner("Inspecting data quality..."):
        results = inspector.inspect(start_date, end_date, tables=table_filter)
    st.sidebar.success(f"Checked {len(results)} rules")
    st.rerun()

st.sidebar.divider()
st.sidebar.subheader("Export")
if st.sidebar.button("Export CSV Report"):
    path = f"quality_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    n = reporter.export_csv(start_date, end_date, path)
    with open(path, "rb") as f:
        st.sidebar.download_button("Download CSV", f, file_name=path)
    st.sidebar.success(f"{n} rows exported")


# ── Summary Cards ───────────────────────────────────────────────
summary = inspector.get_summary(start_date, end_date)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Days Scanned", summary["total_days"])
col2.metric("Days Passed", summary["pass_days"])
col3.metric("Days Failed", summary["fail_days"])
col4.metric("Pass Rate", f"{summary['pass_rate']}%")


# ── Per-Table Pass Rate Bar Chart ───────────────────────────────
st.subheader("Per-Table Pass Rate")

db = client["quant"]
reports = list(db["quality_reports"].find(
    {"date": {"$gte": start_date, "$lte": end_date}}
))

if reports:
    table_data = {}
    for r in reports:
        for d in r.get("details", []):
            tbl = d["table"]
            if tbl not in table_data:
                table_data[tbl] = {"pass": 0, "fail": 0}
            if d["status"] == "pass":
                table_data[tbl]["pass"] += 1
            else:
                table_data[tbl]["fail"] += 1

    df_table = pd.DataFrame([
        {"table": t, "pass_rate": round(s["pass"] / max(s["pass"] + s["fail"], 1) * 100, 1)}
        for t, s in table_data.items()
    ])

    fig, ax = plt.subplots(figsize=(10, 4))
    colors = ["#4CAF50" if v >= 90 else "#FF9800" if v >= 50 else "#f44336"
              for v in df_table["pass_rate"]]
    ax.barh(df_table["table"], df_table["pass_rate"], color=colors)
    ax.set_xlabel("Pass Rate (%)")
    ax.set_xlim(0, 105)
    for i, v in enumerate(df_table["pass_rate"]):
        ax.text(v + 1, i, f"{v}%", va="center")
    st.pyplot(fig)
else:
    st.info("No data. Run an inspection first.")


# ── Daily Quality Overview Bar ──────────────────────────────
st.subheader("Daily Quality Overview")

if reports:
    df_days = pd.DataFrame([
        {"date": r["date"], "passed": r["overall_pass"], "fail_count": r["failed"]}
        for r in reports
    ])
    df_days["color"] = df_days["passed"].apply(lambda x: "#4CAF50" if x else "#f44336")

    fig2, ax2 = plt.subplots(figsize=(14, 3))
    ax2.bar(range(len(df_days)), [1] * len(df_days), width=0.9,
            color=df_days["color"], edgecolor="white")
    ax2.set_xticks(range(len(df_days)))
    ax2.set_xticklabels(df_days["date"], rotation=90, fontsize=6)
    ax2.set_yticks([])
    ax2.set_title("Green = All rules pass, Red = Some rules fail")
    st.pyplot(fig2)
else:
    st.info("No daily quality data yet.")


# ── Date Drill-Down ─────────────────────────────────────────────
st.subheader("Date Detail")
date_options = [r["date"] for r in reports][-50:] if reports else ["N/A"]
selected_date = st.selectbox("Select date", date_options)

if selected_date and selected_date != "N/A":
    report = db["quality_reports"].find_one({"date": selected_date})
    if report:
        details_df = pd.DataFrame(report["details"])
        st.dataframe(details_df, use_container_width=True)

        failing = [d for d in report["details"] if d["status"] == "fail"]
        if failing:
            st.warning(f"{len(failing)} failing rules detected")
            tables_to_repair = list(set(d["table"] for d in failing))
            if st.button(f"Repair all failing tables for {selected_date}"):
                for tbl in tables_to_repair:
                    with st.spinner(f"Repairing {tbl} {selected_date}..."):
                        entry = repairer.repair_date(tbl, selected_date)
                    if entry.status == "success":
                        st.success(f"{tbl} repaired successfully")
                    else:
                        st.error(f"{tbl} repair failed: {entry.message}")
                st.rerun()


# ── Repair History ──────────────────────────────────────────────
st.subheader("Recent Repairs")
repair_history = repairer.get_repair_history(limit=20)
if repair_history:
    hist_df = pd.DataFrame(repair_history)
    st.dataframe(hist_df[["date", "table", "status", "timestamp", "message"]],
                 use_container_width=True)
else:
    st.info("No repair history yet.")


inspector.close()
repairer.close()
