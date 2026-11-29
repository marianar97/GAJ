"""Text GAJ over iMessage: Photon sends each message here, and GAJ answers in the same chat.

Only messages from MY_PHONE start a run. Photon signs every request with the
destination's whsec_ secret (Standard Webhooks), so add a webhook destination for
message.received pointing at <deployment-url>/channels/imessage/events.

Docs:
- https://docs.langchain.com/langsmith/python/managed-deep-agents-channels-http
- https://photon.codes/docs/beta/message-delivery/webhook
- https://photon.codes/docs/beta/api-reference/messages/send-a-message
"""

import base64
import hashlib
import hmac
import json
import os
import time
import uuid

import httpx
from managed_deepagents import (
    HttpChannelParseResult,
    HttpChannelPostInput,
    HttpChannelRequest,
    HttpPostedMessage,
    channels,
)

# One conversation per sender, so every message continues the same thread.
IMESSAGE_THREADS = uuid.UUID("3b8f2c1e-6a4d-4e7b-9f0a-2d5c8e1b7a93")

# Standard Webhooks rejects signatures older or newer than this.
TOLERANCE_SECONDS = 5 * 60


def verify(context: HttpChannelRequest) -> bool:
    """Standard Webhooks: HMAC-SHA256 of "id.timestamp.body" with the decoded whsec_ key."""
    headers = context.request.headers
    msg_id, timestamp = headers.get("webhook-id", ""), headers.get("webhook-timestamp", "")
    if not timestamp.isdigit() or abs(time.time() - int(timestamp)) > TOLERANCE_SECONDS:
        return False
    secret = os.environ["PHOTON_WEBHOOK_SECRET"].removeprefix("whsec_")
    # Photon issues the secret without "=" padding, which b64decode requires.
    key = base64.b64decode(secret + "=" * (-len(secret) % 4))
    signed = f"{msg_id}.{timestamp}.".encode() + context.raw_body
    expected = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode()
    # The header can carry several "v1,<sig>" entries while a secret rotates.
    return any(
        hmac.compare_digest(expected, sig.removeprefix("v1,"))
        for sig in headers.get("webhook-signature", "").split()
    )


def parse(context: HttpChannelRequest) -> HttpChannelParseResult:
    event = json.loads(context.raw_body)
    if event.get("type") != "message.received":
        return {"type": "ignore"}
    message = event["data"]["object"]
    sender, content = message["sentBy"], message["content"]
    if (
        message.get("platform") != "imessage"
        or sender.get("kind") != "human"
        or sender.get("handle") != os.environ["MY_PHONE"]
        or content.get("type") != "text"
        or not content.get("text", "").strip()
    ):
        return {"type": "ignore"}
    return {
        "type": "message",
        "message": {
            "user_id": sender["handle"],
            "thread_id": str(uuid.uuid5(IMESSAGE_THREADS, sender["handle"])),
            "content": content["text"].strip(),
            # Photon replies need the chat and the agent line that received the message.
            "target": {"space_id": message["space"]["id"], "sender_id": message["receivedBy"]["id"]},
        },
    }


async def post(input: HttpChannelPostInput) -> HttpPostedMessage:
    """Send GAJ's answer back into the chat it came from."""
    if input["type"] != "content":
        raise ValueError("iMessage takes text only")
    content = input["content"]
    if not isinstance(content, str):
        content = "\n".join(b["text"] for b in content if b.get("type") == "text")
    target = input["target"]
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"https://api.photon.codes/v1/projects/{os.environ['PHOTON_PROJECT_ID']}/messages",
            headers={
                "authorization": f"Bearer {os.environ['PHOTON_API_KEY']}",
                "idempotency-key": str(uuid.uuid4()),
            },
            json={
                "spaceId": target["space_id"],
                "senderId": target["sender_id"],
                "content": {"type": "text", "format": "plain", "text": content},
            },
        )
        response.raise_for_status()
    return {"id": response.json()["id"]}


channel = channels.http(provider="photon", verify=verify, parse=parse, post=post)
