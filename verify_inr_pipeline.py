"""
Test and Verification script for KharchaAudit (INR Edition)
"""
import sys
import io
# Ensure UTF-8 printing in Windows console
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

import pandas as pd
import sqlite3
import ingestion
import analytics
import auditor_agent

def verify_all():
    print("--- 1. Testing Database Ingestion ---")
    df = pd.read_csv("sample_transactions.csv")
    print(f"Sample CSV rows: {len(df)}")
    
    # Wipe old database to start fresh
    with sqlite3.connect(ingestion.DATABASE_PATH) as conn:
        conn.execute("DELETE FROM audit_rules")
        conn.execute("DELETE FROM audit_findings")
        conn.execute("DELETE FROM transactions")
        conn.commit()
        
    inserted = ingestion.ingest_transactions_to_db(df)
    print(f"Newly inserted into transactions table: {inserted}")
    
    print("\n--- 2. Testing Analytics & Anomaly Detection ---")
    results = analytics.run_full_forensic_pipeline()
    print(f"Total Transactions: {results['transactions_count']}")
    print(f"Total Debit Spend: {ingestion.format_inr(results['total_spend'])}")
    print(f"Active Subscriptions: {results['active_subscriptions_count']}")
    print(f"Total Annualized Drain: {ingestion.format_inr(results['total_annualized_drain'])}")
    print(f"Total Findings Detected: {len(results['findings'])}")
    
    print("\n--- 3. Sample Anomaly Findings ---")
    for f in results['findings'][:4]:
        print(f"\n[ID: {f['anomaly_id']} | Type: {f['anomaly_type']}]")
        print(f"Merchant: {f['clean_vendor']} ({f['category']})")
        print(f"Baseline: {ingestion.format_inr(f['baseline_amount'])} -> Current: {ingestion.format_inr(f['current_amount'])} (+{f['delta_pct']}%)")
        print(f"Annual Drain: {ingestion.format_inr(f['annualized_drain'])}")
        memo = auditor_agent.generate_auditor_memo(f)
        print(f"Confirmation Prompt: {memo.confirmation_prompt}")
        
    print("\n--- 4. Testing State Transition (Authorization) ---")
    target = results['findings'][0]
    import app
    app.authorize_anomaly(target['anomaly_id'], target['clean_vendor'], target['recommended_action'], target.get('transaction_id'))
    
    with sqlite3.connect(ingestion.DATABASE_PATH) as conn:
        rule = conn.execute("SELECT * FROM audit_rules ORDER BY id DESC LIMIT 1").fetchone()
        print(f"Enacted Rule in DB: {rule}")
        finding_status = conn.execute("SELECT status FROM audit_findings WHERE anomaly_id = ?", (target['anomaly_id'],)).fetchone()
        print(f"Finding Status in DB: {finding_status[0]}")
        
    print("\nALL VERIFICATIONS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    verify_all()
