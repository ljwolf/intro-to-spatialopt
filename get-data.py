"""
Build the data snapshot used by the workshop notebooks.

This is for the instructor: students do not need to run it. It downloads and
processes open data for the area covered by the Bristol ("BS") postcode
districts used in the workshop, and writes everything to ./data/:

    data/lsoas.gpkg            Lower Layer Super Output Areas (LSOAs, 2021) that
                               contain at least one live BS postcode, with
                               Census 2021 counts from nomis
    data/osm.gpkg              OpenStreetMap features: schools, GP practices,
                               EV charging stations, green space, and the
                               Bristol Clean Air Zone
    data/roads.graphml.gz      the drivable OpenStreetMap road network
    data/lsoa_costs.parquet    shortest driving distance (metres) and time
                               (seconds) between every pair of LSOAs
    data/README.md             sources and licences

It also writes ./data-registry.txt, which lists each file and its checksum.
`workshop_data.py` uses that registry to download the files for students.

Run with:

    pixi run data

To publish a new snapshot, bump DATA_VERSION in workshop_data.py, then:

    gh release create <DATA_VERSION> data/* --title "Workshop data <DATA_VERSION>"
"""

import gzip
import hashlib
import io
import shutil
import zipfile
from pathlib import Path

import geopandas
import networkx
import osmnx
import pandas
import pooch
import requests

DATA = Path("./data")
DATA.mkdir(exist_ok=True)
CRS = "EPSG:27700"  # British National Grid, in metres

ONSPD_URL = "https://www.arcgis.com/sharing/rest/content/items/c30935856807445cb57da840abf54b29/data"
ONS_SERVICES = "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services"
NOMIS = "https://www.nomisweb.co.uk/api/v01/dataset"

# ---------------------------------------------------------------------------
# 1. Which LSOAs? Every LSOA containing a live, residential postcode in one of
#    the BS postcode districts used in uk_postcodes.csv
# ---------------------------------------------------------------------------
print("finding LSOAs from the ONS Postcode Directory...")
onspd_zip = pooch.retrieve(
    ONSPD_URL,
    known_hash=None,
    fname="ONSPD_NOV_2026_UK.zip",
    path=pooch.os_cache("intro-to-spatialopt") / "sources",
    downloader=pooch.HTTPDownloader(timeout=600, progressbar=True),  # it's 250MB, so be patient
)
with zipfile.ZipFile(onspd_zip) as archive:
    name = next(n for n in archive.namelist() if n.endswith("_UK_BS.csv"))
    with archive.open(name) as f:
        postcodes = pandas.read_csv(
            io.TextIOWrapper(f, encoding="latin-1"),
            usecols=["pcds", "doterm", "usrtypind", "gridind", "lsoa21cd"],
            dtype=str,
        )
districts = pandas.read_csv("./uk_postcodes.csv").outward
districts = set(districts[districts.str.startswith("BS")])
postcodes["outward"] = postcodes.pcds.str.split(" ").str[0]
postcodes = postcodes[
    postcodes.doterm.isna()  # still in use,
    & (postcodes.usrtypind == "0")  # residential/small business,
    & (postcodes.gridind != "9")  # actually located somewhere,
    & postcodes.outward.isin(districts)  # and in one of our districts
]
lsoa_codes = sorted(postcodes.lsoa21cd.dropna().unique())
print(f"  {len(lsoa_codes)} LSOAs")


# ---------------------------------------------------------------------------
# 2. LSOA boundaries from the ONS Open Geography Portal. The detailed
#    boundaries extend out into the Severn estuary, so we clip them to the
#    coastline using the (coarser) clipped boundaries.
# ---------------------------------------------------------------------------
def ons_features(service, codes):
    """Download the features in an ONS ArcGIS service for a list of LSOA codes."""
    # each service has a single layer, but its id is not always 0
    layers = requests.get(f"{ONS_SERVICES}/{service}/FeatureServer?f=json", timeout=60).json()["layers"]
    layer = layers[0]["id"]
    frames = []
    for start in range(0, len(codes), 100):
        chunk = codes[start : start + 100]
        where = "LSOA21CD IN (" + ",".join(f"'{c}'" for c in chunk) + ")"
        response = requests.post(
            f"{ONS_SERVICES}/{service}/FeatureServer/{layer}/query",
            data=dict(where=where, outFields="*", outSR=27700, f="geojson"),
            timeout=300,
        )
        response.raise_for_status()
        frames.append(geopandas.read_file(io.BytesIO(response.content)))
    return pandas.concat(frames, ignore_index=True).set_crs(CRS, allow_override=True)


