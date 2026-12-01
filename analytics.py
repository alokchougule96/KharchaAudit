"""
Project: KharchaAudit - Forensic Expense Engine (INR Edition)
Module: Statistical & Machine Learning Anomaly Pipeline
Team: DY Patil Agriculture & Technical University, Talsande | Academic Year 2026-27

Implements:
1. Cadence & Subscription Drift Detector (Monthly ~30d ±3d, Weekly ~7d ±1d).
2. Unsupervised Outlier & Velocity Burst Detector using Scikit-learn IsolationForest & Z-score.
3. Monthly Run-Rate Extrapolation (MTD Velocity vs. Trailing 90-day Baseline) in INR (₹).
"""

import calendar
from datetime import datetime, timedelta
import hashlib
import os
import sqlite3
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from ingestion import DATABASE_PATH, format_inr


def _stable_anomaly_id(prefix: str, clean_vendor: str, extra_key: Any = "") -> str:
    """Generates a deterministic, collision-resistant anomaly ID."""
    raw = f"{prefix}:{clean_vendor}:{extra_key}".encode("utf-8")
    digest = hashlib.sha1(raw).hexdigest()[:6].upper()
    return f"ANM-{prefix}-{digest}"


def detect_subscription_drift(
    df: pd.DataFrame,
    min_recurrence: int = 2,
    drift_threshold_pct: float = 4.0,
    min_nominal_increase: float = 20.00
) -> List[Dict[str, Any]]:
    """
    Identifies recurring subscriptions on ~30-day (±3d) or ~7-day (±1d) cadence
    and flags price drift whenever the latest settlement exceeds the historical baseline.
    """
    debits = df[df["type"] == "debit"].copy()
    if debits.empty:
        return []

    debits["date_dt"] = pd.to_datetime(debits["date"])
    anomalies: List[Dict[str, Any]] = []
    counter = 1

    for clean_vendor, group in debits.groupby("clean_vendor"):
        if len(group) < min_recurrence:
            continue

        sorted_group = group.sort_values("date_dt").reset_index(drop=True)
        intervals = sorted_group["date_dt"].diff().dt.days.dropna().values

        if len(intervals) == 0:
            continue

        median_interval = float(np.median(intervals))

        # Monthly cadence (~30 days ± 3 days) or Weekly (~7 days ± 1 day)
        is_monthly = 27 <= median_interval <= 33
        is_weekly = 6 <= median_interval <= 8

        if not (is_monthly or is_weekly):
            continue

        cadence_label = "MONTHLY (~30d)" if is_monthly else "WEEKLY (~7d)"
        multiplier = 12 if is_monthly else 52

        amounts = sorted_group["amount"].values
        latest_amount = float(amounts[-1])
        latest_txn = sorted_group.iloc[-1]

        # Baseline: median of preceding settlements
        if len(amounts) > 1:
            baseline_amount = float(np.median(amounts[:-1]))
        else:
            baseline_amount = float(amounts[0])

        nominal_variance = latest_amount - baseline_amount
        pct_variance = ((latest_amount - baseline_amount) / baseline_amount * 100.0) if baseline_amount > 0 else 0.0

        # Check for meaningful upward drift
        if pct_variance >= drift_threshold_pct and nominal_variance >= min_nominal_increase:
            annualized_drain = round(nominal_variance * multiplier, 2)
            anomaly_id = _stable_anomaly_id("SUB", clean_vendor, latest_txn.get("id", ""))
            counter += 1

            finding_text = (
                f"Subscription price increase detected for {clean_vendor} on {cadence_label} cadence. "
                f"Established baseline was {format_inr(baseline_amount)}; latest settlement rose to {format_inr(latest_amount)} "
                f"(+{pct_variance:.1f}% / +{format_inr(nominal_variance)}). Periodicity: {median_interval:.1f} days."
            )

            prompt = f"Authorize flagging {clean_vendor} at +{pct_variance:.1f}% baseline expansion? (Y/N)"

            anomalies.append({
                "anomaly_id": anomaly_id,
                "transaction_id": int(latest_txn["id"]) if "id" in latest_txn and pd.notna(latest_txn["id"]) else None,
                "vendor": str(latest_txn["vendor"]),
                "clean_vendor": clean_vendor,
                "category": str(latest_txn["category"]),
                "anomaly_type": "SUBSCRIPTION_DRIFT",
                "cadence": cadence_label,
                "baseline_amount": round(baseline_amount, 2),
                "current_amount": round(latest_amount, 2),
                "delta_pct": round(pct_variance, 2),
                "nominal_variance": round(nominal_variance, 2),
                "z_score": round((latest_amount - np.mean(amounts)) / (np.std(amounts) + 1e-6), 2),
                "annualized_drain": annualized_drain,
                "empirical_finding": finding_text,
                "recommended_action": "FLAG_SUBSCRIPTION",
                "confirmation_prompt": prompt,
                "status": "PENDING"
            })

    return anomalies


