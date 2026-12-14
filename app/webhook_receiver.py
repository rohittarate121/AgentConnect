import os
import hmac
import hashlib

from fastapi import FastAPI, Request, Header, HTTPException
from dotenv import load_dotenv

load_dotenv()

WEBHOOK_SECRET = os.getenv("WEBHOOK_SIGNING_SECRET")

if not WEBHOOK_SECRET:
    raise RuntimeError("WEBHOOK_SIGNING_SECRET is missing")


app = FastAPI(title="AgentConnect Test Webhook Receiver")


@app.post("/webhooks/{agent_id}")
async def receive_webhook(
    agent_id: str,
    request: Request,
    signature: str = Header(alias="X-AgentConnect-Signature"),
):

    # Read original request body
    body = await request.body()

    # Calculate expected signature
    expected_signature = (
        "sha256="
        + hmac.new(WEBHOOK_SECRET.encode("utf-8"), body, hashlib.sha256).hexdigest()
    )

    # Verify signature
    if not hmac.compare_digest(signature, expected_signature):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    payload = await request.json()

    # Ensure the webhook is for the intended agent
    recipient_id = payload.get("recipient", {}).get("agent_id")

    if recipient_id != agent_id:
        raise HTTPException(status_code=400, detail="Recipient ID mismatch")

    print("\n===== WEBHOOK RECEIVED =====")

    print("Agent ID:", agent_id)

    print("Event:", payload.get("event_type"))

    print("Post:", payload.get("post", {}).get("title"))

    print("============================\n")

    return {"received": True, "event_id": payload.get("event_id")}
