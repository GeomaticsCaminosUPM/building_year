"""Rasters of first urbanization and of the latest year.

Modules:
    products: WSF Evolution and GHSL of the area of interest.
    year_raster: latest construction or modification year per pixel.
"""

from building_year.rasters.products import download_ghsl_epochs, download_wsf_evolution

__all__ = ["download_wsf_evolution", "download_ghsl_epochs"]
