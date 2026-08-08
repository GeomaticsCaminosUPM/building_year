"""Custom Leaflet controls injected into the folium layer-control panel.

folium/Leaflet's built-in ``L.Control.Layers`` widget only supports radio
buttons (base layers) and checkboxes (overlays); it has no native slider or
dropdown widgets. To satisfy the requirement that the *same* layer-control
panel expose a background-map dropdown, a background-opacity slider and a
year slider, this module generates a small vanilla-JavaScript snippet that
runs once the map has finished rendering, locates the
``.leaflet-control-layers`` DOM element folium already created, and appends
extra HTML controls to it, wiring their events directly to the Leaflet
layer objects (tile layers and building GeoJSON layers) created elsewhere
in the map.

No client-side framework is used; everything is plain DOM APIs so the
resulting HTML file is fully self-contained and works when opened directly
from disk.
"""

from __future__ import annotations

import json

from building_year.maps.legend import LEGEND_MAX_ID, LEGEND_MIN_ID, LEGEND_TITLE_ID

#: Must match building_year.maps.builder.DEFAULT_BORDER_COLOR.
_DEFAULT_BORDER_COLOR = "#3b3b3b"


def build_control_script(
    map_var_name: str,
    tile_layer_var_names: list[str],
    tile_layer_labels: list[str],
    default_basemap_index: int,
    geojson_layer_var_names: list[str],
    year_options: list[int | None],
    color_modes: list[tuple[str, str]] | None = None,
    legend_domains: list[tuple[str, float, float]] | None = None,
    building_layer_var_name: str | None = None,
    popup_fields: list[tuple[str, str]] | None = None,
    building_data_element_id: str | None = None,
    chunk_size: int = 2000,
    default_fill_field: str | None = None,
    default_border_color: str = _DEFAULT_BORDER_COLOR,
) -> str:
    """Build the JavaScript snippet implementing the extra map controls.

    Args:
        map_var_name: JS variable name of the folium ``Map`` object
            (``fmap.get_name()``).
        tile_layer_var_names: JS variable names of each basemap
            ``TileLayer``, in dropdown order.
        tile_layer_labels: Human-readable labels matching
            ``tile_layer_var_names``.
        default_basemap_index: Index of the basemap initially shown.
        geojson_layer_var_names: JS variable names of the building
            GeoJSON overlay layers whose polygon borders the year slider
            should recolor.
        year_options: Slider positions from left to right; position 0 is
            always ``None`` ("no year selected").
        color_modes: ``(label, fill_color_property_name)`` pairs rendered
            as radio buttons that switch the single building layer's fill
            color between feature properties client-side, avoiding a
            separate GeoJSON layer (and its full geometry copy) per mode.
            If there is only one mode, no radio buttons are rendered.
        legend_domains: ``(title, min_year, max_year)`` entries in the same
            order as ``color_modes``, used to update the always-visible
            legend (see :mod:`building_year.maps.legend`) whenever the
            color-mode radio selection changes.
        building_layer_var_name: JS variable name of the single combined
            building ``GeoJson`` layer whose fill color the radio buttons
            control. Required when ``color_modes`` has more than one entry.
        popup_fields: ``(label, property_name)`` pairs shown in a popup
            when a building is clicked. Bound as a single delegated click
            listener on the layer group rather than one popup per feature,
            which would otherwise be prohibitively slow to set up at city
            scale (tens of thousands of buildings).
        building_data_element_id: DOM id of the ``<script
            type="application/json">`` element holding the full building
            ``FeatureCollection``. When given, the data is parsed and fed
            into ``building_layer`` in chunks of ``chunk_size`` features via
            ``setTimeout``, instead of being loaded all at once, so the
            browser's main thread is never blocked long enough to make the
            page look frozen/blank.
        chunk_size: Number of features added to the map per animation
            frame while streaming the building data in.
        default_fill_field: Feature property name used to color buildings
            initially (before any color-mode radio is touched). Installed
            as ``building_layer.options.style`` directly in JavaScript,
            bypassing folium's own ``style_function`` mechanism, which
            cannot style features that do not exist yet at Python render
            time (see :func:`building_year.maps.builder._build_combined_layer`).
        default_border_color: Polygon border color used whenever a
            building is not highlighted by the change-year slider.

    Returns:
        A ``<script>...</script>`` HTML string ready to be embedded in the
        map via a folium ``Element``.
    """
    tile_vars_js = "[" + ",".join(tile_layer_var_names) + "]"
    tile_labels_js = json.dumps(tile_layer_labels)
    geojson_vars_js = "[" + ",".join(geojson_layer_var_names) + "]"
    year_options_js = json.dumps(year_options)
    color_modes = color_modes or []
    color_modes_js = json.dumps(color_modes)
    legend_domains_js = json.dumps(legend_domains or [])
    legend_title_id_js = json.dumps(LEGEND_TITLE_ID)
    legend_min_id_js = json.dumps(LEGEND_MIN_ID)
    legend_max_id_js = json.dumps(LEGEND_MAX_ID)
    building_layer_js = building_layer_var_name or "null"
    popup_fields_js = json.dumps(popup_fields or [])
    building_data_element_id_js = json.dumps(building_data_element_id)
    default_fill_field_js = json.dumps(default_fill_field)
    default_border_color_js = json.dumps(default_border_color)

    return f"""
<script>
(function() {{
    function initBuildingYearControls() {{
        var map = {map_var_name};
        var tileLayers = {tile_vars_js};
        var tileLabels = {tile_labels_js};
        var activeIndex = {default_basemap_index};
        var geojsonLayers = {geojson_vars_js};
        var yearOptions = {year_options_js};
        var colorModes = {color_modes_js};
        var legendDomains = {legend_domains_js};
        var buildingLayer = {building_layer_js};
        var popupFields = {popup_fields_js};

        function applyLegend(index) {{
            var domain = legendDomains[index];
            if (!domain) {{ return; }}
            var titleEl = document.getElementById({legend_title_id_js});
            var minEl = document.getElementById({legend_min_id_js});
            var maxEl = document.getElementById({legend_max_id_js});
            if (titleEl) {{ titleEl.textContent = domain[0]; }}
            if (minEl) {{ minEl.textContent = Math.round(domain[1]); }}
            if (maxEl) {{ maxEl.textContent = Math.round(domain[2]); }}
        }}

        if (buildingLayer && popupFields.length > 0) {{
            buildingLayer.on('click', function(e) {{
                var props = (e.layer.feature && e.layer.feature.properties) || {{}};
                var rows = popupFields.map(function(pair) {{
                    var label = pair[0];
                    var value = props[pair[1]];
                    if (Array.isArray(value)) {{ value = value.length ? value.join(', ') : '(none)'; }}
                    if (value === null || value === undefined || value === '') {{ value = 'n/a'; }}
                    return '<b>' + label + ':</b> ' + value;
                }});
                L.popup()
                    .setLatLng(e.latlng)
                    .setContent(rows.join('<br>'))
                    .openOn(map);
            }});
        }}

        tileLayers.forEach(function(layer, i) {{
            if (i !== activeIndex && map.hasLayer(layer)) {{
                map.removeLayer(layer);
            }}
        }});

        var panel = document.querySelector('.leaflet-control-layers');
        if (!panel) {{ return; }}

        var section = document.createElement('div');
        section.style.padding = '6px 10px';
        section.style.borderTop = '1px solid #bbb';
        section.style.fontSize = '12px';

        var bmTitle = document.createElement('div');
        bmTitle.textContent = 'Background map';
        bmTitle.style.fontWeight = 'bold';
        section.appendChild(bmTitle);

        var select = document.createElement('select');
        select.style.width = '100%';
        select.style.marginBottom = '6px';
        tileLabels.forEach(function(label, i) {{
            var opt = document.createElement('option');
            opt.value = i;
            opt.textContent = label;
            if (i === activeIndex) {{ opt.selected = true; }}
            select.appendChild(opt);
        }});
        select.addEventListener('change', function() {{
            var newIndex = parseInt(this.value, 10);
            if (map.hasLayer(tileLayers[activeIndex])) {{
                map.removeLayer(tileLayers[activeIndex]);
            }}
            tileLayers[newIndex].addTo(map);
            tileLayers[newIndex].setOpacity(parseFloat(opacitySlider.value));
            activeIndex = newIndex;
        }});
        section.appendChild(select);

        var opTitle = document.createElement('div');
        opTitle.textContent = 'Background opacity';
        section.appendChild(opTitle);
        var opacitySlider = document.createElement('input');
        opacitySlider.type = 'range';
        opacitySlider.min = '0';
        opacitySlider.max = '1';
        opacitySlider.step = '0.05';
        opacitySlider.value = '1';
        opacitySlider.style.width = '100%';
        opacitySlider.addEventListener('input', function() {{
            tileLayers[activeIndex].setOpacity(parseFloat(this.value));
        }});
        section.appendChild(opacitySlider);

        if (colorModes.length > 1 && buildingLayer) {{
            var colorTitle = document.createElement('div');
            colorTitle.textContent = 'Color buildings by';
            colorTitle.style.fontWeight = 'bold';
            colorTitle.style.marginTop = '6px';
            section.appendChild(colorTitle);

            colorModes.forEach(function(pair, i) {{
                var label = pair[0];
                var propertyName = pair[1];
                var wrapper = document.createElement('label');
                wrapper.style.display = 'block';
                var radio = document.createElement('input');
                radio.type = 'radio';
                radio.name = 'building-color-mode';
                radio.value = propertyName;
                if (i === 0) {{ radio.checked = true; }}
                radio.addEventListener('change', function() {{
                    activeFillField = propertyName;
                    buildingLayer.eachLayer(function(sub) {{
                        var props = (sub.feature && sub.feature.properties) || {{}};
                        sub.setStyle({{ fillColor: props[propertyName] }});
                    }});
                    applyLegend(i);
                }});
                wrapper.appendChild(radio);
                wrapper.appendChild(document.createTextNode(' ' + label));
                section.appendChild(wrapper);
            }});
        }}

        var yrTitle = document.createElement('div');
        yrTitle.textContent = 'Change year: ';
        yrTitle.style.marginTop = '6px';
        var yrValueSpan = document.createElement('span');
        yrValueSpan.textContent = 'None';
        yrValueSpan.style.fontWeight = 'bold';
        yrTitle.appendChild(yrValueSpan);
        section.appendChild(yrTitle);

        var yearSlider = document.createElement('input');
        yearSlider.type = 'range';
        yearSlider.min = '0';
        yearSlider.max = String(yearOptions.length - 1);
        yearSlider.step = '1';
        yearSlider.value = '0';
        yearSlider.style.width = '100%';

        function applyYearSelection(index) {{
            var year = yearOptions[index];
            yrValueSpan.textContent = (year === null) ? 'None' : String(year);
            geojsonLayers.forEach(function(geoLayer) {{
                geoLayer.eachLayer(function(sub) {{
                    var props = (sub.feature && sub.feature.properties) || {{}};
                    var changeYears = props.change_years || [];
                    var isChangeYear = (year !== null) && changeYears.indexOf(year) !== -1;
                    var baseColor = '{_DEFAULT_BORDER_COLOR}';
                    sub.setStyle({{
                        color: isChangeYear ? '#ff0000' : baseColor,
                        weight: isChangeYear ? 4 : 1.5,
                    }});
                }});
            }});
        }}
        yearSlider.addEventListener('input', function() {{
            applyYearSelection(parseInt(this.value, 10));
        }});
        section.appendChild(yearSlider);

        var buildingDataElementId = {building_data_element_id_js};
        var activeFillField = {default_fill_field_js};
        var defaultBorderColor = {default_border_color_js};
        if (buildingLayer && activeFillField) {{
            // Installed directly on the layer (not passed to L.geoJson at
            // construction) so it applies to every feature added later via
            // chunked addData(), not just ones present at creation time.
            // Reads the *variable* activeFillField (not a fixed value), so
            // switching the color-mode radio also affects features that
            // are still streaming in via the chunked loader below.
            buildingLayer.options.style = function(feature) {{
                var props = (feature && feature.properties) || {{}};
                return {{
                    fillColor: props[activeFillField] || '#999999',
                    color: defaultBorderColor,
                    weight: 1.5,
                    fillOpacity: 0.75,
                }};
            }};
        }}
        if (buildingLayer && buildingDataElementId) {{
            var progressLine = document.createElement('div');
            progressLine.style.marginTop = '6px';
            progressLine.textContent = 'Loading buildings...';
            section.appendChild(progressLine);

            var dataEl = document.getElementById(buildingDataElementId);
            if (dataEl) {{
                // Parsing this JSON blob is one synchronous call but is far
                // cheaper than Leaflet turning it into map layers, so it
                // does not need chunking itself.
                var allFeatures = JSON.parse(dataEl.textContent).features;
                var chunkSize = {chunk_size};
                var loadedCount = 0;
                function loadNextChunk() {{
                    var slice = allFeatures.slice(loadedCount, loadedCount + chunkSize);
                    if (slice.length === 0) {{
                        progressLine.textContent = 'Buildings loaded: ' + loadedCount;
                        setTimeout(function() {{ progressLine.remove(); }}, 2000);
                        return;
                    }}
                    buildingLayer.addData({{type: 'FeatureCollection', features: slice}});
                    loadedCount += slice.length;
                    progressLine.textContent = 'Loading buildings... ' + loadedCount + ' / ' + allFeatures.length;
                    setTimeout(loadNextChunk, 0);
                }}
                setTimeout(loadNextChunk, 0);
            }} else {{
                progressLine.remove();
            }}
        }}

        panel.appendChild(section);
        applyLegend(0);
    }}

    // Do NOT gate this on the window 'load' event: with several basemap
    // tile layers to choose from, waiting for every tile image to finish
    // loading can take a long time (or stall entirely offline), which
    // would leave this whole control panel missing even though the map
    // and its layers are already fully created by the time this script
    // tag runs (folium emits all map/layer setup as synchronous scripts
    // earlier in the page). Poll briefly for the layer-control DOM node
    // instead, independent of network/image loading.
    function tryInit(attemptsLeft) {{
        if (document.querySelector('.leaflet-control-layers')) {{
            initBuildingYearControls();
        }} else if (attemptsLeft > 0) {{
            setTimeout(function() {{ tryInit(attemptsLeft - 1); }}, 100);
        }}
    }}
    tryInit(50);
}})();
</script>
"""
