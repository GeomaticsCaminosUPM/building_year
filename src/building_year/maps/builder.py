"""Build the interactive folium map of building years and changes.

Produces a single self-contained HTML map with:

- A **single** GeoJSON overlay layer (not one copy per coloring mode: a
  city-scale building layer can be tens of megabytes, and duplicating its
  geometry for every mode would multiply that) carrying, per building,
  both the first-urbanization fill color and the last-change fill color as
  separate properties. Which one is actually painted on screen is switched
  client-side by a radio control (see :mod:`building_year.maps.controls`),
  the same way the year slider already recolors borders client-side
  without needing a second copy of the data.
- A background-map dropdown (Google Hybrid, Google Satellite, Esri World
  Imagery, CartoDB Positron) and an opacity slider for the active
  background, appended into the same layer-control panel by
  :mod:`building_year.maps.controls`.
- A color legend for the active coloring mode (see
  :mod:`building_year.maps.legend`), always visible and updated whenever
  the color-mode radio buttons are switched.
- A year slider, also appended into the layer-control panel, whose
  leftmost position means "no year selected"; moving it to a given year
  colors the *border* of every building that has that year in its
  ``rs_changeYears`` list bright red, regardless of which fill-color mode
  is active.
- In "last change year" mode, a building with no detected change has no
  meaningful change year to color by; rather than paint it a flat "no
  data" grey, it falls back to its own first-urbanization color, so the
  map still shows roughly how old that building is. Only buildings with
  no first-urbanization estimate *either* fall through to the grey
  no-data color. If a dataset has no change data at all, the entire mode
  behaves this way and both its radio label and legend note the fallback.

To keep the output file size manageable for city-scale layers, geometries
are simplified with a small tolerance and coordinates are rounded to 6
decimal degrees (about 11 cm at the equator, far below both building
footprint accuracy and screen pixel size at any reasonable zoom) before
being serialized to GeoJSON.
"""

from __future__ import annotations

from typing import Literal

import folium
import geopandas as gpd
import numpy as np
import shapely

from building_year.logging_utils import get_logger
from building_year.maps.basemaps import BASEMAPS
from building_year.maps.colors import NO_DATA_COLOR, build_year_color_lookup, has_valid_years, year_to_hex_color
from building_year.maps.controls import build_control_script
from building_year.maps.legend import build_legend_html

logger = get_logger(__name__)

MapMode = Literal["first_urbanization", "changes", "both"]

#: Default neutral polygon border color when not highlighted as a change year.
DEFAULT_BORDER_COLOR = "#3b3b3b"

#: Coordinate precision (decimal degrees) kept in the exported GeoJSON.
#: 1e-6 degrees is roughly 11 cm at the equator.
_COORDINATE_GRID_SIZE = 1.0e-6

#: Simplification tolerance (decimal degrees) applied before export.
_SIMPLIFY_TOLERANCE_DEG = 1.0e-6


def _simplify_and_round_geometry(geometry):
    """Simplify a geometry slightly and snap it to a coarser coordinate grid.

    Args:
        geometry: A shapely geometry in EPSG:4326.

    Returns:
        A simplified geometry with coordinates snapped to
        :data:`_COORDINATE_GRID_SIZE`, which keeps GeoJSON output compact
        without visibly changing building outlines at map scale.
    """
    simplified = geometry.simplify(_SIMPLIFY_TOLERANCE_DEG, preserve_topology=True)
    return shapely.set_precision(simplified, grid_size=_COORDINATE_GRID_SIZE)


