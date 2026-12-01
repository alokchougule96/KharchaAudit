"""
Project: KharchaAudit - Forensic Expense Engine (INR Edition)
Module: Data Ingestion & Indian Banking/UPI Statement Sanitization
Team: DY Patil Agriculture & Technical University, Talsande | Academic Year 2026-27

This module handles:
1. Parsing raw Indian bank CSV statements (HDFC, SBI, ICICI, Axis, Kotak, GPay, PhonePe, Paytm).
2. Sanitizing obfuscated UPI reference numbers, terminal IDs, and merchant codes.
3. Categorizing transactions into Indian expenditure buckets (Food Delivery, Quick Commerce, OTT, Cabs, etc.).
4. Deduplicating and loading clean records into local SQLite storage.
"""

import os
import re
import sqlite3
from typing import Dict, List, Optional, Tuple, Union
import numpy as np
import pandas as pd


DATABASE_PATH = os.path.join(os.path.dirname(__file__), "forensic_audit.db")
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.sql")


# ---------------------------------------------------------------------------
# Canonical Indian Merchant Dictionary (Regex -> Canonical Name, Category)
# Handcrafted for Indian personal banking & digital UPI payment ecosystems
# ---------------------------------------------------------------------------
INDIAN_CANONICAL_MERCHANTS: List[Tuple[str, str, str]] = [
    # Quick Commerce & Food Delivery (Match specific subscriptions before generic vendor)
    (r"\b(SWIGGY[\s\-\*]?ONE|BUNDL.*MEMBERSHIP)\b", "SWIGGY ONE", "OTT & Subscriptions"),
    (r"\b(ZOMATO[\s\-\*]?GOLD)\b", "ZOMATO GOLD", "OTT & Subscriptions"),
    (r"\b(SWIGGY|BUNDL TECHNOLOGIES)\b", "SWIGGY", "Food Delivery & Dining"),
    (r"\b(ZOMATO|DEEPINDER)\b", "ZOMATO", "Food Delivery & Dining"),
    (r"\b(BLINKIT|GROFERS)\b", "BLINKIT", "Quick Commerce & Groceries"),
    (r"\b(ZEPTO|KIRANAKART)\b", "ZEPTO", "Quick Commerce & Groceries"),
    (r"\b(INSTAMART)\b", "SWIGGY INSTAMART", "Quick Commerce & Groceries"),
    (r"\b(BIGBASKET|INNOVATIVE RETAIL)\b", "BIGBASKET", "Quick Commerce & Groceries"),
    (r"\b(DMART|AVENUE SUPERMARTS)\b", "DMART", "Quick Commerce & Groceries"),
    (r"\b(NATURES BASKET)\b", "NATURES BASKET", "Quick Commerce & Groceries"),

    # OTT & Digital Entertainment Subscriptions
    (r"\b(NETFLIX|NETFLIX INDIA|NETFLIX\.COM)\b", "NETFLIX INDIA", "OTT & Subscriptions"),
    (r"\b(HOTSTAR|DISNEY\*?HOTSTAR|DISNEY STAR|NOVI DIGITAL)\b", "DISNEY+ HOTSTAR", "OTT & Subscriptions"),
    (r"\b(SPOTIFY|SPOTIFY INDIA)\b", "SPOTIFY INDIA", "OTT & Subscriptions"),
    (r"\b(PRIME VIDEO|AMAZON PRIME|PRIME MEMBER)\b", "AMAZON PRIME", "OTT & Subscriptions"),
    (r"\b(YOUTUBE\*?PREMIUM|GOOGLE\*?YOUTUBE)\b", "YOUTUBE PREMIUM", "OTT & Subscriptions"),
    (r"\b(SONYLIV|SONY PICTURES)\b", "SONYLIV", "OTT & Subscriptions"),
    (r"\b(ZEE5|ZEE ENTERTAINMENT)\b", "ZEE5", "OTT & Subscriptions"),
    (r"\b(JIOCINEMA|JIO CINEMA)\b", "JIOCINEMA", "OTT & Subscriptions"),
    (r"\b(APPLE\.COM/BILL|APPLE SERVICES|ICLOUD)\b", "APPLE SERVICES", "OTT & Subscriptions"),

    # Daily Commute, Cabs & Transit
    (r"\b(UBER|UBER INDIA|UBER TRIP|UBER EATS)\b", "UBER INDIA", "Cab & Daily Commute"),
    (r"\b(OLA|OLA CABS|ANI TECHNOLOGIES)\b", "OLA CABS", "Cab & Daily Commute"),
    (r"\b(RAPIDO|ROOPENEN)\b", "RAPIDO", "Cab & Daily Commute"),
    (r"\b(NANDI TOLL|FASTAG|IHMCL|NETC FASTAG)\b", "FASTAG TOLL", "Cab & Daily Commute"),
    (r"\b(METRO RAIL|BMRC|MAHA METRO|DELHI METRO)\b", "METRO TRANSIT", "Cab & Daily Commute"),

    # Fuel & Vehicle
    (r"\b(INDIAN OIL|IOCL|IND OIL)\b", "INDIAN OIL", "Fuel & Vehicle"),
    (r"\b(HINDUSTAN PETROL|HPCL|HP PETROL)\b", "HP PETROL", "Fuel & Vehicle"),
    (r"\b(BHARAT PETROL|BPCL)\b", "BHARAT PETROLEUM", "Fuel & Vehicle"),
    (r"\b(SHELL PETROL|SHELL INDIA)\b", "SHELL FUEL", "Fuel & Vehicle"),

    # E-Commerce & Retail Shopping
    (r"\b(AMAZON|AMZN|AMZN MKTP|AMAZON PAY)\b", "AMAZON INDIA", "E-Commerce & Shopping"),
    (r"\b(FLIPKART|FKART|FLIPKART PAYMENTS)\b", "FLIPKART", "E-Commerce & Shopping"),
    (r"\b(MYNTRA|MYNTRA DESIGNS)\b", "MYNTRA", "E-Commerce & Shopping"),
    (r"\b(AJIO|RELIANCE RETAIL AJIO)\b", "AJIO", "E-Commerce & Shopping"),
    (r"\b(NYKAA|FSN E-COMMERCE)\b", "NYKAA", "E-Commerce & Shopping"),
    (r"\b(MEESHO|FASHNEAR)\b", "MEESHO", "E-Commerce & Shopping"),
    (r"\b(ZARA|ZARA INDIA)\b", "ZARA", "E-Commerce & Shopping"),
    (r"\b(H&M|H AND M HENNES)\b", "H&M", "E-Commerce & Shopping"),

    # Electronics & Gadgets (High Value Outliers)
    (r"\b(APPLE STORE BKC|APPLE STORE SAKET|APPLE STORE)\b", "APPLE STORE INDIA", "Electronics & Gadgets"),
    (r"\b(CROMA|INFINITI RETAIL)\b", "CROMA", "Electronics & Gadgets"),
    (r"\b(RELIANCE DIGITAL)\b", "RELIANCE DIGITAL", "Electronics & Gadgets"),
    (r"\b(VIJAY SALES)\b", "VIJAY SALES", "Electronics & Gadgets"),
    (r"\b(TANISHQ|TITAN COMPANY)\b", "TANISHQ JEWELLERY", "Jewellery & Luxury"),

    # Telecom, Internet & Utilities
    (r"\b(JIO|RELIANCE JIO|JIO PREPAID|JIO FIBER)\b", "JIO RECHARGE", "Utilities & Bills"),
    (r"\b(AIRTEL|BHARTI AIRTEL|AIRTEL FIBER|AIRTEL BROADBAND)\b", "AIRTEL BROADBAND", "Utilities & Bills"),
    (r"\b(TATA PLAY|TATA SKY)\b", "TATA PLAY", "Utilities & Bills"),
    (r"\b(BESCOM|MSEDCL|MAHADISCOM|TATA POWER|ADANI ELECTRICITY)\b", "ELECTRICITY BOARD", "Utilities & Bills"),
    (r"\b(INDANE|BHARAT GAS|HP GAS|MAHANAGAR GAS|MGL)\b", "PIPED GAS / LPG", "Utilities & Bills"),

    # Health, Gym & Lifestyle
    (r"\b(CULT\.FIT|CUREFIT|CULT GYM)\b", "CULT.FIT", "Health & Fitness"),
    (r"\b(APOLLO PHARMACY|APOLLO HOSPITALS)\b", "APOLLO PHARMACY", "Health & Medical"),
    (r"\b(1MG|TATA 1MG)\b", "TATA 1MG", "Health & Medical"),
    (r"\b(PHARMEASY)\b", "PHARMEASY", "Health & Medical"),

    # Travel, Hotels & Flights
    (r"\b(IRCTC|INDIAN RAILWAYS)\b", "IRCTC", "Travel & Tourism"),
    (r"\b(MAKEMYTRIP|MMT|MAKE MY TRIP)\b", "MAKEMYTRIP", "Travel & Tourism"),
    (r"\b(INDIGO|INTERGLOBE AVIATION)\b", "INDIGO AIRLINES", "Travel & Tourism"),
    (r"\b(AIR INDIA|AIR INDIA EXPRESS)\b", "AIR INDIA", "Travel & Tourism"),
    (r"\b(CLEARTRIP)\b", "CLEARTRIP", "Travel & Tourism"),

    # Cafes & Casual Dining
    (r"\b(STARBUCKS|TATA STARBUCKS)\b", "STARBUCKS", "Food Delivery & Dining"),
    (r"\b(BLUE TOKAI|BLUE TOKAI COFFEE)\b", "BLUE TOKAI", "Food Delivery & Dining"),
    (r"\b(THIRD WAVE|THIRD WAVE COFFEE)\b", "THIRD WAVE COFFEE", "Food Delivery & Dining"),
    (r"\b(CHAI POINT|CHAAYOS)\b", "CHAAYOS / CHAI POINT", "Food Delivery & Dining"),
    (r"\b(MCDONALDS|HARDCASTLE)\b", "MCDONALDS", "Food Delivery & Dining"),
    (r"\b(DOMINOS|JUBILANT FOODWORKS)\b", "DOMINOS PIZZA", "Food Delivery & Dining"),

    # Professional & SaaS
    (r"\b(AWS|AMAZON WEB SERVICES)\b", "AWS INDIA", "Cloud & Professional"),
    (r"\b(GOOGLE CLOUD|GCP)\b", "GOOGLE CLOUD", "Cloud & Professional"),
    (r"\b(GITHUB)\b", "GITHUB", "Cloud & Professional"),
    (r"\b(CHATGPT|OPENAI)\b", "OPENAI CHATGPT", "Cloud & Professional"),
    (r"\b(LINKEDIN|LINKEDIN PREMIUM)\b", "LINKEDIN PREMIUM", "Cloud & Professional"),
]

