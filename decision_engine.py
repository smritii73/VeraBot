from store import store
from composer import compose_message
import hashlib
from datetime import datetime, timezone

def should_fire(trigger):
    """Check suppression + expiry."""
    sup_key = trigger.get("suppression_key", "")
    if sup_key and sup_key in store["fired_suppression_keys"]:
        return False
    exp = trigger.get("expires_at", "")
    if exp:
        try:
            if datetime.fromisoformat(exp.replace("Z", "+00:00")) < datetime.now(timezone.utc):
                return False
        except Exception:
            pass
    return True

def handle_tick(data):
    actions = []
    merchant_action_count = {}  # merchant_id -> count (max 2 per tick)

    # Sort by urgency descending
    trigger_entries = []
    for tid in data.get("available_triggers", []):
        t = store["trigger"].get(tid)
        if t:
            trigger_entries.append((tid, t))
    trigger_entries.sort(key=lambda x: -x[1].get("urgency", 1))

    for trigger_id, trigger in trigger_entries:
        if not should_fire(trigger):
            continue

        mid = trigger.get("merchant_id")
        if not mid:
            continue

        # Max 2 actions per merchant per tick
        if merchant_action_count.get(mid, 0) >= 2:
            continue

        merchant = store["merchant"].get(mid)
        if not merchant:
            continue

        category = store["category"].get(merchant.get("category_slug", ""), {})
        cid = trigger.get("customer_id")
        customer = store["customer"].get(cid) if cid else None

        try:
            composed = compose_message(category, merchant, trigger, customer)
            if not composed or "body" not in composed:
                print(f"[WARN] Invalid compose output for {trigger_id}")
            continue
        except Exception as e:
            print(f"[WARN] Compose failed for {trigger_id}: {e}")
            continue

        # Build stable conv_id
        sup_key = trigger.get("suppression_key", trigger_id)
        conv_id = f"conv_{mid}_{trigger.get('kind', 'x')}_{hashlib.md5(sup_key.encode()).hexdigest()[:8]}"

        # Log in conversation store
        store["conversations"].setdefault(conv_id, []).append({
            "role": "vera", "body": composed["body"]
        })
        store["conv_merchant"][conv_id] = mid

        identity = merchant.get("identity", {})
        owner = identity.get("owner_first_name", identity.get("name", ""))
        slug = category.get("slug", "")
        salutation = f"Dr. {owner}" if slug == "dentists" and owner else owner

        actions.append({
            "conversation_id": conv_id,
            "merchant_id": mid,
            "customer_id": cid,
            "send_as": composed.get("send_as", "vera"),
            "trigger_id": trigger_id,
            "template_name": f"vera_{trigger.get('kind', 'generic')}_v1",
            "template_params": [salutation, composed["body"][:100], composed.get("cta", "")],
            "body": composed["body"],
            "cta": composed.get("cta", "open_ended"),
            "suppression_key": sup_key,
            "rationale": composed.get("rationale", ""),
        })

        # Mark suppression
        store["fired_suppression_keys"].add(sup_key)

        merchant_action_count[mid] = merchant_action_count.get(mid, 0) + 1

        if len(actions) >= 10:
            break

    return {"actions": actions}