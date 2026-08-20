from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any


class RiskScoreResponse(BaseModel):
    transaction_id: str
    amount: float
    risk_score: float
    fraud_probability: float
    anomaly_risk: float
    cluster_risk: float
    cluster_ids: List[str]
    expected_loss: float
    expected_loss_components: Dict[str, float]
    recommended_action: str
    decision_rationale: str
    intervention_cost: float
    net_expected_benefit: float


class ExplainResponse(RiskScoreResponse):
    explanation: str
    top_contributors: List[Dict[str, Any]]
    counterfactual: List[Dict[str, Any]]


class ChargebackAnalysisResponse(BaseModel):
    chargeback_id: str
    transaction_id: str
    amount: float
    reason: Optional[str]
    evidence_readiness: float
    evidence_breakdown: Dict[str, Optional[float]]
    weakest_evidence_category: str
    win_probability: float
    expected_recovery: float
    operational_cost: float
    net_expected_value: float
    recommendation: str


class ClusterResponse(BaseModel):
    cluster_id: str
    accounts: int
    transactions: int
    devices: int
    ip_ranges: int
    exposure: float
    risk_score: float
    avg_account_age_days: Optional[float]
    avg_velocity_24h: Optional[float]
    shared_signals: Dict[str, Any]


class CostOverrides(BaseModel):
    verification_cost: Optional[float] = None
    manual_review_cost: Optional[float] = None
    hold_cost: Optional[float] = None
    chargeback_processing_cost: Optional[float] = None
    false_decline_customer_ltv_cost: Optional[float] = None
