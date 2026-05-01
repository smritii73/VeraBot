from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from store import store
from decision_engine import handle_tick
from reply_handler import handle_reply
from datetime import datetime, timezone
import time

app = FastAPI()
START = time.time()

@app.get("/v1/healthz")
def healthz():
    return {
        "status": "ok",
        "uptime_seconds": int(time.time() - START),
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
        "model": "llama-3.3-70b-versatile (Groq)",
        "approach": "4-context composer: category voice + merchant signals + trigger routing + customer state. Groq LLaMA 70B with classification-based reply routing.",
        "version": "1.0.0"
    }

@app.post("/v1/context")
async def context(req: Request):
    data = await req.json()
    scope = data["scope"]
    cid = data["context_id"]
    version = data.get("version", 1)

    # Version check — return 409 if stale
    ver_key = (scope, cid)
    current_ver = store["context_versions"].get(ver_key, 0)
    if current_ver >= version:
        return JSONResponse(status_code=409, content={
            "accepted": False,
            "reason": "stale_version",
            "current_version": current_ver
        })

    store[scope][cid] = data["payload"]
    store["context_versions"][ver_key] = version

    return {
        "accepted": True,
        "ack_id": f"ack_{cid}_v{version}",
        "stored_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    }

@app.post("/v1/tick")
async def tick(req: Request):
    data = await req.json()
    return handle_tick(data)

@app.post("/v1/reply")
async def reply(req: Request):
    data = await req.json()
    return handle_reply(data)