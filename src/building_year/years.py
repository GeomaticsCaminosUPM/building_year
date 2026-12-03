"""Final year columns: ``first_construction_year``, ``last_modification_year``, ``year``.

Rules (documented, deterministic):

* **Cadaster first.** Buildings with a valid ``cadaster_year`` (from the input
  data or from a registered cadaster provider, see
  :func:`register_cadaster_year_provider`) get ``first_construction_year =
  cadaster_year`` and ``year_source = "cadaster"``. Remote sensing is NOT run
  for them. An optional ``cadaster_last_modification_year`` column is used as
  their ``last_modification_year``.
* **Field survey next.** Buildings without a cadaster year but with a valid ``survey_year`` (or
  ``survey_first_construction_year``) take it as ``first_construction_year`` with
  ``year_source = "survey"``; ``survey_last_modification_year`` is their ``last_modification_year``.
  A cadaster year may also come as ``cadaster_first_construction_year`` (it wins over ``cadaster_year``).
* **Remote sensing for the rest.** ``first_construction_year`` is the WSF
  Evolution year if valid, else the GHSL epoch (see
  :mod:`building_year.pipeline_urbanization`). ``last_modification_year`` is the
  detected ``change_year`` (see :mod:`building_year.pipeline_changes`) when
  ``change_detected`` is true and the change is later than the first
  construction year (a change at or before it is construction itself, not a
  modification); otherwise NaN. ``year_source = "remote_sensing"``.
* ``year`` is the most recent of the two (NaN-safe: the one that exists).
  Buildings with no information get NaN and ``year_source = "none"``.

Years outside ``[1000, current year]`` are treated as invalid (NaN).
"""

from __future__ import annotations

import tempfile
from datetime import date
from pathlib import Path
from typing import Callable

import geopandas as gpd
import numpy as np
import pandas as pd

from building_year.config import PipelineConfig
from building_year.footprints.aoi import compute_area_of_interest
from building_year.footprints.loader import load_building_footprints
from building_year.logging_utils import get_logger

logger = get_logger(__name__)

MIN_VALID_YEAR = 1000
YEAR_COLUMNS = ["first_construction_year", "last_modification_year", "year", "year_source"]

#: Registered cadaster providers: ``fn(footprints: GeoDataFrame) -> pd.Series``
#: of years aligned to ``footprints.index`` (NaN where unknown).
_CADASTER_PROVIDERS: list[Callable[[gpd.GeoDataFrame], pd.Series]] = []


def register_cadaster_year_provider(provider: Callable[[gpd.GeoDataFrame], pd.Series]) -> None:
    """Register a cadaster year provider (plug-in point, e.g. Spanish cadaster).

    Args:
        provider: Callable taking the footprints (EPSG:4326, with
            ``building_id``) and returning a Series of construction years
            indexed like the input (NaN where unknown). Providers are queried
            in registration order and only for buildings still without a year.
    """
    _CADASTER_PROVIDERS.append(provider)


def clear_cadaster_year_providers() -> None:
    """Remove all registered cadaster year providers."""
    _CADASTER_PROVIDERS.clear()


def _clean_year(values) -> pd.Series:
    """Coerce to numeric and null years outside the valid range.

    Args:
        values: Series-like of years.

    Returns:
        Float Series with invalid years as NaN.
    """
    s = pd.to_numeric(pd.Series(values), errors="coerce").astype(float)
    return s.where((s >= MIN_VALID_YEAR) & (s <= date.today().year))


def compose_years(df: pd.DataFrame) -> pd.DataFrame:
    """Compute the final year columns from cadaster and remote-sensing columns.

    Args:
        df: Frame that may contain ``cadaster_year`` (or ``cadaster_first_construction_year``),
            ``cadaster_last_modification_year``, ``survey_year`` (or ``survey_first_construction_year``),
            ``survey_last_modification_year``, ``first_construction_year``
            (remote sensing), ``change_detected`` and ``change_year``.

    Returns:
        Copy of ``df`` with ``first_construction_year``,
        ``last_modification_year``, ``year`` (float, NaN if unknown) and
        ``year_source`` (``cadaster``/``survey``/``remote_sensing``/``none``).
    """
    out = df.rename(columns={c: c.replace("cadastre", "cadaster") for c in df.columns
                             if isinstance(c, str) and c.startswith("cadastre_")})
    idx = out.index
    nan = pd.Series(np.nan, index=idx)

    def col(name):
        return _clean_year(out[name]).set_axis(idx) if name in out else nan

    # ground truth, best first: cadaster, then field survey
    cad = col("cadaster_first_construction_year").fillna(col("cadaster_year"))
    cad_mod = col("cadaster_last_modification_year")
    sur = col("survey_first_construction_year").fillna(col("survey_year"))
    sur_mod = col("survey_last_modification_year")
    rs_first = col("first_construction_year")
    change = col("change_year")
    detected = out["change_detected"].fillna(False).astype(bool) if "change_detected" in out else pd.Series(False, index=idx)

    has_cad = cad.notna()
    has_sur = ~has_cad & sur.notna()
    first = cad.where(has_cad, sur.where(has_sur, rs_first))
    rs_mod = change.where(detected & (first.isna() | (change > first)))
    last = cad_mod.where(has_cad, sur_mod.where(has_sur, rs_mod))
    # A modification year before the construction year is inconsistent.
    last = last.where(~(last <= first))

    year = pd.concat([first, last], axis=1).max(axis=1)
    source = np.where(has_cad, "cadaster", np.where(has_sur, "survey", np.where(year.notna(), "remote_sensing", "none")))

    out["first_construction_year"] = first
    out["last_modification_year"] = last
    out["year"] = year
    out["year_source"] = source
    return out