# Fallback Keyword Classifiers for Indian Transactions
INDIAN_CATEGORY_KEYWORDS = {
    "Food Delivery & Dining": ["restaurant", "cafe", "coffee", "dhaba", "bistro", "biryani", "bakery", "kitchen", "caterers", "eats", "dine"],
    "Quick Commerce & Groceries": ["mart", "supermarket", "groceries", "kirana", "provision", "vegetables", "fruits", "dairy", "milk"],
    "OTT & Subscriptions": ["music", "streaming", "prime", "subscription", "recurring", "annual fee", "entertainment"],
    "Cab & Daily Commute": ["cab", "taxi", "ride", "auto", "travels", "toll", "fastag", "parking"],
    "Fuel & Vehicle": ["petrol", "diesel", "fuel", "gas station", "cng", "service station"],
    "E-Commerce & Shopping": ["retail", "fashion", "apparel", "clothing", "lifestyle", "shopping", "store", "footwear"],
    "Electronics & Gadgets": ["electronics", "digital", "gadgets", "computer", "mobile", "laptop", "hardware"],
    "Utilities & Bills": ["broadband", "fiber", "recharge", "electricity", "water", "bill payment", "telecom", "dth"],
    "Health & Fitness": ["gym", "fitness", "yoga", "pharmacy", "chemist", "hospital", "clinic", "diagnostic"],
    "Travel & Tourism": ["hotel", "resort", "flight", "airlines", "railways", "booking", "homestay"],
    "Professional & Income": ["salary", "retainer", "dividend", "interest", "consulting", "stipend"]
}


