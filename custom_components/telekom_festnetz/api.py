"""Small asynchronous client for Telekom's undocumented availability endpoint."""
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
import math
import re

import aiohttp

BASE = "https://ebs01.telekom.de/acproxy/"
TIMEOUT = aiohttp.ClientTimeout(total=30)
TMAP_BASE = "https://t-map.telekom.de/tmap2/coverage_checker/"
TMAP_TIMEOUT = aiohttp.ClientTimeout(total=15)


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
class Tariff:
    name: str
    technology: str
    download: float | None
    upload: float | None
    source: str
    status: str
    carrier: str | None = None

    def attributes(self):
        return {
            "name": self.name, "technology": self.technology,
            "download_mbit_s": self.download / 1000 if self.download is not None else None,
            "upload_mbit_s": self.upload / 1000 if self.upload is not None else None,
            "source": self.source, "status": self.status, "carrier": self.carrier,
        }


@dataclass(frozen=True)
class Availability:
    downstream: float
    upstream: float
    checked_at: datetime
    fiber_offered: bool | None = None
    fiber_downstream: float | None = None
    fiber_upstream: float | None = None
    fiber_status: str | None = None
    fiber_build_start: date | None = None
    fiber_build_end: date | None = None
    homes_passed_downstream: float | None = None
    fiber_source: str = "ace"
    tmap_status: str = "not_checked"
    tmap_fiber_available: bool = False
    regio_offered: bool | None = None
    regio_downstream: float | None = None
    regio_upstream: float | None = None
    regio_tariff: str | None = None
    regio_carrier: str | None = None
    regio_source: str = "ace"
    tmap_regio_available: bool = False
    tariffs: tuple[Tariff, ...] = ()
    tariff_list_reported: bool = False
    stale: bool = False
    map_coordinates: tuple[float, float] | None = None

    @property
    def availability_status(self) -> str:
        """Evidence only: T-Map availability is not binding bookability."""
        technology = self.preferred_technology
        if technology == "fiber" and self.tmap_fiber_available:
            return "available_reported"
        if technology == "regio" and self.tmap_regio_available:
            return "available_reported"
        if technology in ("fiber", "regio", "fixed_line"):
            if any(t.technology == technology and t.status == "available_reported"
                   for t in self.tariffs):
                return "available_reported"
            return "offer_reported"
        if self.fiber_status == "vvm_ongoing":
            return "pre_marketing"
        if self.fiber_status == "planning":
            return "planned"
        return "no_offer" if technology == "none" else "unknown"

    @property
    def fiber_availability_status(self) -> str:
        if self.tmap_fiber_available:
            return "available_reported"
        if self.fiber_status == "vvm_ongoing":
            return "pre_marketing"
        if self.fiber_status == "planning":
            return "planned"
        if self.fiber_offered is True:
            return "offer_reported"
        return "no_offer" if self.fiber_offered is False else "unknown"

    def mbps(self, key: str) -> float | None:
        """Convert the backend's kbit/s bandwidth to Mbit/s."""
        value = getattr(self, key)
        return value / 1000 if value is not None else None

    @property
    def preferred_technology(self) -> str:
        """Prefer an explicitly reported FTTH offer over general bandwidth."""
        # A purely announced rollout is not yet a substitute for DSL.
        if self.fiber_offered is True and (
            self.tmap_fiber_available or self.fiber_status not in (
                "planning", "not_planned", "vvm_ongoing",
            )
        ):
            return "fiber"
        # Outside an offered fiber connection, prefer the faster fixed-line
        # product. Equal speeds favour the own-network DSL offer.
        if self.regio_offered is True and (
            self.downstream <= 0 or
            (self.regio_downstream or -1, self.regio_upstream or -1)
            > (self.downstream, self.upstream)
        ):
            return "regio"
        if self.downstream > 0:
            return "fixed_line"
        return "none" if self.fiber_offered is False else "unknown"

    def preferred_mbps(self, direction: str) -> float | None:
        """Select download/upload from the same technology, never mix them."""
        if direction not in ("downstream", "upstream"):
            raise ValueError("Invalid bandwidth direction")
        technology = self.preferred_technology
        key = f"{technology}_{direction}" if technology in ("fiber", "regio") else direction
        return self.mbps(key)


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


