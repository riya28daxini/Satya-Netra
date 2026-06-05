import networkx as nx
import pandas as pd


def build_entity_graph(beneficiaries: pd.DataFrame, death_matches: pd.DataFrame | None = None) -> nx.Graph:
    g = nx.Graph()
    unique_beneficiaries = beneficiaries.drop_duplicates(subset=["beneficiary_id"])
    for _, row in unique_beneficiaries.iterrows():
        bid = f"beneficiary::{row['beneficiary_id']}"
        g.add_node(bid, node_type="beneficiary", beneficiary_id=row["beneficiary_id"])
        if row["norm_bank"]:
            bank = f"bank::{row['norm_bank']}"
            g.add_node(bank, node_type="bank")
            g.add_edge(bid, bank, edge_type="has_bank")
        if row["norm_mobile"]:
            mob = f"mobile::{row['norm_mobile']}"
            g.add_node(mob, node_type="mobile")
            g.add_edge(bid, mob, edge_type="has_mobile")
        if row["norm_address"]:
            addr = f"address::{row['norm_address']}"
            g.add_node(addr, node_type="address")
            g.add_edge(bid, addr, edge_type="has_address")

    if death_matches is not None and not death_matches.empty:
        for _, row in death_matches.iterrows():
            bid = f"beneficiary::{row['beneficiary_id']}"
            did = f"death::{row.get('death_record_id', '')}:{row['beneficiary_id']}"
            g.add_node(did, node_type="death_record")
            g.add_edge(bid, did, edge_type="matched_death_record")
    return g


def derive_graph_features(
    beneficiaries: pd.DataFrame, flags_by_beneficiary: dict[str, list[dict]], g: nx.Graph
) -> pd.DataFrame:
    base = beneficiaries.groupby("beneficiary_id").agg(
        full_name=("full_name", "first"),
        state=("state", "first"),
        district=("district", "first"),
        schemes=("scheme_name", lambda s: sorted(set(s))),
        num_schemes_enrolled=("scheme_name", "nunique"),
        total_payments=("payment_amount", "count"),
        recent_payment_frequency=("payment_date", lambda s: int(s.dropna().ge(pd.Timestamp.today() - pd.Timedelta(days=90)).sum())),
    )
    rows = []
    for bid, row in base.iterrows():
        flags = flags_by_beneficiary.get(bid, [])
        identity_scores = [f.get("confidence", 0) for f in flags if f["type"] == "possible_identity_variation"]
        rows.append(
            {
                "beneficiary_id": bid,
                "full_name": row["full_name"],
                "state": row["state"],
                "district": row["district"],
                "schemes": row["schemes"],
                "num_schemes_enrolled": row["num_schemes_enrolled"],
                "high_land_pds_risk_flag": int(any(f["type"] == "high_land_pds_risk_flag" for f in flags)),
                "high_consumption_pds_risk_flag": int(
                    any(f["type"] == "high_consumption_pds_risk_flag" for f in flags)
                ),
                "bank_mobile_cluster_size": max(
                    [f.get("cluster_size", 1) for f in flags if f["type"] == "bank_mobile_cluster"] or [1]
                ),
                "matched_death_record_flag": int(any(f["type"] == "payment_after_death" for f in flags)),
                "payment_after_death_flag": int(any(f["type"] == "payment_after_death" for f in flags)),
                "identity_variation_score": float(max(identity_scores) if identity_scores else 0.0),
                "name_similarity_cluster_size": int(len(identity_scores)),
                "age_impossibility_flag": int(any(f["type"] == "age_impossibility" for f in flags)),
                "total_payments": int(row["total_payments"]),
                "recent_payment_frequency": int(row["recent_payment_frequency"]),
                "cross_scheme_presence_flag": int(row["num_schemes_enrolled"] > 1),
                "triggered_anomalies": sorted({f["type"] for f in flags}),
                "anomaly_details": flags,
            }
        )
    return pd.DataFrame(rows)
