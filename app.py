"""
Project: KharchaAudit - Forensic Expense Engine (INR Edition)
Module: Streamlit Web Dashboard & Supervisory Compliance UI
Team: DY Patil Agriculture & Technical University, Talsande | Academic Year 2026-27

Institutional FinTech & SecOps interface designed for:
1. Reviewing detected Indian spending anomalies (Subscription Drift, Velocity Bursts, Category Leaks).
2. Inspecting trailing 90-day baselines vs. MTD run-rate projections in Indian Rupees (₹).
3. Human-in-the-loop authorization queue enforcing atomic raw SQL updates to governance rules.
4. Exploring sanitized UPI and bank statement ledgers.
"""

from datetime import datetime, timezone
import html
import io
import json
import os
import sqlite3
from typing import Optional
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import analytics
from auditor_agent import generate_auditor_memo
import ingestion
from ingestion import format_inr


# ---------------------------------------------------------------------------
# 1. Indian FinTech / SecOps Styling & Database Helpers
# ---------------------------------------------------------------------------

# Custom High-Utility Indian FinTech Palette CSS (Obsidian, Emerald & Indigo)
FINTECH_THEME_CSS = """
<style>
/* Main Background and Font */
html, body, [data-testid="stAppViewContainer"] {
    background-color: #0A0F1D !important;
    color: #E2E8F0 !important;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
}

[data-testid="stSidebar"] {
    background-color: #0F172A !important;
    border-right: 1px solid #1E293B !important;
}

/* Metric Containers */
div[data-testid="metric-container"] {
    background: linear-gradient(180deg, #162032 0%, #111A29 100%) !important;
    border: 1px solid #24344D !important;
    padding: 16px 20px !important;
    border-radius: 8px !important;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.35) !important;
}
div[data-testid="metric-container"] label {
    color: #94A3B8 !important;
    font-size: 0.76rem !important;
    text-transform: uppercase !important;
    letter-spacing: 0.07em !important;
    font-weight: 600 !important;
}
div[data-testid="metric-container"] [data-testid="stMetricValue"] {
    color: #F8FAFC !important;
    font-family: "SF Pro Display", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
    font-size: 1.65rem !important;
    font-weight: 700 !important;
}

/* Audit Cards */
.audit-card {
    background-color: #121A29;
    border: 1px solid #23334A;
    border-radius: 8px;
    padding: 22px;
    margin-bottom: 22px;
    box-shadow: 0 8px 16px -2px rgba(0, 0, 0, 0.4);
    transition: border-color 0.2s ease, transform 0.2s ease;
}
.audit-card:hover {
    border-color: #38BDF8;
}

.audit-card-drift {
    border-left: 4px solid #F59E0B;
}
.audit-card-volume {
    border-left: 4px solid #EF4444;
}
.audit-card-leak {
    border-left: 4px solid #8B5CF6;
}
.audit-card-velocity {
    border-left: 4px solid #EC4899;
}

/* Badges */
.badge {
    display: inline-block;
    padding: 3px 10px;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    border-radius: 4px;
    text-transform: uppercase;
    font-family: monospace;
}
.badge-id { background-color: #1E293B; color: #38BDF8; border: 1px solid #0284C7; }
.badge-drift { background-color: rgba(245, 158, 11, 0.15); color: #FBBF24; border: 1px solid #D97706; }
.badge-volume { background-color: rgba(239, 68, 68, 0.15); color: #F87171; border: 1px solid #DC2626; }
.badge-leak { background-color: rgba(139, 92, 246, 0.15); color: #C084FC; border: 1px solid #7C3AED; }
.badge-velocity { background-color: rgba(236, 72, 153, 0.15); color: #F472B6; border: 1px solid #DB2777; }
.badge-confirmed { background-color: rgba(16, 185, 129, 0.15); color: #34D399; border: 1px solid #059669; }
.badge-dismissed { background-color: rgba(100, 116, 139, 0.15); color: #94A3B8; border: 1px solid #475569; }

/* Stat Box Grid */
.stat-box {
    background-color: #0D1424;
    border: 1px solid #1E2B40;
    border-radius: 6px;
    padding: 12px 14px;
    margin-bottom: 12px;
}
.stat-label {
    color: #64748B;
    font-size: 0.72rem;
    text-transform: uppercase;
    font-weight: 600;
    letter-spacing: 0.04em;
}
.stat-val {
    color: #F1F5F9;
    font-family: "SF Mono", Consolas, monospace;
    font-size: 1.15rem;
    font-weight: 700;
    margin-top: 4px;
}

/* Auditor Finding Box */
.finding-box {
    background-color: #0B111D;
    border: 1px solid #1E2B40;
    border-left: 3px solid #06B6D4;
    border-radius: 4px;
    padding: 16px 18px;
    font-family: "SF Mono", Consolas, monospace;
    font-size: 0.84rem;
    line-height: 1.55;
    color: #CBD5E1;
    white-space: pre-wrap;
    margin: 16px 0;
}

/* Confirmation Prompt Header */
.prompt-box {
    background-color: rgba(6, 182, 212, 0.08);
    border: 1px solid #0891B2;
    border-radius: 4px;
    padding: 12px 16px;
    margin-top: 10px;
    font-family: monospace;
    font-size: 0.85rem;
    color: #67E8F9;
    font-weight: 600;
}

/* Tab Headers */
button[data-baseweb="tab"] {
    font-weight: 600 !important;
    font-size: 0.88rem !important;
}

/* Custom Scrollbars */
::-webkit-scrollbar {
    width: 6px;
    height: 6px;
}
::-webkit-scrollbar-track {
    background: #0A0F1D;
}
::-webkit-scrollbar-thumb {
    background: #24344D;
    border-radius: 3px;
}
</style>
"""