def detect_outliers_and_velocity_spikes(
    df: pd.DataFrame,
    contamination: float = 0.03
) -> List[Dict[str, Any]]:
    """
    Standardizes feature vectors [amount, rolling_category_spend, frequency_score]
    and fits an IsolationForest to detect volumetric outliers and 48-hour velocity clusters.
    """
    debits = df[df["type"] == "debit"].copy()
    if len(debits) < 5:
        return []

    debits["date_dt"] = pd.to_datetime(debits["date"])
    debits = debits.sort_values("date_dt").reset_index(drop=True)

    # 1. Feature Engineering
    amounts = debits["amount"].values
    rolling_cat_spend = []
    frequency_scores = []
    short_burst_counts = []

    for idx, row in debits.iterrows():
        current_time = row["date_dt"]
        cat = row["category"]
        vendor = row["clean_vendor"]

        t_minus_30 = current_time - pd.Timedelta(days=30)
        t_minus_14 = current_time - pd.Timedelta(days=14)
        t_minus_2 = current_time - pd.Timedelta(hours=48)

        # 30-day category rolling sum
        cat_mask = (debits["date_dt"] <= current_time) & (debits["date_dt"] >= t_minus_30) & (debits["category"] == cat)
        rolling_cat_spend.append(float(debits.loc[cat_mask, "amount"].sum()))

        # 14-day frequency in category
        freq_mask = (debits["date_dt"] <= current_time) & (debits["date_dt"] >= t_minus_14) & (debits["category"] == cat)
        frequency_scores.append(int(freq_mask.sum()))

        # 48-hour short window burst by same merchant (e.g. repeated Swiggy/Zepto/Uber)
        burst_mask = (debits["date_dt"] <= current_time) & (debits["date_dt"] >= t_minus_2) & (debits["clean_vendor"] == vendor)
        short_burst_counts.append(int(burst_mask.sum()))

    debits["rolling_category_spend"] = rolling_cat_spend
    debits["frequency_score"] = frequency_scores
    debits["short_burst_count"] = short_burst_counts

    # Calculate univariate Z-scores per category (fallback to global median/std for singleton categories)
    global_median = float(debits["amount"].median())
    global_std = float(debits["amount"].std()) if len(debits) > 1 else 1.0
    if global_std == 0:
        global_std = 1.0

    cat_counts = debits.groupby("category")["amount"].transform("count")
    cat_means = debits.groupby("category")["amount"].transform("mean")
    cat_stds = debits.groupby("category")["amount"].transform("std").fillna(global_std).replace(0, global_std)

    debits["cat_mean"] = np.where(cat_counts >= 2, cat_means, global_median)
    debits["cat_std"] = np.where(cat_counts >= 2, cat_stds, global_std)
    debits["z_score"] = (debits["amount"] - debits["cat_mean"]) / debits["cat_std"]

    # 2. Train Isolation Forest
    feature_matrix = debits[["amount", "rolling_category_spend", "frequency_score"]].values
    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(feature_matrix)

    adj_contamination = min(contamination, max(0.01, 2.0 / len(debits)))
    iso = IsolationForest(contamination=adj_contamination, random_state=42)
    debits["iso_pred"] = iso.fit_predict(scaled_features)

    anomalies: List[Dict[str, Any]] = []
    seen_velocity_vendors = set()

    for _, row in debits.iterrows():
        is_iso_outlier = row["iso_pred"] == -1
        is_z_outlier = row["z_score"] >= 2.5
        is_velocity_burst = row["short_burst_count"] >= 3

        if not (is_iso_outlier or is_z_outlier or is_velocity_burst):
            continue

        clean_vendor = str(row["clean_vendor"])
        amount = float(row["amount"])
        baseline = float(row["cat_mean"])
        z_val = float(row["z_score"])

        if is_velocity_burst and row["short_burst_count"] > 2:
            if clean_vendor in seen_velocity_vendors:
                continue
            seen_velocity_vendors.add(clean_vendor)

            # Aggregate the entire 48h burst cluster for this merchant
            current_time = row["date_dt"]
            t_minus_2 = current_time - pd.Timedelta(hours=48)
            cluster_rows = debits[
                (debits["clean_vendor"] == clean_vendor)
                & (debits["date_dt"] <= current_time)
                & (debits["date_dt"] >= t_minus_2)
            ]
            cluster_total = float(cluster_rows["amount"].sum())
            cluster_count = len(cluster_rows)
            vendor_non_burst = debits[
                (debits["clean_vendor"] == clean_vendor) & (debits["date_dt"] < t_minus_2)
            ]["amount"]
            ref_baseline = float(vendor_non_burst.mean()) if not vendor_non_burst.empty else float(cluster_rows["amount"].mean())
            nominal_var = max(0.0, cluster_total - ref_baseline)
            delta_pct = (nominal_var / ref_baseline * 100.0) if ref_baseline > 0 else 0.0

            anomaly_type = "VELOCITY_SPIKE"
            rec_action = "BLOCK_AUTOPAY"
            annualized_drain = round(nominal_var * 12.0, 2)
            finding_text = (
                f"High-frequency settlement cluster observed for {clean_vendor}: {cluster_count} transactions "
                f"executed within 48 hours in '{row['category']}'. Cluster total: {format_inr(cluster_total)} "
                f"(Single-order baseline: {format_inr(ref_baseline)}, +{delta_pct:.1f}% burst expansion)."
            )
            prompt = f"Authorize transaction frequency review on {clean_vendor}? (Y/N)"
            anomaly_id = _stable_anomaly_id("VEL", clean_vendor, row["date"])

            anomalies.append({
                "anomaly_id": anomaly_id,
                "transaction_id": int(row["id"]) if "id" in row and pd.notna(row["id"]) else None,
                "vendor": str(row["vendor"]),
                "clean_vendor": clean_vendor,
                "category": str(row["category"]),
                "anomaly_type": anomaly_type,
                "cadence": "BURST_48H",
                "baseline_amount": round(ref_baseline, 2),
                "current_amount": round(cluster_total, 2),
                "delta_pct": round(delta_pct, 2),
                "nominal_variance": round(nominal_var, 2),
                "z_score": round(z_val, 2),
                "annualized_drain": annualized_drain,
                "empirical_finding": finding_text,
                "recommended_action": rec_action,
                "confirmation_prompt": prompt,
                "status": "PENDING"
            })
        else:
            nominal_var = max(0.0, amount - baseline)
            delta_pct = (nominal_var / baseline * 100.0) if baseline > 0 else 0.0
            anomaly_type = "VOLUME_ANOMALY"
            rec_action = "RECLASSIFY" if z_val < 3.5 else "BLOCK_AUTOPAY"
            annualized_drain = round(nominal_var, 2) if delta_pct > 500.0 else round(nominal_var * 4.0, 2)
            finding_text = (
                f"Statistical spending outlier detected in '{row['category']}' by {clean_vendor}. "
                f"Amount of {format_inr(amount)} deviates significantly from benchmark baseline of {format_inr(baseline)} "
                f"(+{delta_pct:.1f}% nominal delta, Empirical Z-Score: {z_val:.2f})."
            )
            prompt = f"Authorize auditing or reclassifying {clean_vendor} ({format_inr(amount)})? (Y/N)"
            anomaly_id = _stable_anomaly_id("VOL", clean_vendor, row.get("id", row["date"]))

            anomalies.append({
                "anomaly_id": anomaly_id,
                "transaction_id": int(row["id"]) if "id" in row and pd.notna(row["id"]) else None,
                "vendor": str(row["vendor"]),
                "clean_vendor": clean_vendor,
                "category": str(row["category"]),
                "anomaly_type": anomaly_type,
                "cadence": "SPORADIC_SPIKE",
                "baseline_amount": round(baseline, 2),
                "current_amount": round(amount, 2),
                "delta_pct": round(delta_pct, 2),
                "nominal_variance": round(nominal_var, 2),
                "z_score": round(z_val, 2),
                "annualized_drain": annualized_drain,
                "empirical_finding": finding_text,
                "recommended_action": rec_action,
                "confirmation_prompt": prompt,
                "status": "PENDING"
            })

    return anomalies


