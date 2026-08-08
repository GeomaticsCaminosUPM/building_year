"""Remote-sensing raster products used to estimate first urbanization."""

from building_year.rasters.ghsl import download_ghsl_epochs
from building_year.rasters.wsf_evolution import download_wsf_evolution

__all__ = ["download_wsf_evolution", "download_ghsl_epochs"]
