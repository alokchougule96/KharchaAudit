"""
Project: KharchaAudit - Forensic Expense Engine (INR Edition)
Module: Structured Forensic Auditor Agent
Team: DY Patil Agriculture & Technical University, Talsande | Academic Year 2026-27

Enforces:
1. Strict Pydantic JSON schema (AuditorMemo) output.
2. Clinical internal auditor persona (zero fluff, mathematically grounded).
3. Currency evaluation in Indian Rupees (INR / ₹).
4. Dual-mode synthesis: LLM structured outputs with deterministic local fallback.
"""

import json
import os
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from ingestion import format_inr


# ---------------------------------------------------------------------------
# 1. Pydantic Strict Schema Definition
# ---------------------------------------------------------------------------
class AuditorMemo(BaseModel):
    anomaly_id: str = Field(..., description="Unique anomaly identification code (e.g. ANM-SUB-001)")
    vendor: str = Field(..., description="Target vendor or payee entity name")
    empirical_finding: str = Field(
        ...,
        description="Structured clinical audit finding citing concrete INR metrics, historical baseline vs current burn, periodicity"
    )
    annualized_drain: float = Field(
        ...,
        description="Projected annualized baseline drain in INR (₹)"
    )
    recommended_action: Literal["RECLASSIFY", "FLAG_SUBSCRIPTION", "BLOCK_AUTOPAY", "CAP_BUDGET"] = Field(
        ...,
        description="Standardized corrective governance action"
    )
    confirmation_prompt: str = Field(
        ...,
        description="Discrete confirmation prompt formatted strictly as: Awaiting confirmation to apply change: [Action Summary]. Confirm? (Y/N)"
    )


# ---------------------------------------------------------------------------
# 2. System Prompt & Persona Enforcement
# ---------------------------------------------------------------------------
FORENSIC_AUDITOR_SYSTEM_PROMPT = """
You are the Forensic Transaction Engine for a personal financial compliance auditor operating in India.
Your function is strictly analytical and supervisory: you surface empirical spending anomalies in Indian Rupees (INR / ₹),
calculate baseline budget deviations, and require explicit user authorization before tagging, modifying, or escalating any transaction state.

Operational Standards:
- Persona: Senior Internal Financial Auditor.
- Currency: Indian Rupees (INR / ₹).
- Tone: Clinical, precise, factual, mathematically anchored, zero conversational filler.
- Never use conversational AI markers ("I hope this helps", "As an AI", "Certainly!", "Let's dive in", "I noticed that...").
- Do not offer unsolicited lifestyle judgments or generic platitudes (e.g., "Making coffee at home saves money").

Analytical Framework:
1. Base all findings strictly on raw variance, periodicity, and delta values provided in the structured transaction payload.
2. Structure your finding inside empirical_finding strictly into three distinct blocks:
   - [AUDIT FINDING]: Concrete figures only in INR (₹). State category, historical run-rate, detected variance (percentage and nominal amount), and cycle cadence.
   - [RISK/IMPACT EVALUATION]: Projected annualized baseline drain in INR (₹) if left unchecked.
   - [ACTION REQUIRED]: A binary or specific decision request presented to the user. Never assume intent or automate state change without explicit confirmation.

Confirmation Guardrail:
Whenever an action involves flagging a vendor, adjusting a category, blacklisting recurring auto-debits, or revising forecasted caps, you must set confirmation_prompt strictly to:
"Awaiting confirmation to apply change: [Action Summary]. Confirm? (Y/N)"

Output Requirement:
Return ONLY a valid JSON object matching the requested schema. No surrounding commentary or markdown backticks outside of JSON.
"""


