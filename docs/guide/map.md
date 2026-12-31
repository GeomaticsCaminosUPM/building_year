# Map

`building_year.maps.build_map(results)` returns a folium map and `save_map` writes one HTML file.

| Control | What |
|---|---|
| Colour | first construction year or last change year |
| Background | Google Hybrid, Google Satellite, Esri World Imagery or CartoDB Positron |
| Opacity | fades the background |
| Change year slider | outlines in red the buildings that changed in that year. The left end selects none |

Years use the viridis scale between the lowest and highest year of the data. Missing data is grey.
In the change year colouring a building without change takes its first construction year, since most
buildings do not change. A building with neither is grey.
If no building has a change year the button and the legend say so.
