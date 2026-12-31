"""Final year columns: ``year`` and ``yearSource`` (plus the remote-sensing ``rs_*`` years).

Rules (documented, deterministic):

* **Field survey first.** Buildings with a valid ``survey_year`` (or ``survey_firstConstructionYear``,
  which wins) get ``yearSource = "survey"``. An optional ``survey_lastModificationYear`` is their
  modification year.
* **Cadaster next.** Buildings without a survey year but with a valid ``cadaster_year`` (or
  ``cadaster_firstConstructionYear``, which wins; from the input data or from a registered cadaster
  provider, see :func:`register_cadaster_year_provider`) get ``yearSource = "cadaster"``;
  ``cadaster_lastModificationYear`` is their modification year. Remote sensing is NOT run for
  buildings with a survey or cadaster year.
* **Remote sensing for the rest.** ``rs_firstConstructionYear`` is the WSF Evolution year if valid,
  else the GHSL epoch (see :mod:`building_year.pipeline_urbanization`). ``rs_lastModificationYear`` is the
  detected ``rs_changeYear`` (see :mod:`building_year.pipeline_changes`) when
  ``rs_changeDetected`` is true and the change is later than the first
  construction year (a change at or before it is construction itself, not a
  modification); otherwise NaN. ``yearSource = "remote_sensing"``.
* ``rs_firstConstructionYear`` and ``rs_lastModificationYear`` are always the remote-sensing values (empty for
  buildings that have a survey or cadaster year, where remote sensing is not run).
* ``year`` is the most recent construction or modification year of the winning tier (NaN-safe: the one that
  exists). Buildings with no information get NaN and ``yearSource = "none"``.

Years outside ``[1000, current year]`` are treated as invalid (NaN). Old column names (``cadaster_year``
spelled ``cadastre_*``, ``*_first_construction_year``...) are renamed with a warning.
"""

from __future__ import annotations

import tempfile
import warnings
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
from building_year.rasters.year_raster import LAST_CHANGE_NAME

logger = get_logger(__name__)

MIN_VALID_YEAR = 1000
YEAR_COLUMNS = ["rs_firstConstructionYear", "rs_lastModificationYear", "year", "yearSource"]

#: Old input column names, renamed with a warning (camelCase convention, see docs/naming.rst).
LEGACY_COLUMNS = {
    "cadaster_first_construction_year": "cadaster_firstConstructionYear",
    "cadaster_last_modification_year": "cadaster_lastModificationYear",
    "survey_first_construction_year": "survey_firstConstructionYear",
    "survey_last_modification_year": "survey_lastModificationYear",
    "first_construction_year": "rs_firstConstructionYear",
    "last_modification_year": "rs_lastModificationYear",
    "change_detected": "rs_changeDetected",
    "change_year": "rs_changeYear",
    "year_source": "yearSource",
}