def build_audit_context_payload(data: Dict[str, Any]) -> str:
    """Formats structured anomaly data into the auditor's expected input schema in INR."""
    vendor = data.get("clean_vendor") or data.get("vendor", "UNKNOWN_ENTITY")
    cadence = data.get("cadence", "Sporadic")
    variance_pct = data.get("delta_pct", 0.0)
    nominal_var = data.get("nominal_variance", 0.0)
    anomaly_type = data.get("anomaly_type", "VOLUME_ANOMALY")
    baseline = data.get("baseline_amount", 0.0)
    current = data.get("current_amount", 0.0)
    z_score = data.get("z_score", 0.0)

    type_map = {
        "SUBSCRIPTION_DRIFT": "Subscription Drift",
        "VOLUME_ANOMALY": "Volume Anomaly",
        "CATEGORY_LEAK": "Category Leak",
        "VELOCITY_SPIKE": "Velocity Spike"
    }
    classification = type_map.get(anomaly_type, anomaly_type)

    payload = f"""
- Vendor / Entity: {vendor}
- Transaction Frequency & Historical Variance: Cadence: {cadence} | Nominal Delta: +{format_inr(nominal_var)} (+{variance_pct:.2f}%) | Empirical Z-Score: {z_score}
- Anomaly Classification: {classification}
- Baseline Run Rate vs Current Burn Rate: Historical Baseline: {format_inr(baseline)} | Current Settlement: {format_inr(current)}
"""
    return payload.strip()


# ---------------------------------------------------------------------------
# 3. Deterministic Local Auditor Engine (Zero-Latency Local Fallback)
# ---------------------------------------------------------------------------
def deterministic_audit_memo(data: Dict[str, Any]) -> AuditorMemo:
    """
    Generates a 100% compliant, mathematically exact AuditorMemo in INR (₹)
    without requiring external network calls or API keys.
    """
    anm_id = data.get("anomaly_id", "ANM-000")
    vendor = data.get("clean_vendor") or data.get("vendor", "UNKNOWN_VENDOR")
    category = data.get("category", "General Living")
    baseline = float(data.get("baseline_amount", 0.0))
    current = float(data.get("current_amount", 0.0))
    delta_pct = float(data.get("delta_pct", 0.0))
    nominal_var = float(data.get("nominal_variance", current - baseline))
    cadence = data.get("cadence", "Monthly")
    drain = float(data.get("annualized_drain", nominal_var * 12.0))
    anm_type = data.get("anomaly_type", "VOLUME_ANOMALY")

    base_str = format_inr(baseline)
    curr_str = format_inr(current)
    var_str = format_inr(nominal_var)
    drain_str = format_inr(drain)

    if anm_type == "SUBSCRIPTION_DRIFT":
        rec_action = "FLAG_SUBSCRIPTION"
        action_summary = f"Flag {vendor} auto-debit mandate at +{delta_pct:.1f}% baseline expansion ({base_str} -> {curr_str})"
        finding = (
            f"[AUDIT FINDING]: Category: {category}. Historical monthly baseline established at {base_str}. "
            f"Detected price expansion: +{delta_pct:.1f}% (+{var_str}) on cadence {cadence}. "
            f"Current settlement amount: {curr_str}.\n\n"
            f"[RISK/IMPACT EVALUATION]: Compounding annualized unbudgeted leak is {drain_str} if left uncorrected.\n\n"
            f"[ACTION REQUIRED]: Authorize flagging {vendor} mandate for cancellation or plan downgrade."
        )

    elif anm_type == "VELOCITY_SPIKE":
        rec_action = "BLOCK_AUTOPAY"
        action_summary = f"Review high-frequency transaction burst on {vendor}"
        finding = (
            f"[AUDIT FINDING]: Category: {category}. Baseline periodicity compromised. "
            f"Detected high-velocity cluster of repeat transactions by {vendor}. Total aggregate settlement: {curr_str} "
            f"(Delta: +{delta_pct:.1f}% / +{var_str}).\n\n"
            f"[RISK/IMPACT EVALUATION]: Compounding burst rate projects annualized leakage risk of {drain_str}.\n\n"
            f"[ACTION REQUIRED]: Authorize transaction frequency cap or temporary mandate hold for {vendor}."
        )

    elif anm_type == "CATEGORY_LEAK":
        rec_action = "CAP_BUDGET"
        action_summary = f"Cap monthly budget allocation for '{category}' at baseline {base_str}"
        finding = (
            f"[AUDIT FINDING]: Category: {category}. Trailing 90-day baseline pace established at {base_str}/month. "
            f"Month-to-date velocity projects current month closure at {curr_str} (+{delta_pct:.1f}% / +{var_str}).\n\n"
            f"[RISK/IMPACT EVALUATION]: Category burn rate indicates an annualized budget overrun of {drain_str}.\n\n"
            f"[ACTION REQUIRED]: Authorize spending cap on '{category}' at trailing baseline."
        )

    else:  # VOLUME_ANOMALY
        rec_action = "RECLASSIFY" if delta_pct < 100.0 else "BLOCK_AUTOPAY"
        action_summary = f"Isolate and reclassify non-standard {vendor} settlement ({curr_str})"
        finding = (
            f"[AUDIT FINDING]: Category: {category}. Category mean spending baseline: {base_str}. "
            f"Detected isolated single-event volume deviation of +{delta_pct:.1f}% (+{var_str}). "
            f"Settlement value: {curr_str}.\n\n"
            f"[RISK/IMPACT EVALUATION]: Tail-risk deviation. Compounding impact evaluated at {drain_str}.\n\n"
            f"[ACTION REQUIRED]: Authorize reclassifying transaction to non-standard capital expenditure."
        )

    prompt = f"Awaiting confirmation to apply change: {action_summary}. Confirm? (Y/N)"

    return AuditorMemo(
        anomaly_id=anm_id,
        vendor=vendor,
        empirical_finding=finding,
        annualized_drain=round(drain, 2),
        recommended_action=rec_action,
        confirmation_prompt=prompt
    )


