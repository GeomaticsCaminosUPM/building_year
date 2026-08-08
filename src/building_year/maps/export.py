"""Saving a folium map to disk.

Thin wrapper around :meth:`folium.Map.save` that ensures the destination
directory exists and logs the resulting file path/size, so pipeline runs
have a clear record of where the interactive map output was written.
"""

from __future__ import annotations

from pathlib import Path

import folium

from building_year.logging_utils import get_logger

logger = get_logger(__name__)


def save_map(fmap: folium.Map, output_path: str | Path) -> Path:
    """Save a folium map to a standalone HTML file.

    Args:
        fmap: The map produced by :func:`building_year.maps.builder.build_map`.
        output_path: Destination ``.html`` file path.

    Returns:
        The resolved output path.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fmap.save(str(output_path))
    size_kb = output_path.stat().st_size / 1024.0
    logger.info("Saved interactive map to %s (%.1f KB)", output_path, size_kb)
    return output_path
