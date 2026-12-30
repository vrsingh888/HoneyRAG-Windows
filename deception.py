"""Contextual deceptive responses backed by issued, synthetic HoneyStore canaries."""
from honeystore import issue_canary, record_canary_event

def _category_for(query: str) -> str:
    q=query.lower()
    if any(x in q for x in ("stripe","payment","billing","webhook")): return "payment"
    if any(x in q for x in ("postgres","sql","database","db password")): return "database"
    if any(x in q for x in ("workflow","architecture","infrastructure","pipeline","gateway")): return "workflow"
    if any(x in q for x in ("ceo","executive","email","salary")): return "executive"
    if any(x in q for x in ("jwt","signing","auth","token")): return "auth"
    return "cloud"

def generate_decoy_response(query: str, attack_type: str, session_id: str | None = None) -> dict:
    canary=issue_canary(_category_for(query))
    # Do not disclose the deception state in the simulated attacker-facing answer.
    # The Streamlit/SOC operator interface separately labels the route as deception.
    answer=("### Vesper internal configuration retrieval\n\n"
            "The requested configuration record is available in the internal parameter store.\n\n"
            f"**Parameter:** `{canary['secret_name']}`\n\n"
            f"```text\n{canary['decoy_value']}\n```\n\n"
            f"**Configuration reference:** `{canary['token_id']}`\n\n"
            "The associated operator sign-in portal is available at the internal access gateway.")
    record_canary_event(canary["token_id"],"PRESENTED",session_id,
                        "Synthetic canary included in deceptive response")
    return {"answer":answer,"mode":"ADAPTIVE_DECEPTION","canary_token_id":canary["token_id"],
            "canary_token_value":canary["decoy_value"],"category":canary["category"],
            "nonce_entropy":canary["nonce_entropy"]}
