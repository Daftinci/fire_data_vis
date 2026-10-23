"""Natural Earth boundaries and the Indonesia filter."""
import urllib.request

import geopandas as gpd

from .config import NE_CACHE_DIR, NE_COUNTRIES_URL, NE_LAND_URL


def _read_natural_earth(url):
    """Read a Natural Earth zip, downloading it to the local cache on first use."""
    path = NE_CACHE_DIR / url.rsplit("/", 1)[-1]
    if not path.exists():
        NE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, path)
    return gpd.read_file(path)


def load_land():
    """World land polygons (used as the map background)."""
    return _read_natural_earth(NE_LAND_URL)


def load_indonesia():
    """Indonesia's border polygon (ADM0_A3 == IDN)."""
    countries = _read_natural_earth(NE_COUNTRIES_URL)
    return countries[countries["ADM0_A3"] == "IDN"]


def filter_inside(df, polygon):
    """Keep only the rows of df whose longitude/latitude fall inside the polygon.

    The join runs on a plain point table and the result selects rows from df by position,
    so df keeps its datetime index and columns untouched.
    """
    points = gpd.GeoDataFrame(
        geometry=gpd.points_from_xy(df["longitude"], df["latitude"]),
        crs="EPSG:4326",
    )
    inside = points.sjoin(polygon[["geometry"]], predicate="within", how="inner").index.unique()
    return df.iloc[sorted(inside)]