# Known rollout phases; other values are deliberately left unknown.
FIBER_STATES = {
    "planning": "planning",
    "planned": "planning",
    "notplanned": "not_planned",
    "vvmongoing": "vvm_ongoing",
    "homespassed": "homes_passed",
    "homespassedplus": "homes_passed_plus",
    "prepared": "prepared",
    "homesprepared": "prepared",
    "ready": "ready",
    "homesready": "ready",
    "connected": "connected",
}


def _optional_number(value):
    try:
        return _number(value)
    except TelekomError:
        return None


def _provider_date(value):
    if not isinstance(value, dict):
        return None
    try:
        return date(value["year"], value["monthValue"], value["dayOfMonth"])
    except (KeyError, ValueError, TypeError):
        return None


def _is_fiber_offer(offer):
    """Use explicit FTTH identifiers, not bandwidth thresholds."""
    source = str(offer.get("quelle") or "").casefold()
    product = " ".join(
        str(offer.get(key) or "").casefold()
        for key in ("produktName", "zmpproduktName", "pibUrl", "zielUrl")
    )
    return source == "tmagic" or any(
        token in product for token in ("glasfaser", "ftth", "fiber", "fibre")
    )


def _regio_name(value):
    """Recognize an explicit name, not a regional price flag."""
    return isinstance(value, str) and re.search(r"\bregio\b", value, re.I) is not None


def _is_regio_offer(offer):
    source = str(offer.get("quelle") or "").casefold()
    return source == "wholebuy" or (
        source != "interessenten" and any(
            _regio_name(offer.get(key)) for key in ("produktName", "zmpproduktName")
        )
    )


def _safe_label(value):
    return value.strip()[:160] if isinstance(value, str) and value.strip() else None


def _ace_regio(offers, offer_list_valid, legacy):
    """Select one explicit Regio/wholesale recommendation, never mix rates."""
    regio_offers = [
        offer for offer in offers if isinstance(offer, dict) and _is_regio_offer(offer)
    ] if isinstance(offers, list) else []
    candidates = []
    for offer in regio_offers:
        download = _optional_number(offer.get("maxDownloadKabel"))
        upload = _optional_number(offer.get("maxUploadKabel"))
        if download is None or download <= 0:
            continue
        carrier = offer.get("carrier")
        candidates.append((
            download, upload if upload is not None and upload > 0 else None,
            _safe_label(offer.get("produktName")) or _safe_label(offer.get("zmpproduktName")),
            _safe_label(carrier.get("name")) if isinstance(carrier, dict) else None,
        ))
    best = max(candidates, key=lambda x: (x[0], x[1] or -1), default=None)
    if best is not None:
        return True, *best
    # The independent aggregate has no corresponding upload/tariff metadata.
    if legacy is not None and legacy > 0:
        return True, legacy, None, None, None
    return (True if regio_offers else False if offer_list_valid and legacy == 0 else None,
            None, None, None, None)


def _positive_rate(value):
    rate = _optional_number(value)
    return rate if rate is not None and rate > 0 else None


def _ace_tariffs(offers):
    result = []
    for offer in offers if isinstance(offers, list) else []:
        if not isinstance(offer, dict):
            continue
        source = str(offer.get("quelle") or "").casefold()
        if source == "interessenten" or offer.get("hybrid") is True:
            continue
        name = _safe_label(offer.get("produktName")) or _safe_label(offer.get("zmpproduktName"))
        if not name or "hybrid" in name.casefold():
            continue
        technology = ("fiber" if _is_fiber_offer(offer) else "regio" if _is_regio_offer(offer)
                      else "fixed_line" if source == "hpac" else None)
        if technology is None:
            continue
        carrier = offer.get("carrier")
        result.append(Tariff(name, technology,
                             _positive_rate(offer.get("maxDownloadKabel")),
                             _positive_rate(offer.get("maxUploadKabel")),
                             "ace", "offer_reported",
                             _safe_label(carrier.get("name")) if isinstance(carrier, dict) else None))
    return _combine_tariffs((), result)


