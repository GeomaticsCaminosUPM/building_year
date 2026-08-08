"""Year-to-color mapping used to fill building polygons on the map.

Years are mapped to hex colors using matplotlib's ``viridis`` perceptually
uniform colormap, linearly scaled between the minimum and maximum year
present in the data (older buildings appear dark purple, newer ones
yellow). Buildings with a missing/null year (e.g. no valid WSF/GHSL
detection, or no detected change) are rendered in a fixed neutral grey so
missing data is visually distinguishable from any real year.

Returned colors are plain hex strings (``"#rrggbb"``) so they can be
embedded directly into GeoJSON feature properties and read by the
client-side JavaScript styling function without any further computation.
"""

from __future__ import annotations

import base64
from io import BytesIO

import matplotlib
import matplotlib.image
import numpy as np

#: Color used for buildings with no valid year value.
NO_DATA_COLOR = "#999999"

#: Colormap used for the year gradient.
_COLORMAP_NAME = "viridis"


def year_to_hex_color(year: float | int | None, min_year: float, max_year: float) -> str:
    """Convert a single year to a hex color on the shared year gradient.

    Args:
        year: Year value, or ``None``/``NaN`` for missing data.
        min_year: Minimum year of the color scale domain.
        max_year: Maximum year of the color scale domain.

    Returns:
        A ``"#rrggbb"`` hex color string.
    """
    if year is None or (isinstance(year, float) and np.isnan(year)):
        return NO_DATA_COLOR

    span = max(max_year - min_year, 1)
    fraction = float(np.clip((year - min_year) / span, 0.0, 1.0))
    colormap = matplotlib.colormaps[_COLORMAP_NAME]
    return matplotlib.colors.to_hex(colormap(fraction))


def build_year_color_lookup(
    years: list[float | int | None],
) -> tuple[list[str], float, float]:
    """Build hex colors for a list of years sharing one color scale.

    Args:
        years: Sequence of year values (``None``/``NaN`` allowed).

    Returns:
        A tuple ``(colors, min_year, max_year)`` where ``colors`` has the
        same length and order as ``years``.
    """
    valid_years = [y for y in years if y is not None and not (isinstance(y, float) and np.isnan(y))]
    if not valid_years:
        return [NO_DATA_COLOR for _ in years], 0.0, 1.0

    min_year, max_year = float(min(valid_years)), float(max(valid_years))
    colors = [year_to_hex_color(y, min_year, max_year) for y in years]
    return colors, min_year, max_year


def has_valid_years(years: list[float | int | None]) -> bool:
    """Check whether a list of year values contains at least one real value.

    Args:
        years: Sequence of year values (``None``/``NaN`` allowed).

    Returns:
        ``True`` if at least one entry is a real, non-NaN year.
    """
    return any(y is not None and not (isinstance(y, float) and np.isnan(y)) for y in years)


def viridis_gradient_data_uri(width: int = 256, height: int = 14) -> str:
    """Render the viridis colormap as a horizontal gradient PNG.

    The color stops of a colormap normalized to ``[0, 1]`` do not depend on
    the data domain it is applied to, so a single gradient image can be
    reused for every legend regardless of which year range (first
    urbanization vs. last change) is currently active; only the min/max
    text labels drawn next to it need to change.

    Args:
        width: Gradient image width in pixels.
        height: Gradient image height in pixels.

    Returns:
        A ``data:image/png;base64,...`` URI ready to use as an ``<img src>``.
    """
    colormap = matplotlib.colormaps[_COLORMAP_NAME]
    gradient = np.tile(np.linspace(0.0, 1.0, width), (height, 1))
    buffer = BytesIO()
    matplotlib.image.imsave(buffer, gradient, cmap=colormap, format="png")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"
