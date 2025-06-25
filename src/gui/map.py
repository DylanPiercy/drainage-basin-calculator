import json
import folium
from shapely.geometry import shape

def get_geojson_center(geojson_path):
    """Compute an approximate center (lat, lon) of all features."""
    data = json.load(open(geojson_path))
    # average all polygon centroids
    xs = []; ys = []
    for feat in data['features']:
        geom = shape(feat['geometry'])
        lon, lat = geom.centroid.x, geom.centroid.y
        xs.append(lat)
        ys.append(lon)
    return [sum(xs)/len(xs), sum(ys)/len(ys)]

def plot_basins(geojson_path, output_html='basins_map.html'):
    # 1. Compute center to initialize map
    center = get_geojson_center(geojson_path)
    m = folium.Map(location=center, zoom_start=10, tiles='OpenStreetMap')

    # 2. Add the basin polygons
    folium.GeoJson(
        geojson_path,
        name='Drainage Basins',
        style_function=lambda feat: {
            'fillColor': '#0077be',
            'color': '#003f5c',
            'weight': 1,
            'fillOpacity': 0.4,
        },
        tooltip=folium.GeoJsonTooltip(
            fields=['basin_id'],
            aliases=['Basin ID:'],
            localize=True
        )
    ).add_to(m)

    # 3. Optional: add layer control
    folium.LayerControl().add_to(m)

    # 4. Save to HTML
    m.save(output_html)
    print(f"Map saved to {output_html}")
    return m

if __name__ == '__main__':
    # Path to the GeoJSON produced by basin_delineation.py
    geojson_file = 'output_basins.geojson'
    plot_basins(geojson_file)