def _tmap_tariffs(payload):
    result = []
    for product in payload.get("products", []):
        if not isinstance(product, dict) or product.get("hybrid") is True:
            continue
        if product.get("displayStatus") != "AVAILABLE":
            continue
        name = _safe_label(product.get("name"))
        if not name or "hybrid" in name.casefold():
            continue
        kind = product.get("type")
        if kind == "AVAILABLE_FIBER":
            tech = "fiber"
        elif kind == "AVAILABLE_COPPER":
            tech = "regio" if _regio_name(name) else "fixed_line"
        else:
            continue
        speed = product.get("speed")
        speed = speed if isinstance(speed, dict) else {}
        down, up = speed.get("download"), speed.get("upload")
        result.append(Tariff(name, tech,
                             _positive_rate(down.get("fixedline")) if isinstance(down, dict) else None,
                             _positive_rate(up.get("fixedline")) if isinstance(up, dict) else None,
                             "tmap", "available_reported"))
    return result


def _combine_tariffs(existing, additional):
    """Deduplicate identical named offers; keep distinct speeds and variants."""
    items = {}
    for tariff in (*existing, *additional):
        key = (tariff.technology, re.sub(r"[()]", "", tariff.name).casefold(),
               tariff.download, tariff.upload)
        previous = items.get(key)
        if previous is None or tariff.source == "tmap":
            items[key] = replace(tariff, carrier=tariff.carrier or (previous.carrier if previous else None))
    return tuple(sorted(items.values(), key=lambda t: (
        t.technology, -(t.download or 0), -(t.upload or 0), t.name.casefold(), t.source,
    )))


def parse_availability(payload):
    """Parse validated general rates and independent fiber evidence."""
    if not isinstance(payload, dict) or any(payload.get(key) for key in (
        "error", "errors", "erroneous", "unbekannterFehler",
        "validierungsFehler", "fehlerPlz", "fehlerOrt", "fehlerStrasse",
        "fehlerHausnummer", "fehlerHausnummerzusatz", "fehlerOrtsteil",
    )):
        raise TelekomError("Unexpected or error response")
    if payload.get("messageInvalidCaptcha"):
        raise CaptchaRequired("Interactive verification required")
    if "maxDownstream" not in payload or "maxUpstream" not in payload:
        raise TelekomError("Bandwidth fields missing")

    # A returned recommendation is not a guarantee of installation/activation.
    recommendations = payload.get("empfehlungen")
    offers = recommendations.get("empfehlung") if isinstance(recommendations, dict) else None
    offer_list_valid = isinstance(offers, list) and all(
        isinstance(offer, dict) and any(
            offer.get(key) for key in ("quelle", "produktName", "zmpproduktName", "pibUrl", "zielUrl")
        ) for offer in offers
    )
    fiber_offers = [
        offer for offer in offers if isinstance(offer, dict) and _is_fiber_offer(offer)
    ] if isinstance(offers, list) else []
    downloads = [_optional_number(offer.get("maxDownloadKabel")) for offer in fiber_offers]
    uploads = [_optional_number(offer.get("maxUploadKabel")) for offer in fiber_offers]
    legacy_fiber = _optional_number(payload.get("fiberBandbreite"))
    if legacy_fiber is not None and legacy_fiber > 0:
        downloads.append(legacy_fiber)
    fiber_downstream = max((x for x in downloads if x is not None and x > 0), default=None)
    fiber_upstream = max((x for x in uploads if x is not None and x > 0), default=None)
    fiber_offered = True if fiber_offers or fiber_downstream is not None else (
        False if offer_list_valid and legacy_fiber == 0 else None
    )

    regio_offered, regio_downstream, regio_upstream, regio_tariff, regio_carrier = _ace_regio(
        offers, offer_list_valid, _optional_number(payload.get("wholebuyBandBreite")),
    )

    tmagic = payload.get("tmagic")
    tmagic = tmagic if isinstance(tmagic, dict) else {}
    raw_status = tmagic.get("status")
    status = FIBER_STATES.get(re.sub(r"[^a-z]", "", raw_status.lower())) if isinstance(raw_status, str) else None
    return Availability(
        _number(payload["maxDownstream"]),
        _number(payload["maxUpstream"]),
        datetime.now(timezone.utc),
        fiber_offered=fiber_offered,
        fiber_downstream=fiber_downstream,
        fiber_upstream=fiber_upstream,
        fiber_status=status,
        fiber_build_start=_provider_date(tmagic.get("ausbaudatumAnfang")),
        fiber_build_end=_provider_date(tmagic.get("ausbaudatumEnde")),
        homes_passed_downstream=_optional_number(payload.get("homespassedBandBreite")),
        regio_offered=regio_offered,
        regio_downstream=regio_downstream,
        regio_upstream=regio_upstream,
        regio_tariff=regio_tariff,
        regio_carrier=regio_carrier,
        tariffs=_ace_tariffs(offers),
        tariff_list_reported=offer_list_valid,
    )