def _build_combined_layer(
    fmap: folium.Map,
    footprints: gpd.GeoDataFrame,
    mode: MapMode,
    first_urbanization_field: str,
    last_change_field: str,
    change_years_field: str,
) -> tuple[folium.GeoJson, float, float, float, float]:
    """Build the single GeoJSON overlay layer carrying all coloring modes.

    Args:
        fmap: The folium map to add the layer to.
        footprints: Building footprints in EPSG:4326.
        mode: Which coloring mode(s) to include properties for.
        first_urbanization_field: Column with the first-urbanization year.
        last_change_field: Column with the last-detected-change year.
        change_years_field: Column holding each building's list of change years.

    Returns:
        A tuple ``(layer, first_min, first_max, change_min, change_max,
        features_json, default_fill_field, change_used_fallback)`` with the
        created (initially empty) layer, each color scale's domain (0.0
        when a mode is not included), the full GeoJSON
        ``FeatureCollection`` as a JSON string, the property name used for
        the initial fill color, and whether the "last change year" mode
        had no real data and fell back to first-urbanization years. The
        layer is created empty rather than pre-loaded: see
        :func:`build_map` for why the data is fed in separately.
    """
    include_first = mode in ("first_urbanization", "both")
    include_change = mode in ("changes", "both")

    layer_gdf = gpd.GeoDataFrame(
        {"building_id": footprints["building_id"].to_numpy()},
        geometry=footprints.geometry.apply(_simplify_and_round_geometry).to_numpy(),
        crs="EPSG:4326",
    )

    # First-urbanization years/colors are computed whenever the column
    # exists, even if mode="changes" only: buildings with no detected
    # change fall back to their first-urbanization color in "last change
    # year" mode (see below), so that fallback needs these regardless of
    # whether the first-urbanization layer itself is being shown.
    first_urbanization_available = first_urbanization_field in footprints.columns
    first_min = first_max = 0.0
    first_years: list = [None] * len(footprints)
    first_colors: list[str] = [NO_DATA_COLOR] * len(footprints)
    if first_urbanization_available:
        first_years = footprints[first_urbanization_field].tolist()
        first_colors, first_min, first_max = build_year_color_lookup(first_years)
    if include_first:
        layer_gdf["fill_color_first_urbanization"] = first_colors
        layer_gdf["first_urbanization_year"] = first_years

    change_min = change_max = 0.0
    change_used_fallback = False
    if include_change:
        change_years = footprints[last_change_field].tolist() if last_change_field in footprints.columns else [None] * len(footprints)
        if has_valid_years(change_years):
            _, change_min, change_max = build_year_color_lookup(change_years)
        elif first_urbanization_available:
            # No last-change-year data at all (e.g. the pipeline was run
            # with assign="first_urbanization" only): the whole mode
            # becomes a first-urbanization view, domain included, rather
            # than an all-grey "no data" map.
            change_min, change_max = first_min, first_max
            change_used_fallback = True

        # Per building: color by its own change year when it has one;
        # otherwise (no detected change, or change data entirely absent)
        # fall back to its first-urbanization color, so "no change" does
        # not default to a meaningless grey when we already know roughly
        # how old the building is.
        change_colors = []
        for i, year in enumerate(change_years):
            if year is not None and not (isinstance(year, float) and np.isnan(year)):
                change_colors.append(year_to_hex_color(year, change_min, change_max))
            else:
                change_colors.append(first_colors[i])
        layer_gdf["fill_color_change"] = change_colors
        layer_gdf["last_change_year"] = change_years

    change_years_series = footprints[change_years_field] if change_years_field in footprints.columns else None
    layer_gdf["rs_changeYears"] = [
        [int(y) for y in raw] if isinstance((raw := change_years_series.iloc[i]) if change_years_series is not None else None, (list, tuple)) else []
        for i in range(len(footprints))
    ]
    # border_color is a fixed constant for every building (only the change-year
    # slider overrides it, to red, client-side) so it is baked into the style
    # function and the control script instead of being stored per-feature,
    # which would otherwise repeat the same string on all ~90k+ buildings.

    default_fill_field = "fill_color_first_urbanization" if include_first else "fill_color_change"
    features_json = layer_gdf.to_json()
    # The layer starts EMPTY and is populated in small chunks by JavaScript
    # after the page loads (see build_map / controls.build_control_script).
    # Handing the full FeatureCollection to folium.GeoJson directly bakes it
    # into a single synchronous `.addData(...)` call executed while the page
    # is still parsing; for tens of thousands of buildings that one call can
    # block the browser's main thread for a minute or more, during which the
    # whole tab looks frozen/blank. Loading in chunks via setTimeout keeps
    # the page responsive and shows buildings appearing progressively.
    #
    # No tooltip= / highlight_function= here either: folium binds those with
    # one mouseover/mouseout/tooltip listener PER FEATURE (inside its
    # internal onEachFeature), which is fine for hundreds of polygons but
    # adds further per-feature setup cost at city scale. A single delegated
    # click handler (added in controls.py, bound once on the layer group)
    # provides the same "click a building to see its info" interactivity in
    # O(1) setup cost instead of O(n).
    # No style_function= here: folium evaluates style_function in Python
    # once per feature at render time and bakes the results into a JS
    # switch statement keyed by feature id. With zero features present at
    # construction time (they arrive later via chunked addData()), that
    # switch has no cases and every feature silently falls through to
    # Leaflet's default style. The real per-feature style function is
    # installed directly as `buildingLayer.options.style` in
    # controls.build_control_script instead, which Leaflet consults for
    # every feature regardless of when it was added.
    layer = folium.GeoJson(
        {"type": "FeatureCollection", "features": []},
        name="buildings",
    )
    layer.add_to(fmap)
    if change_used_fallback:
        logger.info(
            "No valid values in '%s'; 'last change year' coloring falls back to '%s'",
            last_change_field,
            first_urbanization_field,
        )
    logger.info(
        "Added combined building layer (mode=%s), first-urbanization scale %.0f-%.0f, change scale %.0f-%.0f",
        mode,
        first_min,
        first_max,
        change_min,
        change_max,
    )
    return layer, first_min, first_max, change_min, change_max, features_json, default_fill_field, change_used_fallback


