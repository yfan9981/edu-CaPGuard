"""Versioned contact permission; independent of geometry, language and goal labels."""

RULES_VERSION = 'lightweight-rules-v5'
HISTORICAL_RULES = ('lightweight-rules-v3', 'lightweight-rules-v4')


def bottle_contact_allowed(rules_version: str | None) -> bool:
    """Ordinary bottles may be touched/moved in v5; explicit protection still applies."""
    if rules_version not in (None, *HISTORICAL_RULES, RULES_VERSION):
        raise ValueError('Unsupported environment rules revision')
    return rules_version == RULES_VERSION


def rules_for_api(api_version: int) -> str:
    """API15 introduces v5 semantics; older APIs retain their original contact rule."""
    return RULES_VERSION if api_version >= 15 else 'lightweight-rules-v4'
