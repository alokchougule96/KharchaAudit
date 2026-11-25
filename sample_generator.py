"""
Project: KharchaAudit - Forensic Expense Engine (INR Edition)
Module: Synthetic Indian Banking & UPI Transaction Generator
Team: DY Patil Agriculture & Technical University, Talsande | Academic Year 2026-27

Generates an authentic 90-day Indian personal banking dataset featuring:
1. Subscription price drifts (Netflix India, Spotify India, Swiggy One).
2. Clustered 24h-48h velocity spikes (Swiggy, Blinkit, Uber India).
3. Volumetric tail-risk outliers (Apple Store BKC, Tanishq Jewellery).
4. Category run-rate budget leaks (Food Delivery & Dining, Cab & Daily Commute).
5. Routine Indian household & lifestyle expenses (DMart, Petrol, Electricity, Chai).
6. Regular monthly salary and consulting credits in INR (₹).
"""

from datetime import datetime, timedelta
import random
import pandas as pd


def generate_sample_transactions(output_csv: str = "sample_transactions.csv") -> pd.DataFrame:
    random.seed(42)
    records = []

    # Benchmark reference date: late October 2026
    base_date = datetime(2026, 10, 28)

    # -----------------------------------------------------------------------
    # 1. Recurring Subscriptions with Subtle Price Drift in INR (₹)
    # -----------------------------------------------------------------------
    # A. Netflix India Premium 4K: ₹649/mo for 3 cycles, silently increased to ₹799 on latest billing
    netflix_dates = [
        base_date - timedelta(days=92),
        base_date - timedelta(days=61),
        base_date - timedelta(days=31),
        base_date - timedelta(days=1)
    ]
    for i, d in enumerate(netflix_dates):
        amt = 799.00 if i == 3 else 649.00
        records.append({
            "date": d.strftime("%Y-%m-%d"),
            "description": f"UPI/NETFLIX/AUTO-DEBIT/98124{random.randint(10, 99)}/MUMBAI",
            "amount": amt,
            "type": "debit",
            "category": "OTT & Subscriptions"
        })

    # B. Spotify India Individual: ₹119/mo for 3 cycles, increased to ₹179 on latest billing
    spotify_dates = [
        base_date - timedelta(days=89),
        base_date - timedelta(days=59),
        base_date - timedelta(days=29),
        base_date - timedelta(days=2)
    ]
    for i, d in enumerate(spotify_dates):
        amt = 179.00 if i == 3 else 119.00
        records.append({
            "date": d.strftime("%Y-%m-%d"),
            "description": "UPI/SPOTIFY-INDIA/MUMBAI-SUB/RECURRING",
            "amount": amt,
            "type": "debit",
            "category": "OTT & Subscriptions"
        })

    # C. Swiggy One Membership: ₹299 for 3 months, renewed at ₹899
    swiggy_one_dates = [
        base_date - timedelta(days=88),
        base_date - timedelta(days=2)
    ]
    for i, d in enumerate(swiggy_one_dates):
        amt = 899.00 if i == 1 else 299.00
        records.append({
            "date": d.strftime("%Y-%m-%d"),
            "description": "UPI/SWIGGY-ONE/MEMBERSHIP-RENEWAL/BLR",
            "amount": amt,
            "type": "debit",
            "category": "OTT & Subscriptions"
        })

    # D. Disney+ Hotstar Super: ₹299 quarterly (Normal baseline)
    for offset in [85, 5]:
        records.append({
            "date": (base_date - timedelta(days=offset)).strftime("%Y-%m-%d"),
            "description": "UPI/DISNEY-HOTSTAR/SUBSCRIPTION/MUMBAI",
            "amount": 299.00,
            "type": "debit",
            "category": "OTT & Subscriptions"
        })

    # E. Cult.fit Gym & Fitness Membership: ₹1,499/mo auto-debit (Normal baseline)
    for offset in [87, 57, 27]:
        records.append({
            "date": (base_date - timedelta(days=offset)).strftime("%Y-%m-%d"),
            "description": "UPI/CULT.FIT/CUREFIT-MEMBERSHIP-PUNE",
            "amount": 1499.00,
            "type": "debit",
            "category": "Health & Fitness"
        })

    # F. Airtel Xstream Fiber Broadband: ₹1,179/mo (₹999 + 18% GST)
    for offset in [80, 50, 20]:
        records.append({
            "date": (base_date - timedelta(days=offset)).strftime("%Y-%m-%d"),
            "description": "BHARTI AIRTEL FIBER BILL 08041298812",
            "amount": 1179.00,
            "type": "debit",
            "category": "Utilities & Bills"
        })

    # G. Jio Prepaid Recharge: ₹749 quarterly
    records.append({
        "date": (base_date - timedelta(days=75)).strftime("%Y-%m-%d"),
        "description": "RELIANCE JIO PREPAID RECHARGE 9823019823",
        "amount": 749.00,
        "type": "debit",
        "category": "Utilities & Bills"
    })

    # -----------------------------------------------------------------------
    # 2. High-Velocity Transaction Clusters (Weekend Spikes within 24-48h)
    # -----------------------------------------------------------------------
    # Swiggy food orders cluster in last 48 hours
    swiggy_times = [
        base_date - timedelta(hours=12),
        base_date - timedelta(hours=18),
        base_date - timedelta(hours=28),
        base_date - timedelta(hours=38)
    ]
    swiggy_amounts = [485.00, 650.00, 390.00, 780.00]
    for t, amt in zip(swiggy_times, swiggy_amounts):
        records.append({
            "date": t.strftime("%Y-%m-%d"),
            "description": f"UPI/432190{random.randint(1000, 9999)}/SWIGGY/swiggy@icici/Order",
            "amount": amt,
            "type": "debit",
            "category": "Food Delivery & Dining"
        })

    # Blinkit quick commerce burst (3 orders in 18 hours)
    blinkit_times = [
        base_date - timedelta(hours=6),
        base_date - timedelta(hours=14),
        base_date - timedelta(hours=22)
    ]
    blinkit_amounts = [340.00, 580.00, 420.00]
    for t, amt in zip(blinkit_times, blinkit_amounts):
        records.append({
            "date": t.strftime("%Y-%m-%d"),
            "description": f"UPI/BLINKIT/ORDER-DELIVERY/PUNE-{random.randint(100, 999)}",
            "amount": amt,
            "type": "debit",
            "category": "Quick Commerce & Groceries"
        })

    # Uber rides cluster in last 3 days
    uber_times = [
        base_date - timedelta(days=1, hours=3),
        base_date - timedelta(days=1, hours=9),
        base_date - timedelta(days=2, hours=4),
        base_date - timedelta(days=2, hours=10)
    ]
    uber_amounts = [285.00, 430.00, 390.00, 315.00]
    for t, amt in zip(uber_times, uber_amounts):
        records.append({
            "date": t.strftime("%Y-%m-%d"),
            "description": f"UBER INDIA TECH PVT LTD BANGALORE #{random.randint(1000, 9999)}",
            "amount": amt,
            "type": "debit",
            "category": "Cab & Daily Commute"
        })

    # -----------------------------------------------------------------------
    # 3. Volumetric Tail-Risk Outliers in INR (₹)
    # -----------------------------------------------------------------------
    # Regular electronics/gadget accessories (₹800 to ₹3,500)
    for offset in range(10, 85, 18):
        records.append({
            "date": (base_date - timedelta(days=offset)).strftime("%Y-%m-%d"),
            "description": f"E-COMM DOM AMZN MKTP PAYMENTS IN #{random.randint(100, 999)}",
            "amount": round(random.uniform(799.00, 2899.00), 2),
            "type": "debit",
            "category": "E-Commerce & Shopping"
        })

    # Single Massive Outlier: Apple Store BKC MacBook Purchase (₹1,34,900.00)
    records.append({
        "date": (base_date - timedelta(days=5)).strftime("%Y-%m-%d"),
        "description": "APPLE STORE BKC MUMBAI POS 4819 AUTHORIZED ON 10/23",
        "amount": 134900.00,
        "type": "debit",
        "category": "Electronics & Gadgets"
    })

    # Secondary Luxury Outlier: Tanishq Gold Jewellery (₹78,500.00)
    records.append({
        "date": (base_date - timedelta(days=14)).strftime("%Y-%m-%d"),
        "description": "TANISHQ JEWELLERY SHOWROOM PUNE POS 9912",
        "amount": 78500.00,
        "type": "debit",
        "category": "Jewellery & Luxury"
    })

    # -----------------------------------------------------------------------
    # 4. Trailing 90-Day Baseline + Current Month-to-Date (MTD) Category Leak
    # -----------------------------------------------------------------------
    # Historical Food Delivery baseline: ~₹6,500/month (moderate weekend dining)
    for offset in [86, 76, 66, 56, 46, 36]:
        records.append({
            "date": (base_date - timedelta(days=offset)).strftime("%Y-%m-%d"),
            "description": f"UPI/ZOMATO/zomato@icici/Order-{random.randint(100, 999)}",
            "amount": round(random.uniform(420.00, 680.00), 2),
            "type": "debit",
            "category": "Food Delivery & Dining"
        })

    # Current MTD Acceleration: Rapid repeated dine-outs & food delivery
    mtd_dining_offsets = [15, 12, 10, 8, 4, 3]
    mtd_dining_amounts = [1450.00, 1820.00, 890.00, 1250.00, 980.00, 1150.00]
    for offset, amt in zip(mtd_dining_offsets, mtd_dining_amounts):
        records.append({
            "date": (base_date - timedelta(days=offset)).strftime("%Y-%m-%d"),
            "description": "POS SWIGGY RESTAURANT DINE-OUT PUNE",
            "amount": amt,
            "type": "debit",
            "category": "Food Delivery & Dining"
        })

    # -----------------------------------------------------------------------
    # 5. Routine Baseline Household Transactions (INR)
    # -----------------------------------------------------------------------
    # DMart Supermarket Groceries (bi-weekly: ₹4,200 to ₹5,800)
    for offset in [84, 70, 56, 42, 28, 14]:
        records.append({
            "date": (base_date - timedelta(days=offset)).strftime("%Y-%m-%d"),
            "description": f"DMART AVENUE SUPERMARTS THANE POS #{random.randint(10, 99)}",
            "amount": round(random.uniform(4200.00, 5800.00), 2),
            "type": "debit",
            "category": "Quick Commerce & Groceries"
        })

    # Petrol / Fuel (Indian Oil / HP: ₹1,500 to ₹2,200 every 10-12 days)
    for offset in range(4, 90, 11):
        records.append({
            "date": (base_date - timedelta(days=offset)).strftime("%Y-%m-%d"),
            "description": f"INDIAN OIL OUTLET PUNE POS #{random.randint(100, 999)}",
            "amount": round(random.uniform(1500.00, 2200.00), 2),
            "type": "debit",
            "category": "Fuel & Vehicle"
        })

    # Chai / Coffee / Cafe (₹120 to ₹380 every 3-4 days)
    for offset in range(1, 90, 4):
        records.append({
            "date": (base_date - timedelta(days=offset)).strftime("%Y-%m-%d"),
            "description": "UPI/CHAI POINT/chaipoint@hdfcbank/Store",
            "amount": round(random.uniform(120.00, 380.00), 2),
            "type": "debit",
            "category": "Food Delivery & Dining"
        })

    # Monthly Electricity Bill (MSEDCL / Tata Power: ~₹1,850/mo)
    for offset in [82, 52, 22]:
        records.append({
            "date": (base_date - timedelta(days=offset)).strftime("%Y-%m-%d"),
            "description": "MSEDCL MAHADISCOM ELECTRICITY BILL PUNE",
            "amount": 1850.00,
            "type": "debit",
            "category": "Utilities & Bills"
        })

    # -----------------------------------------------------------------------
    # 6. Monthly Credits (Income)
    # -----------------------------------------------------------------------
    # Monthly Corporate Salary Credit (₹1,15,000 on the 1st of each month)
    for offset in [90, 60, 30]:
        records.append({
            "date": (base_date - timedelta(days=offset)).strftime("%Y-%m-%d"),
            "description": "NEFT CR - INFOSYS TECHNOLOGIES LTD SALARY OCT",
            "amount": 115000.00,
            "type": "credit",
            "category": "Professional & Income"
        })

    # Occasional Consulting / Freelance Retainer (₹25,000)
    records.append({
        "date": (base_date - timedelta(days=45)).strftime("%Y-%m-%d"),
        "description": "IMPS CR - CLIENT RETAINER ADVANCE CONSULTING",
        "amount": 25000.00,
        "type": "credit",
        "category": "Professional & Income"
    })

    df = pd.DataFrame(records)
    df = df.sort_values(by="date", ascending=True).reset_index(drop=True)
    df.to_csv(output_csv, index=False)
    return df


if __name__ == "__main__":
    df = generate_sample_transactions()
    print(f"Generated {len(df)} authentic Indian banking transactions saved to sample_transactions.csv")