def assign_years(
    footprints=None,
    aoi=None,
    *,
    output_dir: str | Path | None = None,
    config: PipelineConfig | None = None,
    sources: str | list[str] | None = None,
    id_field: str | None = None,
    use_cadaster: bool = True,
) -> gpd.GeoDataFrame:
    """Assign ``first_construction_year``, ``last_modification_year`` and ``year``.

    Cadaster years (column ``cadaster_year`` or registered providers) are used
    where available; WSF/GHSL/change detection runs only for the other
    buildings. See the module docstring for the exact rules.

    Args:
        footprints: Path or GeoDataFrame of footprints; ``None`` downloads
            them for ``aoi``.
        aoi: Area of interest (needed when ``footprints`` is ``None``).
        output_dir: Cache directory root for rasters; a temp dir if ``None``.
        config: Pipeline options (``assign`` is ignored: both steps run).
        sources: Footprint sources for the automatic download.
        id_field: Existing column to reuse as ``building_id``.
        use_cadaster: If False, ignore ``cadaster_year`` and providers.

    Returns:
        GeoDataFrame (EPSG:4326) of all footprints with the input columns plus
        ``first_construction_year``, ``last_modification_year``, ``year``
        (float, NaN if unknown), ``year_source`` and, for remote-sensed
        buildings, the intermediate WSF/GHSL/change columns.
    """
    from building_year.pipeline_changes import detect_changes
    from building_year.pipeline_urbanization import estimate_first_urbanization

    config = config or PipelineConfig()
    cache_dir = Path(output_dir) / "cache" if output_dir else Path(tempfile.mkdtemp(prefix="building_year_"))
    cache_dir.mkdir(parents=True, exist_ok=True)

    gdf = load_building_footprints(footprints, id_field=id_field, aoi=aoi, sources=sources, cache_dir=cache_dir)
    gdf = gdf.rename(columns={c: c.replace("cadastre", "cadaster") for c in gdf.columns if isinstance(c, str) and c.startswith("cadastre_")})
    # Remote-sensing columns of a previous run must not be mistaken for inputs.
    gdf = gdf.drop(columns=[c for c in ("first_construction_year", "last_modification_year", "year", "year_source") if c in gdf], errors="ignore")

    if use_cadaster:
        gdf["cadaster_year"] = _clean_year(gdf["cadaster_year"]).set_axis(gdf.index) if "cadaster_year" in gdf else np.nan
        for provider in _CADASTER_PROVIDERS:
            missing = gdf["cadaster_year"].isna()
            if not missing.any():
                break
            found = _clean_year(provider(gdf[missing].copy()))
            gdf.loc[missing, "cadaster_year"] = found.reindex(gdf.index[missing]).to_numpy()
    else:
        gdf = gdf.drop(columns=[c for c in ("cadaster_year", "cadaster_first_construction_year",
                                            "cadaster_last_modification_year") if c in gdf])

    # buildings with a cadaster or survey year do not need remote sensing
    known = pd.Series(False, index=gdf.index)
    for name in ("cadaster_year", "cadaster_first_construction_year", "survey_year", "survey_first_construction_year"):
        if name in gdf and not (name.startswith("cadaster") and not use_cadaster):
            known |= _clean_year(gdf[name]).set_axis(gdf.index).notna()
    needs_rs = ~known
    logger.info("Years: %d from cadaster or survey, %d need remote sensing", int(known.sum()), int(needs_rs.sum()))

    result = gdf
    if needs_rs.any():
        subset = gdf[needs_rs].copy()
        aoi_geom = compute_area_of_interest(subset, buffer_m=config.buffer_m)
        rs = estimate_first_urbanization(subset, aoi_geom, cache_dir, overwrite=config.overwrite)
        rs = detect_changes(
            rs, aoi_geom, cache_dir,
            start_year=config.start_year, end_year=config.end_year,
            landsat_resolution_m=config.landsat_resolution_m,
            max_cloud_cover_landsat=config.max_cloud_cover_landsat,
            max_cloud_cover_sentinel2=config.max_cloud_cover_sentinel2,
            minimum_changed_pixel_fraction=config.minimum_changed_pixel_fraction,
            minimum_persistent_years=config.minimum_persistent_years,
        )
        extra = [c for c in rs.columns if c not in gdf.columns or c == "first_construction_year"]
        for c in extra:
            if c not in result.columns:
                numeric = pd.api.types.is_numeric_dtype(rs[c]) and not pd.api.types.is_bool_dtype(rs[c])
                result[c] = np.nan if numeric and c != "change_years" else pd.Series(None, index=result.index, dtype=object)
            result.loc[needs_rs, c] = rs[c].to_numpy() if c != "change_years" else pd.Series(list(rs[c]), index=rs.index)
    out = compose_years(pd.DataFrame(result))
    return gpd.GeoDataFrame(out, geometry="geometry", crs=gdf.crs)


register_cadastre_year_provider = register_cadaster_year_provider  # accepted alias
