"""
ISRO Bhuvan Satellite Data Integration Module.

Bhuvan (https://bhuvan.nrsc.gov.in/) is ISRO's geoportal that provides:
  - WMS/WMTS tile services for satellite imagery layers
  - Thematic map layers (LULC, flood, disaster)
  - India-specific satellite products (Resourcesat, Cartosat, INSAT)

This module integrates Bhuvan's publicly available OGC-compliant services
(WMS, WMTS) which do NOT require authentication for base layers, plus
the Bhoonidhi catalog search for ordering imagery.

NOTE: Bhuvan tiles provide *rendered imagery* (map images), not raw satellite
data products. For raw GeoTIFF imagery, users must register at Bhoonidhi
(https://bhoonidhi.nrsc.gov.in/) and download manually.
"""
import sys
import io
import math
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import SATELLITE_DATA_DIR, get_logger
from database.db_manager import insert_satellite_image, execute_query

logger = get_logger(__name__)


# ============================================================
# BHUVAN ENDPOINT CONFIGURATION
# ============================================================
# Bhuvan provides two main tile services:
#   1. GMAPS tile service (vec1) — WORKS RELIABLY for satellite imagery
#   2. OGC WMS service (vec2) — only supports vector/thematic layers
#
# The GMAPS endpoint on vec1 is what powers Folium/Leaflet map tiles
# and is the most reliable way to fetch Bhuvan satellite imagery.

BHUVAN_GMAPS_BASE = "https://bhuvan-vec1.nrsc.gov.in/bhuvan/gwc/service/gmaps"
BHUVAN_WMS_BASE = "https://bhuvan-vec2.nrsc.gov.in/bhuvan/wms"

# Official Bhuvan imagery tile URLs for Folium/Leaflet map overlays
BHUVAN_TILE_LAYERS = {
    "bhuvan_satellite": {
        "name": "Bhuvan Satellite Imagery (Resourcesat)",
        "url": "https://bhuvan-vec1.nrsc.gov.in/bhuvan/gwc/service/gmaps?layers=india3&zoom={z}&x={x}&y={y}",
        "attribution": "ISRO Bhuvan | NRSC",
        "description": "Resourcesat/Cartosat natural color satellite imagery of India",
    },
    "bhuvan_hybrid": {
        "name": "Bhuvan Hybrid (Satellite + Labels)",
        "url": "https://bhuvan-vec1.nrsc.gov.in/bhuvan/gwc/service/gmaps?layers=Bhuvan_LibyaIndia3Hybrid&zoom={z}&x={x}&y={y}",
        "attribution": "ISRO Bhuvan | NRSC",
        "description": "Satellite imagery with place names and administrative boundaries",
    },
}

# WMS layers for thematic/disaster data (vec2 only supports these vector layers)
BHUVAN_WMS_LAYERS = {
    "india_state_boundary": {
        "layer": "india_state_boundary",
        "title": "India State Boundaries",
        "category": "Administrative",
    },
    "india_district_boundary": {
        "layer": "india_district_boundary",
        "title": "India District Boundaries",
        "category": "Administrative",
    },
    "india_village": {
        "layer": "india_village",
        "title": "India Village Boundaries",
        "category": "Administrative",
    },
    "lulc50k_1112": {
        "layer": "lulc50k_1112",
        "title": "Land Use / Land Cover (1:50K, 2011-12)",
        "category": "Thematic",
    },
    "flood_affected_area": {
        "layer": "flood_affected_area",
        "title": "Flood Affected Areas",
        "category": "Disaster",
    },
}

# Bhoonidhi catalog — requires registration
BHOONIDHI_CATALOG_URL = "https://bhoonidhi.nrsc.gov.in/"
BHOONIDHI_INFO = {
    "description": "ISRO's satellite data distribution portal",
    "registration_url": "https://bhoonidhi.nrsc.gov.in/register",
    "available_satellites": [
        "Resourcesat-2/2A (LISS-III, LISS-IV, AWiFS)",
        "Cartosat-1/2/2S/3 (PAN, MX)",
        "RISAT-1/1A (C-band SAR)",
        "EOS-04 (RISAT-1A, SAR)",
        "Oceansat-3",
        "INSAT-3D/3DR (meteorological)",
        "HySIS (Hyperspectral)",
    ],
    "note": "Free registration required. Some products are free for "
            "Indian academic/government users. Ordering is manual.",
}