def rename_legacy(df: pd.DataFrame) -> pd.DataFrame:
    """Rename ``cadastre_*`` and the old snake_case year columns, warning once with the new names."""
    ren = {c: c.replace("cadastre", "cadaster") for c in df.columns if isinstance(c, str) and c.startswith("cadastre_")}
    ren = {c: LEGACY_COLUMNS.get(n, n) for c, n in ren.items()}
    ren.update({c: n for c, n in LEGACY_COLUMNS.items() if c in df.columns and n not in df.columns and c not in ren})
    if ren:
        warnings.warn("building_year: old column names renamed: "
                      + ", ".join(f"{a} -> {b}" for a, b in ren.items()), stacklevel=3)
    return df.rename(columns=ren)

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
    """Compute the final year columns from survey, cadaster and remote-sensing columns.

    Args:
        df: Frame that may contain ``cadaster_year`` (or ``cadaster_firstConstructionYear``),
            ``cadaster_lastModificationYear``, ``survey_year`` (or ``survey_firstConstructionYear``),
            ``survey_lastModificationYear``, ``rs_firstConstructionYear``
            (remote sensing), ``rs_changeDetected`` and ``rs_changeYear``.

    Returns:
        Copy of ``df`` with ``rs_firstConstructionYear``,
        ``rs_lastModificationYear``, ``year`` (float, NaN if unknown) and
        ``yearSource`` (``survey``/``cadaster``/``remote_sensing``/``none``).
    """
    out = rename_legacy(df)
    idx = out.index
    nan = pd.Series(np.nan, index=idx)

    def col(name):
        return _clean_year(out[name]).set_axis(idx) if name in out else nan

    # ground truth, best first: field survey, then cadaster
    cad = col("cadaster_firstConstructionYear").fillna(col("cadaster_year"))
    cad_mod = col("cadaster_lastModificationYear")
    sur = col("survey_firstConstructionYear").fillna(col("survey_year"))
    sur_mod = col("survey_lastModificationYear")
    rs_first = col("rs_firstConstructionYear")
    change = col("rs_changeYear")
    detected = out["rs_changeDetected"].fillna(False).astype(bool) if "rs_changeDetected" in out else pd.Series(False, index=idx)

    has_sur = sur.notna()
    has_cad = ~has_sur & cad.notna()
    first = sur.where(has_sur, cad.where(has_cad, rs_first))
    rs_mod = change.where(detected & (first.isna() | (change > first)))
    last = sur_mod.where(has_sur, cad_mod.where(has_cad, rs_mod))
    # A modification year before the construction year is inconsistent.
    last = last.where(~(last <= first))

    year = pd.concat([first, last], axis=1).max(axis=1)
    source = np.where(has_sur, "survey", np.where(has_cad, "cadaster", np.where(year.notna(), "remote_sensing", "none")))

    out["rs_firstConstructionYear"] = rs_first
    out["rs_lastModificationYear"] = rs_mod.where(~has_sur & ~has_cad)
    out["year"] = year
    out["yearSource"] = source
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
    """Assign ``rs_firstConstructionYear``, ``rs_lastModificationYear`` and ``year``.

    Survey years come first, then cadaster years (column ``cadaster_year`` or
    registered providers); WSF/GHSL/change detection runs only for the other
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
        ``rs_firstConstructionYear``, ``rs_lastModificationYear``, ``year``
        (float, NaN if unknown), ``yearSource`` and, for remote-sensed
        buildings, the intermediate WSF/GHSL/change columns.
    """
    from building_year.pipeline_changes import detect_changes
    from building_year.pipeline_urbanization import estimate_first_urbanization

    config = config or PipelineConfig()
    cache_dir = Path(output_dir) / "cache" if output_dir else Path(tempfile.mkdtemp(prefix="building_year_"))
    cache_dir.mkdir(parents=True, exist_ok=True)

    gdf = load_building_footprints(footprints, id_field=id_field, aoi=aoi, sources=sources, cache_dir=cache_dir)
    gdf = rename_legacy(gdf)
    # Remote-sensing columns of a previous run must not be mistaken for inputs.
    gdf = gdf.drop(columns=[c for c in ("rs_firstConstructionYear", "rs_lastModificationYear", "year", "yearSource") if c in gdf], errors="ignore")

    if use_cadaster:
        gdf["cadaster_year"] = _clean_year(gdf["cadaster_year"]).set_axis(gdf.index) if "cadaster_year" in gdf else np.nan
        for provider in _CADASTER_PROVIDERS:
            missing = gdf["cadaster_year"].isna()
            if not missing.any():
                break
            found = _clean_year(provider(gdf[missing].copy()))
            gdf.loc[missing, "cadaster_year"] = found.reindex(gdf.index[missing]).to_numpy()
    else:
        gdf = gdf.drop(columns=[c for c in ("cadaster_year", "cadaster_firstConstructionYear",
                                            "cadaster_lastModificationYear") if c in gdf])

    # buildings with a survey or cadaster year do not need remote sensing
    known = pd.Series(False, index=gdf.index)
    for name in ("cadaster_year", "cadaster_firstConstructionYear", "survey_year", "survey_firstConstructionYear"):
        if name in gdf and not (name.startswith("cadaster") and not use_cadaster):
            known |= _clean_year(gdf[name]).set_axis(gdf.index).notna()
    needs_rs = ~known
    logger.info("Years: %d from survey or cadaster, %d need remote sensing", int(known.sum()), int(needs_rs.sum()))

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
            change_raster_path=cache_dir / LAST_CHANGE_NAME,
        )
        extra = [c for c in rs.columns if c not in gdf.columns or c == "rs_firstConstructionYear"]
        for c in extra:
            if c not in result.columns:
                numeric = pd.api.types.is_numeric_dtype(rs[c]) and not pd.api.types.is_bool_dtype(rs[c])
                result[c] = np.nan if numeric and c != "rs_changeYears" else pd.Series(None, index=result.index, dtype=object)
            result.loc[needs_rs, c] = rs[c].to_numpy() if c != "rs_changeYears" else pd.Series(list(rs[c]), index=rs.index)
    out = compose_years(pd.DataFrame(result))
    return gpd.GeoDataFrame(out, geometry="geometry", crs=gdf.crs)


register_cadastre_year_provider = register_cadaster_year_provider  # accepted alias
