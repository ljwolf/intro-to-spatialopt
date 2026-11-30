"""
Build the postcode-to-postcode driving distance table used in 02-coverage.qmd.

For every pair of Bristol ("BS") outward postcodes, this computes the shortest
driving route between their centroids over the OpenStreetMap road network and
records its length in metres. The result is written to ./cost_table.csv with
columns (origin_postcode, destination_postcode, travel_cost).

Run with:

    pixi run costs

This downloads the Bristol road network from OpenStreetMap the first time it
is run (cached afterwards in ./cache/), so it needs an internet connection.
"""

import geopandas
import networkx
import osmnx
import pandas

# create the postcode dataframe for Bristol
postcodes = pandas.read_csv("./uk_postcodes.csv")
postcodes = geopandas.GeoDataFrame(
    postcodes,
    geometry=geopandas.points_from_xy(postcodes.lon, postcodes.lat, crs="epsg:4326"),
)
bristol_postcodes = postcodes[postcodes.outward.str.startswith("BS")].copy()

# get the area where we need to pull the OSM graph, padded a little so that
# routes between postcodes near the edge are not cut off by the bounding box
west, south, east, north = bristol_postcodes.total_bounds
pad = 0.05  # degrees
bbox = (west - pad, south - pad, east + pad, north + pad)  # (left, bottom, right, top)

# pull the drivable road network, and keep only the part of it where
# every node can reach every other node (respecting one-way streets)
graph = osmnx.graph_from_bbox(bbox, network_type="drive")
graph = osmnx.truncate.largest_component(graph, strongly=True)

# snap each postcode centroid to its nearest node on the road network
bristol_postcodes["osmid"] = osmnx.distance.nearest_nodes(
    graph, bristol_postcodes.lon, bristol_postcodes.lat
)

# compute the shortest driving distance (in metres) from every postcode to
# every other postcode. Roads can be one-way, so the table is not symmetric.
records = []
for origin, origin_node in zip(bristol_postcodes.outward, bristol_postcodes.osmid):
    distances = networkx.single_source_dijkstra_path_length(
        graph, origin_node, weight="length"
    )
    for destination, destination_node in zip(
        bristol_postcodes.outward, bristol_postcodes.osmid
    ):
        records.append((origin, destination, round(distances[destination_node], 1)))

cost_table = pandas.DataFrame.from_records(
    records, columns=["origin_postcode", "destination_postcode", "travel_cost"]
)

# save the result
cost_table.to_csv("./cost_table.csv", index=False)
print(cost_table.describe())
