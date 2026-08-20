"""
RISKOS synthetic data generator.

Generates a realistic e-commerce transaction dataset with:
  - Normal customers with stable behavior
  - Opportunistic fraud (stolen card, one-off)
  - Coordinated fraud rings (shared devices/IPs, multiple accounts)
  - Refund-abuse customers (legitimate account, abusive return pattern)
  - Chargebacks with reasons, evidence completeness, and outcomes

IMPORTANT: This is SYNTHETIC data for prototyping and demoing RISKOS.
It is not real Razorpay or merchant production data, and results
produced from it are not claims about real-world fraud rates.

Design choices that avoid label leakage:
  - Every "history" feature (customer_total_chargebacks, refund_frequency, etc.)
    is computed using only transactions with an earlier timestamp than the
    transaction being scored. We build this by generating events in time order
    and computing running aggregates, rather than aggregating over the whole
    dataset and attaching it to every row.
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import random
import uuid
import json
import os

RNG_SEED = 42
random.seed(RNG_SEED)
np.random.seed(RNG_SEED)

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")
os.makedirs(OUT_DIR, exist_ok=True)

MERCHANT_CATEGORIES = ["electronics", "fashion", "grocery", "travel", "digital_goods", "home"]
PAYMENT_METHODS = ["card", "upi", "netbanking", "wallet"]
CHARGEBACK_REASONS = [
    "fraud_unauthorized", "product_not_received", "product_not_as_described",
    "duplicate_charge", "subscription_cancelled", "credit_not_processed",
]

N_LEGIT_CUSTOMERS = 6000
N_ABUSE_CUSTOMERS = 250          # legitimate identity, abusive refund behavior
N_FRAUD_RINGS = 18               # coordinated abuse rings
RING_SIZE_RANGE = (4, 14)
N_OPPORTUNISTIC_FRAUDSTERS = 400  # one-off stolen-card style fraud, no ring structure

SIM_DAYS = 120
START_DATE = datetime(2026, 1, 1)


def new_id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


@dataclass
class Customer:
    customer_id: str
    segment: str                  # legit | abuser | ring | opportunistic
    ring_id: str = None
    account_age_days: int = 0
    home_device: str = None
    home_ip: str = None
    avg_amount: float = 1000.0
    std_amount: float = 400.0
    activity_rate: float = 1.0    # transactions per week, roughly
    created_at: datetime = None


def make_devices_and_ips(n):
    return [new_id("dev") for _ in range(n)], [new_id("ip") for _ in range(n)]


def build_customers():
    customers = []
    # a small shared pool that some legit customers legitimately share (family devices,
    # office wifi, cybercafes) - this is what creates realistic overlap with fraud-ring
    # sharing signals, rather than shared-device always meaning fraud.
    # pool sized so that sharing stays small (2-5 people per device/ip), like real
    # family/office sharing, rather than accidentally forming a "small world" graph
    # that bridges thousands of unrelated customers into one meaningless component
    legit_shared_devices, legit_shared_ips = make_devices_and_ips(700)

    # 1) Legit customers: mostly individual device/IP, stable spend pattern.
    #    ~7% legitimately share a device/IP with other legit customers (family, office).
    #    ~8% are brand-new customers (young account), overlapping with fraud's age signal.
    for _ in range(N_LEGIT_CUSTOMERS):
        shares_device = random.random() < 0.07
        is_new_customer = random.random() < 0.08
        cust = Customer(
            customer_id=new_id("cust"),
            segment="legit",
            account_age_days=random.randint(0, 15) if is_new_customer else random.randint(10, 900),
            home_device=random.choice(legit_shared_devices) if shares_device else new_id("dev"),
            home_ip=random.choice(legit_shared_ips) if shares_device else new_id("ip"),
            avg_amount=float(np.random.lognormal(mean=7.5, sigma=0.6)),  # ~ tens of thousands INR scale
            std_amount=0,
            activity_rate=np.random.uniform(0.1, 2.0),
            created_at=START_DATE - timedelta(days=random.randint(10, 900)) if not is_new_customer
            else START_DATE + timedelta(days=random.randint(0, SIM_DAYS - 1)),
        )
        cust.std_amount = cust.avg_amount * 0.35
        customers.append(cust)

    # 2) Refund abusers: legit-looking single account, high refund propensity
    for _ in range(N_ABUSE_CUSTOMERS):
        cust = Customer(
            customer_id=new_id("cust"),
            segment="abuser",
            account_age_days=random.randint(30, 500),
            home_device=new_id("dev"),
            home_ip=new_id("ip"),
            avg_amount=float(np.random.lognormal(mean=7.7, sigma=0.5)),
            std_amount=0,
            activity_rate=np.random.uniform(0.8, 3.0),
            created_at=START_DATE - timedelta(days=random.randint(30, 500)),
        )
        cust.std_amount = cust.avg_amount * 0.3
        customers.append(cust)

    # 3) Coordinated fraud rings: multiple accounts sharing devices/IPs, created close together.
    #    A minority use account-takeover on AGED accounts rather than fresh signups, which is
    #    harder to separate from legit behavior on account_age alone (realistic ambiguity).
    for r in range(N_FRAUD_RINGS):
        ring_id = new_id("ring")
        ring_size = random.randint(*RING_SIZE_RANGE)
        n_devices = max(2, ring_size // 3)
        n_ips = max(1, ring_size // 4)
        devices, ips = make_devices_and_ips(n_devices)
        ips_pool, _ = make_devices_and_ips(n_ips)
        ring_created = START_DATE + timedelta(days=random.randint(0, SIM_DAYS - 20))
        for _ in range(ring_size):
            takeover = random.random() < 0.25
            cust = Customer(
                customer_id=new_id("cust"),
                segment="ring",
                ring_id=ring_id,
                account_age_days=random.randint(60, 700) if takeover else random.randint(0, 12),
                home_device=random.choice(devices),
                home_ip=random.choice(ips_pool),
                avg_amount=float(np.random.lognormal(mean=8.3, sigma=0.4)),  # ring goes after higher tickets
                std_amount=0,
                activity_rate=np.random.uniform(2.0, 6.0),  # bursty
                created_at=ring_created + timedelta(hours=random.randint(0, 72)),
            )
            cust.std_amount = cust.avg_amount * 0.2
            customers.append(cust)

    # 4) Opportunistic fraud: mostly one-off with a new device, but a meaningful minority
    #    reuse a device/IP that happens to coincide with an existing legit customer's
    #    footprint (shared household / cybercafe / resold device) - adds realistic overlap.
    shared_pool_devices, shared_pool_ips = make_devices_and_ips(60)
    for _ in range(N_OPPORTUNISTIC_FRAUDSTERS):
        reuse_shared = random.random() < 0.12
        cust = Customer(
            customer_id=new_id("cust"),
            segment="opportunistic",
            account_age_days=random.randint(0, 5),
            home_device=random.choice(shared_pool_devices) if reuse_shared else new_id("dev"),
            home_ip=random.choice(shared_pool_ips) if reuse_shared else new_id("ip"),
            avg_amount=float(np.random.lognormal(mean=8.6, sigma=0.5)),  # go after bigger tickets
            std_amount=0,
            activity_rate=0.0,
            created_at=START_DATE + timedelta(days=random.randint(0, SIM_DAYS - 1)),
        )
        customers.append(cust)

    return customers, shared_pool_devices, shared_pool_ips


SIM_END = START_DATE + timedelta(days=SIM_DAYS)


def simulate_transactions(customers):
    """Generate a time-ordered transaction stream, then compute pre-transaction
    running aggregates per customer to avoid leakage."""
    events = []

    for cust in customers:
        if cust.segment == "legit":
            n_tx = np.random.poisson(cust.activity_rate * (SIM_DAYS / 7))
            n_tx = max(1, n_tx)
            window_start = max(cust.created_at, START_DATE)
            if window_start >= SIM_END:
                continue
            for _ in range(n_tx):
                t = window_start + (SIM_END - window_start) * random.random()
                amt = max(50, np.random.normal(cust.avg_amount, cust.std_amount))
                device = cust.home_device if random.random() > 0.03 else new_id("dev")
                ip = cust.home_ip if random.random() > 0.05 else new_id("ip")
                events.append(_base_event(cust, t, amt, device, ip, is_fraud=0))

        elif cust.segment == "abuser":
            n_tx = np.random.poisson(cust.activity_rate * (SIM_DAYS / 7))
            n_tx = max(2, n_tx)
            window_start = max(cust.created_at, START_DATE)
            if window_start >= SIM_END:
                continue
            for _ in range(n_tx):
                t = window_start + (SIM_END - window_start) * random.random()
                amt = max(50, np.random.normal(cust.avg_amount, cust.std_amount))
                ev = _base_event(cust, t, amt, cust.home_device, cust.home_ip, is_fraud=0)
                # high refund propensity, not "fraud" in the payment-fraud sense
                ev["will_refund"] = random.random() < 0.55
                events.append(ev)

        elif cust.segment == "ring":
            n_tx = np.random.poisson(cust.activity_rate)
            n_tx = max(1, n_tx)
            for _ in range(n_tx):
                t = cust.created_at + timedelta(hours=random.uniform(0, 96))  # burst window
                amt = max(200, np.random.normal(cust.avg_amount, cust.std_amount))
                events.append(_base_event(cust, t, amt, cust.home_device, cust.home_ip, is_fraud=1))

        elif cust.segment == "opportunistic":
            t = cust.created_at + timedelta(hours=random.uniform(0, 6))
            amt = max(500, np.random.normal(cust.avg_amount, cust.avg_amount * 0.4))
            events.append(_base_event(cust, t, amt, cust.home_device, cust.home_ip, is_fraud=1))

    df = pd.DataFrame(events)
    df = df.sort_values("timestamp").reset_index(drop=True)
    return df


def _base_event(cust, t, amount, device, ip, is_fraud):
    return {
        "transaction_id": new_id("txn"),
        "customer_id": cust.customer_id,
        "segment": cust.segment,
        "ring_id": cust.ring_id,
        "timestamp": t,
        "amount": round(float(amount), 2),
        "merchant_category": random.choice(MERCHANT_CATEGORIES),
        "payment_method": random.choice(PAYMENT_METHODS),
        "device_id": device,
        "ip_id": ip,
        "customer_account_age_days_at_signup": cust.account_age_days,
        "customer_created_at": cust.created_at,
        "is_fraud": is_fraud,
        "will_refund": False,
    }


def add_pre_transaction_features(df):
    """Compute running, per-customer aggregates using ONLY prior transactions
    (strict left-to-right pass over the time-sorted frame) to avoid leakage."""
    df = df.sort_values("timestamp").reset_index(drop=True)

    cust_count = {}
    cust_amount_sum = {}
    cust_last_time = {}
    cust_prev_chargebacks = {}
    cust_prev_refunds = {}
    device_cust_set = {}
    ip_cust_set = {}

    rows_out = []
    for _, row in df.iterrows():
        cid = row["customer_id"]
        dev = row["device_id"]
        ip = row["ip_id"]

        prior_count = cust_count.get(cid, 0)
        prior_sum = cust_amount_sum.get(cid, 0.0)
        prior_avg = (prior_sum / prior_count) if prior_count > 0 else row["amount"]
        last_t = cust_last_time.get(cid)
        time_since_prev = (row["timestamp"] - last_t).total_seconds() / 3600.0 if last_t is not None else 9999.0

        device_known_cust_count = len(device_cust_set.get(dev, set()))
        ip_known_cust_count = len(ip_cust_set.get(ip, set()))
        new_device_flag = 1 if cid not in device_cust_set.get(dev, set()) and device_known_cust_count == 0 else 0

        account_age_days = row["customer_account_age_days_at_signup"] + \
            (row["timestamp"] - row["customer_created_at"]).days

        rows_out.append({
            **row.to_dict(),
            "customer_transaction_count": prior_count,
            "customer_average_amount": round(prior_avg, 2),
            "amount_deviation": round(abs(row["amount"] - prior_avg) / (prior_avg + 1e-6), 3),
            "time_since_previous_transaction_hr": round(min(time_since_prev, 9999.0), 2),
            "previous_chargebacks": cust_prev_chargebacks.get(cid, 0),
            "previous_refunds": cust_prev_refunds.get(cid, 0),
            "device_account_count": device_known_cust_count,
            "ip_account_count": ip_known_cust_count,
            "new_device_flag": new_device_flag,
            "account_age_days": max(account_age_days, 0),
            "transaction_hour": row["timestamp"].hour,
            "transaction_day_of_week": row["timestamp"].weekday(),
        })

        # update running state AFTER using it (so current row never sees itself)
        cust_count[cid] = prior_count + 1
        cust_amount_sum[cid] = prior_sum + row["amount"]
        cust_last_time[cid] = row["timestamp"]
        device_cust_set.setdefault(dev, set()).add(cid)
        ip_cust_set.setdefault(ip, set()).add(cid)

        if row["will_refund"]:
            cust_prev_refunds[cid] = cust_prev_refunds.get(cid, 0) + 1

    out = pd.DataFrame(rows_out)

    # velocity: transactions by same customer in trailing 24h (computed via groupby, still causal)
    out = out.sort_values(["customer_id", "timestamp"]).reset_index(drop=True)
    velocity = []
    for cid, g in out.groupby("customer_id"):
        times = g["timestamp"].values
        v = []
        for i in range(len(times)):
            window_start = times[i] - np.timedelta64(24, "h")
            cnt = np.sum((times[:i] >= window_start))
            v.append(cnt)
        velocity.extend(v)
    out["transaction_velocity_24h"] = velocity

    out = out.sort_values("timestamp").reset_index(drop=True)
    return out


def assign_chargebacks_and_refunds(df):
    """Assign chargeback outcomes for a subset of fraud + some legit disputes,
    plus evidence-completeness fields used by the chargeback model."""
    df = df.copy()
    df["chargeback"] = 0
    df["chargeback_reason"] = None
    df["chargeback_amount"] = 0.0
    df["evidence_payment_proof"] = np.nan
    df["evidence_authentication"] = np.nan
    df["evidence_order"] = np.nan
    df["evidence_delivery"] = np.nan
    df["evidence_communication"] = np.nan
    df["chargeback_won"] = np.nan  # target for chargeback model, only defined where chargeback==1

    n = len(df)
    fraud_idx = df.index[df["is_fraud"] == 1].tolist()
    legit_idx = df.index[df["is_fraud"] == 0].tolist()

    # ~78% of fraud transactions eventually get charged back
    cb_from_fraud = random.sample(fraud_idx, int(len(fraud_idx) * 0.78))
    # ~1.2% of legit transactions get a (mostly non-fraud-reason) chargeback/dispute
    cb_from_legit = random.sample(legit_idx, int(len(legit_idx) * 0.012))

    for i in cb_from_fraud:
        df.at[i, "chargeback"] = 1
        df.at[i, "chargeback_reason"] = "fraud_unauthorized"
        df.at[i, "chargeback_amount"] = df.at[i, "amount"]
        # merchant usually has weak evidence against a genuinely unauthorized/stolen-card txn
        auth = np.random.beta(2, 5)
        df.at[i, "evidence_authentication"] = auth
        df.at[i, "evidence_payment_proof"] = np.random.beta(5, 2)
        df.at[i, "evidence_order"] = np.random.beta(3, 3)
        df.at[i, "evidence_delivery"] = np.random.beta(2, 4)
        df.at[i, "evidence_communication"] = np.random.beta(2, 5)
        # win probability genuinely low for true unauthorized fraud regardless of evidence
        df.at[i, "chargeback_won"] = 1 if np.random.random() < (0.05 + 0.15 * auth) else 0

    for i in cb_from_legit:
        df.at[i, "chargeback"] = 1
        reason = random.choice([r for r in CHARGEBACK_REASONS if r != "fraud_unauthorized"])
        df.at[i, "chargeback_reason"] = reason
        df.at[i, "chargeback_amount"] = df.at[i, "amount"]
        strength = np.random.beta(5, 2)  # legit merchant, usually decent evidence
        df.at[i, "evidence_authentication"] = np.random.beta(6, 2)
        df.at[i, "evidence_payment_proof"] = np.random.beta(7, 1.5)
        df.at[i, "evidence_order"] = np.random.beta(6, 2)
        df.at[i, "evidence_delivery"] = strength
        df.at[i, "evidence_communication"] = np.random.beta(5, 2)
        df.at[i, "chargeback_won"] = 1 if np.random.random() < (0.35 + 0.55 * strength) else 0

    return df


def main():
    print("Building customer population...")
    customers, _, _ = build_customers()
    print(f"  {len(customers)} customers")

    print("Simulating transaction stream...")
    df = simulate_transactions(customers)
    print(f"  {len(df)} raw transactions")

    print("Computing pre-transaction (leakage-safe) aggregate features...")
    df = add_pre_transaction_features(df)

    print("Assigning chargebacks + evidence fields...")
    df = assign_chargebacks_and_refunds(df)

    df = df.drop(columns=["customer_created_at"])

    out_path = os.path.join(OUT_DIR, "transactions.csv")
    df.to_csv(out_path, index=False)
    print(f"Saved {len(df)} rows -> {out_path}")

    summary = {
        "n_transactions": int(len(df)),
        "n_customers": int(df['customer_id'].nunique()),
        "fraud_rate": float(df['is_fraud'].mean()),
        "chargeback_rate": float(df['chargeback'].mean()),
        "segments": df['segment'].value_counts().to_dict(),
        "date_range": [str(df['timestamp'].min()), str(df['timestamp'].max())],
    }
    with open(os.path.join(OUT_DIR, "dataset_summary.json"), "w") as f:
        json.dump(summary, f, indent=2, default=str)
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