def compute_monthly_run_rate_projections(
    df: pd.DataFrame
) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
    """
    Extrapolates month-to-date (MTD) expenditure velocity to calendar month-end
    and benchmarks against the trailing 90-day monthly baseline in INR (₹).
    Flags CATEGORY_LEAK if MTD projected run-rate exceeds historical baseline by > 15% and nominal variance > ₹1,500.
    """
    debits = df[df["type"] == "debit"].copy()
    if debits.empty:
        return pd.DataFrame(), []

    debits["date_dt"] = pd.to_datetime(debits["date"])
    max_date = debits["date_dt"].max()

    # Trailing 90-day window (excluding current month)
    current_month_start = pd.Timestamp(year=max_date.year, month=max_date.month, day=1)
    trailing_90d_start = current_month_start - pd.Timedelta(days=90)

    t90_data = debits[(debits["date_dt"] >= trailing_90d_start) & (debits["date_dt"] < current_month_start)]
    mtd_data = debits[debits["date_dt"] >= current_month_start]

    if not t90_data.empty:
        t90_total_days = max(1, (current_month_start - trailing_90d_start).days)
        t90_category_monthly = (t90_data.groupby("category")["amount"].sum() / (t90_total_days / 30.0)).to_dict()
    else:
        total_days = max(1, (max_date - debits["date_dt"].min()).days)
        t90_category_monthly = (debits.groupby("category")["amount"].sum() / (max(30, total_days) / 30.0)).to_dict()

    days_in_month = calendar.monthrange(max_date.year, max_date.month)[1]
    days_elapsed = max(1, max_date.day)
    projection_multiplier = days_in_month / days_elapsed

    mtd_actual = mtd_data.groupby("category")["amount"].sum().to_dict() if not mtd_data.empty else {}
    all_categories = sorted(list(set(list(t90_category_monthly.keys()) + list(mtd_actual.keys()))))

    rows = []
    category_leaks: List[Dict[str, Any]] = []
    leak_counter = 1

    for cat in all_categories:
        baseline_rate = float(t90_category_monthly.get(cat, 0.0))
        actual_mtd = float(mtd_actual.get(cat, 0.0))
        projected_run_rate = actual_mtd * projection_multiplier
        variance = projected_run_rate - baseline_rate
        pct_variance = ((variance / baseline_rate) * 100.0) if baseline_rate > 0 else (100.0 if projected_run_rate > 0 else 0.0)

        is_elevated = baseline_rate > 0 and pct_variance > 15.0 and variance > 1500.0

        rows.append({
            "category": cat,
            "baseline_run_rate": round(baseline_rate, 2),
            "actual_mtd_spend": round(actual_mtd, 2),
            "projected_run_rate": round(projected_run_rate, 2),
            "variance": round(variance, 2),
            "variance_pct": round(pct_variance, 2),
            "status": "ELEVATED" if is_elevated else "NOMINAL"
        })

        # Flag Category Leak Anomaly (requires an established trailing baseline > 0)
        if is_elevated and variance > 2000.0:
            annualized_drain = round(variance * 12.0, 2)
            anomaly_id = _stable_anomaly_id("LEA", cat, max_date.strftime("%Y-%m"))
            leak_counter += 1

            finding_text = (
                f"Budget pace overrun detected in '{cat}'. Trailing 90-day baseline established monthly spending of "
                f"{format_inr(baseline_rate)}. Month-to-date velocity ({format_inr(actual_mtd)} across {days_elapsed} days) "
                f"projects monthly closure at {format_inr(projected_run_rate)} (+{pct_variance:.1f}% / +{format_inr(variance)} over baseline)."
            )
            prompt = f"Authorize capping budget allocation on '{cat}' at baseline {format_inr(baseline_rate)}? (Y/N)"

            category_leaks.append({
                "anomaly_id": anomaly_id,
                "transaction_id": None,
                "vendor": f"CATEGORY // {cat.upper()}",
                "clean_vendor": f"{cat.upper()}_LEAK",
                "category": cat,
                "anomaly_type": "CATEGORY_LEAK",
                "cadence": "MONTHLY_MTD",
                "baseline_amount": round(baseline_rate, 2),
                "current_amount": round(projected_run_rate, 2),
                "delta_pct": round(pct_variance, 2),
                "nominal_variance": round(variance, 2),
                "z_score": round(pct_variance / 20.0, 2),
                "annualized_drain": annualized_drain,
                "empirical_finding": finding_text,
                "recommended_action": "CAP_BUDGET",
                "confirmation_prompt": prompt,
                "status": "PENDING"
            })

    run_rate_df = pd.DataFrame(rows)
    return run_rate_df, category_leaks


