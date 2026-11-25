-- ============================================================================
-- Project: KharchaAudit - Forensic Expense Engine (INR Edition)
-- Institution: D Y Patil Agriculture & Technical University, Talsande
-- Department: Computer Science & Engineering | Academic Year 2026-27
-- Database Schema: SQLite Ledger for Transaction Normalization & Audit State
-- ============================================================================

PRAGMA foreign_keys = ON;

-- 1. Transactions Ledger Table (Stores cleaned bank & UPI transactions)
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,                     -- ISO format: YYYY-MM-DD
    vendor TEXT NOT NULL,                   -- Raw narrative from bank statement / UPI
    clean_vendor TEXT NOT NULL,             -- Normalized canonical merchant entity
    amount REAL NOT NULL,                   -- Transaction amount in INR (₹)
    type TEXT NOT NULL CHECK(type IN ('debit', 'credit', 'DEBIT', 'CREDIT')),
    category TEXT NOT NULL DEFAULT 'Uncategorized',
    flagged INTEGER NOT NULL DEFAULT 0 CHECK(flagged IN (0, 1)),
    audit_status TEXT NOT NULL DEFAULT 'PENDING' CHECK(audit_status IN ('PENDING', 'CONFIRMED', 'DISMISSED')),
    anomaly_id TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Fast lookup indexes for merchant grouping, dates, and audit review
CREATE INDEX IF NOT EXISTS idx_txns_clean_vendor ON transactions(clean_vendor);
CREATE INDEX IF NOT EXISTS idx_txns_date ON transactions(date);
CREATE INDEX IF NOT EXISTS idx_txns_category ON transactions(category);
CREATE INDEX IF NOT EXISTS idx_txns_audit_status ON transactions(audit_status);

-- 2. Audit Findings & Anomaly Log (Stores isolated leaks, drift, and outlier proofs)
CREATE TABLE IF NOT EXISTS audit_findings (
    anomaly_id TEXT PRIMARY KEY,
    transaction_id INTEGER,
    vendor TEXT NOT NULL,
    clean_vendor TEXT NOT NULL,
    category TEXT NOT NULL,
    anomaly_type TEXT NOT NULL CHECK(anomaly_type IN ('SUBSCRIPTION_DRIFT', 'VOLUME_ANOMALY', 'CATEGORY_LEAK', 'VELOCITY_SPIKE')),
    cadence TEXT,                           -- e.g. 'MONTHLY (~30d)', 'WEEKLY (~7d)', 'BURST_48H'
    baseline_amount REAL NOT NULL,          -- Pre-spike baseline in INR (₹)
    current_amount REAL NOT NULL,           -- Current settlement or projected spend in INR (₹)
    delta_pct REAL NOT NULL,                -- Percentage increase over baseline
    nominal_variance REAL NOT NULL,         -- Absolute difference in INR (₹)
    z_score REAL,                           -- Statistical Z-score from Isolation Forest / Gaussian model
    annualized_drain REAL NOT NULL,         -- Projected 12-month drain in INR (₹)
    empirical_finding TEXT NOT NULL,        -- Structured findings text
    recommended_action TEXT NOT NULL CHECK(recommended_action IN ('RECLASSIFY', 'FLAG_SUBSCRIPTION', 'BLOCK_AUTOPAY', 'CAP_BUDGET')),
    confirmation_prompt TEXT NOT NULL,      -- Discrete human authorization prompt
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING', 'CONFIRMED', 'DISMISSED')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP,
    FOREIGN KEY (transaction_id) REFERENCES transactions(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_findings_status ON audit_findings(status);
CREATE INDEX IF NOT EXISTS idx_findings_vendor ON audit_findings(clean_vendor);

-- 3. Confirmed Budget Caps & Auto-Pay Mandate Rules
CREATE TABLE IF NOT EXISTS audit_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clean_vendor TEXT NOT NULL,
    action_type TEXT NOT NULL,
    rule_scope TEXT NOT NULL DEFAULT 'VENDOR',
    baseline_cap REAL,                      -- Authorized spending cap in INR (₹)
    enacted_from_anomaly_id TEXT,
    notes TEXT,
    enacted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
