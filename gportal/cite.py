"""Official-style JAXA / G-Portal attribution helpers."""

from __future__ import annotations

from datetime import datetime, timezone

# Manual §1.1 points to Terms of Use + JAXA site policy.
# Re-check https://gportal.jaxa.jp and http://www.jaxa.jp/policy_j.html before publication.

CREDIT_SHORT = (
    "Data provided by the Japan Aerospace Exploration Agency (JAXA) G-Portal. Data © JAXA."
)

CREDIT_FULL = (
    "This study used Earth observation products distributed by the Japan Aerospace "
    "Exploration Agency (JAXA) G-Portal (https://gportal.jaxa.jp/). Data © JAXA. "
    "Use is subject to the G-Portal Terms of Use and the JAXA site policy "
    "(http://www.jaxa.jp/policy_j.html). Please cite the specific satellite/sensor "
    "product and G-Portal as the distribution source."
)

SUPPORT_EMAIL = "z-gportal-support@ml.jaxa.jp"


def credit_text(style: str = "full") -> str:
    style = (style or "full").lower()
    if style in ("short", "brief"):
        return CREDIT_SHORT
    return CREDIT_FULL


def attribution_block(
    *,
    dataset_id: str | None = None,
    product: str | None = None,
    platform: str | None = None,
    sensor: str | None = None,
    style: str = "full",
) -> str:
    """Build a citation block for README / NetCDF global attrs / CSV sidecar."""
    lines = [credit_text(style)]
    details: list[str] = []
    if platform:
        details.append(f"platform={platform}")
    if sensor:
        details.append(f"sensor={sensor}")
    if product:
        details.append(f"product={product}")
    if dataset_id:
        details.append(f"datasetId={dataset_id}")
    if details:
        lines.append("Product: " + "; ".join(details))
    lines.append(
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} UTC"
    )
    lines.append(f"Support: {SUPPORT_EMAIL}")
    return "\n".join(lines)
