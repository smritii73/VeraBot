from store import store
from composer import compose_message

def handle_tick(data):
    actions = []

    for trigger_id in data.get("available_triggers", []):
        
        # 🔒 skip if already fired
        if trigger_id in store["fired_triggers"]:
            continue

        trigger = store["trigger"].get(trigger_id)
        if not trigger:
            continue

        merchant = store["merchant"].get(trigger["merchant_id"])
        category = store["category"].get(merchant["category_slug"])

        message = compose_message(category, merchant, trigger)

        actions.append({
            "conversation_id": f"conv_{trigger_id}",
            "merchant_id": trigger["merchant_id"],
            "customer_id": trigger.get("customer_id"),
            "send_as": "vera",
            "trigger_id": trigger_id,
            "body": message,
            "cta": "binary_yes_no"
        })

        # ✅ mark as fired
        store["fired_triggers"].add(trigger_id)
        print("Fired triggers:", store["fired_triggers"])

        break

    return {"actions": actions}