"""Example: assign first-urbanization and change years to San Jose buildings.

Runs the full ``building_year`` pipeline on the sample building footprint
layer at ``examples/data/SanJose/san_jose_esquivel.gpkg`` and writes every
output (results GeoPackage/CSV, cached rasters, interactive map) under
``examples/output/SanJose``.

This example performs real network downloads (WSF Evolution, GHSL,
Landsat/Sentinel-2 scenes through the Planetary Computer STAC API) and can
take a long time and transfer a non-trivial amount of data the first time
it is run for a new area; results are cached under
``examples/output/SanJose/cache`` so subsequent runs are much faster.

Run with:

    uv run python examples/san_jose_example.py
"""

from __future__ import annotations

from pathlib import Path

from building_year.config import PipelineConfig
from building_year.pipeline import run_pipeline

EXAMPLE_DIR = Path(__file__).resolve().parent
FOOTPRINTS_PATH = EXAMPLE_DIR / "data" / "SanJose" / "san_jose_esquivel.gpkg"
OUTPUT_DIR = EXAMPLE_DIR / "output" / "SanJose"


def main() -> None:
    """Run the building_year pipeline on the San Jose sample dataset."""
    config = PipelineConfig(
        assign="both",  # first_urbanization, changes, or both
        buffer_m=300.0,
        start_year=2000,
        end_year=2023,
    )
    run_pipeline(FOOTPRINTS_PATH, OUTPUT_DIR, config=config)
    print(f"Done. Open {OUTPUT_DIR / 'interactive_map.html'} in a browser.")


if __name__ == "__main__":
    main()
