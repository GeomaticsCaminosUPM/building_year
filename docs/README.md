# building_year documentation

`building_year` assigns, to every polygon in a user-supplied building
footprint layer, a first-urbanization year (from WSF Evolution and GHSL)
and/or a change history (from an annual Landsat + Sentinel-2 time series),
and renders the result as an interactive folium map.

This directory is the detailed reference. For installation and a quick
start, see the [top-level README](../README.md).

## Contents

- **[methodology.md](methodology.md)** — the science: what each remote-sensing
  product measures, every spectral index formula, the change-detection and
  change-typing algorithms, confidence scoring, and the primary sources.
- **[api_reference.md](api_reference.md)** — every public module, function,
  class and configuration option, organized by subpackage.
- **[example.md](example.md)** — a full walkthrough of the San Jose example,
  including how to view the generated interactive map.
- **hosting.md** *(not published — see below)* — how to preview these docs
  locally and publish them on GitHub Pages.

## Why is `hosting.md` missing from the repository?

`docs/hosting.md` is intentionally listed in `.gitignore`. It documents
concrete local ports/URLs and one-time repository-hosting setup steps that
are specific to whoever is serving the docs, not part of the package's
own behavior — so it isn't published as project documentation. Generate it
locally by asking your AI assistant, or write it yourself following the
outline in this README's hosting section conventions used by
[MkDocs](https://www.mkdocs.org/) (referenced in the rest of these docs).