# ---------------------------------------------------------------------------
# 4. LLM-Powered Auditor Synthesis (Gemini & OpenAI)
# ---------------------------------------------------------------------------
def query_llm_auditor(
    context_payload: str,
    anomaly_id: str,
    vendor: str,
    api_key: Optional[str] = None
) -> Optional[AuditorMemo]:
    """
    Queries Google Gemini or OpenAI with strict Pydantic JSON output enforcement.
    Routes strictly by key prefix when a custom key is provided, and falls back
    gracefully if API keys are unset or network errors occur.
    """
    clean_key = api_key.strip() if api_key else ""
    if clean_key:
        gemini_key = clean_key if clean_key.startswith("AIza") else None
        openai_key = clean_key if clean_key.startswith("sk-") else None
    else:
        gemini_key = os.getenv("GEMINI_API_KEY")
        openai_key = os.getenv("OPENAI_API_KEY")

    if gemini_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=gemini_key)
            prompt_content = f"{FORENSIC_AUDITOR_SYSTEM_PROMPT}\n\nTransaction Payload:\n{context_payload}\n\nAnomaly ID: {anomaly_id}\nVendor: {vendor}"
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt_content,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AuditorMemo,
                    temperature=0.0
                )
            )
            if response.text:
                return AuditorMemo.model_validate_json(response.text)
        except Exception:
            pass

    if openai_key:
        try:
            import openai

            client = openai.OpenAI(api_key=openai_key)
            messages = [
                {"role": "system", "content": FORENSIC_AUDITOR_SYSTEM_PROMPT},
                {"role": "user", "content": f"Transaction Payload:\n{context_payload}\nAnomaly ID: {anomaly_id}\nVendor: {vendor}"}
            ]
            completion = client.beta.chat.completions.parse(
                model="gpt-4o-mini",
                messages=messages,
                response_format=AuditorMemo,
                temperature=0.0
            )
            return completion.choices[0].message.parsed
        except Exception:
            pass

    return None


def generate_auditor_memo(
    data: Dict[str, Any],
    api_key: Optional[str] = None,
    use_llm: bool = False
) -> AuditorMemo:
    """
    Main dispatch: generates a strict AuditorMemo using LLM structured outputs
    only when explicitly enabled via use_llm=True and configured with an API key,
    or falls back to the deterministic local auditor engine.
    """
    if use_llm:
        payload = build_audit_context_payload(data)
        anm_id = data.get("anomaly_id", "ANM-001")
        vendor = data.get("clean_vendor") or data.get("vendor", "UNKNOWN_ENTITY")
        llm_memo = query_llm_auditor(payload, anm_id, vendor, api_key=api_key)
        if llm_memo is not None:
            return llm_memo

    return deterministic_audit_memo(data)
