"""Always-visible color legend for the active building coloring mode.

Unlike the basemap/opacity/year controls in
:mod:`building_year.maps.controls` (which live inside the folium
layer-control panel), the legend is rendered as its own small fixed panel
in a map corner, matching the common cartographic convention of keeping a
color key visible at all times rather than tucked inside a collapsible
menu. It shows the shared viridis gradient (see
:func:`building_year.maps.colors.viridis_gradient_data_uri`) together with
the minimum/maximum year of whichever coloring mode is currently selected,
and a swatch for the "no data" color. The min/max labels and title are
updated in place by JavaScript (see
:func:`building_year.maps.controls.build_control_script`) whenever the
color-mode radio buttons are switched, rather than swapping in a different
image, since the gradient's colors do not depend on the data domain.
"""

from __future__ import annotations

from building_year.maps.colors import NO_DATA_COLOR, viridis_gradient_data_uri

#: DOM ids used by controls.py to update the legend when the mode changes.
LEGEND_TITLE_ID = "building-year-legend-title"
LEGEND_MIN_ID = "building-year-legend-min"
LEGEND_MAX_ID = "building-year-legend-max"


def build_legend_html(initial_title: str, initial_min: float, initial_max: float) -> str:
    """Build the static HTML for the legend panel.

    Args:
        initial_title: Label shown above the gradient for the initially
            active coloring mode (e.g. ``"First urbanization year"``).
        initial_min: Minimum year of the initially active color scale.
        initial_max: Maximum year of the initially active color scale.

    Returns:
        A ``<div>...</div>`` HTML string, positioned as a fixed overlay in
        the bottom-left corner of the map, ready to embed via a folium
        ``Element``.
    """
    gradient_uri = viridis_gradient_data_uri()
    return f"""
<div id="building-year-legend" style="
    position: fixed;
    bottom: 24px;
    left: 12px;
    z-index: 1000;
    background: white;
    padding: 8px 10px;
    border-radius: 4px;
    box-shadow: 0 1px 5px rgba(0,0,0,0.4);
    font-size: 12px;
    font-family: Arial, sans-serif;
    color: #222;
">
    <div id="{LEGEND_TITLE_ID}" style="font-weight: bold; margin-bottom: 4px;">{initial_title}</div>
    <img src="{gradient_uri}" style="display:block; width: 180px; height: 14px; border: 1px solid #999;">
    <div style="display:flex; justify-content: space-between; width: 180px;">
        <span id="{LEGEND_MIN_ID}">{initial_min:.0f}</span>
        <span id="{LEGEND_MAX_ID}">{initial_max:.0f}</span>
    </div>
    <div style="margin-top: 6px; display:flex; align-items:center;">
        <span style="display:inline-block; width:12px; height:12px; background:{NO_DATA_COLOR};
            border:1px solid #666; margin-right:6px;"></span>
        <span>No data</span>
    </div>
</div>
"""