print("downloading LSOA boundaries...")
detailed = ons_features("LSOA_2021_EW_BFE_V10_RUC", lsoa_codes)
clipped = ons_features("LSOA_2021_EW_BSC_V4_RUC", lsoa_codes)
land = clipped.union_all().buffer(100)
lsoas = detailed[["LSOA21CD", "LSOA21NM", "RUC21NM", "geometry"]].copy()
lsoas["geometry"] = lsoas.geometry.intersection(land)
lsoas = lsoas.rename(
    columns=dict(LSOA21CD="lsoa21cd", LSOA21NM="lsoa21nm", RUC21NM="rural_urban")
)
assert len(lsoas) == len(lsoa_codes), "some LSOA boundaries are missing"


# ---------------------------------------------------------------------------
# 3. Census 2021 counts for each LSOA from nomis
# ---------------------------------------------------------------------------
def nomis_table(dataset, category, codes):
    """Download one Census 2021 table for a list of LSOAs, one column per category."""
    frames = []
    for start in range(0, len(codes), 100):
        chunk = codes[start : start + 100]
        url = (
            f"{NOMIS}/{dataset}.data.csv?geography={','.join(chunk)}"
            f"&measures=20100&select=geography_code,{category}_name,obs_value"
        )
        frames.append(pandas.read_csv(url))
    table = pandas.concat(frames)
    return table.pivot_table(
        index="GEOGRAPHY_CODE", columns=f"{category.upper()}_NAME", values="OBS_VALUE"
    )


print("downloading Census 2021 tables from nomis...")
age = nomis_table("NM_2020_1", "c2021_age_19", lsoa_codes)
accommodation = nomis_table("NM_2062_1", "c2021_acctype_9", lsoa_codes)
cars = nomis_table("NM_2063_1", "c2021_cars_5", lsoa_codes)

census = pandas.DataFrame(index=age.index)
census["population"] = age["Total"]
census["age_0_4"] = age["Aged 4 years and under"]
census["age_5_9"] = age["Aged 5 to 9 years"]
census["age_10_14"] = age["Aged 10 to 14 years"]
census["age_15_19"] = age["Aged 15 to 19 years"]
census["age_65_plus"] = age[[c for c in age.columns if any(a in c for a in ("65 to", "70 to", "75 to", "80 to", "85 years"))]].sum(axis=1)
census["households"] = cars["Total: All households"]
census["households_no_car"] = cars["No cars or vans in household"]
census["households_1_car"] = cars["1 car or van in household"]
census["households_2plus_cars"] = cars["2 cars or vans in household"] + cars["3 or more cars or vans in household"]
census["homes_detached_or_semi"] = accommodation["Detached"] + accommodation["Semi-detached"]
census["homes_terraced"] = accommodation["Terraced"]
census["homes_flat"] = accommodation[[c for c in accommodation.columns if c not in ("Total", "Detached", "Semi-detached", "Terraced")]].sum(axis=1)
census = census.astype(int)

lsoas = lsoas.merge(census, left_on="lsoa21cd", right_index=True, how="left")
assert lsoas.population.notna().all(), "some LSOAs are missing Census data"
lsoas = lsoas.sort_values("lsoa21cd").reset_index(drop=True)
lsoas.to_file(DATA / "lsoas.gpkg", layer="lsoas", driver="GPKG")
print(f"  {lsoas.population.sum():,} people in {len(lsoas)} LSOAs")


# ---------------------------------------------------------------------------
# 4. OpenStreetMap features inside the study area
# ---------------------------------------------------------------------------
print("downloading OpenStreetMap features...")
study_area = lsoas.to_crs("EPSG:4326").union_all()
osm_layers = {
    "schools": {"amenity": "school"},
    "gp_practices": {"amenity": "doctors"},
    "ev_chargers": {"amenity": "charging_station"},
    "greenspace": {
        "leisure": ["park", "nature_reserve", "golf_course"],
        "landuse": ["forest", "grass", "meadow", "recreation_ground", "village_green"],
        "natural": ["wood"],
    },
}
keep = ["name", "amenity", "leisure", "landuse", "natural", "operator", "isced:level", "capacity", "geometry"]
for layer, tags in osm_layers.items():
    features = osmnx.features_from_polygon(study_area, tags=tags).reset_index()
    if layer != "greenspace":
        # use one point per school/practice/charger, even if it is mapped as a polygon
        features["geometry"] = features.to_crs(CRS).representative_point().to_crs("EPSG:4326")
    else:
        features = features[features.geom_type.isin(["Polygon", "MultiPolygon"])]
    features = features[[c for c in ["element", "id", *keep] if c in features.columns]]
    features.to_crs(CRS).to_file(DATA / "osm.gpkg", layer=layer, driver="GPKG")
    print(f"  {layer}: {len(features)}")

