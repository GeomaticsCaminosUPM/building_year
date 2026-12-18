Naming
======

Columns that ``building_year`` reads and writes. The full project convention (camelCase words, ``_`` only after a
prefix, ``rs_`` for remote sensing) is described in the *Naming conventions* page of ``exposure_database``.

Input columns
-------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Column
     - Meaning
   * - ``cadaster_year`` or ``cadaster_firstConstructionYear`` (wins)
     - construction year from the cadaster. Remote sensing is not run for these buildings
   * - ``cadaster_lastModificationYear``
     - optional modification year from the cadaster
   * - ``survey_year`` or ``survey_firstConstructionYear``
     - construction year from your field survey. Used when there is no cadaster year
   * - ``survey_lastModificationYear``
     - optional modification year from the field survey
   * - ``id``
     - your building id, kept as ``building_id``

Years outside 1000 to the current year are treated as missing. Old names (``cadastre_*``, ``*_first_construction_year``,
``*_last_modification_year``) are renamed with a warning.

Result columns
--------------

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - Column
     - Meaning
   * - ``year``
     - the most recent construction or modification year of the winning tier (cadaster, then survey, then remote sensing)
   * - ``yearSource``
     - ``cadaster``, ``survey``, ``remote_sensing`` or ``none``
   * - ``rs_firstConstructionYear``
     - remote sensing only: the WSF Evolution year if valid, else the GHSL epoch (empty where a cadaster or survey year decided)
   * - ``rs_lastModificationYear``
     - remote sensing only: the detected ``rs_changeYear`` when it is later than the first construction

Remote-sensing diagnostics
--------------------------

.. list-table::
   :header-rows: 1
   :widths: 36 64

   * - Column
     - Meaning
   * - ``wsf_firstConstructionYear``, ``wsf_valid``, ``wsf_samplingMethod``
     - WSF Evolution year of the footprint (1985 onwards) and how it was sampled
   * - ``ghsl_firstConstructionYear``, ``ghsl_firstPeriod``, ``ghsl_valid``, ``ghsl_samplingMethod``
     - first GHSL-BUILT-S epoch with built-up area, its period, and how it was sampled
   * - ``rs_firstConstructionDifference``
     - absolute WSF - GHSL difference in years, where both exist
   * - ``rs_constructionDateAgreement``
     - ``strong`` (up to 5 years apart), ``moderate`` (up to 10), ``weak`` or ``unavailable``
   * - ``rs_firstConstructionConsensus``
     - the mean of WSF and GHSL where agreement is strong or moderate
   * - ``rs_changeDetected``
     - ``True`` when Landsat / Sentinel-2 composites show a persistent change
   * - ``rs_changeYear``, ``rs_changeYears``
     - the selected year and all candidate years
   * - ``rs_changeYearStatus``
     - ``resolved``, ``interval_only`` or ``no_change``
   * - ``rs_changeIntervalStart``, ``rs_changeIntervalEnd``, ``rs_changeYearUncertainty``
     - the interval the change falls in and its width
   * - ``rs_changeConfidence``
     - heuristic confidence, 0 to 1
   * - ``rs_changeTypeProbable``, ``rs_changedPixelFraction``
     - probable type of change. Share of the footprint's pixels that changed
   * - ``rs_firstObservationYear``, ``rs_lastObservationYear``
     - first and last year with a usable composite

Files
-----

- ``buildings_first_construction_changes.gpkg``: all the columns above for the footprints of a run.
- ``year_raster.tif``: one 30 m raster over the whole AOI (not only the footprints) with the latest of the first
  construction and the last modification year per pixel (0 = no built-up area). See
  :func:`building_year.rasters.year_raster.year_raster`.
