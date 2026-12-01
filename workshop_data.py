"""
Download the workshop data.

The data are published as files on the GitHub release named DATA_VERSION, and
are downloaded the first time you ask for them. After that, they are read from
a cache on your computer, so you only need an internet connection once.

    from workshop_data import fetch
    lsoas = geopandas.read_file(fetch("lsoas.gpkg"))

If you have built the data yourself with `get-data.py`, the files in ./data/
are used instead.
"""

import gzip
import shutil
from pathlib import Path

import pooch

DATA_VERSION = "data-v1"
HERE = Path(__file__).parent

_fetcher = pooch.create(
    path=pooch.os_cache("intro-to-spatialopt") / DATA_VERSION,
    base_url=f"https://github.com/ljwolf/intro-to-spatialopt/releases/download/{DATA_VERSION}/",
    registry=None,
)
_fetcher.load_registry(HERE / "data-registry.txt")


def fetch(name):
    """
    Return the local path to a workshop data file, downloading it if needed.
    Compressed files (ending in .gz) are decompressed, and the path to the
    decompressed file is returned.
    """
    local = HERE / "data" / name
    if local.exists() and not name.endswith(".gz"):
        return str(local)
    if local.exists():
        # decompress our own copy into the cache, rather than next to it
        decompressed = Path(_fetcher.abspath) / name.removesuffix(".gz")
        if not decompressed.exists():
            decompressed.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(local, "rb") as source, open(decompressed, "wb") as target:
                shutil.copyfileobj(source, target)
        return str(decompressed)
    if name.endswith(".gz"):
        return _fetcher.fetch(name, processor=pooch.Decompress(), progressbar=True)
    return _fetcher.fetch(name, progressbar=True)
