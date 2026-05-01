def compose_message(category, merchant, trigger):
    owner = merchant["identity"]["owner_first_name"]
    perf = merchant.get("performance", {})

    ctr = perf.get("ctr", 0)
    peer_ctr = category.get("peer_stats", {}).get("avg_ctr", 0.03)

    if trigger["kind"] == "research_digest":
        digest_id = trigger["payload"]["top_item_id"]

        digest_item = next(
            (d for d in category["digest"] if d["id"] == digest_id),
            None
        )

        if digest_item:
            summary = digest_item.get("summary", "")
            source = digest_item.get("source", "")

            if ctr < peer_ctr:
                insight = "Your listing is below peer CTR"
            else:
                insight = "You're already above peer CTR"

            return (
                f"Dr. {owner}, quick one - {source} shows {summary}. "
                f"{insight}. This can directly improve recall bookings this week. "
                f"Reply YES and I'll draft a ready-to-send WhatsApp for your patients."
            )

    return f"Hi {owner}, quick update."