"""Estimate first-urbanization year for Lomas del Centinela, Zapopan (Mexico).

Only ``assign="first_urbanization"`` (WSF Evolution + GHSL) is used, not
``"both"``: risk_viewer's ml_structural_system pipeline just needs a single
``year`` feature per building, not the full Landsat/Sentinel-2 change-history
product, which is far more expensive to compute for no benefit here.

Run with:

    uv run python examples/lomas_centinela_example.py
"""

from __future__ import annotations

from pathlib import Path

from building_year.config import PipelineConfig
from building_year.pipeline import run_pipeline

EXAMPLE_DIR = Path(__file__).resolve().parent
FOOTPRINTS_PATH = EXAMPLE_DIR / "data" / "LomasCentinela" / "lomas_centinela_footprints.gpkg"
OUTPUT_DIR = EXAMPLE_DIR / "output" / "LomasCentinela"


def main() -> None:
    config = PipelineConfig(assign="first_urbanization", buffer_m=300.0)
    run_pipeline(FOOTPRINTS_PATH, OUTPUT_DIR, config=config, id_field="id")
    print(f"Done. Output written to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
