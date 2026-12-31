"""
Population Exposure Analysis - Estimates population affected by disasters.
"""
import sys
import math
import numpy as np
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config.settings import POPULATION_DATA_DIR, get_logger
from database.db_manager import (
    execute_query, execute_insert
)

logger = get_logger(__name__)

# Census 2011 approximate data for key Indian districts
DISTRICT_POPULATION_DATA = {
    ("Uttarakhand", "Nainital"): {"population": 954605, "area_sqkm": 4251, "year": 2011},
    ("Uttarakhand", "Dehradun"): {"population": 1696694, "area_sqkm": 3088, "year": 2011},
    ("Uttarakhand", "Chamoli"): {"population": 391605, "area_sqkm": 8030, "year": 2011},
    ("Uttarakhand", "Rudraprayag"): {"population": 242285, "area_sqkm": 1984, "year": 2011},
    ("Uttarakhand", "Uttarkashi"): {"population": 330086, "area_sqkm": 8016, "year": 2011},
    ("Uttarakhand", "Haridwar"): {"population": 1890422, "area_sqkm": 2360, "year": 2011},
    ("Uttarakhand", "Pithoragarh"): {"population": 483439, "area_sqkm": 7090, "year": 2011},
    ("Kerala", "Wayanad"): {"population": 817420, "area_sqkm": 2131, "year": 2011},
    ("Kerala", "Idukki"): {"population": 1108974, "area_sqkm": 4358, "year": 2011},
    ("Kerala", "Ernakulam"): {"population": 3282388, "area_sqkm": 3068, "year": 2011},
    ("Kerala", "Kozhikode"): {"population": 3086293, "area_sqkm": 2345, "year": 2011},
    ("Kerala", "Thiruvananthapuram"): {"population": 3301427, "area_sqkm": 2192, "year": 2011},
    ("Assam", "Kamrup Metropolitan"): {"population": 1253938, "area_sqkm": 1528, "year": 2011},
    ("Assam", "Cachar"): {"population": 1736617, "area_sqkm": 3786, "year": 2011},
    ("Assam", "Dibrugarh"): {"population": 1327748, "area_sqkm": 3381, "year": 2011},
    ("Bihar", "Patna"): {"population": 5838465, "area_sqkm": 3202, "year": 2011},
    ("Bihar", "Muzaffarpur"): {"population": 4801062, "area_sqkm": 3173, "year": 2011},
    ("Bihar", "Darbhanga"): {"population": 3937385, "area_sqkm": 2279, "year": 2011},
    ("West Bengal", "Kolkata"): {"population": 4486679, "area_sqkm": 185, "year": 2011},
    ("West Bengal", "South 24 Parganas"): {"population": 8153176, "area_sqkm": 9960, "year": 2011},
    ("West Bengal", "Darjeeling"): {"population": 1842034, "area_sqkm": 3149, "year": 2011},
    ("Odisha", "Puri"): {"population": 1698730, "area_sqkm": 3479, "year": 2011},
    ("Odisha", "Khordha"): {"population": 2246341, "area_sqkm": 2813, "year": 2011},
    ("Gujarat", "Kutch"): {"population": 2092371, "area_sqkm": 45652, "year": 2011},
    ("Gujarat", "Ahmedabad"): {"population": 7214225, "area_sqkm": 8107, "year": 2011},
    ("Maharashtra", "Mumbai"): {"population": 12442373, "area_sqkm": 603, "year": 2011},
    ("Maharashtra", "Pune"): {"population": 9429408, "area_sqkm": 15643, "year": 2011},
    ("Tamil Nadu", "Chennai"): {"population": 4681087, "area_sqkm": 426, "year": 2011},
    ("Rajasthan", "Jaipur"): {"population": 6626178, "area_sqkm": 11117, "year": 2011},
    ("Himachal Pradesh", "Kullu"): {"population": 437903, "area_sqkm": 5503, "year": 2011},
    ("Himachal Pradesh", "Shimla"): {"population": 814010, "area_sqkm": 5131, "year": 2011},
    ("Himachal Pradesh", "Kinnaur"): {"population": 84121, "area_sqkm": 6401, "year": 2011},
    ("Delhi", "Delhi"): {"population": 16787941, "area_sqkm": 1484, "year": 2011},
    ("Uttar Pradesh", "Varanasi"): {"population": 3676841, "area_sqkm": 1535, "year": 2011},
    ("Uttar Pradesh", "Lucknow"): {"population": 4589838, "area_sqkm": 2528, "year": 2011},
}

