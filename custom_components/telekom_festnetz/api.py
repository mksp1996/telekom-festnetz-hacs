"""Small asynchronous client for Telekom's undocumented availability endpoint."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
import re

import aiohttp

BASE = "https://ebs01.telekom.de/acproxy/"
TIMEOUT = aiohttp.ClientTimeout(total=30)


class TelekomError(Exception):
    """The check did not produce reliable data."""


class CaptchaRequired(TelekomError):
    """Interactive verification is required; do not bypass it."""


@dataclass(frozen=True)
class Address:
    postcode: str
    city: str
    street: str
    house_number: str
    house_number_suffix: str = ""
    district: str = ""

    def __post_init__(self):
        if not re.fullmatch(r"[0-9]{5}", self.postcode):
            raise ValueError("Invalid postcode")
        if not all(x.strip() for x in (self.city, self.street, self.house_number)):
            raise ValueError("Incomplete address")


@dataclass(frozen=True)
class Availability:
    downstream: float
    upstream: float
    checked_at: datetime


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise TelekomError("Invalid bandwidth")
    try:
        result = float(value)
    except ValueError:
        raise TelekomError("Invalid bandwidth") from None
    if not math.isfinite(result) or result < 0:
        raise TelekomError("Invalid bandwidth")
    return result


def parse_availability(payload):
    """Only accept recognised bandwidth fields; never infer missing values."""
    if not isinstance(payload, dict) or payload.get("error") or payload.get("errors"):
        raise TelekomError("Unexpected or error response")
    if "maxDownstream" not in payload or "maxUpstream" not in payload:
        raise TelekomError("Bandwidth fields missing")
    return Availability(
        _number(payload["maxDownstream"]),
        _number(payload["maxUpstream"]),
        datetime.now(timezone.utc),
    )


async def async_check(address: Address) -> Availability:
    """Perform one session and one read-only availability query."""
    fields = {
        "plz": address.postcode,
        "ort": address.city,
        "strasse": address.street,
        "hausnummer": address.house_number,
        "hausnummerzusatz": address.house_number_suffix,
        "ortsteil": address.district,
        "source": "verfuegbarkeit",
        "captchacode": "",
        "ausbauinformationen": "true",
        "wholebuy": "true",
        "empfehlung": "true",
        "ausbaufiber": "true",
        "ausbautmagic": "true",
        "geschaeftsfall": "2000",
        "geschaeftsfallVespa": "BESTANDSKUNDE_AENDERN",
        "geschaeftsfallPom": "UPGRADE",
        "komplettwechsel": "false",
        "homespassed": "true",
    }
    # Isolated short-lived cookie jar: no cross-address session reuse.
    try:
        async with aiohttp.ClientSession(timeout=TIMEOUT, headers={
            "Accept": "application/json",
            "User-Agent": "HomeAssistant-TelekomFestnetz/0.1",
        }) as session:
            async with session.get(BASE + "usesCaptcha.do", params={
                "source": "verfuegbarkeit"
            }, allow_redirects=False) as response:
                if response.status != 200:
                    raise TelekomError(f"Session HTTP {response.status}")
                captcha = (await response.text()).strip().lower()
                if captcha != "false":
                    raise CaptchaRequired("Interactive verification required or unknown")
            async with session.post(BASE + "ace.do", data=fields,
                                    allow_redirects=False) as response:
                if response.status != 200:
                    raise TelekomError(f"Availability HTTP {response.status}")
                payload = await response.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError, UnicodeError) as err:
        raise TelekomError(f"Request failed ({type(err).__name__})") from None
    return parse_availability(payload)
