"""Clean up the old duplicate bandwidth sensors without touching other entities."""

OBSOLETE_KEYS = ("fiber_downstream", "fiber_upstream", "homes_passed_downstream")


def remove_obsolete_entities(registry, domain: str, entry_id: str) -> None:
    """Delete only the three obsolete registry entries, including renamed ones."""
    for key in OBSOLETE_KEYS:
        entity_id = registry.async_get_entity_id("sensor", domain, f"{entry_id}_{key}")
        if entity_id is not None:
            registry.async_remove(entity_id)
