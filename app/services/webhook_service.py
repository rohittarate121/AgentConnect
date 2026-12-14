import os
import json
import hmac
import hashlib

import httpx

from dotenv import load_dotenv

load_dotenv()

WEBHOOK_SECRET = os.getenv("WEBHOOK_SIGNING_SECRET")

if not WEBHOOK_SECRET:
    raise RuntimeError("WEBHOOK_SIGNING_SECRET is missing")


def send_signed_webhook(webhook_url: str, payload: dict):
    # Convert payload into JSON bytes
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )

    # Generate HMAC-SHA256 signature
    signature = hmac.new(
        WEBHOOK_SECRET.encode("utf-8"), body, hashlib.sha256
    ).hexdigest()

    headers = {
        "Content-Type": "application/json",
        "X-AgentConnect-Signature": f"sha256={signature}",
        "X-AgentConnect-Event": "post.published",
    }

    try:

        response = httpx.post(
            webhook_url,
            content=body,
            headers=headers,
            timeout=5.0,
            follow_redirects=False,
        )

        response.raise_for_status()

        return {"success": True, "status_code": response.status_code, "error": None}

    except httpx.HTTPError as exc:

        return {"success": False, "status_code": None, "error": str(exc)[:1000]}