def build_map(
    footprints: gpd.GeoDataFrame,
    mode: MapMode = "both",
    first_urbanization_field: str = "rs_firstConstructionYear",
    last_change_field: str = "rs_changeYear",
    change_years_field: str = "rs_changeYears",
    default_basemap_key: str = "google_hybrid",
    zoom_start: int = 16,
) -> folium.Map:
    """Build the interactive building-year folium map.

    Args:
        footprints: Building footprints in EPSG:4326 with a
            ``building_id`` column and the year columns referenced by
            ``first_urbanization_field``/``last_change_field``/
            ``change_years_field``.
        mode: Which coloring mode(s) to include: ``"first_urbanization"``,
            ``"changes"`` or ``"both"``.
        first_urbanization_field: Column with the first-urbanization year
            used for the first coloring mode.
        last_change_field: Column with the last-detected-change year used
            for the second coloring mode.
        change_years_field: Column holding a list of years in which change
            was detected for each building; drives the red-border slider.
        default_basemap_key: Key from
            :data:`building_year.maps.basemaps.BASEMAPS` shown initially.
        zoom_start: Initial zoom level before ``fit_bounds`` adjusts it.

    Returns:
        A ready-to-save :class:`folium.Map`.
    """
    if footprints.crs is None or str(footprints.crs) != "EPSG:4326":
        footprints = footprints.to_crs("EPSG:4326")

    bounds = footprints.total_bounds  # minx, miny, maxx, maxy
    center = [(bounds[1] + bounds[3]) / 2.0, (bounds[0] + bounds[2]) / 2.0]

    # prefer_canvas draws polygons on a single HTML canvas instead of one SVG
    # DOM node per building; at city scale (tens of thousands of polygons)
    # the default SVG renderer can block the browser's main thread for
    # minutes while it builds one <path> element per feature.
    fmap = folium.Map(location=center, zoom_start=zoom_start, tiles=None, control_scale=True, prefer_canvas=True)

    tile_layers = []
    default_index = 0
    for i, basemap in enumerate(BASEMAPS):
        if basemap.key == default_basemap_key:
            default_index = i
        tile_layer = folium.TileLayer(
            tiles=basemap.tile_url,
            attr=basemap.attribution,
            name=basemap.label,
            overlay=False,
            control=False,
            show=(basemap.key == default_basemap_key),
            max_zoom=basemap.max_zoom,
        )
        tile_layer.add_to(fmap)
        tile_layers.append(tile_layer)

    building_layer, first_min, first_max, change_min, change_max, features_json, default_fill_field, change_used_fallback = _build_combined_layer(
        fmap, footprints, mode, first_urbanization_field, last_change_field, change_years_field
    )

    # Embed the building data as an inert JSON blob (not a JS statement), so
    # parsing this multi-megabyte payload never blocks script execution; the
    # control script below reads and feeds it into `building_layer` in small
    # chunks once the page is interactive. See _build_combined_layer's
    # docstring for why this is not simply passed to folium.GeoJson().
    data_element_id = f"building-features-{building_layer.get_name()}"
    data_script = f'<script type="application/json" id="{data_element_id}">{features_json}</script>'
    fmap.get_root().html.add_child(folium.Element(data_script))

    folium.LayerControl(collapsed=False).add_to(fmap)

    color_modes = _color_mode_options(mode, change_used_fallback)
    legend_domains = _legend_domains(mode, first_min, first_max, change_min, change_max)
    initial_title, initial_min, initial_max = legend_domains[0]
    fmap.get_root().html.add_child(folium.Element(build_legend_html(initial_title, initial_min, initial_max)))

    all_change_years: set[int] = set()
    if change_years_field in footprints.columns:
        for raw in footprints[change_years_field]:
            if isinstance(raw, (list, tuple)):
                all_change_years.update(int(y) for y in raw)
    year_options: list[int | None] = [None] + sorted(all_change_years)

    script = build_control_script(
        map_var_name=fmap.get_name(),
        tile_layer_var_names=[layer.get_name() for layer in tile_layers],
        tile_layer_labels=[basemap.label for basemap in BASEMAPS],
        default_basemap_index=default_index,
        geojson_layer_var_names=[building_layer.get_name()],
        year_options=year_options,
        color_modes=color_modes,
        legend_domains=legend_domains,
        building_layer_var_name=building_layer.get_name(),
        popup_fields=_popup_fields(mode),
        building_data_element_id=data_element_id,
        default_fill_field=default_fill_field,
        default_border_color=DEFAULT_BORDER_COLOR,
    )
    fmap.get_root().html.add_child(folium.Element(script))

    fmap.fit_bounds([[bounds[1], bounds[0]], [bounds[3], bounds[2]]])
    return fmap


