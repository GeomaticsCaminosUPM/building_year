Naming conventions
==================

Input and output columns of ``building_year``.

Source prefix
-------------

Source columns are ``<source>_<quantity>``. This package **reads** only the cadaster ones:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Input column
     - Meaning
   * - ``cadaster_year`` (or ``cadaster_first_construction_year``, which wins)
     - construction year from the cadaster; used first, remote sensing is not run for these buildings
   * - ``cadaster_last_modification_year``
     - optional modification year from the cadaster
   * - ``survey_year`` (or ``survey_first_construction_year``)
     - construction year from your field survey; used when there is no cadaster year, remote sensing is not run
   * - ``survey_last_modification_year``
     - optional modification year from the field survey
   * - ``id``
     - your building id, kept as ``building_id``

Other prefixes of the project: ``photo_``, ``vantor_``, ``overture_``, ``osm_``,
``gba_``, ``microsoft_``. Legacy ``cadastre_*`` and ``catastro_*`` columns are renamed to ``cadaster_*``.
Years outside 1000 to the current year are treated as missing.

Final year columns
------------------

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - Column
     - Meaning
   * - ``first_construction_year``
     - the cadaster year if valid, else the survey year, else the WSF Evolution year, else the GHSL epoch
   * - ``last_modification_year``
     - ``cadaster_last_modification_year`` or ``survey_last_modification_year`` (of the source used), or the detected ``change_year`` when it is later than the first
       construction (otherwise empty)
   * - ``year``
     - the more recent of the two, the one that exists if only one does
   * - ``year_source``
     - ``cadaster``, ``survey``, ``remote_sensing`` or ``none``

Per-source and diagnostic columns
---------------------------------

.. list-table::
   :header-rows: 1
   :widths: 36 64

   * - Column
     - Meaning
   * - ``first_construction_wsf``, ``wsf_valid``, ``wsf_sampling_method``
     - WSF Evolution year of the footprint (1985 onwards) and how it was sampled
   * - ``first_construction_ghsl``, ``ghsl_first_period``, ``ghsl_valid``, ``ghsl_sampling_method``
     - first GHSL-BUILT-S epoch with built-up area, its period, and how it was sampled
   * - ``first_construction_difference``
     - |WSF - GHSL| in years, where both exist
   * - ``construction_date_agreement``
     - ``strong`` (up to 5 years apart), ``moderate`` (up to 10), ``weak``, or ``unavailable``
   * - ``first_construction_consensus``
     - the mean of WSF and GHSL where agreement is strong or moderate

Change detection
----------------

.. list-table::
   :header-rows: 1
   :widths: 36 64

   * - Column
     - Meaning
   * - ``change_detected``
     - ``True`` when Landsat / Sentinel-2 composites show a persistent change
   * - ``change_year``, ``change_years``
     - the selected year and all candidate years
   * - ``change_year_status``
     - ``resolved``, ``interval_only`` or ``no_change``
   * - ``change_interval_start``, ``change_interval_end``, ``change_year_uncertainty``
     - the interval the change falls in and its width
   * - ``change_confidence``
     - heuristic confidence, 0 to 1
   * - ``change_type_probable``, ``changed_pixel_fraction``
     - probable type of change; share of the footprint's pixels that changed
   * - ``first_observation_year``, ``last_observation_year``
     - first and last year with a usable composite

Files
-----

``buildings_first_construction_changes.gpkg`` holds all the columns above for the footprints of a run.
