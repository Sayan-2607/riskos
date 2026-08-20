"""
Module 2 (Expected Loss Engine) + Module 4 (Cost-Sensitive Decision Engine).

Deliberately NOT a machine-learned model. This is transparent business logic
that turns model outputs (fraud probability, anomaly score, cluster membership)
plus transaction amount into (a) a monetary expected-loss estimate and
(b) an intervention decision, using explicit, inspectable cost assumptions.

All cost constants below are ASSUMPTIONS, clearly named as such, and are
meant to be configured per-merchant in a real deployment (verification cost,
chargeback processing cost, average customer lifetime value, etc. vary a lot
by business). They are not fitted to data.
"""
from dataclasses import dataclass


@dataclass
class CostAssumptions:
    """Per-merchant configurable cost assumptions (illustrative defaults)."""
    verification_cost: float = 15.0        # cost of a step-up verification (SMS/OTP/etc.), INR
    manual_review_cost: float = 120.0      # analyst time cost per manual review, INR
    hold_cost: float = 40.0                # cost of a temporary hold/ops overhead, INR
    chargeback_processing_cost: float = 200.0  # ops cost of handling a chargeback, INR
    false_decline_customer_ltv_cost: float = 0.35  # fraction of transaction amount treated as
    # additional "soft" cost of wrongly blocking a legitimate customer (lost trust /
    # future purchases), on top of the immediate lost revenue. This is an assumption,
    # not an empirically fitted churn model.


DEFAULT_COSTS = CostAssumptions()


def expected_loss(
    amount: float,
    fraud_probability: float,
    chargeback_probability: float = None,
    refund_abuse_probability: float = 0.0,
    costs: CostAssumptions = DEFAULT_COSTS,
) -> dict:
    """
    Expected Loss = P(Fraud) * FraudExposure
                   + P(Chargeback) * ChargebackExposure
                   + P(RefundAbuse) * RefundExposure

    If chargeback_probability is not separately estimated, we approximate it
    as a fraction of fraud_probability (most chargebacks in this system
    originate from confirmed/likely fraud - see chargeback model training
    data where ~78% of synthetic fraud eventually charges back).
    """
    if chargeback_probability is None:
        chargeback_probability = fraud_probability * 0.6  # conservative approx, not fitted

    fraud_component = fraud_probability * amount
    chargeback_component = chargeback_probability * costs.chargeback_processing_cost
    refund_component = refund_abuse_probability * amount * 0.5  # assume ~50% of refunded amount is unrecoverable cost

    total = fraud_component + chargeback_component + refund_component
    return {
        "expected_loss": round(total, 2),
        "components": {
            "fraud_component": round(fraud_component, 2),
            "chargeback_component": round(chargeback_component, 2),
            "refund_component": round(refund_component, 2),
        },
    }


def decide_action(
    amount: float,
    risk_score: float,
    exp_loss: float,
    costs: CostAssumptions = DEFAULT_COSTS,
) -> dict:
    """
    Cost-sensitive decision: compare the cost of each intervention tier against
    the expected loss it would prevent, rather than using fixed score bands alone.
    Score bands still gate WHICH interventions are even considered (a very
    low-risk transaction should never reach manual review, regardless of amount),
    consistent with the design doc's threshold table.
    """
    false_decline_cost = amount * costs.false_decline_customer_ltv_cost

    if risk_score < 30:
        action = "APPROVE"
        rationale = "Low risk score; expected loss does not justify any intervention cost."
        intervention_cost = 0.0
    elif risk_score < 60:
        # MONITOR is essentially free (no customer friction) so it's justified
        # whenever expected loss is non-trivial, without needing a cost comparison.
        action = "MONITOR"
        rationale = "Moderate risk; transaction proceeds but future activity is tracked."
        intervention_cost = 0.0
    elif risk_score < 80:
        if exp_loss > costs.verification_cost:
            action = "VERIFY"
            rationale = (
                f"Expected loss (₹{exp_loss:,.0f}) exceeds step-up verification cost "
                f"(₹{costs.verification_cost:,.0f}); verification is the cheapest "
                f"intervention that meaningfully reduces exposure."
            )
            intervention_cost = costs.verification_cost
        else:
            action = "MONITOR"
            rationale = "Expected loss too small to justify even a low-friction verification step."
            intervention_cost = 0.0
    else:
        if exp_loss > costs.manual_review_cost:
            action = "REVIEW"
            rationale = (
                f"High risk and expected loss (₹{exp_loss:,.0f}) exceeds manual review "
                f"cost (₹{costs.manual_review_cost:,.0f}); a human analyst should confirm "
                f"before this is blocked or approved."
            )
            intervention_cost = costs.manual_review_cost
        else:
            action = "VERIFY"
            rationale = "High risk score but modest amount; verification is proportionate."
            intervention_cost = costs.verification_cost

    return {
        "action": action,
        "rationale": rationale,
        "intervention_cost": intervention_cost,
        "false_decline_risk_cost": round(false_decline_cost, 2),
        "net_expected_benefit_if_intervened": round(exp_loss - intervention_cost, 2),
    }


def chargeback_recommendation(
    chargeback_amount: float,
    win_probability: float,
    costs: CostAssumptions = DEFAULT_COSTS,
) -> dict:
    """Module 5/6: contest-vs-accept, purely a comparison of expected recovery
    against the operational cost of contesting."""
    expected_recovery = round(win_probability * chargeback_amount, 2)
    op_cost = costs.chargeback_processing_cost
    net = round(expected_recovery - op_cost, 2)
    recommendation = "CONTEST" if net > 0 else "ACCEPT"
    return {
        "expected_recovery": expected_recovery,
        "operational_cost": op_cost,
        "net_expected_value": net,
        "recommendation": recommendation,
    }