def _kls_identifier(value):
    """Match the exact provider address ID; never use a nearby result."""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    text = str(value).strip()
    return text if re.fullmatch(r"[1-9][0-9]{0,20}", text) else None


def _tmap_coordinates(payload, kls_id):
    """Find the exact same KLS address and project its WGS84 point to EPSG:3857."""
    if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
        return None
    for feature in payload["features"]:
        if not isinstance(feature, dict):
            continue
        props = feature.get("properties")
        geometry = feature.get("geometry")
        if not isinstance(props, dict) or _kls_identifier(props.get("id")) != kls_id:
            continue
        if not isinstance(geometry, dict) or geometry.get("type") != "Point":
            continue
        coords = geometry.get("coordinates")
        if not isinstance(coords, list) or len(coords) != 2:
            continue
        lon, lat = coords
        if (isinstance(lon, bool) or isinstance(lat, bool)
            or not isinstance(lon, (int, float)) or not isinstance(lat, (int, float))
            or not (-180 <= lon <= 180 and -85.05112878 <= lat <= 85.05112878)):
            continue
        radius = 6378137.0
        return (radius * math.radians(lon),
                radius * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))
    return None


def _tmap_fiber_rates(payload):
    """Select the fastest explicitly AVAILABLE_FIBER product, in kbit/s."""
    if not isinstance(payload, dict) or not isinstance(payload.get("products"), list):
        return None
    candidates = []
    for product in payload["products"]:
        if (not isinstance(product, dict)
            or product.get("type") != "AVAILABLE_FIBER"
            or product.get("displayStatus") != "AVAILABLE"
            or product.get("hybrid") is True):
            continue
        speed = product.get("speed")
        if not isinstance(speed, dict):
            continue
        down = speed.get("download")
        up = speed.get("upload")
        download = _optional_number(down.get("fixedline")) if isinstance(down, dict) else None
        upload = _optional_number(up.get("fixedline")) if isinstance(up, dict) else None
        if download is not None and download > 0:
            candidates.append((download, upload if upload is not None and upload > 0 else None))
    return max(candidates, key=lambda pair: (pair[0], pair[1] or -1), default=None)


def _merge_tmap(availability, rates):
    """An explicit T-Map fiber offer can supplement the legacy availability."""
    if rates is None:
        return replace(availability, tmap_status="no_available_fiber")
    download, upload = rates
    # Keep both directions from the same source when switching to a faster tariff.
    # A missing upload must not acquire an unrelated slower tariff's upload speed.
    old = (availability.fiber_downstream or -1, availability.fiber_upstream or -1)
    new = (download, upload or -1)
    if new >= old:
        return replace(availability, fiber_offered=True, fiber_downstream=download,
                       fiber_upstream=upload, fiber_source="tmap", tmap_status="ok",
                       tmap_fiber_available=True)
    return replace(availability, fiber_offered=True, tmap_status="ok",
                   tmap_fiber_available=True)