def run_full_forensic_pipeline(db_path: str = DATABASE_PATH) -> Dict[str, Any]:
    """
    Executes all analytical algorithms, synchronizes findings with SQLite,
    and returns analytical payloads.
    """
    from ingestion import load_transactions_from_db

    df = load_transactions_from_db(db_path)
    if df.empty:
        return {
            "transactions_count": 0,
            "total_spend": 0.0,
            "findings": [],
            "run_rate_df": pd.DataFrame(),
            "active_subscriptions_count": 0,
            "total_annualized_drain": 0.0
        }

    sub_anomalies = detect_subscription_drift(df)
    ml_anomalies = detect_outliers_and_velocity_spikes(df)
    run_rate_df, leak_anomalies = compute_monthly_run_rate_projections(df)

    all_findings = sub_anomalies + ml_anomalies + leak_anomalies

    # Synchronize into SQLite audit_findings table
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT anomaly_id, status FROM audit_findings")
        existing_status = {row[0]: row[1] for row in cursor.fetchall()}

        for f in all_findings:
            anm_id = f["anomaly_id"]
            if anm_id in existing_status:
                f["status"] = existing_status[anm_id]
                continue

            cursor.execute(
                """
                INSERT OR REPLACE INTO audit_findings (
                    anomaly_id, transaction_id, vendor, clean_vendor, category, anomaly_type,
                    cadence, baseline_amount, current_amount, delta_pct, nominal_variance,
                    z_score, annualized_drain, empirical_finding, recommended_action,
                    confirmation_prompt, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f["anomaly_id"],
                    f.get("transaction_id"),
                    f["vendor"],
                    f["clean_vendor"],
                    f["category"],
                    f["anomaly_type"],
                    f.get("cadence"),
                    f["baseline_amount"],
                    f["current_amount"],
                    f["delta_pct"],
                    f["nominal_variance"],
                    f.get("z_score"),
                    f["annualized_drain"],
                    f["empirical_finding"],
                    f["recommended_action"],
                    f["confirmation_prompt"],
                    f["status"]
                )
            )
        conn.commit()

        persisted_findings_df = pd.read_sql_query(
            "SELECT * FROM audit_findings ORDER BY created_at DESC", conn
        )

    debits = df[df["type"] == "debit"]
    sub_count = len(sub_anomalies)
    pending_df = persisted_findings_df[persisted_findings_df["status"] == "PENDING"] if not persisted_findings_df.empty else persisted_findings_df
    total_drain = float(pending_df["annualized_drain"].sum()) if not pending_df.empty else 0.0

    return {
        "transactions_count": len(df),
        "total_spend": float(debits["amount"].sum()),
        "findings": persisted_findings_df.to_dict(orient="records"),
        "findings_df": persisted_findings_df,
        "run_rate_df": run_rate_df,
        "active_subscriptions_count": sub_count,
        "total_annualized_drain": total_drain
    }
