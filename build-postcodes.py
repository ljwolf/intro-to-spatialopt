"""
Rebuild ./uk_postcodes.csv from the ONS Postcode Directory (ONSPD).

Each row is a postcode district (the "outward" part of a postcode, like BS8),
located at the mean position of all of its live, geographic, small-user
postcodes. Districts with no such postcodes (retired districts, or PO-box-only
districts like BS98) are dropped.

`population` is the Census 2021 usual resident population of the district,
built from output area (OA) counts on nomis: each OA's population is shared
equally among its postcodes. nomis only covers England & Wales, so the file
only covers England & Wales. `demand` is the square root of `population`, so
that very large districts do not completely dominate the teaching examples.

Usage:

    python build-postcodes.py path/to/ONSPD_<MONTH>_<YEAR>.zip

The ONSPD can be downloaded from the ONS Open Geography Portal:
https://geoportal.statistics.gov.uk/ (search "ONS Postcode Directory").
"""

import io
import sys
import zipfile

import numpy
import pandas
import pyproj

onspd_zip = sys.argv[1]
columns = ["pcds", "doterm", "usrtypind", "gridind", "lat", "long", "oa21cd"]

# read every postcode area's file from the ONSPD zip
records = []
with zipfile.ZipFile(onspd_zip) as archive:
    for name in archive.namelist():
        if "multi_csv/" in name and name.endswith(".csv"):
            with archive.open(name) as f:
                records.append(
                    pandas.read_csv(
                        io.TextIOWrapper(f, encoding="latin-1"),
                        usecols=columns,
                        dtype={"pcds": str, "doterm": str, "usrtypind": str, "gridind": str, "oa21cd": str},
                    )
                )
onspd = pandas.concat(records, ignore_index=True)

# keep postcodes that are:
is_live = onspd.doterm.isna()  # still in use (no termination date),
is_small_user = onspd.usrtypind == "0"  # residential/small business,
has_location = onspd.gridind != "9"  # and actually located somewhere
live = onspd[is_live & is_small_user & has_location].copy()
live["outward"] = live.pcds.str.split(" ").str[0]

# locate each district at the mean position of its postcodes
districts = (
    live.groupby("outward")[["lat", "long"]]
    .mean()
    .rename(columns={"long": "lon"})
    .reset_index()
)
to_bng = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
easting, northing = to_bng.transform(districts.lon.values, districts.lat.values)
districts["easting"] = numpy.round(easting).astype(int)
districts["northing"] = numpy.round(northing).astype(int)

# get the Census 2021 usual resident population of every output area (OA)
# in England & Wales from nomis, 25,000 rows at a time
nomis = (
    "https://www.nomisweb.co.uk/api/v01/dataset/NM_2021_1.data.csv"
    "?geography=TYPE150&c2021_restype_3=0&measures=20100"
    "&select=geography_code,obs_value"
)
pages = []
offset = 0
while True:
    page = pandas.read_csv(f"{nomis}&RecordOffset={offset}")
    if page.empty:
        break
    pages.append(page)
    offset += 25_000
oa_population = (
    pandas.concat(pages).drop_duplicates("GEOGRAPHY_CODE").set_index("GEOGRAPHY_CODE").OBS_VALUE
)

# share each OA's population equally among its live postcodes,
# then add those shares up by district
live = live[live.oa21cd.isin(oa_population.index)].copy()
live["population"] = live.oa21cd.map(oa_population) / live.groupby("oa21cd").pcds.transform("size")
population = live.groupby("outward").population.sum()

# demand is the square root of population, so that very large districts
# do not completely dominate the problems we solve with this data
districts = districts[districts.outward.isin(population.index)].copy()
districts["population"] = districts.outward.map(population).round().astype(int)
districts["demand"] = numpy.sqrt(districts.population)

districts = districts[["outward", "easting", "northing", "lat", "lon", "population", "demand"]]
districts = districts.sort_values("outward").reset_index(drop=True)
districts.to_csv("./uk_postcodes.csv", index=False)

print(f"kept {len(districts)} districts in England & Wales")
print(f"total population: {districts.population.sum():,}")
