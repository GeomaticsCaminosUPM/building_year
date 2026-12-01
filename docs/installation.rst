Installation
============

Install from GitHub (pip or uv):

.. code-block:: bash

   pip install git+https://github.com/GeomaticsCaminosUPM/building_year
   uv add git+https://github.com/GeomaticsCaminosUPM/building_year

For development, the project uses `uv <https://docs.astral.sh/uv/>`_:

.. code-block:: bash

   git clone https://github.com/GeomaticsCaminosUPM/building_year
   cd building_year
   uv sync

The ``viz`` extra adds ``fancymaps`` and the notebook tooling used by the
example notebook:

.. code-block:: bash

   pip install "building-year[viz] @ git+https://github.com/GeomaticsCaminosUPM/building_year"

No API key is required. Optionally, add a Planetary Computer subscription
key to raise the imagery-search rate limit by putting it in
``api_keys.json`` (see ``API_KEYS.md`` in the repository).

Quick start
-----------

.. code-block:: python

   from building_year.config import PipelineConfig
   from building_year.pipeline import run_pipeline

   config = PipelineConfig(assign="both", buffer_m=300.0, start_year=2000, end_year=2023)
   results = run_pipeline("my_buildings.gpkg", "output_dir", config=config)

Set ``config.assign`` to ``"first_urbanization"``, ``"changes"`` or
``"both"`` to control which product(s) are computed.

Testing
-------

.. code-block:: bash

   uv run pytest

Tests cover pure logic (spectral index formulas, UTM zone estimation, AOI
buffering, footprint loading and repair, change-type rules, change-year
selection, map colour scale and map HTML structure) and need no network
access.