caz = osmnx.features_from_place("Bristol, England", tags={"boundary": "low_emission_zone"}).reset_index()
caz = caz[caz.name == "Bristol Clean Air Zone"][["element", "id", "name", "geometry"]]
caz.to_crs(CRS).to_file(DATA / "osm.gpkg", layer="clean_air_zone", driver="GPKG")
print(f"  clean_air_zone: {len(caz)}")


# ---------------------------------------------------------------------------
# 5. The drivable road network, with speeds and travel times
# ---------------------------------------------------------------------------
print("downloading the road network (this takes a while)...")
area_with_margin = lsoas.union_all().buffer(2_000)  # 2km, so routes near the edge aren't cut off
area_with_margin = geopandas.GeoSeries([area_with_margin], crs=CRS).to_crs("EPSG:4326").iloc[0]
roads = osmnx.graph_from_polygon(area_with_margin, network_type="drive")
roads = osmnx.truncate.largest_component(roads, strongly=True)
roads = osmnx.routing.add_edge_speeds(roads)
roads = osmnx.routing.add_edge_travel_times(roads)
osmnx.save_graphml(roads, DATA / "roads.graphml")
with open(DATA / "roads.graphml", "rb") as raw, gzip.open(DATA / "roads.graphml.gz", "wb") as compressed:
    shutil.copyfileobj(raw, compressed)
(DATA / "roads.graphml").unlink()
print(f"  {roads.number_of_nodes():,} nodes, {roads.number_of_edges():,} edges")


# ---------------------------------------------------------------------------
# 6. Driving distance and time between every pair of LSOAs, measured between
#    the road nodes nearest to each LSOA's representative point
# ---------------------------------------------------------------------------
print("computing LSOA-to-LSOA driving costs...")
points = lsoas.representative_point().to_crs("EPSG:4326")
nodes = osmnx.distance.nearest_nodes(roads, points.x.values, points.y.values)
records = []
for origin, origin_node in zip(lsoas.lsoa21cd, nodes):
    distance = networkx.single_source_dijkstra_path_length(roads, origin_node, weight="length")
    time = networkx.single_source_dijkstra_path_length(roads, origin_node, weight="travel_time")
    for destination, destination_node in zip(lsoas.lsoa21cd, nodes):
        records.append((origin, destination, distance[destination_node], time[destination_node]))
costs = pandas.DataFrame.from_records(
    records, columns=["origin", "destination", "distance_m", "time_s"]
)
costs[["distance_m", "time_s"]] = costs[["distance_m", "time_s"]].round(1)
costs.to_parquet(DATA / "lsoa_costs.parquet", index=False)
print(f"  {len(costs):,} pairs")


# ---------------------------------------------------------------------------
# 7. Sources, licences, and the checksum registry
# ---------------------------------------------------------------------------
(DATA / "README.md").write_text(
    """# Workshop data

Built by `get-data.py` for the *Introduction to Spatial Optimisation* workshop.

## Sources and licences

- **LSOA boundaries (December 2021) and the ONS Postcode Directory** (November 2026):
  Office for National Statistics, Open Geography Portal. Source: Office for National
  Statistics licensed under the Open Government Licence v3.0. Contains OS data
  © Crown copyright and database right 2026.
- **Census 2021 tables TS007A (age), TS044 (accommodation type), TS045 (car or van
  availability)**: Office for National Statistics, via nomis. Open Government Licence v3.0.
- **Schools, GP practices, EV charging stations, green space, the Bristol Clean Air
  Zone, and the road network**: © OpenStreetMap contributors, available under the Open
  Database Licence (ODbL) v1.0. See https://www.openstreetmap.org/copyright. Derived
  databases built from these files must also be shared under the ODbL.
"""
)

with open("./data-registry.txt", "w") as registry:
    for path in sorted(DATA.iterdir()):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        registry.write(f"{path.name} sha256:{digest}\n")
print("done! wrote data-registry.txt")
