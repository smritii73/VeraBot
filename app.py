from fastapi import FastAPI, Request
from store import store
from decision_engine import handle_tick

app = FastAPI()

@app.get("/v1/healthz")
def healthz():
    return {
        "status": "ok",
        "contexts_loaded": {
            "category": len(store["category"]),
            "merchant": len(store["merchant"]),
            "customer": len(store["customer"]),
            "trigger": len(store["trigger"])
        }
    }

@app.get("/v1/metadata")
def metadata():
    return {
        "team_name": "Smriti Bot",
        "team_members": ["Smriti"],
        "model": "hybrid (rule + LLM)",
        "approach": "deterministic + LLM enhancement",
        "version": "1.0.0"
    }

@app.post("/v1/context")
async def context(req: Request):
    data = await req.json()

    store[data["scope"]][data["context_id"]] = data["payload"]

    # 🔥 reset triggers when new data comes
    store["fired_triggers"] = set()

    return {
        "accepted": True,
        "ack_id": f"ack_{data['context_id']}"
    }

@app.post("/v1/tick")
async def tick(req: Request):
    data = await req.json()
    return handle_tick(data)