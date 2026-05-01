import json
import re
from llm import call_llm


def compose_message(category, merchant, trigger, customer=None):
    """
    LLM-first composer with safe fallback.
    ALWAYS returns:
    {
        "body": str,
        "cta": str,
        "send_as": str,
        "rationale": str
    }
    """

    kind = trigger.get("kind", "unknown")

    # Build context
    ctx = build_context_string(category, merchant, trigger, customer)
    kind_instruction = get_kind_instruction(kind)

    system = """You are Vera — magicpin's merchant AI assistant.

RULES:
- Use at least 1 real fact from context (number, metric, source)
- Keep it under 300 chars
- ONE clear CTA at the end
- No fake info
- Tone: helpful, practical, slightly persuasive

Return ONLY valid JSON:
{"body":"...","cta":"binary_yes_no|open_ended","send_as":"vera","rationale":"..."}"""

    user = f"""{kind_instruction}

CONTEXT:
{ctx}

Generate message."""

    try:
        raw = call_llm(system, user)

        # Clean response
        raw = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()

        result = json.loads(raw)

        # ✅ Safety checks (VERY IMPORTANT)
        if "body" not in result:
            raise ValueError("Missing body")

        result.setdefault("cta", "binary_yes_no")
        result.setdefault("send_as", "vera")
        result.setdefault("rationale", "LLM generated")

        return result

    except Exception as e:
        return fallback_message(category, merchant, trigger, str(e))


# ----------------------------
# Trigger instructions
# ----------------------------
def get_kind_instruction(kind):
    instructions = {
        "research_digest": "Share a useful research insight and why it matters for this merchant.",
        "perf_dip": "Performance dropped. Mention metric and suggest quick fix.",
        "recall_due": "Customers are due. Encourage recall booking.",
        "offer_push": "Promote offer to increase walk-ins.",
    }
    return instructions.get(kind, f"Trigger: {kind}. Generate relevant business message.")


# ----------------------------
# Context builder (simplified but effective)
# ----------------------------
def build_context_string(category, merchant, trigger, customer=None):
    identity = merchant.get("identity", {})
    perf = merchant.get("performance", {})
    peer_ctr = category.get("peer_stats", {}).get("avg_ctr", 0.03)

    owner = identity.get("owner_first_name", "Owner")
    ctr = perf.get("ctr", 0)

    # Find digest item if exists
    digest_item = None
    tip_id = trigger.get("payload", {}).get("top_item_id")

    if tip_id:
        for d in category.get("digest", []):
            if d.get("id") == tip_id:
                digest_item = d
                break

    return f"""
Owner: {owner}
Category: {category.get("slug")}
CTR: {ctr} vs peer {peer_ctr}
Calls: {perf.get("calls")}
Views: {perf.get("views")}

Trigger: {trigger.get("kind")}
Digest: {digest_item}
"""


# ----------------------------
# Safe fallback (VERY IMPORTANT)
# ----------------------------
def fallback_message(category, merchant, trigger, error):
    owner = merchant.get("identity", {}).get("owner_first_name", "there")
    slug = category.get("slug", "")

    salutation = f"Dr. {owner}" if slug == "dentists" else owner

    return {
        "body": f"{salutation}, quick update - something useful for your business. Reply YES and I’ll help you act on it.",
        "cta": "binary_yes_no",
        "send_as": "vera",
        "rationale": f"fallback due to error: {error[:50]}"
    }