SAMPLE_CSV_PATH = os.path.join(os.path.dirname(__file__), "sample_transactions.csv")


def reload_audit_pipeline():
    """Forces re-computation of the analytical anomaly pipeline."""
    return analytics.run_full_forensic_pipeline()


def read_uploaded_csv(uploaded_file) -> pd.DataFrame:
    """Reads an uploaded Indian bank CSV with UTF-8/UTF-8-SIG/Latin-1 fallback."""
    raw_bytes = uploaded_file.getvalue()
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(raw_bytes), encoding=enc)
        except UnicodeDecodeError:
            continue
    return pd.read_csv(io.BytesIO(raw_bytes), encoding="utf-8", errors="replace")


def authorize_anomaly(
    anomaly_id: str,
    clean_vendor: str,
    action_type: str,
    txn_id: Optional[int] = None,
    baseline_cap: Optional[float] = None,
):
    """Executes atomic raw SQL transaction to confirm audit finding and enact governance policy."""
    with sqlite3.connect(ingestion.DATABASE_PATH) as conn:
        cursor = conn.cursor()
        now_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        if baseline_cap is None:
            row = cursor.execute(
                "SELECT baseline_amount FROM audit_findings WHERE anomaly_id = ?",
                (anomaly_id,),
            ).fetchone()
            if row and row[0] is not None:
                baseline_cap = float(row[0])

        # 1. Update finding status
        cursor.execute(
            """
            UPDATE audit_findings 
            SET status = 'CONFIRMED', resolved_at = ? 
            WHERE anomaly_id = ?
            """,
            (now_ts, anomaly_id)
        )

        # 2. Update transaction flags
        if txn_id:
            cursor.execute(
                """
                UPDATE transactions 
                SET flagged = 1, audit_status = 'CONFIRMED', anomaly_id = ?
                WHERE id = ?
                """,
                (anomaly_id, txn_id)
            )
        else:
            cursor.execute(
                """
                UPDATE transactions 
                SET flagged = 1, audit_status = 'CONFIRMED', anomaly_id = ?
                WHERE clean_vendor = ?
                """,
                (anomaly_id, clean_vendor)
            )

        # 3. Add continuous governance rule
        cursor.execute(
            """
            INSERT INTO audit_rules (clean_vendor, action_type, baseline_cap, enacted_from_anomaly_id, notes)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                clean_vendor,
                action_type,
                baseline_cap,
                anomaly_id,
                f"Action {action_type} authorized on {now_ts} UTC (INR Compliance)"
            )
        )
        conn.commit()


def dismiss_anomaly(anomaly_id: str, txn_id: Optional[int] = None):
    """Marks anomaly as dismissed / normal living expenditure."""
    with sqlite3.connect(ingestion.DATABASE_PATH) as conn:
        cursor = conn.cursor()
        now_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute(
            """
            UPDATE audit_findings 
            SET status = 'DISMISSED', resolved_at = ? 
            WHERE anomaly_id = ?
            """,
            (now_ts, anomaly_id)
        )

        if txn_id:
            cursor.execute(
                "UPDATE transactions SET audit_status = 'DISMISSED' WHERE id = ?",
                (txn_id,)
            )
        conn.commit()


def reset_database():
    """Wipes transactions, findings, and rules for a fresh audit cycle."""
    with sqlite3.connect(ingestion.DATABASE_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM audit_rules")
        cursor.execute("DELETE FROM audit_findings")
        cursor.execute("DELETE FROM transactions")
        conn.commit()


def main():
    """Renders the KharchaAudit Streamlit SecOps & FinOps Dashboard."""
    st.set_page_config(
        page_title="KharchaAudit // Forensic Expense Engine (INR)",
        page_icon="₹",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    st.markdown(FINTECH_THEME_CSS, unsafe_allow_html=True)

    # ---------------------------------------------------------------------------
    # 2. Database & Application State Initialization
    # ---------------------------------------------------------------------------
    ingestion.init_db()

    if "api_key" not in st.session_state:
        st.session_state["api_key"] = os.getenv("GEMINI_API_KEY", "") or os.getenv("OPENAI_API_KEY", "")

    if "audit_result_msg" not in st.session_state:
        st.session_state["audit_result_msg"] = None

    if "memo_cache" not in st.session_state:
        st.session_state["memo_cache"] = {}

    if "db_was_reset" not in st.session_state:
        st.session_state["db_was_reset"] = False

    # Auto-seed benchmark dataset on fresh cold-start if database is empty
    with sqlite3.connect(ingestion.DATABASE_PATH) as conn:
        txn_count = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    if txn_count == 0 and not st.session_state["db_was_reset"] and os.path.exists(SAMPLE_CSV_PATH):
        sample_df = pd.read_csv(SAMPLE_CSV_PATH)
        ingestion.ingest_transactions_to_db(sample_df)

    # ---------------------------------------------------------------------------
    # 3. Sidebar: Ingestion & Control Hub
    # ---------------------------------------------------------------------------
    with st.sidebar:
        st.markdown("### 🇮🇳 KHARCHA-AUDIT CONTROLS")
        st.caption("Forensic Transaction Engine // INR Edition")

        st.markdown("---")
        st.markdown("#### 📥 Bank / UPI Statement Upload")

        uploaded_file = st.file_uploader(
            "Upload Indian Bank Statement (CSV)",
            type=["csv"],
            help="Upload CSV export from HDFC, SBI, ICICI, Axis, Kotak, Paytm, PhonePe, or GPay"
        )

        if uploaded_file is not None:
            try:
                raw_df = read_uploaded_csv(uploaded_file)
                st.caption(f"Detected payload: {len(raw_df)} transaction rows")
                if st.button("Ingest & Sanitize Records", type="primary", width="stretch"):
                    inserted = ingestion.ingest_transactions_to_db(raw_df)
                    st.session_state["db_was_reset"] = False
                    st.session_state["memo_cache"].clear()
                    st.session_state["audit_result_msg"] = f"Successfully ingested {inserted} transactions into INR ledger."
                    reload_audit_pipeline()
                    st.rerun()
            except Exception as e:
                st.error(f"Ingestion error: {e}")

        # Indian Benchmark Dataset Button
        st.markdown("#### 🧪 Test Data Corporation (INR)")
        if st.button("Load Indian Benchmark CSV (₹)", width="stretch"):
            if not os.path.exists(SAMPLE_CSV_PATH):
                import sample_generator
                sample_generator.generate_sample_transactions(SAMPLE_CSV_PATH)
            sample_df = pd.read_csv(SAMPLE_CSV_PATH)
            inserted = ingestion.ingest_transactions_to_db(sample_df)
            st.session_state["db_was_reset"] = False
            st.session_state["memo_cache"].clear()
            st.session_state["audit_result_msg"] = f"Loaded {inserted} transactions from Indian benchmark statement."
            reload_audit_pipeline()
            st.rerun()

        st.markdown("---")
        st.markdown("#### ⚙️ Pipeline Execution")

        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            if st.button("Re-run Audit", width="stretch"):
                st.session_state["memo_cache"].clear()
                reload_audit_pipeline()
                st.session_state["audit_result_msg"] = "Audit pipeline re-executed successfully."
                st.rerun()
        with col_btn2:
            if st.button("Reset DB", width="stretch"):
                reset_database()
                st.session_state["db_was_reset"] = True
                st.session_state["memo_cache"].clear()
                st.session_state["audit_result_msg"] = "Database ledger reset to clean state."
                st.rerun()

        st.markdown("---")
        st.markdown("#### 🤖 Auditor Agent Synthesis")
        agent_mode = st.radio(
            "Synthesis Engine",
            ["Deterministic Local (Strict INR)", "Gemini / OpenAI API"],
            index=0,
            help="Local engine generates mathematically verified INR audit findings in <10ms with zero API cost."
        )

        use_llm = agent_mode == "Gemini / OpenAI API"
        if use_llm:
            api_input = st.text_input(
                "API Key (Gemini or OpenAI)",
                value=st.session_state.get("api_key", ""),
                type="password"
            )
            if api_input != st.session_state.get("api_key", ""):
                st.session_state["api_key"] = api_input
                st.session_state["memo_cache"].clear()

        st.markdown("---")
        with sqlite3.connect(ingestion.DATABASE_PATH) as conn:
            rules_df = pd.read_sql_query("SELECT * FROM audit_rules ORDER BY enacted_at DESC", conn)
        st.caption(f"Active Governance Caps Enacted: **{len(rules_df)}**")

    # ---------------------------------------------------------------------------
    # 4. Main View: Header & Live Telemetry
    # ---------------------------------------------------------------------------
    header_col1, header_col2 = st.columns([3, 1])
    with header_col1:
        st.title("KHARCHA-AUDIT : FORENSIC EXPENSE ENGINE")
        st.markdown(
            "<span style='color: #06B6D4; font-family: monospace; font-size: 0.86rem; font-weight: 600;'>"
            "// DETERMINISTIC PERSONAL FINANCIAL LEAK & ANOMALY SUPERVISORY AUDITOR (INR EDITION)"
            "</span>",
            unsafe_allow_html=True
        )
    with header_col2:
        st.markdown("<div style='text-align: right; margin-top: 12px;'>", unsafe_allow_html=True)
        st.markdown(
            "<span class='badge' style='background-color: #064E3B; color: #34D399; border: 1px solid #059669; padding: 6px 12px; font-size: 0.8rem;'>"
            "🇮🇳 CURRENCY: INR (₹)"
            "</span>",
            unsafe_allow_html=True
        )
        st.markdown("</div>", unsafe_allow_html=True)

    if st.session_state.get("audit_result_msg"):
        st.info(st.session_state["audit_result_msg"], icon="ℹ️")
        st.session_state["audit_result_msg"] = None

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

    # Fetch latest telemetry data
    pipeline_output = analytics.run_full_forensic_pipeline()
    findings_list = pipeline_output["findings"]
    run_rate_df = pipeline_output.get("run_rate_df", pd.DataFrame())
    total_scanned_amt = pipeline_output["total_spend"]
    total_scanned_count = pipeline_output["transactions_count"]

    pending_findings = [f for f in findings_list if f["status"] == "PENDING"]
    confirmed_findings = [f for f in findings_list if f["status"] == "CONFIRMED"]
    dismissed_findings = [f for f in findings_list if f["status"] == "DISMISSED"]

    monthly_leak_delta = sum(
        f["nominal_variance"] for f in pending_findings
        if f.get("cadence") and "MONTH" in str(f["cadence"]).upper()
    )
    total_annual_drain = sum(f["annualized_drain"] for f in pending_findings)

    # Top Bar KPIs (All in INR ₹)
    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    with kpi1:
        st.metric(
            label="Scanned Volume (INR)",
            value=format_inr(total_scanned_amt),
            delta=f"{total_scanned_count} Transactions"
        )
    with kpi2:
        st.metric(
            label="Active Subscriptions",
            value=f"{pipeline_output['active_subscriptions_count']} Detected",
            delta="Cadence Tracked",
            delta_color="normal"
        )
    with kpi3:
        st.metric(
            label="Monthly Leak Variance",
            value=f"+{format_inr(monthly_leak_delta)}/mo",
            delta=f"Annualized: -{format_inr(total_annual_drain)}",
            delta_color="inverse"
        )
    with kpi4:
        st.metric(
            label="Audit Pending Review",
            value=f"{len(pending_findings)} Items",
            delta=f"{len(confirmed_findings)} Confirmed | {len(dismissed_findings)} Dismissed",
            delta_color="off"
        )

    st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

    # ---------------------------------------------------------------------------
    # 5. Tabbed Navigation
    # ---------------------------------------------------------------------------
    tab_queue, tab_analytics, tab_ledger, tab_governance = st.tabs([
        f"🚨 AUDIT ACTION LOG ({len(pending_findings)} PENDING)",
        "📊 RUN-RATE & CATEGORY CHARTS (₹)",
        "📑 TRANSACTION LEDGER (INR)",
        f"⚖️ ACTIVE BUDGET CAPS & RULES ({len(rules_df)})"
    ])

    # ---------------------------------------------------------------------------
    # TAB 1: AUDIT ACTION LOG (CONFIRMATION QUEUE)
    # ---------------------------------------------------------------------------
    with tab_queue:
        st.markdown("### 📋 Anomaly Confirmation Queue")
        st.caption("Human-in-the-Loop Supervision: Explicit confirmation is required before enacting state changes or budget caps.")

        q_col1, q_col2 = st.columns([1, 2])
        with q_col1:
            view_status = st.selectbox(
                "Queue Filter",
                [
                    f"Pending Authorization ({len(pending_findings)})",
                    f"Confirmed Actions ({len(confirmed_findings)})",
                    f"Dismissed Items ({len(dismissed_findings)})",
                    "All Findings"
                ],
                index=0
            )
        with q_col2:
            type_filter = st.multiselect(
                "Anomaly Class Filter",
                ["SUBSCRIPTION_DRIFT", "VOLUME_ANOMALY", "CATEGORY_LEAK", "VELOCITY_SPIKE"],
                default=[]
            )

        if "Pending" in view_status:
            target_findings = pending_findings
        elif "Confirmed" in view_status:
            target_findings = confirmed_findings
        elif "Dismissed" in view_status:
            target_findings = dismissed_findings
        else:
            target_findings = findings_list

        if type_filter:
            target_findings = [f for f in target_findings if f["anomaly_type"] in type_filter]

        if not target_findings:
            st.markdown(
                """
                <div style='background-color: #121A29; border: 1px dashed #24344D; border-radius: 8px; padding: 36px; text-align: center; margin-top: 20px;'>
                    <p style='color: #10B981; font-family: monospace; font-size: 1.1rem; margin-bottom: 6px;'>
                        ✓ QUEUE RECONCILED — NO ACTION REQUIRED
                    </p>
                    <p style='color: #64748B; font-size: 0.85rem;'>
                        No anomalous variances matching the selected criteria require supervisory escalation.
                    </p>
                </div>
                """,
                unsafe_allow_html=True
            )

        # Render Audit Finding Cards
        for finding in target_findings:
            anm_id = finding["anomaly_id"]
            vendor = finding["clean_vendor"]
            category = finding["category"]
            anm_type = finding["anomaly_type"]
            baseline = float(finding["baseline_amount"])
            current = float(finding["current_amount"])
            delta_pct = float(finding["delta_pct"])
            nominal_var = float(finding["nominal_variance"])
            annual_drain = float(finding["annualized_drain"])
            status = finding["status"]
            rec_action = finding["recommended_action"]
            txn_id = finding.get("transaction_id")

            type_class_map = {
                "SUBSCRIPTION_DRIFT": ("audit-card-drift", "badge-drift"),
                "VOLUME_ANOMALY": ("audit-card-volume", "badge-volume"),
                "CATEGORY_LEAK": ("audit-card-leak", "badge-leak"),
                "VELOCITY_SPIKE": ("audit-card-velocity", "badge-velocity")
            }
            card_class, badge_class = type_class_map.get(anm_type, ("", "badge-id"))

            cache_key = f"{anm_id}:{use_llm}:{bool(st.session_state.get('api_key'))}"
            if cache_key not in st.session_state["memo_cache"]:
                st.session_state["memo_cache"][cache_key] = generate_auditor_memo(
                    finding,
                    api_key=st.session_state.get("api_key"),
                    use_llm=use_llm
                )
            memo = st.session_state["memo_cache"][cache_key]

            safe_anm_id = html.escape(str(anm_id))
            safe_vendor = html.escape(str(vendor))
            safe_category = html.escape(str(category))
            safe_status = html.escape(str(status))
            safe_finding_text = html.escape(str(memo.empirical_finding))
            safe_prompt_text = html.escape(str(memo.confirmation_prompt))

            # Render Header Card
            st.markdown(
                f"""
                <div class='audit-card {card_class}'>
                    <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;'>
                        <div>
                            <span class='badge badge-id'>{safe_anm_id}</span>
                            <span class='badge {badge_class}' style='margin-left: 6px;'>{html.escape(anm_type.replace('_', ' '))}</span>
                            <span style='margin-left: 10px; font-weight: 700; font-size: 1.15rem; color: #F8FAFC;'>{safe_vendor}</span>
                            <span style='margin-left: 8px; color: #64748B; font-size: 0.85rem;'>({safe_category})</span>
                        </div>
                        <div>
                            <span class='badge {"badge-confirmed" if status == "CONFIRMED" else "badge-dismissed" if status == "DISMISSED" else "badge-id"}'>
                                STATUS: {safe_status}
                            </span>
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

            # Statistical Proof Grid in INR (₹)
            pcol1, pcol2, pcol3, pcol4 = st.columns(4)
            with pcol1:
                st.markdown(
                    f"""
                    <div class='stat-box'>
                        <div class='stat-label'>Historical Baseline</div>
                        <div class='stat-val'>{format_inr(baseline)}</div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
            with pcol2:
                st.markdown(
                    f"""
                    <div class='stat-box'>
                        <div class='stat-label'>Current Settlement</div>
                        <div class='stat-val' style='color: #F87171;'>{format_inr(current)}</div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
            with pcol3:
                st.markdown(
                    f"""
                    <div class='stat-box'>
                        <div class='stat-label'>Detected Variance</div>
                        <div class='stat-val' style='color: #FBBF24;'>+{delta_pct:.1f}% (+{format_inr(nominal_var)})</div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
            with pcol4:
                st.markdown(
                    f"""
                    <div class='stat-box'>
                        <div class='stat-label'>Projected Annual Drain</div>
                        <div class='stat-val' style='color: #F43F5E;'>-{format_inr(annual_drain)}</div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

            # Clinical 3-block findings container
            st.markdown(
                f"<div class='finding-box'>{safe_finding_text}</div>",
                unsafe_allow_html=True
            )

            # Discrete Confirmation Prompt & Action Triggers (Only if PENDING)
            if status == "PENDING":
                st.markdown(
                    f"<div class='prompt-box'>{safe_prompt_text}</div>",
                    unsafe_allow_html=True
                )

                btn_col1, btn_col2, _ = st.columns([2.5, 1.5, 3])
                with btn_col1:
                    if st.button(f"✓ Authorize Action [{rec_action}]", key=f"auth_{anm_id}", type="primary", width="stretch"):
                        authorize_anomaly(anm_id, vendor, rec_action, txn_id=txn_id, baseline_cap=baseline)
                        st.session_state["audit_result_msg"] = f"Action authorized: Enacted {rec_action} on {vendor} (Cap: {format_inr(baseline)})."
                        st.rerun()
                with btn_col2:
                    if st.button("✕ Ignore / Normal", key=f"dism_{anm_id}", width="stretch"):
                        dismiss_anomaly(anm_id, txn_id=txn_id)
                        st.session_state["audit_result_msg"] = f"Anomaly {anm_id} marked as normal expenditure."
                        st.rerun()

            st.markdown("<hr style='border: 0; border-top: 1px solid #1E293B; margin: 24px 0;'/>", unsafe_allow_html=True)

    # ---------------------------------------------------------------------------
    # TAB 2: RUN-RATE & VARIANCE CHARTS (₹)
    # ---------------------------------------------------------------------------
    with tab_analytics:
        st.markdown("### 📊 Category Run-Rate & Baseline Variance (INR ₹)")
        st.caption("Month-to-Date (MTD) Burn Rate projected to full month closure vs. Trailing 90-day Historical Monthly Baseline.")

        if not run_rate_df.empty:
            chart_data = run_rate_df.melt(
                id_vars=["category", "status", "variance_pct"],
                value_vars=["baseline_run_rate", "projected_run_rate"],
                var_name="Metric",
                value_name="Amount"
            )
            chart_data["Metric"] = chart_data["Metric"].replace({
                "baseline_run_rate": "Trailing 90d Baseline (₹/mo)",
                "projected_run_rate": "Projected MTD Burn (₹/mo)"
            })

            run_rate_chart = alt.Chart(chart_data).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
                x=alt.X("category:N", title="Expense Category", axis=alt.Axis(labelAngle=-25, labelColor="#94A3B8", titleColor="#CBD5E1")),
                y=alt.Y("Amount:Q", title="Monthly Run-Rate (₹)", axis=alt.Axis(labelColor="#94A3B8", titleColor="#CBD5E1")),
                xOffset="Metric:N",
                color=alt.Color(
                    "Metric:N",
                    scale=alt.Scale(
                        domain=["Trailing 90d Baseline (₹/mo)", "Projected MTD Burn (₹/mo)"],
                        range=["#0284C7", "#EF4444"]
                    ),
                    legend=alt.Legend(title=None, orient="top", labelColor="#E2E8F0")
                ),
                tooltip=[
                    alt.Tooltip("category:N", title="Category"),
                    alt.Tooltip("Metric:N", title="Metric"),
                    alt.Tooltip("Amount:Q", title="Amount (₹)", format=",.2f"),
                    alt.Tooltip("variance_pct:Q", title="Variance (%)", format="+.1f")
                ]
            ).properties(
                height=380,
                background="#0A0F1D"
            ).configure_view(
                strokeOpacity=0
            )

            st.altair_chart(run_rate_chart, width="stretch")

            st.markdown("#### 📐 Category Variance Matrix (₹)")
            display_rr = run_rate_df.copy()
            display_rr["baseline_run_rate"] = display_rr["baseline_run_rate"].apply(format_inr)
            display_rr["actual_mtd_spend"] = display_rr["actual_mtd_spend"].apply(format_inr)
            display_rr["projected_run_rate"] = display_rr["projected_run_rate"].apply(format_inr)
            display_rr["variance"] = display_rr["variance"].apply(lambda v: format_inr(v))
            display_rr["variance_pct"] = display_rr["variance_pct"].apply(lambda p: f"{p:+.1f}%")

            display_rr = display_rr.rename(columns={
                "category": "Expense Category",
                "baseline_run_rate": "Trailing 90d Baseline (₹/mo)",
                "actual_mtd_spend": "Actual MTD Spend (₹)",
                "projected_run_rate": "Projected Month-End (₹)",
                "variance": "Variance (₹)",
                "variance_pct": "Delta (%)",
                "status": "Audit Flag"
            })
            st.dataframe(display_rr, width="stretch")
        else:
            st.info("No run-rate data available. Ingest Indian bank transactions to render variance projections.")

        # Subscription Drift Tracker in INR
        st.markdown("---")
        st.markdown("### 🔄 Recurring Subscription Price Drift Tracker (INR ₹)")

        sub_anomalies = [f for f in findings_list if f["anomaly_type"] == "SUBSCRIPTION_DRIFT"]
        if sub_anomalies:
            sub_df = pd.DataFrame(sub_anomalies)
            sub_melt = sub_df.melt(
                id_vars=["clean_vendor", "delta_pct", "nominal_variance"],
                value_vars=["baseline_amount", "current_amount"],
                var_name="Metric",
                value_name="Amount"
            )
            sub_melt["Metric"] = sub_melt["Metric"].replace({
                "baseline_amount": "Contracted Baseline (₹)",
                "current_amount": "Latest Billed Amount (₹)"
            })

            sub_chart = alt.Chart(sub_melt).mark_bar(size=24).encode(
                x=alt.X("clean_vendor:N", title="Subscription Vendor", axis=alt.Axis(labelColor="#94A3B8", titleColor="#CBD5E1")),
                y=alt.Y("Amount:Q", title="Periodic Charge (₹)", axis=alt.Axis(labelColor="#94A3B8", titleColor="#CBD5E1")),
                xOffset="Metric:N",
                color=alt.Color(
                    "Metric:N",
                    scale=alt.Scale(
                        domain=["Contracted Baseline (₹)", "Latest Billed Amount (₹)"],
                        range=["#10B981", "#F59E0B"]
                    ),
                    legend=alt.Legend(title=None, orient="top", labelColor="#E2E8F0")
                ),
                tooltip=[
                    alt.Tooltip("clean_vendor:N", title="Vendor"),
                    alt.Tooltip("Metric:N", title="Tier"),
                    alt.Tooltip("Amount:Q", title="Charge (₹)", format=",.2f"),
                    alt.Tooltip("delta_pct:Q", title="Drift (%)", format="+.1f"),
                    alt.Tooltip("nominal_variance:Q", title="Delta (₹)", format="+.2f")
                ]
            ).properties(
                height=300,
                background="#0A0F1D"
            ).configure_view(
                strokeOpacity=0
            )

            st.altair_chart(sub_chart, width="stretch")
        else:
            st.caption("No recurring subscription price drift detected in active dataset.")

    # ---------------------------------------------------------------------------
    # TAB 3: TRANSACTION LEDGER (INR)
    # ---------------------------------------------------------------------------
    with tab_ledger:
        st.markdown("### 📑 Sanitized Indian Transaction Ledger")
        st.caption("All amounts in Indian Rupees (INR / ₹). Obfuscated UPI hashes and POS terminal IDs normalized.")

        all_txns_df = ingestion.load_transactions_from_db()

        if not all_txns_df.empty:
            f_col1, f_col2, f_col3 = st.columns([2, 1, 1])
            with f_col1:
                search_query = st.text_input("🔍 Search Merchant, UPI ID, or Narration", "")
            with f_col2:
                status_filter = st.selectbox("Audit Status", ["ALL", "PENDING", "CONFIRMED", "DISMISSED"], index=0)
            with f_col3:
                category_filter = st.selectbox(
                    "Category Filter",
                    ["ALL"] + sorted(all_txns_df["category"].dropna().unique().tolist()),
                    index=0
                )

            filtered_df = all_txns_df.copy()

            if search_query:
                filtered_df = filtered_df[
                    filtered_df["clean_vendor"].str.contains(search_query, case=False, na=False, regex=False) |
                    filtered_df["vendor"].str.contains(search_query, case=False, na=False, regex=False)
                ]
            if status_filter != "ALL":
                filtered_df = filtered_df[filtered_df["audit_status"] == status_filter]
            if category_filter != "ALL":
                filtered_df = filtered_df[filtered_df["category"] == category_filter]

            st.caption(f"Displaying {len(filtered_df)} of {len(all_txns_df)} transactions.")

            display_txns = filtered_df.copy()
            display_txns["formatted_amount"] = display_txns["amount"].apply(format_inr)

            display_txns = display_txns[[
                "id", "date", "clean_vendor", "vendor", "formatted_amount", "type", "category", "flagged", "audit_status"
            ]].rename(columns={
                "id": "ID",
                "date": "Date",
                "clean_vendor": "Clean Merchant",
                "vendor": "Raw Bank / UPI Narration",
                "formatted_amount": "Amount (₹)",
                "type": "Type",
                "category": "Category",
                "flagged": "Flagged",
                "audit_status": "Audit Status"
            })

            st.dataframe(display_txns, width="stretch", height=420)

            # CSV Export
            csv_data = filtered_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="📥 Export Sanitized Ledger (CSV)",
                data=csv_data,
                file_name=f"kharcha_audit_ledger_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv"
            )
        else:
            st.info("Transaction ledger is currently empty. Upload an Indian bank CSV statement from the sidebar.")

    # ---------------------------------------------------------------------------
    # TAB 4: ACTIVE BUDGET CAPS & GOVERNANCE RULES
    # ---------------------------------------------------------------------------
    with tab_governance:
        st.markdown("### ⚖️ Active Budget Caps & Governance Rules")
        st.caption("Immutable record of confirmed audit actions, auto-pay mandate caps, and spending limits in INR (₹).")

        with sqlite3.connect(ingestion.DATABASE_PATH) as conn:
            rules_df = pd.read_sql_query("SELECT * FROM audit_rules ORDER BY enacted_at DESC", conn)

        if not rules_df.empty:
            display_rules = rules_df.copy()
            if "baseline_cap" in display_rules.columns:
                display_rules["baseline_cap"] = display_rules["baseline_cap"].apply(lambda v: format_inr(v) if pd.notna(v) else "-")

            st.dataframe(
                display_rules.rename(columns={
                    "id": "Rule ID",
                    "clean_vendor": "Merchant / Entity",
                    "action_type": "Enacted Action",
                    "rule_scope": "Scope",
                    "baseline_cap": "Spending Cap (₹)",
                    "enacted_from_anomaly_id": "Trigger Anomaly",
                    "notes": "Auditor Record",
                    "enacted_at": "Timestamp (UTC)"
                }),
                width="stretch"
            )
        else:
            st.info("No governance rules enacted yet. Authorize actions in the Audit Action Log to enforce continuous spending caps.")


if __name__ == "__main__":
    main()
