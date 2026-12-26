"""Minimal order attachment service used by the proof-by-failure walkthrough."""


def normalize_attachments(record: dict) -> list[str]:
    """Return attachment list for an order record (legacy records store a single string)."""
    raw = record.get("attachment")
    if not raw:
        return []
    return [raw]


def save_order(order_id: str, attachment: str) -> dict:
    return {"order_id": order_id, "attachment": attachment}