def format_inr(number: float, show_paise: bool = True) -> str:
    """
    Formats a numeric amount into Indian Rupee (INR / ₹) representation using
    standard Indian numbering commas (e.g., 1,49,900.00 instead of 149,900.00).
    """
    if number is None or (isinstance(number, float) and np.isnan(number)):
        return "₹0.00"

    is_negative = number < 0
    num_abs = abs(float(number))
    rounded_str = f"{num_abs:.2f}"
    int_part, paise_part = rounded_str.split(".")

    if len(int_part) <= 3:
        formatted_int = int_part
    else:
        last_three = int_part[-3:]
        remaining = int_part[:-3]
        groups = []
        while remaining:
            groups.append(remaining[-2:])
            remaining = remaining[:-2]
        groups.reverse()
        formatted_int = ",".join(groups) + "," + last_three

    result = f"₹{'-' if is_negative else ''}{formatted_int}"
    if show_paise:
        result += f".{paise_part}"
    return result


def init_db(db_path: str = DATABASE_PATH, schema_path: str = SCHEMA_PATH) -> None:
    """Initializes local SQLite database with relational constraints and tables."""
    with sqlite3.connect(db_path) as conn:
        with open(schema_path, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.commit()


def clean_vendor_string(raw_vendor: str) -> Tuple[str, str]:
    """
    Sanitizes Indian bank statement narratives and UPI reference strings:
    - Strips UPI handles (e.g. /swiggy@icici/UPI), RRN numbers, POS terminal IDs.
    - Matches against canonical Indian merchant dictionary.
    - Returns: (clean_vendor_name, inferred_category)
    """
    if not isinstance(raw_vendor, str) or not raw_vendor.strip():
        return "UNKNOWN_PAYEE", "General Living"

    text = raw_vendor.strip().upper()

    # Step 1: Check canonical rule set first (fastest and most accurate)
    for pattern, canonical_name, category in INDIAN_CANONICAL_MERCHANTS:
        if re.search(pattern, text, flags=re.IGNORECASE):
            return canonical_name, category

    # Step 2: Strip Indian banking prefixes & UPI wrappers
    prefixes_to_strip = [
        r"^UPI/(?:\d+/)?",                         # e.g., UPI/4321908129/
        r"^UPI-",                                  # e.g., UPI-ZOMATO
        r"^(?:POS|E-COMM|E-COM)\s+(?:PURCHASE|DEBIT|DOM)?\s*",
        r"^(?:NEFT|IMPS|RTGS|ACH|NACH)\s+(?:CR|DR|DEBIT|CREDIT|TRANSFER)?\s*[-/]?\s*",
        r"^(?:PAYTM|PHONEPE|GPAY|CRED|BHIM)\s*\*\s*",
        r"^CARD\s+TXN\s+\d{4}\s*",
        r"^SETTLEMENT\s+FOR\s+",
    ]
    for prefix in prefixes_to_strip:
        text = re.sub(prefix, "", text, flags=re.IGNORECASE)

    # Step 3: Strip trailing UPI handles, VPA addresses, and bank suffixes
    # e.g., /swiggy@icici/UPI, @paytm, @okaxis, @okhdfcbank, @ybl
    text = re.sub(r"/[a-zA-Z0-9.\-_]+@[a-zA-Z0-9]+(?:/UPI)?", "", text)
    text = re.sub(r"@[a-zA-Z0-9.\-_]+", "", text)

    # Step 4: Strip terminal IDs, POS reference numbers, and city/state codes
    text = re.sub(r"\b\d{10,16}\b", "", text)          # Long 12-digit UPI RRN / card masks
    text = re.sub(r"#\s*\d+", "", text)
    text = re.sub(r"\b(?:STORE|TERMINAL|POS|REF|TXN)\s*[A-Z0-9]+\b", "", text)

    # Strip major Indian city names commonly stamped in POS narratives
    indian_cities = r"\b(MUMBAI|PUNE|BANGALORE|BENGALURU|DELHI|NEW DELHI|NOIDA|GURGAON|GURUGRAM|HYDERABAD|CHENNAI|KOLKATA|AHMEDABAD|JAIPUR|CHANDIGARH|THANE|NAVI MUMBAI|KOLHAPUR|NAGPUR|INDORE|KOCHI|IN|IND|INDIA)\b"
    text = re.sub(indian_cities, "", text)

    # Step 5: Clean extraneous punctuation and whitespace
    text = re.sub(r"[*_\-–—/\\.]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    clean_name = text if len(text) >= 2 else raw_vendor.strip().upper()

    # Step 6: Fallback keyword matching for category
    inferred_category = "General Living"
    for cat, keywords in INDIAN_CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if re.search(r"\b" + re.escape(kw) + r"\b", clean_name, flags=re.IGNORECASE):
                inferred_category = cat
                break
        if inferred_category != "General Living":
            break

    return clean_name, inferred_category


def parse_and_sanitize_transactions(df: pd.DataFrame) -> pd.DataFrame:
    """
    Standardizes raw transaction dataframe to:
    [date, vendor, clean_vendor, amount, type, category, flagged, audit_status]
    Supports amount in INR (₹) with clean handling of Indian statements.
    """
    df = df.copy()

    # Match common Indian bank statement column names
    col_mapping = {}
    debit_col = None
    credit_col = None
    for col in df.columns:
        c_low = col.strip().lower().replace(" ", "_").replace(".", "")
        if c_low in ["date", "txn_date", "transaction_date", "value_date", "posted_date"]:
            col_mapping[col] = "date"
        elif c_low in ["description", "narration", "particulars", "remarks", "vendor", "payee"]:
            col_mapping[col] = "vendor"
        elif c_low in ["amount", "txn_amount", "transaction_amount"]:
            col_mapping[col] = "amount"
        elif c_low in ["debit_amount", "withdrawal_amount", "withdrawal_amt", "debit", "dr"]:
            debit_col = col
        elif c_low in ["credit_amount", "deposit_amount", "deposit_amt", "credit", "cr"]:
            credit_col = col
        elif c_low in ["type", "dr_cr", "cr_dr", "transaction_type", "entry_type"]:
            col_mapping[col] = "type"
        elif c_low in ["category", "expense_head", "classification"]:
            col_mapping[col] = "category"

    df = df.rename(columns=col_mapping)

    # Handle separate Withdrawal/Debit and Deposit/Credit columns from HDFC/SBI/ICICI exports
    if "amount" not in df.columns and (debit_col or credit_col):
        deb_vals = (
            pd.to_numeric(df[debit_col].astype(str).str.replace(r"[^\d.-]", "", regex=True), errors="coerce").fillna(0.0)
            if debit_col and debit_col in df.columns else pd.Series(0.0, index=df.index)
        )
        cred_vals = (
            pd.to_numeric(df[credit_col].astype(str).str.replace(r"[^\d.-]", "", regex=True), errors="coerce").fillna(0.0)
            if credit_col and credit_col in df.columns else pd.Series(0.0, index=df.index)
        )
        df["amount"] = np.where(deb_vals.abs() > 0, deb_vals.abs(), cred_vals.abs())
        if "type" not in df.columns:
            df["type"] = np.where(cred_vals.abs() > 0, "credit", "debit")

    required = ["date", "vendor", "amount"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Uploaded statement missing required columns: {missing}. Found: {list(df.columns)}")

    # Standardize dates to YYYY-MM-DD (handles ISO YYYY-MM-DD and Indian DD/MM/YYYY cleanly)
    raw_dates = df["date"].astype(str).str.strip()
    iso_mask = raw_dates.str.match(r"^\d{4}[-/]\d{2}[-/]\d{2}")
    parsed_dates = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    if iso_mask.any():
        parsed_dates.loc[iso_mask] = pd.to_datetime(raw_dates.loc[iso_mask], errors="coerce")
    if (~iso_mask).any():
        parsed_dates.loc[~iso_mask] = pd.to_datetime(raw_dates.loc[~iso_mask], errors="coerce", dayfirst=True)
    df["date"] = parsed_dates.dt.strftime("%Y-%m-%d")
    df = df.dropna(subset=["date"])

    # Parse Amount in INR
    df["raw_amount"] = pd.to_numeric(
        df["amount"].astype(str).str.replace(r"[^\d.-]", "", regex=True),
        errors="coerce"
    ).fillna(0.0)

    # Determine Debit vs Credit
    if "type" not in df.columns:
        df["type"] = np.where(df["raw_amount"] < 0, "debit", "credit")
        df["amount"] = df["raw_amount"].abs()
    else:
        df["type"] = df["type"].astype(str).str.strip().str.lower()
        df["type"] = np.where(df["type"].str.contains("cr|credit", case=False), "credit", "debit")
        df["amount"] = df["raw_amount"].abs()

    # Clean vendor names and assign categories
    sanitized = [clean_vendor_string(str(v)) for v in df["vendor"]]
    df["clean_vendor"] = [s[0] for s in sanitized]

    if "category" not in df.columns:
        df["category"] = [s[1] for s in sanitized]
    else:
        df["category"] = [
            c if pd.notna(c) and str(c).strip() and str(c).strip().lower() != "uncategorized"
            else s[1]
            for c, s in zip(df["category"], sanitized)
        ]

    df["flagged"] = 0
    df["audit_status"] = "PENDING"
    df["anomaly_id"] = None

    df = df.sort_values(by=["date", "clean_vendor", "amount"], ascending=[True, True, False]).reset_index(drop=True)

    cols = ["date", "vendor", "clean_vendor", "amount", "type", "category", "flagged", "audit_status", "anomaly_id"]
    return df[cols]


def ingest_transactions_to_db(df: pd.DataFrame, db_path: str = DATABASE_PATH) -> int:
    """
    Loads sanitized bank & UPI records into SQLite transactions table.
    Enforces idempotency to avoid re-inserting identical statement rows.
    """
    init_db(db_path)
    clean_df = parse_and_sanitize_transactions(df)

    inserted_count = 0
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        for _, row in clean_df.iterrows():
            cursor.execute(
                """
                SELECT id FROM transactions 
                WHERE date = ? AND clean_vendor = ? AND amount = ? AND type = ?
                LIMIT 1
                """,
                (row["date"], row["clean_vendor"], float(row["amount"]), row["type"])
            )
            if not cursor.fetchone():
                cursor.execute(
                    """
                    INSERT INTO transactions (date, vendor, clean_vendor, amount, type, category, flagged, audit_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["date"],
                        row["vendor"],
                        row["clean_vendor"],
                        float(row["amount"]),
                        row["type"],
                        row["category"],
                        int(row["flagged"]),
                        row["audit_status"]
                    )
                )
                inserted_count += 1
        conn.commit()

    return inserted_count


def load_transactions_from_db(db_path: str = DATABASE_PATH) -> pd.DataFrame:
    """Reads all sanitized transactions from SQLite."""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(
            """
            SELECT id, date, vendor, clean_vendor, amount, type, category, flagged, audit_status, anomaly_id, created_at
            FROM transactions
            ORDER BY date DESC, id DESC
            """,
            conn
        )
    return df
