# KharchaAudit: Forensic Expense Engine (INR Edition)

> **Automated Financial Leak & Anomaly Auditor for Indian Banking & UPI Statements**  
> *Developed at Department of Computer Science & Engineering (AIML), School of Engineering & Technology, D. Y. Patil Agriculture & Technical University, Talsande, Kolhapur.*  
> **Academic Year:** 2025–26  
> **Guide:** Mr. R. S. Todkar  
> **Authors:** Sarthak Surywanshi, Satish Jambhale, Shrinath Rajput, Zilhan Patwekar

---

## 🇮🇳 Project Overview

**KharchaAudit** is an institutional-grade financial auditing and expenditure surveillance engine built specifically for the **Indian digital banking and Unified Payments Interface (UPI) ecosystem**. 

Traditional personal finance apps rely on passive backward-looking pie charts or easily bypassed static budget rules, while conversational AI chatbots suffer from mathematical hallucinations. KharchaAudit replaces passive accounting with an **active, deterministic supervisory internal auditor**:
- **Indian Rupee (INR / ₹) Native:** All variance scoring, burst metrics, and financial reporting enforce authentic Indian comma grouping (e.g., `₹4,12,850.00`).
- **Indian Banking & UPI Support:** Multi-stage regex sanitization decodes obfuscated narration tokens from HDFC, State Bank of India (SBI), ICICI Bank, Axis Bank, Paytm, PhonePe, and Google Pay (e.g., `UPI/4321908129/SWIGGY/swiggy@icici` $\to$ `SWIGGY`).
- **Cadence & Auto-Debit Drift Detection:** Detects silent price expansion on recurring 30-day and 7-day e-mandates (e.g., Netflix stepping up from ₹649 to ₹799/month, resulting in ₹1,800/yr leak).
- **Unsupervised Anomaly Scoring:** Uses Scikit-learn's `IsolationForest` to isolate volumetric outliers and 48-hour velocity spikes with zero reliance on labeled training data.
- **Month-to-Date (MTD) Run-Rate Extrapolation:** Projects intra-month spending velocity in INR against trailing 90-day category baselines to catch overruns weeks before month-end ledger closure.
- **Human-in-the-Loop Governance:** Flagged leaks route to an **Anomaly Confirmation Queue** requiring explicit binary authorization (`Authorize` / `Dismiss`). Approved actions trigger atomic raw SQL transactions to enact spending caps or auto-debit freezes.

---

## 🏛️ System Architecture

```
+---------------------------------------------------------------------------------------------------+
|                                  KHARCHAAUDIT SYSTEM PIPELINE                                     |
+---------------------------------------------------------------------------------------------------+
|  1. INGESTION LAYER       |  2. ANALYTICS & ML ENGINE      |  3. SUPERVISORY AGENT               |
|  - Multi-Bank CSV Parser  |  - Inter-Transaction Cadence   |  - Senior Internal Auditor Persona  |
|  - Regex Token Stripper   |  - Isolation Forest Outliers   |  - Strict Pydantic JSON Schema      |
|  - Canonical Merchant Map |  - 48h Velocity Spike Counter  |  - Local Deterministic Fallback     |
|  - INR Currency Formatter |  - MTD Run-Rate Extrapolator   |  - Remediation Advice Synthesis     |
+---------------------------------------------------------------------------------------------------+
                                              |
                                              v
+---------------------------------------------------------------------------------------------------+
|  4. RELATIONAL DATASTORE (SQLite 3)                                                                |
|  - transactions Table (Raw, Canonical, Timestamps, Amounts in INR)                                |
|  - audit_findings Table (Status: PENDING, CONFIRMED, DISMISSED)                                    |
|  - audit_rules Table (Threshold Enforcements & Governance Policies)                                |
+---------------------------------------------------------------------------------------------------+
                                              |
                                              v
+---------------------------------------------------------------------------------------------------+
|  5. SECOPS & FINOPS DASHBOARD (Streamlit & Altair)                                                |
|  - KPI Telemetry Top Bar (Spend, Leakage, Record Counts)                                          |
|  - Anomaly Confirmation Queue (Severity Badges, Memos, Authorize/Dismiss Controls)                 |
|  - Altair Run-Rate Projection & Category Burn Rate Visualizations                                 |
|  - Forensic Transaction Ledger & Outlier Distribution Histograms                                  |
+---------------------------------------------------------------------------------------------------+
```