# ============================================================
# TILE MATH — Convert lat/lon to Google Maps tile coordinates
# ============================================================
def _lat_lon_to_tile(lat: float, lon: float, zoom: int) -> Tuple[int, int]:
    """Convert WGS84 lat/lon to Google Maps tile (x, y) at given zoom."""
    n = 2 ** zoom
    x = int((lon + 180.0) / 360.0 * n)
    lat_rad = math.radians(lat)
    y = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return x, y


def _choose_zoom_for_radius(radius_km: float) -> int:
    """Pick a zoom level so the radius fits nicely in a tile grid."""
    # Approx ground resolution at equator per zoom level (km per 256px tile)
    # zoom 6 ≈ 600km, 7 ≈ 300km, 8 ≈ 150km, 9 ≈ 75km, 10 ≈ 37km,
    # 11 ≈ 19km, 12 ≈ 9km, 13 ≈ 5km, 14 ≈ 2.4km
    if radius_km >= 100:
        return 7
    elif radius_km >= 50:
        return 8
    elif radius_km >= 25:
        return 9
    elif radius_km >= 12:
        return 10
    elif radius_km >= 6:
        return 11
    elif radius_km >= 3:
        return 12
    else:
        return 13


class BhuvanSatelliteClient:
    """
    Client for ISRO Bhuvan satellite services.
    
    Capabilities:
    1. Fetch satellite tiles for any Indian location (no auth needed)
    2. Provide Folium tile layer URLs for map overlays
    3. Stitch multiple tiles into composite images for export
    4. Query available Bhuvan layers
    5. Guide users to Bhoonidhi for raw satellite data ordering
    """

    def __init__(self):
        self.gmaps_base = BHUVAN_GMAPS_BASE
        self.wms_base = BHUVAN_WMS_BASE
        self.tile_layers = BHUVAN_TILE_LAYERS
        self.wms_layers = BHUVAN_WMS_LAYERS

    # ────────────────────────────────────────────────
    # 1. Tile-based Fetch — Reliable satellite imagery
    # ────────────────────────────────────────────────
    def fetch_tile(self, x: int, y: int, zoom: int,
                   layer: str = "india3") -> Dict[str, Any]:
        """
        Fetch a single Bhuvan GMAPS tile (256×256 PNG).

        Args:
            x, y: Tile coordinates.
            zoom: Zoom level (1-14).
            layer: Bhuvan layer name.

        Returns:
            Dict with 'image_data' (bytes) on success, or error info.
        """
        try:
            import requests
        except ImportError:
            return {"status": "error", "message": "requests library required"}

        url = f"{self.gmaps_base}?layers={layer}&zoom={zoom}&x={x}&y={y}"
        try:
            resp = requests.get(url, timeout=30)
            content_type = resp.headers.get("Content-Type", "")
            if resp.status_code == 200 and "image" in content_type:
                return {
                    "status": "success",
                    "image_data": resp.content,
                    "content_type": content_type,
                    "tile_x": x, "tile_y": y, "zoom": zoom,
                }
            elif resp.status_code == 200:
                return {
                    "status": "error",
                    "message": f"Server returned {content_type} instead of image",
                    "detail": resp.text[:300] if "xml" in content_type else "",
                }
            else:
                return {"status": "error", "message": f"HTTP {resp.status_code}"}
        except requests.exceptions.ConnectionError:
            return {"status": "offline",
                    "message": "Cannot reach Bhuvan. Check internet connection."}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def fetch_composite_image(
        self,
        lat: float,
        lon: float,
        radius_km: float = 10.0,
        grid_size: int = 3,
        layer: str = "india3",
    ) -> Dict[str, Any]:
        """
        Fetch a composite satellite image by downloading a grid of tiles
        around the given lat/lon and stitching them together.

        Args:
            lat, lon: Center coordinates (WGS84).
            radius_km: Radius — used to auto-select zoom level.
            grid_size: NxN grid of tiles (default 3×3 = 768×768 px).
            layer: Bhuvan layer name.

        Returns:
            Dict with stitched 'image_data' (PNG bytes) on success.
        """
        try:
            import requests
            from PIL import Image
        except ImportError as e:
            return {"status": "error",
                    "message": f"Required library missing: {e.name}"}

        zoom = _choose_zoom_for_radius(radius_km)
        cx, cy = _lat_lon_to_tile(lat, lon, zoom)

        # Calculate tile grid around center
        half = grid_size // 2
        tile_size = 256
        composite = Image.new("RGB", (grid_size * tile_size, grid_size * tile_size))
        tiles_fetched = 0
        tiles_failed = 0

        for dy in range(grid_size):
            for dx in range(grid_size):
                tx = cx - half + dx
                ty = cy - half + dy
                result = self.fetch_tile(tx, ty, zoom, layer)
                if result["status"] == "success":
                    tile_img = Image.open(io.BytesIO(result["image_data"]))
                    composite.paste(tile_img, (dx * tile_size, dy * tile_size))
                    tiles_fetched += 1
                elif result["status"] == "offline":
                    return result  # Network is down, stop immediately
                else:
                    tiles_failed += 1
                    logger.warning(f"Tile ({tx},{ty}) z{zoom} failed: {result.get('message')}")

        if tiles_fetched == 0:
            return {"status": "error",
                    "message": "Could not fetch any tiles from Bhuvan"}

        # Convert to PNG bytes
        buf = io.BytesIO()
        composite.save(buf, format="PNG")
        png_bytes = buf.getvalue()
        total_px = grid_size * tile_size

        return {
            "status": "success",
            "image_data": png_bytes,
            "content_type": "image/png",
            "width": total_px,
            "height": total_px,
            "zoom": zoom,
            "grid": f"{grid_size}x{grid_size}",
            "tiles_fetched": tiles_fetched,
            "tiles_failed": tiles_failed,
            "center_tile": (cx, cy),
            "layer": layer,
            "source": "ISRO Bhuvan Satellite Tiles",
            "note": "Rendered satellite tiles — not raw satellite data",
        }

    # ────────────────────────────────────────────────
    # 2. Legacy WMS GetMap (thematic layers only)
    # ────────────────────────────────────────────────
    def fetch_wms_image(
        self,
        bbox: Tuple[float, float, float, float],
        layer: str = "india_state_boundary",
        width: int = 512,
        height: int = 512,
        srs: str = "EPSG:4326",
        img_format: str = "image/png",
    ) -> Dict[str, Any]:
        """
        Fetch a WMS GetMap image from Bhuvan for thematic/vector layers.

        NOTE: The WMS endpoint only supports vector/thematic layers
        (boundaries, LULC, flood areas). For satellite imagery, use
        fetch_composite_image() which uses the reliable GMAPS tile service.

        Args:
            bbox: (west, south, east, north) in decimal degrees.
            layer: WMS layer name (e.g. 'india_state_boundary').
            width, height: Image dimensions in pixels.
            srs: Spatial reference system.
            img_format: Output format.

        Returns:
            Dict with 'image_data' (bytes), metadata, or error.
        """
        try:
            import requests
        except ImportError:
            return {"status": "error", "message": "requests library required"}

        params = {
            "SERVICE": "WMS",
            "VERSION": "1.1.1",
            "REQUEST": "GetMap",
            "LAYERS": layer,
            "BBOX": f"{bbox[0]},{bbox[1]},{bbox[2]},{bbox[3]}",
            "WIDTH": width,
            "HEIGHT": height,
            "SRS": srs,
            "FORMAT": img_format,
            "STYLES": "",
        }

        try:
            resp = requests.get(self.wms_base, params=params, timeout=30)
            content_type = resp.headers.get("Content-Type", "")
            if resp.status_code == 200 and "image" in content_type:
                return {
                    "status": "success",
                    "image_data": resp.content,
                    "content_type": content_type,
                    "width": width,
                    "height": height,
                    "bbox": bbox,
                    "layer": layer,
                    "source": "ISRO Bhuvan WMS",
                    "note": "Rendered WMS tile — not raw satellite data",
                }
            elif resp.status_code == 200:
                return {
                    "status": "error",
                    "message": (f"Layer '{layer}' not available on Bhuvan WMS. "
                                "The WMS endpoint supports vector/thematic layers only."),
                    "response_text": resp.text[:500],
                }
            else:
                return {"status": "error", "message": f"HTTP {resp.status_code}"}
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
            return {
                "status": "offline",
                "message": "Cannot reach Bhuvan WMS service. Check internet connection.",
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ────────────────────────────────────────────────
    # 3. Fetch satellite image for a disaster location
    # ────────────────────────────────────────────────
    def fetch_disaster_area_image(
        self,
        lat: float,
        lon: float,
        radius_km: float = 10.0,
        event_id: str = None,
        save: bool = True,
    ) -> Dict[str, Any]:
        """
        Fetch Bhuvan satellite imagery centered on a disaster location.
        Uses the GMAPS tile service (reliable) rather than WMS.

        Args:
            lat, lon: Center coordinates.
            radius_km: Radius around center to capture (in km).
            event_id: Disaster event ID to link in database.
            save: Whether to save the image to disk and database.

        Returns:
            Dict with image data, file path, metadata.
        """
        # Use tile-based composite (reliable — GMAPS endpoint)
        result = self.fetch_composite_image(
            lat, lon, radius_km, grid_size=3, layer="india3")

        if result["status"] != "success" or not save:
            return result

        # Save to disk
        save_dir = SATELLITE_DATA_DIR / (event_id or "bhuvan_cache")
        save_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"bhuvan_sat_{lat:.4f}_{lon:.4f}_{timestamp}.png"
        save_path = save_dir / filename

        with open(save_path, "wb") as f:
            f.write(result["image_data"])

        result["file_path"] = str(save_path)
        result["file_name"] = filename
        logger.info(f"Saved Bhuvan image: {save_path}")

        # Register in database if event_id provided
        if event_id:
            img_id = insert_satellite_image({
                "event_id": event_id,
                "source_satellite": "ISRO Bhuvan (Resourcesat/Cartosat)",
                "satellite_type": "Optical",
                "acquisition_date": datetime.now().strftime("%Y-%m-%d"),
                "file_path": str(save_path),
                "file_name": filename,
                "image_type": "Satellite Tile Composite",
                "bands": "3",
                "width": result["width"],
                "height": result["height"],
                "crs": "EPSG:4326",
                "verification_status": "Bhuvan Tile Composite — Rendered Visualization (Not Raw Data)",
            })
            result["image_id"] = img_id
            result["database_registered"] = True

        return result

    # ────────────────────────────────────────────────
    # 4. Available layers catalog
    # ────────────────────────────────────────────────
    def get_available_layers(self) -> List[Dict[str, str]]:
        """List all configured Bhuvan WMS layers."""
        layers = []
        for key, info in self.wms_layers.items():
            layers.append({
                "layer_id": key,
                "layer_name": info["layer"],
                "title": info["title"],
                "category": info["category"],
                "wms_url": self.wms_base,
            })
        return layers

    # ────────────────────────────────────────────────
    # 5. Folium tile layer for map overlays
    # ────────────────────────────────────────────────
    def get_folium_tile_layer(self, layer_key: str = "bhuvan_satellite") -> Dict[str, str]:
        """Get tile URL and attribution for Folium map overlay."""
        if layer_key in self.tile_layers:
            return self.tile_layers[layer_key]
        return self.tile_layers["bhuvan_satellite"]

    def add_bhuvan_layer_to_map(self, folium_map, layer_key: str = "bhuvan_satellite"):
        """Add Bhuvan satellite tile layer to an existing Folium map."""
        import folium
        layer_info = self.get_folium_tile_layer(layer_key)
        folium.TileLayer(
            tiles=layer_info["url"],
            attr=layer_info["attribution"],
            name=layer_info["name"],
            overlay=True,
            control=True,
        ).add_to(folium_map)
        return folium_map

    # ────────────────────────────────────────────────
    # 6. WMS GetCapabilities (discover layers)
    # ────────────────────────────────────────────────
    def get_capabilities(self) -> Dict[str, Any]:
        """
        Query Bhuvan WMS GetCapabilities to discover available layers.
        Returns parsed summary or error.
        """
        try:
            import requests
            resp = requests.get(self.wms_base, params={
                "SERVICE": "WMS", "VERSION": "1.1.1", "REQUEST": "GetCapabilities"
            }, timeout=30)
            if resp.status_code == 200:
                # Parse XML to extract layer names
                import xml.etree.ElementTree as ET
                root = ET.fromstring(resp.text)
                ns = {"wms": "http://www.opengis.net/wms"}
                layers = []
                for layer_elem in root.iter("Layer"):
                    name = layer_elem.find("Name")
                    title = layer_elem.find("Title")
                    if name is not None and name.text:
                        layers.append({
                            "name": name.text,
                            "title": title.text if title is not None else name.text,
                        })
                return {
                    "status": "success",
                    "total_layers": len(layers),
                    "layers": layers[:50],  # Return first 50
                    "source": "Bhuvan WMS GetCapabilities",
                }
            return {"status": "error", "message": f"HTTP {resp.status_code}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ────────────────────────────────────────────────
    # 7. Bhoonidhi guidance (raw data ordering)
    # ────────────────────────────────────────────────
    @staticmethod
    def get_bhoonidhi_info() -> Dict[str, Any]:
        """Return information about ISRO Bhoonidhi for raw data download."""
        return {
            **BHOONIDHI_INFO,
            "access_steps": [
                "1. Register at https://bhoonidhi.nrsc.gov.in/register",
                "2. Login and go to 'Order Data'",
                "3. Select satellite (e.g., Resourcesat-2A, RISAT-1A)",
                "4. Draw area of interest on map or enter coordinates",
                "5. Select date range",
                "6. Browse available scenes and add to cart",
                "7. Submit order — processing may take 24-48 hours",
                "8. Download processed data (GeoTIFF) from 'My Orders'",
            ],
            "recommended_for_disasters": {
                "floods": "RISAT-1A (SAR, C-band) — works through clouds",
                "landslides": "Cartosat-2S (PAN, 0.6m resolution)",
                "earthquakes": "Resourcesat-2A (LISS-IV, 5.8m multispectral)",
                "cyclones": "INSAT-3D/3DR (meteorological, every 30 min)",
                "forest_fires": "Resourcesat-2A (AWiFS, thermal bands)",
            },
        }

    # ────────────────────────────────────────────────
    # 8. Street-level current image and an older archive
    # ────────────────────────────────────────────────
    def fetch_xyz_mosaic(
        self,
        url_template: str,
        lat: float,
        lon: float,
        zoom: int = 17,
        grid_size: int = 3,
    ) -> Dict[str, Any]:
        """
        Stitch an XYZ tile mosaic centred on lat/lon.

        Zoom 17–18 is street-block scale. Bhuvan regional tiles stop around
        zoom 13, which is why a coordinate lookup looked like a plain map.
        """
        try:
            import requests
            from PIL import Image
        except ImportError as e:
            return {"status": "error", "message": f"Required library missing: {e.name}"}

        zoom = int(max(10, min(19, zoom)))
        grid_size = int(max(1, min(5, grid_size)))
        cx, cy = _lat_lon_to_tile(lat, lon, zoom)
        half = grid_size // 2
        tile_px = 256
        composite = Image.new("RGB", (grid_size * tile_px, grid_size * tile_px), (30, 41, 59))
        fetched = 0
        failed = 0
        headers = {"User-Agent": "DisasterIntelligenceSystem/1.0 (academic; local)"}

        for dy in range(grid_size):
            for dx in range(grid_size):
                tx = cx - half + dx
                ty = cy - half + dy
                url = url_template.format(z=zoom, x=tx, y=ty)
                try:
                    resp = requests.get(url, timeout=25, headers=headers)
                    ctype = resp.headers.get("Content-Type", "")
                    if resp.status_code == 200 and "image" in ctype and len(resp.content) > 500:
                        tile_img = Image.open(io.BytesIO(resp.content)).convert("RGB")
                        composite.paste(tile_img, (dx * tile_px, dy * tile_px))
                        fetched += 1
                    else:
                        failed += 1
                except Exception as exc:
                    failed += 1
                    logger.warning(f"Tile fetch failed {url}: {exc}")

        if fetched == 0:
            return {"status": "error", "message": "No imagery tiles could be downloaded for this location."}

        buf = io.BytesIO()
        composite.save(buf, format="PNG")
        return {
            "status": "success",
            "image_data": buf.getvalue(),
            "width": grid_size * tile_px,
            "height": grid_size * tile_px,
            "zoom": zoom,
            "grid": f"{grid_size}x{grid_size}",
            "tiles_fetched": fetched,
            "tiles_failed": failed,
            "center_tile": (cx, cy),
        }

    def _wayback_releases(self) -> List[Dict[str, str]]:
        """Return Esri World Imagery Wayback releases, newest first."""
        try:
            import requests
            resp = requests.get(
                "https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json",
                timeout=25,
                headers={"User-Agent": "DisasterIntelligenceSystem/1.0"},
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
            releases = []
            for release_id, info in data.items():
                title = str(info.get("itemTitle") or info.get("title") or release_id)
                releases.append({"id": str(release_id), "title": title})
            releases.sort(key=lambda item: item["title"], reverse=True)
            return releases
        except Exception as exc:
            logger.warning(f"Wayback catalog unavailable: {exc}")
            return []

    def fetch_street_before_after(
        self,
        lat: float,
        lon: float,
        zoom: int = 17,
        grid_size: int = 3,
        event_id: str = None,
        save: bool = True,
    ) -> Dict[str, Any]:
        """
        Download a street-scale satellite photo of the coordinates, plus an
        older archive photo of the same streets so the two can be compared.
        """
        current_url = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
        current = self.fetch_xyz_mosaic(current_url, lat, lon, zoom=zoom, grid_size=grid_size)
        if current.get("status") != "success":
            return current

        releases = self._wayback_releases()
        older = None
        older_label = ""
        # Skip the newest few releases so "older" is visibly a previous year.
        candidates = releases[8:] if len(releases) > 12 else releases[3:]
        wayback_tmpl = (
            "https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/"
            "WMTS/1.0.0/default028mm/MapServer/tile/{release}/{z}/{y}/{x}"
        )
        for rel in candidates[:6]:
            url = wayback_tmpl.replace("{release}", rel["id"])
            trial = self.fetch_xyz_mosaic(url, lat, lon, zoom=zoom, grid_size=grid_size)
            if trial.get("status") == "success" and trial.get("tiles_fetched", 0) >= max(1, grid_size):
                older = trial
                older_label = rel["title"]
                break

        result = {
            "status": "success",
            "current": current,
            "older": older,
            "older_label": older_label or "Older archive was not available for this zoom",
            "lat": lat,
            "lon": lon,
            "zoom": zoom,
            "note": (
                "Street-scale satellite photos of this latitude and longitude. "
                "These are overhead views of the streets and buildings, not a ground-level camera."
            ),
        }

        if not save:
            return result

        save_dir = SATELLITE_DATA_DIR / (event_id or "bhuvan_cache")
        save_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        def _write(blob: bytes, tag: str, when: str, source: str) -> Dict[str, Any]:
            filename = f"{tag}_{lat:.4f}_{lon:.4f}_z{zoom}_{stamp}.png"
            path = save_dir / filename
            with open(path, "wb") as handle:
                handle.write(blob)
            saved = {"file_path": str(path), "file_name": filename, "acquisition_date": when}
            if event_id:
                img_id = insert_satellite_image({
                    "event_id": event_id,
                    "source_satellite": source,
                    "satellite_type": "Optical",
                    "acquisition_date": when,
                    "file_path": str(path),
                    "file_name": filename,
                    "image_type": "Pre-Disaster" if tag == "street_older" else "Post-Disaster",
                    "bands": "3",
                    "width": grid_size * 256,
                    "height": grid_size * 256,
                    "crs": "EPSG:3857",
                    "verification_status": "Street-scale satellite mosaic",
                })
                saved["image_id"] = img_id
            return saved

        result["current_file"] = _write(
            current["image_data"], "street_latest",
            datetime.now().strftime("%Y-%m-%d"),
            "Esri World Imagery (latest street-scale)",
        )
        if older and older.get("image_data"):
            year = "2018-01-01"
            for token in older_label.replace("(", " ").replace(")", " ").split():
                if len(token) >= 4 and token[:4].isdigit():
                    year = token[:10] if len(token) >= 10 else f"{token[:4]}-01-01"
                    break
            result["older_file"] = _write(
                older["image_data"], "street_older", year,
                f"Esri Wayback ({older_label})",
            )
        return result

    # ────────────────────────────────────────────────
    # 9. MOSDAC integration for weather satellite data
    # ────────────────────────────────────────────────
    @staticmethod
    def get_mosdac_info() -> Dict[str, Any]:
        """Return info about MOSDAC weather/disaster satellite products."""
        return {
            "url": "https://www.mosdac.gov.in/",
            "description": "Meteorological & Oceanographic Satellite Data Archival Centre",
            "available_products": [
                "INSAT-3D/3DR satellite imagery (visible, IR, water vapor)",
                "Rainfall estimation (IMSRA)",
                "Cyclone intensity and track",
                "Sea surface temperature",
                "Active fire detections",
                "Fog/snow cover products",
            ],
            "access": "Free registration required. Products available via web portal.",
        }
