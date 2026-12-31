"""Earth Search Sentinel-2 L2A windows on one local metric grid."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from urllib.parse import urlparse

import numpy as np
import requests
from PIL import Image


def photo_location(file):
    if file.read(4) in (b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+"):
        from rasterio.io import MemoryFile
        from rasterio.warp import transform
        file.seek(0)
        with MemoryFile(file.read()) as mem, mem.open() as src:
            if src.crs:
                x, y = src.transform * (src.width / 2, src.height / 2)
                lon, lat = transform(src.crs, "EPSG:4326", [x], [y])
                return lat[0], lon[0]
    file.seek(0)
    with Image.open(file) as im:
        gps = im.getexif().get_ifd(34853)
        if not gps:
            return None

        def degrees(key, refs):
            ref = gps[key - 1]
            if isinstance(ref, bytes):
                ref = ref.decode()
            d, m, s = map(float, gps[key])
            if ref not in list(refs) or not (0 <= m < 60 and 0 <= s < 60):
                raise ValueError("Invalid GPS metadata")
            return (d + m / 60 + s / 3600) * (1 if ref == refs[0] else -1)

        lat, lon = degrees(2, "NS"), degrees(4, "EW")
        if abs(lat) <= 90 and abs(lon) <= 180:
            return lat, lon
        raise ValueError("GPS coordinates out of range")


def search(point, start, end):
    lat, lon = point
    params = dict(collections="sentinel-2-l2a", limit=60,
                  bbox=f"{lon-.001},{lat-.001},{lon+.001},{lat+.001}",
                  datetime=f"{start}T00:00:00Z/{end}T23:59:59Z")
    r = requests.get("https://earth-search.aws.element84.com/v1/search",
                     params=params, timeout=25)
    r.raise_for_status()
    return sorted(r.json()["features"], key=lambda f: f["properties"]["eo:cloud_cover"])


def windows(point, day, span, today):
    if day > today:
        raise ValueError("Choose a past event.")
    return (search(point, day - timedelta(days=span), day - timedelta(days=1)),
            search(point, day, min(today, day + timedelta(days=span-1))))


def read_scene(scene, point):
    import rasterio
    from rasterio.warp import transform
    from rasterio.vrt import WarpedVRT
    from rasterio.transform import from_origin

    lat, lon = point
    crs = f"EPSG:{(32600 if lat >= 0 else 32700) + min(60, int((lon+180)//6)+1)}"
    x, y = transform("EPSG:4326", crs, [lon], [lat])
    grid = from_origin(round(x[0]/10)*10-2000, round(y[0]/10)*10+2000, 10, 10)

    def read(key):
        asset = scene["assets"][key]
        url = asset["href"]
        if urlparse(url).netloc != "sentinel-cogs.s3.us-west-2.amazonaws.com" or not url.startswith("https://"):
            raise ValueError("Unsupported imagery host")
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="25",
                          GDAL_HTTP_MAX_RETRY="1"), rasterio.open(url) as src:
            with WarpedVRT(src, crs=crs, transform=grid, width=400, height=400, nodata=0) as vrt:
                band = vrt.read(1)
        if key == "scl":
            return band
        info = asset["raster:bands"][0]
        offset = 0 if scene["properties"].get("earthsearch:boa_offset_applied") else info.get("offset", 0)
        return np.where(band == 0, np.nan, band.astype("float32") * info["scale"] + offset)

    with ThreadPoolExecutor(4) as pool:
        r, g, b, nir, swir, scl = pool.map(read, ("red", "green", "blue", "nir", "swir16", "scl"))
    data = np.stack([r, g, b, nir, swir], axis=-1)
    valid = np.isin(scl, [4, 5, 6]) & np.isfinite(data).all(axis=2)
    rgb = np.clip(np.nan_to_num(data[:, :, :3]) * 850, 0, 255).astype("uint8")
    return rgb, data, scl, valid, crs, grid


def water_change(pre, post):
    """Conservative new-water screen. SCL 5 includes roofs, rock and soil."""
    from scipy.ndimage import binary_dilation, label

    def water(scene):
        _, data, scl, valid, *_ = scene
        green, nir, swir = data[:, :, 1], data[:, :, 3], data[:, :, 4]
        mndwi = (green - swir) / np.maximum(green + swir, 1e-5)
        return valid & (scl == 6) & (mndwi > .15) & (green > nir) & (swir < .12)

    before, after = water(pre), water(post)
    clear = pre[3] & post[3]
    if clear.mean() < .6:
        raise ValueError("Under 60% usable overlap. Choose clearer scenes covering the full area.")
    candidate = after & clear & ~binary_dilation(pre[2] == 6, iterations=2)
    ids, _ = label(candidate)
    new = candidate & (np.bincount(ids.ravel())[ids] >= 9)
    mask = np.zeros(clear.shape, dtype="uint8")
    mask[before & after] = 1
    mask[new] = 2
    mask[~clear] = 255
    return mask


def example():
    """Modified Copernicus Sentinel data (2024), two 4 km Rishikesh windows."""
    from pathlib import Path
    from rasterio.transform import Affine

    result = []
    path = Path(__file__).resolve().parents[2] / "data/examples/rishikesh.npz"
    with np.load(path, allow_pickle=False) as bundle:
        for i in ("0", "1"):
            bands = bundle[i+"bands"].astype("float32")
            bands[bands == -9999] = np.nan
            bands /= 10000
            scl = bundle[i+"scl"]
            valid = np.isin(scl, [4, 5, 6]) & np.isfinite(bands).all(axis=2)
            rgb = np.clip(np.nan_to_num(bands[:, :, :3])*850, 0, 255).astype("uint8")
            result.append((rgb, bands, scl, valid, "EPSG:32644", Affine(*bundle[i+"affine"])))
    return result
