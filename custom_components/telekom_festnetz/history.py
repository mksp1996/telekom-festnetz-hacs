"""Compact, address-scoped history of confirmed provider observations."""
from dataclasses import dataclass, field

LIMIT = 25
FIELDS = ("technology", "download", "upload", "fiber_status", "fiber_availability")


def snapshot(data):
    return {
        "checked_at": data.checked_at.isoformat(),
        "tmap_status": data.tmap_status,
        "technology": data.preferred_technology,
        "download": data.preferred_mbps("downstream"),
        "upload": data.preferred_mbps("upstream"),
        "fiber_status": data.fiber_status,
        "fiber_availability": data.fiber_availability_status,
    }


@dataclass
class ChangeHistory:
    address_id: str | None
    latest: dict | None = None
    changes: list = field(default_factory=list)

    @classmethod
    def load(cls, address_id, saved):
        if not isinstance(saved, dict) or saved.get("address_id") != address_id:
            return cls(address_id)
        latest = saved.get("latest")
        changes = saved.get("changes")
        return cls(address_id, latest if isinstance(latest, dict) else None,
                   [item for item in changes if isinstance(item, dict)][:LIMIT] if isinstance(changes, list) else [])

    def dump(self):
        return {"address_id": self.address_id, "latest": self.latest, "changes": self.changes}

    def observe(self, data):
        """Return significant changes and improvement reasons; never infer unknown."""
        current = snapshot(data)
        old = self.latest
        if old is None:
            self.latest = current
            return False, []
        changed = {}
        for key in FIELDS:
            before, after = old.get(key), current.get(key)
            if before != after:
                changed[key] = {"from": before, "to": after}
        if not changed:
            self.latest = current
            return False, []
        reasons = []
        if old.get("fiber_availability") in ("planned", "pre_marketing", "no_offer") and current["fiber_availability"] in ("offer_reported", "available_reported"):
            reasons.append("Glasfaser-Angebot neu gemeldet")
        elif old.get("fiber_availability") == "offer_reported" and current["fiber_availability"] == "available_reported":
            reasons.append("Glasfaser laut T-Map verfügbar")
        for key, label in (("download", "Download"), ("upload", "Upload")):
            before, after = old.get(key), current[key]
            if isinstance(before, (int, float)) and isinstance(after, (int, float)) and after > before:
                reasons.append(f"{label}: {before:g} → {after:g} Mbit/s")
        self.latest = current
        self.changes = [{"checked_at": current["checked_at"], "changes": changed}, *self.changes][:LIMIT]
        return True, reasons