def _tmap_regio_offer(payload):
    """Read an explicitly available, named Regio fixed-line product."""
    if not isinstance(payload, dict) or not isinstance(payload.get("products"), list):
        return None
    candidates = []
    for product in payload["products"]:
        if (not isinstance(product, dict)
            or product.get("type") != "AVAILABLE_COPPER"
            or product.get("displayStatus") != "AVAILABLE"
            or product.get("hybrid") is True
            or not _regio_name(product.get("name"))):
            continue
        speed = product.get("speed")
        if not isinstance(speed, dict):
            continue
        down, up = speed.get("download"), speed.get("upload")
        download = _optional_number(down.get("fixedline")) if isinstance(down, dict) else None
        upload = _optional_number(up.get("fixedline")) if isinstance(up, dict) else None
        if download is not None and download > 0:
            candidates.append((download, upload if upload is not None and upload > 0 else None,
                               _safe_label(product.get("name"))))
    return max(candidates, key=lambda pair: (pair[0], pair[1] or -1), default=None)


def _merge_tmap_regio(availability, offer):
    """Use a faster T-Map Regio offer; preserve ACE tariff/carrier on equal rates."""
    if offer is None:
        return availability
    download, upload, name = offer
    old = (availability.regio_downstream or -1, availability.regio_upstream or -1)
    new = (download, upload or -1)
    updates = {
        "regio_offered": True, "tmap_regio_available": True,
        "tmap_status": "regio_ok" if availability.tmap_status == "no_available_fiber" else availability.tmap_status,
    }
    if new > old or (new == old and availability.regio_tariff is None):
        updates.update(regio_downstream=download, regio_upstream=upload,
                       regio_tariff=name, regio_carrier=None, regio_source="tmap")
    return replace(availability, **updates)


async def _async_enrich_tmap(session, address, kls_id, availability):
    """Supplement ACE with the public T-Map address and tariff lookup."""
    if kls_id is None:
        return replace(availability, tmap_status="no_kls_id")
    try:
        # The input address is sent only to another public Telekom service.
        # The ACE KLS ID must match exactly; no approximate geocoding fallback.
        query = f"{address.street} {address.house_number}{address.house_number_suffix}, {address.postcode} {address.city}"
        if address.district:
            query += f" {address.district}"
        async with session.get(TMAP_BASE + "search/", params={"type": "address", "q": query},
                               timeout=TMAP_TIMEOUT, allow_redirects=False) as response:
            if response.status != 200:
                return replace(availability, tmap_status=f"search_http_{response.status}")
            coordinates = _tmap_coordinates(await response.json(content_type=None), kls_id)
        if coordinates is None:
            return replace(availability, tmap_status="no_exact_address")
        x, y = coordinates
        availability = replace(availability, map_coordinates=(math.degrees(2 * math.atan(math.exp(y / 6378137.0)) - math.pi / 2), math.degrees(x / 6378137.0)))
        async with session.get(TMAP_BASE + "hpac/", params={"klsId": kls_id, "x": x, "y": y},
                               timeout=TMAP_TIMEOUT, allow_redirects=False) as response:
            if response.status != 200:
                return replace(availability, tmap_status=f"products_http_{response.status}")
            payload = await response.json(content_type=None)
        if not isinstance(payload, dict) or not isinstance(payload.get("products"), list):
            return replace(availability, tmap_status="invalid_products_response")
        availability = _merge_tmap(availability, _tmap_fiber_rates(payload))
        availability = _merge_tmap_regio(availability, _tmap_regio_offer(payload))
        return replace(availability, tariffs=_combine_tariffs(availability.tariffs, _tmap_tariffs(payload)),
                       tariff_list_reported=True)
    except (aiohttp.ClientError, TimeoutError, ValueError, UnicodeError):
        # The supplementary check must not break existing DSL/fiber readings.
        return replace(availability, tmap_status="request_failed")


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
            "User-Agent": "HomeAssistant-TelekomFestnetz/0.5",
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
            availability = parse_availability(payload)
            return await _async_enrich_tmap(session, address, _kls_identifier(payload.get("klsid")), availability)
    except (aiohttp.ClientError, TimeoutError, ValueError, UnicodeError) as err:
        raise TelekomError(f"Request failed ({type(err).__name__})") from None