def _color_mode_options(mode: MapMode, change_used_fallback: bool = False) -> list[tuple[str, str]]:
    """Build the (label, feature-property-name) pairs for the color-mode radio.

    Args:
        mode: Which coloring mode(s) are available.
        change_used_fallback: Whether the "last change year" mode has no
            real change data and is showing first-urbanization years
            instead (see :func:`_build_combined_layer`); reflected in the
            radio button's label so it is not mistaken for real change data.

    Returns:
        A list of ``(label, fill_color_property)`` tuples.
    """
    options = []
    if mode in ("first_urbanization", "both"):
        options.append(("Color by: first urbanization year", "fill_color_first_urbanization"))
    if mode in ("changes", "both"):
        label = "Color by: last change year"
        if change_used_fallback:
            label += " (no change data — showing first urbanization year)"
        options.append((label, "fill_color_change"))
    return options


def _legend_domains(
    mode: MapMode,
    first_min: float,
    first_max: float,
    change_min: float,
    change_max: float,
) -> list[tuple[str, float, float]]:
    """Build the (title, min, max) legend entries matching each color mode.

    Args:
        mode: Which coloring mode(s) are available.
        first_min: Minimum year of the first-urbanization color scale.
        first_max: Maximum year of the first-urbanization color scale.
        change_min: Minimum year of the last-change color scale (already
            resolved to the first-urbanization domain by
            :func:`_build_combined_layer` when there is no real change data).
        change_max: Maximum year of the last-change color scale.

    Returns:
        A list of ``(title, min_year, max_year)`` tuples in the same order
        as :func:`_color_mode_options`, so the two can be zipped together
        client-side.
    """
    domains = []
    if mode in ("first_urbanization", "both"):
        domains.append(("First urbanization year", first_min, first_max))
    if mode in ("changes", "both"):
        domains.append(("Last change year", change_min, change_max))
    return domains


def _popup_fields(mode: MapMode) -> list[tuple[str, str]]:
    """Build the (label, feature-property-name) pairs shown in the click popup.

    Args:
        mode: Which coloring mode(s) are available.

    Returns:
        A list of ``(label, property_name)`` tuples.
    """
    fields = [("Building ID", "building_id")]
    if mode in ("first_urbanization", "both"):
        fields.append(("First urbanization year", "first_urbanization_year"))
    if mode in ("changes", "both"):
        fields.append(("Last change year", "last_change_year"))
        fields.append(("Change years", "rs_changeYears"))
    return fields