# City-level population data
CITY_POPULATION_DATA = {
    "Haldwani": {"population": 230000, "state": "Uttarakhand", "district": "Nainital", "year": 2011},
    "Nainital": {"population": 41377, "state": "Uttarakhand", "district": "Nainital", "year": 2011},
    "Kathgodam": {"population": 32000, "state": "Uttarakhand", "district": "Nainital", "year": 2011},
    "Dehradun": {"population": 578420, "state": "Uttarakhand", "district": "Dehradun", "year": 2011},
    "Haridwar": {"population": 310562, "state": "Uttarakhand", "district": "Haridwar", "year": 2011},
    "Rishikesh": {"population": 102138, "state": "Uttarakhand", "district": "Dehradun", "year": 2011},
    "Chamoli": {"population": 15000, "state": "Uttarakhand", "district": "Chamoli", "year": 2011},
    "Joshimath": {"population": 16000, "state": "Uttarakhand", "district": "Chamoli", "year": 2011},
}


class PopulationAnalyzer:
    """Geospatial population exposure analysis."""

    def __init__(self):
        pass

    def import_census_csv(self, csv_path: str, event_id: str) -> int:
        """Import population data from CSV."""
        import csv
        with open(csv_path, encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        event = execute_query("SELECT state,district FROM disaster_events WHERE event_id=?", (event_id,))[0]
        matches = [row for row in rows if all(
            (row.get(k) or "").strip().casefold() == (event[k] or "").strip().casefold()
            for k in ("state", "district"))]
        if len(matches) != 1 or not event["district"]:
            raise ValueError("Supply exactly one matching state and district row for this incident.")
        row = matches[0]
        try:
            year, population, area = int(row["year"]), int(row["population"]), float(row["area_sqkm"])
        except (KeyError, ValueError, TypeError) as exc:
            raise ValueError("Check year, population and area_sqkm columns.") from exc
        if not (1900 <= year <= datetime.now().year and 0 < population < 2**63 and math.isfinite(area) and area > 0):
            raise ValueError("Provide a valid year, positive population and area.")
        return execute_insert("""INSERT INTO population_datasets
            (event_id,source_name,data_type,data_year,state,district,total_population,
             area_sqkm,population_density,verification_status) VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (event_id,"Census CSV Import","Administrative",year,event["state"],event["district"],
             population,area,population/area,"User supplied"))

    def import_population_geotiff(self, tif_path: str, event_id: str) -> int:
        """Import WorldPop-style GeoTIFF population raster."""
        try:
            import rasterio
            with rasterio.open(tif_path) as src:
                data = src.read(1)
                total_pop = int(np.nansum(data[data > 0]))
                bounds = src.bounds
                # Rough area estimate
                area = abs(bounds.right - bounds.left) * abs(bounds.top - bounds.bottom) * 111 * 111
                density = total_pop / area if area > 0 else 0

                return execute_insert(
                    """INSERT INTO population_datasets 
                       (event_id, source_name, data_type, data_year, file_path,
                        total_population, area_sqkm, population_density, verification_status)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (event_id, "WorldPop GeoTIFF", "Raster Grid", 2020, tif_path,
                     total_pop, round(area, 2), round(density, 2), "Historical Dataset")
                )
        except ImportError:
            logger.warning("rasterio not available for GeoTIFF import")
            return 0
        except Exception as e:
            logger.error(f"GeoTIFF import failed: {e}")
            return 0

    def create_demo_population_data(self, state: str, district: str, event_id: str) -> int:
        """Create demo population data for a district."""
        key = (state, district)
        if key in DISTRICT_POPULATION_DATA:
            data = DISTRICT_POPULATION_DATA[key]
        else:
            # Try partial match
            data = None
            for k, v in DISTRICT_POPULATION_DATA.items():
                if district.lower() in k[1].lower() or k[1].lower() in district.lower():
                    data = v
                    break
            if data is None:
                data = {"population": 500000, "area_sqkm": 3000, "year": 2011}

        density = data["population"] / data["area_sqkm"] if data["area_sqkm"] > 0 else 0

        dataset_id = execute_insert(
            """INSERT INTO population_datasets 
               (event_id, source_name, data_type, data_year, state, district,
                total_population, area_sqkm, population_density, verification_status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (event_id, "Census of India 2011 (Approximate)", "Administrative",
             data["year"], state, district, data["population"],
             data["area_sqkm"], round(density, 2),
             "Simulated Demonstration Data")
        )
        logger.info(f"Created demo population: {state}/{district} = {data['population']:,}")
        return dataset_id

    def calculate_exposure(self, event_id: str, affected_area_sqkm: float = None,
                           flood_percentage: float = None) -> Dict[str, Any]:
        """Calculate population exposure for a disaster event."""
        # Get population data for event
        pop_data = execute_query(
            "SELECT * FROM population_datasets WHERE event_id=? ORDER BY dataset_id DESC LIMIT 1",
            (event_id,))

        if not pop_data:
            return {"error": "No population data available", "estimated_exposed": 0}

        pop = pop_data[0]
        total_pop = pop["total_population"] or 0
        total_area = pop["area_sqkm"]
        if not total_area or total_area <= 0 or not total_pop:
            return {"error": "District area or population missing."}
        density = total_pop / total_area
        basis = "User-supplied area"
        if affected_area_sqkm is None and flood_percentage is not None:
            affected_area_sqkm = total_area * flood_percentage / 100
            basis = "Supplied percentage"
        if affected_area_sqkm is None:
            if pop["verification_status"] != "Simulated Demonstration Data":
                existing = execute_query("""SELECT * FROM population_exposure_results
                    WHERE event_id=? AND dataset_id=? ORDER BY exposure_id DESC LIMIT 1""",
                    (event_id,pop["dataset_id"]))
                return existing[0] if existing else {"error": "Enter the affected area in Population Exposure."}
            affected_area_sqkm = total_area * .1
            basis = "DEMO assumption (10% of district)"
        if not 0 <= affected_area_sqkm <= total_area:
            return {"error": "Affected area must be within district area."}

        estimated_exposed = int(density * min(affected_area_sqkm, total_area))
        exposure_pct = round(estimated_exposed / total_pop * 100, 2) if total_pop > 0 else 0

        result = {
            "total_population": total_pop,
            "estimated_exposed_population": estimated_exposed,
            "exposure_percentage": exposure_pct,
            "affected_area_sqkm": round(affected_area_sqkm, 2),
            "population_density": round(density, 2),
            "calculation_method": f"{basis} · {affected_area_sqkm:.3f} km² × {density:.2f} people/km²",
            "data_year": pop.get("data_year", "Unknown"),
            "data_source": pop.get("source_name", "Unknown"),
            "limitations": (
                "Exposure estimate uses uniform density assumption. Actual population "
                "distribution is non-uniform. This is NOT a count of casualties, missing, "
                "or trapped persons. Field verification required."
            ),
        }

        # Save result
        self.save_exposure_result(event_id, result, pop.get("dataset_id"))
        return result

    def save_exposure_result(self, event_id: str, result: Dict, dataset_id: int = None):
        """Save exposure calculation result."""
        execute_insert(
            """INSERT INTO population_exposure_results 
               (event_id, dataset_id, total_population, estimated_exposed_population,
                exposure_percentage, calculation_method, data_year, data_source,
                limitations, verification_status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (event_id, dataset_id, result.get("total_population", 0),
             result.get("estimated_exposed_population", 0),
             result.get("exposure_percentage", 0),
             result.get("calculation_method", ""),
             result.get("data_year", ""),
             result.get("data_source", ""),
             result.get("limitations", ""),
             "AI Generated Prediction")
        )

    def get_population_summary(self, event_id: str) -> Dict[str, Any]:
        """Get all population data for an event."""
        datasets = execute_query("SELECT * FROM population_datasets WHERE event_id=? ORDER BY dataset_id", (event_id,))
        exposures = execute_query("SELECT * FROM population_exposure_results WHERE event_id=? ORDER BY exposure_id", (event_id,))
        return {
            "datasets": datasets,
            "exposure_results": exposures,
            "total_datasets": len(datasets),
        }

    def get_population_for_area(self, lat: float, lon: float,
                                 radius_km: float = 25) -> Dict[str, Any]:
        """Estimate population for a geographic area using built-in data."""
        area_sqkm = math.pi * radius_km ** 2
        # Find nearest district in built-in data
        from modules.location_intelligence.location_extractor import LocationExtractor
        extractor = LocationExtractor()
        context = extractor.get_location_context(lat, lon)

        if context:
            state = context.get("state", "")
            district = context.get("district", "")
            key = (state, district)
            if key in DISTRICT_POPULATION_DATA:
                d = DISTRICT_POPULATION_DATA[key]
                density = d["population"] / d["area_sqkm"]
                est_pop = int(density * min(area_sqkm, d["area_sqkm"]))
                return {
                    "estimated_population": est_pop,
                    "density_per_sqkm": round(density, 2),
                    "district": district,
                    "state": state,
                    "data_year": d["year"],
                    "source": "Census 2011 (approximate)",
                }

        return {"estimated_population": 0, "note": "No population data for this area"}
