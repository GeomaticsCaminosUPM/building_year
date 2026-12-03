building_year
=============

**First-urbanization and change years for building footprints.**

``building_year`` assigns, to every polygon in a building footprint layer
(supplied, or downloaded automatically for an area of interest):

* A **first-urbanization year**, estimated independently from two global
  remote-sensing products: **WSF Evolution** (DLR) and **GHS-BUILT-S /
  GHSL** (JRC).
* A **change history**: whether a detectable change occurred, in which
  year(s), and the most probable type of change (``new_construction``,
  ``demolition``, ``rehabilitation``, ``indeterminate``), estimated from an
  annual Landsat + Sentinel-2 spectral-index time series.
* An interactive **folium map** colouring every building by either year,
  with a basemap selector, opacity slider and a change-year slider.

Developed by the `Advanced Geomatics group (AGA)
<https://blogs.upm.es/aga/en/>`_ at the Universidad Politécnica de Madrid
(see :doc:`citation`). Source code:
`github.com/GeomaticsCaminosUPM/building_year
<https://github.com/GeomaticsCaminosUPM/building_year>`_.

.. image:: images/san_jose_map.jpg
   :width: 100%
   :alt: San Jose interactive map coloured by last change year

Read the :ref:`scientific caveats <scientific-caveats>` before interpreting
results: both outputs are estimates bounded by raster resolution, not
cadastral construction dates.

.. toctree::
   :maxdepth: 2
   :caption: Contents

   installation
   concepts
   naming
   api/index
   examples
   citation
   license
