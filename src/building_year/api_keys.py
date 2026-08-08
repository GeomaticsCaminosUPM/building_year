"""Loading of optional third-party API keys from a local ``api_keys.json``.

None of this package's data sources strictly require an API key: WSF
Evolution and GHSL are downloaded from open DLR/JRC servers, and the
Microsoft Planetary Computer STAC catalog (used for Landsat/Sentinel-2) is
publicly readable without authentication. However, unauthenticated
Planetary Computer requests share a low, IP-based rate limit that is easy
to hit when searching/compositing many years of imagery (as the San Jose
example does); registering for a free subscription key raises that limit
substantially.

This module looks for a file named ``api_keys.json`` at the repository
root (next to ``pyproject.toml``) with the shape::

    {"planetary_computer": "your-subscription-key"}

and, if present, wires the key into the ``planetary_computer`` SDK. The
file is optional and gitignored; see ``API_KEYS.md`` for where to obtain
each key. Missing or malformed files are treated as "no key configured"
rather than an error, since every key in this package is an optional
rate-limit upgrade, never a hard requirement.
"""

from __future__ import annotations

import json
from pathlib import Path

from building_year.logging_utils import get_logger

logger = get_logger(__name__)

API_KEYS_FILENAME = "api_keys.json"


def _find_api_keys_file() -> Path | None:
    """Search upward from this file for a repository-root ``api_keys.json``.

    Returns:
        The path to ``api_keys.json`` if found, else ``None``.
    """
    for parent in Path(__file__).resolve().parents:
        candidate = parent / API_KEYS_FILENAME
        if candidate.exists():
            return candidate
    return None


def load_api_keys() -> dict[str, str]:
    """Load the optional API key mapping from ``api_keys.json``.

    Returns:
        A mapping of service name to key, or an empty dict if no file is
        present or it could not be parsed.
    """
    path = _find_api_keys_file()
    if path is None:
        return {}
    try:
        with open(path) as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("api_keys.json must contain a JSON object")
        return {str(k): str(v) for k, v in data.items() if v}
    except Exception as exc:
        logger.warning("Could not read %s: %s", path, exc)
        return {}


def configure_planetary_computer_key() -> bool:
    """Apply a Planetary Computer subscription key, if one is configured.

    Returns:
        ``True`` if a key was found and applied, ``False`` otherwise (the
        Planetary Computer STAC API remains usable, just at the lower
        unauthenticated rate limit).
    """
    key = load_api_keys().get("planetary_computer")
    if not key:
        return False
    import planetary_computer

    planetary_computer.set_subscription_key(key)
    logger.info("Configured Planetary Computer subscription key from api_keys.json")
    return True
