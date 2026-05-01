from store import store
from llm import call_llm
import re, json

# Phrases for classification
AUTO_PHRASES = ["thank you for contacting","our team will respond",
                "this is an automated","automated message",
                "aapki jaankari ke liye","main ek automated","bahut-bahut shukriya"]
HOSTILE_PHRASES = ["stop messaging","don't message","stop sending",
                   "not interested","useless","spam","remove me",
                   "band karo","mat bhejo","nahi chahiye"]
COMMIT_PHRASES = ["yes","ok","okay","let's do it","lets do it","go ahead",
                  "sure","proceed","confirm","chalega","theek hai","haan",
                  "i want to","judrna","sounds good"]
Q_PHRASES = ["?","how","what","when","where","kitna","kab","kya price","kya hai"]

def classify(message: str) -> str:
    m = message.lower().strip()
    if any(p in m for p in AUTO_PHRASES): return "auto_reply"
    if any(p in m for p in HOSTILE_PHRASES): return "hostile"
    # Commit only if no question mark
    if any(p in m for p in COMMIT_PHRASES) and "?" not in m: return "commit"
    if any(p in m for p in Q_PHRASES): return "question"
    return "engaged"

def handle_reply(data: dict) -> dict:
    conv_id = data["conversation_id"]
    mid = data.get("merchant_id") or store["conv_merchant"].get(conv_id, "")
    cid = data.get("customer_id")
    message = data["message"]
    turn = data.get("turn_number", 1)

    # Log incoming message
    history = store["conversations"].setdefault(conv_id, [])
    history.append({"role": data.get("from_role", "merchant"), "body": message})

    cls = classify(message)

    # ── Hard exits ──────────────────────────────────────────
    if cls == "hostile":
        return {"action": "end",
                "rationale": "Merchant opted out explicitly. Closing gracefully."}

    # ── Auto-reply handling ──────────────────────────────────
    auto_count = sum(1 for t in history if t.get("auto_reply"))
    if cls == "auto_reply":
        history[-1]["auto_reply"] = True
        if auto_count == 0:
            reply_body = "Looks like an auto-reply 🙂 When the owner's free, just reply 'Yes' to continue."
            history.append({"role": "vera", "body": reply_body})
            return {"action": "send", "body": reply_body,
                    "cta": "binary_yes_no",
                    "rationale": "First auto-reply detected. One breadcrumb left for owner."}
        elif auto_count == 1:
            return {"action": "wait", "wait_seconds": 14400,
                    "rationale": "Second auto-reply. Backing off 4 hours."}
        else:
            return {"action": "end",
                    "rationale": f"Auto-reply {auto_count+1}× in a row. No real engagement. Closing."}

    # ── Commit → action mode ─────────────────────────────────
    merchant = store["merchant"].get(mid, {})
    category = store["category"].get(merchant.get("category_slug", ""), {})
    customer = store["customer"].get(cid) if cid else None

    hist_text = "\n".join(
        f"[{t.get('role')}]: {t.get('body','')[:100]}"
        for t in history[-4:] if not t.get("auto_reply")
    )
    active_offers = [o["title"] for o in merchant.get("offers", []) if o.get("status") == "active"]

    if cls == "commit":
        system = """You are Vera. Merchant just committed. Switch to ACTION MODE immediately.
Draft the concrete deliverable. Do NOT ask another qualifying question.
Max 200 chars. No URLs. JSON only:
{"action":"send","body":"...","cta":"binary_confirm_cancel","rationale":"1 sentence"}"""
        
        user = f"""Merchant said: "{message}" — they committed.

Category: {category.get('slug')} | Owner: {merchant.get('identity',{}).get('owner_first_name')}
Active offers: {active_offers}
Signals: {merchant.get('signals', [])}
Conversation so far:
{hist_text}

Action mode: confirm what you're doing + one concrete next step + binary confirm. JSON only."""

    else:
        # General engaged/question reply
        peer_ctr = category.get("peer_stats", {}).get("avg_ctr", 0.03)
        perf = merchant.get("performance", {})

        system = """You are Vera continuing a WhatsApp conversation with a merchant.
- question → answer with specific data from context
- engaged → advance toward the CTA, max one follow-up question
- Never re-introduce yourself. Never repeat what was already sent.
- Max 200 chars. No URLs.
JSON only: {"action":"send|wait|end","body":"...","cta":"open_ended|binary_yes_no|none","rationale":"1 sentence"}"""

        user = f"""Merchant said: "{message}" (type: {cls})

Merchant: {merchant.get('identity',{}).get('name')} | {category.get('slug')}
CTR: {perf.get('ctr')} vs peer {peer_ctr}
Signals: {merchant.get('signals', [])}
Active offers: {active_offers}
Conversation:
{hist_text}

Continue naturally. JSON only."""

    try:
        raw = call_llm(system, user)
        raw = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()
        result = json.loads(raw)
        if result.get("action") == "send" and result.get("body"):
            history.append({"role": "vera", "body": result["body"]})
        return result
    except Exception as e:
        body = "Got it — pulling the details now, back with you in a moment."
        history.append({"role": "vera", "body": body})
        return {"action": "send", "body": body, "cta": "none",
                "rationale": f"Fallback reply: {str(e)[:40]}"}