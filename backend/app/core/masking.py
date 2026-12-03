"""Mask sensitive payment identifiers before returning to clients/LLM."""


def mask_upi_id(upi_id: str | None) -> str | None:
    if not upi_id:
        return None
    if "@" not in upi_id:
        return "***"
    local, _, domain = upi_id.partition("@")
    if len(local) <= 3:
        masked_local = local[0] + "***" if local else "***"
    else:
        masked_local = f"{local[:3]}***"
    return f"{masked_local}@{domain}"


def mask_reference(reference: str) -> str:
    if len(reference) <= 4:
        return "****"
    return f"{reference[:2]}****{reference[-2:]}"