![System Architecture](report_diagrams/image3.jpeg)

---

## 📊 Visualizations & Dashboard

### 1. Month-to-Date (MTD) Run-Rate Extrapolation vs. 90-Day Baseline
![Altair Run-Rate Charts](report_diagrams/image10.jpeg)

### 2. Supervisory Telemetry Top Bar & Anomaly Confirmation Queue
![Anomaly Confirmation Queue](report_diagrams/image11.jpeg)

### 3. Forensic Transaction Ledger & Isolation Forest Outlier Distribution
![Forensic Ledger](report_diagrams/image12.jpeg)

---

## 📂 Repository Structure

| File / Directory | Description |
| :--- | :--- |
| `app.py` | Dark-themed (`#0A0F1D`) Streamlit supervisory dashboard with live KPI telemetry, confirmation queue, and Altair charts. |
| `ingestion.py` | Statement parsing, multi-regex token stripping, canonical merchant dictionary, and Indian Rupee formatting. |
| `analytics.py` | Cadence periodicity tracker (~30d/7d), Scikit-learn Isolation Forest model, 48-hour velocity burst counter, and MTD run-rate projector. |
| `auditor_agent.py` | Senior Internal Auditor agent enforcing strict Pydantic `AuditorMemo` JSON schemas with local deterministic fallback. |
| `sample_generator.py` | Benchmark Indian transaction generator producing 93 authentic banking entries across 7 categories. |
| `sample_transactions.csv`| Benchmark dataset in INR featuring Netflix/Spotify drift, Swiggy velocity clusters, and Apple BKC outliers. |
| `schema.sql` | Relational SQLite schema with indexed tables: `transactions`, `audit_findings`, and `audit_rules`. |
| `forensic_audit.db` | Pre-initialized SQLite 3 database with 93 normalized transactions ready for immediate exploration. |
| `verify_inr_pipeline.py` | Automated verification script validating ingestion, anomaly detection, and state transition integrity. |
| `generate_diagrams.py` | Script to programmatically generate publication-grade system architecture and UML diagrams. |
| `build_final_project_report.py` | Automated compiler for the 55-page academic Final Project Report (.docx). |
| `build_perfect_synopsis.py` | Automated compiler for the 13-page academic Project Synopsis (.docx). |
| `report_diagrams/` | Directory containing all 10 high-resolution UML diagrams, DFDs, and system screenshots. |
| `KharchaAudit_Final_Project_Report.docx` | Full official 55-page Final Project Report formatted for D. Y. Patil University submission. |
| `KharchaAudit_Final_Synopsis.docx` | Official 13-page Project Synopsis formatted for D. Y. Patil University submission. |

---

## ⚡ Quickstart & Installation

### 1. Clone the Repository
```bash
git clone https://github.com/alokchougule96/KharchaAudit.git
cd KharchaAudit
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Launch the Audit Dashboard
```bash
streamlit run app.py
```
Open **`http://localhost:8501`** in your browser.

---

## 🧪 Operational Workflow

1. **Load Benchmark Data:** In the left sidebar, click **"Load Indian Benchmark CSV (₹)"** to populate the 93-transaction dataset.
2. **Review Confirmation Queue:** Inspect detected anomalies in the **Anomaly Confirmation Queue** (e.g., Netflix subscription drift, 48-hour Swiggy food delivery bursts, and one-off hardware CapEx debits).
3. **Authorize Governance Actions:** Click **`[✓ Authorize Action]`** to enact spending caps or auto-debit freezes. An atomic raw SQL transaction updates `audit_status = 'CONFIRMED'` and registers the rule in `audit_rules`.
4. **Inspect Run-Rate Variance:** Review the **Run-Rate & Category Charts** tab to evaluate trailing 90-day baselines vs. month-to-date velocity extrapolations.
5. **Explore Ledger & Export:** Search transactions by merchant or category and download the audited ledger in CSV format.

---

## 📑 Academic Deliverables

- **Final Project Report:** [`KharchaAudit_Final_Project_Report.docx`](KharchaAudit_Final_Project_Report.docx)
- **Project Synopsis:** [`KharchaAudit_Final_Synopsis.docx`](KharchaAudit_Final_Synopsis.docx)

---

## 📜 License
This project is open-source under the MIT License.
