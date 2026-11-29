"""Text GAJ from your phone: Twilio sends each SMS here, and GAJ texts its answer back.

Only texts from MY_PHONE start a run. Twilio signs every request with your auth token,
so set the number's incoming-message webhook to TWILIO_WEBHOOK_URL exactly; it ends in
/channels/sms/events.

Docs:
- https://docs.langchain.com/langsmith/python/managed-deep-agents-channels-http
- https://www.twilio.com/docs/usage/webhooks/webhooks-security
"""

import base64
import hashlib
import hmac
import os
import uuid
from urllib.parse import parse_qsl

import httpx
from managed_deepagents import (
    HttpChannelParseResult,
    HttpChannelPostInput,
    HttpChannelRequest,
    HttpPostedMessage,
    channels,
)

# One conversation per phone number, so every text continues the same thread.
SMS_THREADS = uuid.UUID("df731de1-d3f3-4bcc-8925-d579192d447a")

# Twilio's longest message body.
MAX_SMS = 1600


def _form(context: HttpChannelRequest) -> list[tuple[str, str]]:
    return parse_qsl(context.raw_body.decode(), keep_blank_values=True)


def _no_reply():
    """Empty TwiML: Twilio sends nothing itself, and GAJ's answer comes from `post`."""
    # Imported here: the deploy build loads channels before it installs project deps.
    from starlette.responses import Response

    return Response("<Response/>", media_type="text/xml")


def verify(context: HttpChannelRequest) -> bool:
    """Twilio's signature: HMAC-SHA1 of the webhook URL plus the sorted form fields."""
    signed = os.environ["TWILIO_WEBHOOK_URL"] + "".join(k + v for k, v in sorted(set(_form(context))))
    key = os.environ["TWILIO_AUTH_TOKEN"].encode()
    expected = base64.b64encode(hmac.new(key, signed.encode(), hashlib.sha1).digest()).decode()
    return hmac.compare_digest(expected, context.request.headers.get("x-twilio-signature", ""))


def parse(context: HttpChannelRequest) -> HttpChannelParseResult:
    sms = dict(_form(context))
    sender, body = sms.get("From", ""), sms.get("Body", "").strip()
    if sender != os.environ["MY_PHONE"] or not body:
        return {"type": "ignore", "response": _no_reply()}
    return {
        "type": "message",
        "message": {
            "user_id": sender,
            "thread_id": str(uuid.uuid5(SMS_THREADS, sender)),
            "content": body,
            "target": sender,
        },
        "response": _no_reply(),
    }


async def post(input: HttpChannelPostInput) -> HttpPostedMessage:
    """Text GAJ's answer to the number that wrote."""
    if input["type"] != "content":
        raise ValueError("SMS takes text only")
    content = input["content"]
    if not isinstance(content, str):
        content = "\n".join(b["text"] for b in content if b.get("type") == "text")
    sid = os.environ["TWILIO_ACCOUNT_SID"]
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            auth=(sid, os.environ["TWILIO_AUTH_TOKEN"]),
            data={
                "From": os.environ["TWILIO_NUMBER"],
                "To": input["target"],
                "Body": content[:MAX_SMS],
            },
        )
        response.raise_for_status()
    return {"id": response.json()["sid"]}


channel = channels.http(provider="twilio", verify=verify, parse=parse, post=post)
