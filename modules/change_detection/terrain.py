"""Context layers. WorldCover labels are a dated reference, not change labels."""
import math
import numpy as np


def tile(lat, lon):
    return f"{'N' if lat>=0 else 'S'}{abs(lat):02d}{'E' if lon>=0 else 'W'}{abs(lon):03d}"


def context(point, crs, grid):
    import rasterio
    from rasterio.vrt import WarpedVRT
    lat, lon = map(math.floor,point)
    dem = "Copernicus_DSM_COG_10_"+tile(lat,lon).replace("E","_00_E").replace("W","_00_W")+"_00_DEM"
    world = tile(lat//3*3, lon//3*3)
    urls = [f"https://copernicus-dem-30m.s3.amazonaws.com/{dem}/{dem}.tif",
            f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{world}_Map.tif"]
    arrays = []
    for i,url in enumerate(urls):
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",GDAL_HTTP_TIMEOUT="20"), rasterio.open(url) as src:
            with WarpedVRT(src,crs=crs,transform=grid,height=400,width=400,
                           dtype="float32",nodata=-9999,
                           resampling=rasterio.enums.Resampling.nearest if i else rasterio.enums.Resampling.bilinear) as view:
                arrays.append(view.read(1,masked=True).filled(np.nan))
    return arrays


def analyse(pre,post,dem,cover):
    from scipy.ndimage import label
    def ndvi(data):
        r,n = data[:,:,0],data[:,:,3]
        return (n-r)/np.maximum(n+r,.001)
    before,after = ndvi(pre[1]),ndvi(post[1])
    dy,dx = np.gradient(dem,10)
    slope = np.degrees(np.arctan(np.hypot(dx,dy)))
    valid = pre[3] & post[3] & np.isfinite(slope) & np.isfinite(cover)
    if not valid.any():
        raise ValueError("No usable overlap with the terrain tile.")
    raw = (valid & (slope>=20) & (before>.45) & (before-after>.3) &
           (post[2]==5) & (pre[2]==4) & ~np.isin(cover,[50,80]))
    ids,_ = label(raw)
    candidate = raw & (np.bincount(ids.ravel())[ids]>=12)
    return slope, valid, candidate
