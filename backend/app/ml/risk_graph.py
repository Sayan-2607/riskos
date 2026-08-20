"""
Module 3: Coordinated Abuse Ring Sentinel.

Builds a bipartite-ish graph of customer <-> device <-> ip <-> transaction
and finds connected components where multiple customer accounts share
infrastructure. Components are scored by size, shared-signal count, and
total financial exposure - not auto-labeled "fraud ring", per the design
doc's explicit instruction to report "high-risk behavioral cluster"
rather than a definitive fraud verdict.
"""
import networkx as nx
import pandas as pd
import numpy as np


def build_risk_graph(df: pd.DataFrame, max_fanout: int = 8) -> nx.Graph:
    """max_fanout: devices/IPs used by MORE than this many distinct customers are
    treated as shared infrastructure (office wifi, popular NAT/proxy IP, cybercafe)
    rather than an identity-linking signal, and are excluded from the graph.
    Without this, a small number of high fan-out nodes chain large numbers of
    otherwise-unrelated customers into one meaningless giant component - a known
    failure mode of naive identity graphs in production fraud systems.

    Vectorized: builds edges from deduplicated (customer, device) / (customer, ip)
    pairs instead of iterating every transaction row, which matters once the
    transaction table reaches six figures of rows.
    """
    dev_counts = df.groupby("device_id")["customer_id"].nunique()
    ip_counts = df.groupby("ip_id")["customer_id"].nunique()
    high_fanout_devices = set(dev_counts[dev_counts > max_fanout].index)
    high_fanout_ips = set(ip_counts[ip_counts > max_fanout].index)

    G = nx.Graph()

    cust_dev_pairs = df.loc[~df["device_id"].isin(high_fanout_devices), ["customer_id", "device_id"]].drop_duplicates()
    cust_ip_pairs = df.loc[~df["ip_id"].isin(high_fanout_ips), ["customer_id", "ip_id"]].drop_duplicates()

    cust_nodes = ("cust:" + df["customer_id"].unique()).tolist()
    G.add_nodes_from(cust_nodes, kind="customer")

    dev_nodes = ("dev:" + cust_dev_pairs["device_id"].unique()).tolist()
    G.add_nodes_from(dev_nodes, kind="device")
    dev_edges = list(zip("cust:" + cust_dev_pairs["customer_id"], "dev:" + cust_dev_pairs["device_id"]))
    G.add_edges_from(dev_edges)

    ip_nodes = ("ip:" + cust_ip_pairs["ip_id"].unique()).tolist()
    G.add_nodes_from(ip_nodes, kind="ip")
    ip_edges = list(zip("cust:" + cust_ip_pairs["customer_id"], "ip:" + cust_ip_pairs["ip_id"]))
    G.add_edges_from(ip_edges)

    return G


def detect_clusters(df: pd.DataFrame, min_accounts: int = 3):
    """Find connected components spanning >= min_accounts distinct customers,
    and score them. Returns a list of cluster dicts, sorted by exposure desc."""
    G = build_risk_graph(df)
    clusters = []

    for i, component in enumerate(nx.connected_components(G)):
        cust_nodes = [n for n in component if n.startswith("cust:")]
        dev_nodes = [n for n in component if n.startswith("dev:")]
        ip_nodes = [n for n in component if n.startswith("ip:")]

        if len(cust_nodes) < min_accounts:
            continue

        cust_ids = [n.split("cust:")[1] for n in cust_nodes]
        sub = df[df["customer_id"].isin(cust_ids)]

        exposure = float(sub["amount"].sum())
        n_transactions = int(len(sub))
        n_accounts = len(cust_nodes)
        n_devices = len(dev_nodes)
        n_ips = len(ip_nodes)

        # Behavioral signals: burstiness (txns per account very high in short window),
        # account age (new accounts cluster = higher suspicion), velocity
        avg_account_age = float(sub["account_age_days"].mean()) if "account_age_days" in sub else None
        avg_velocity = float(sub["transaction_velocity_24h"].mean()) if "transaction_velocity_24h" in sub else None
        density = n_transactions / max(n_devices, 1)  # transactions per device

        # Simple, explainable 0-100 cluster risk score built from named signals
        # (kept transparent rather than a second black-box model over the graph).
        score = 0.0
        score += min(30, n_accounts / max(n_devices, 1) * 6)          # accounts crowding onto few devices
        score += min(25, (100 - min(avg_account_age or 100, 100)) / 4) if avg_account_age is not None else 0
        score += min(20, (avg_velocity or 0) * 2)
        score += min(15, density)
        score += min(10, n_ips and (n_accounts / n_ips))
        score = round(min(100, score), 1)

        clusters.append({
            "cluster_id": f"RC-{1000 + i}",
            "accounts": n_accounts,
            "transactions": n_transactions,
            "devices": n_devices,
            "ip_ranges": n_ips,
            "exposure": round(exposure, 2),
            "avg_account_age_days": round(avg_account_age, 1) if avg_account_age is not None else None,
            "avg_velocity_24h": round(avg_velocity, 2) if avg_velocity is not None else None,
            "risk_score": score,
            "customer_ids": cust_ids,
            "shared_signals": {
                "devices": n_devices,
                "ip_ranges": n_ips,
                "transactions_per_device": round(density, 1),
            },
        })

    clusters.sort(key=lambda c: c["exposure"], reverse=True)
    return clusters


if __name__ == "__main__":
    import os
    path = os.path.join(os.path.dirname(__file__), "..", "..", "data", "transactions.csv")
    df = pd.read_csv(path, parse_dates=["timestamp"])
    clusters = detect_clusters(df)
    print(f"Found {len(clusters)} clusters with >=3 linked accounts")
    for c in clusters[:5]:
        print(c["cluster_id"], "accounts:", c["accounts"], "exposure:", c["exposure"],
              "risk:", c["risk_score"])
