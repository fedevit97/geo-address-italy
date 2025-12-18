"""
FastAPI Geocoding Service
Uses Nominatim for OSM geocoding + Shapefile queries from filesystem
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
import httpx
from shapely.geometry import Point, shape
import fiona
from pathlib import Path
import os

# App initialization
app = FastAPI(
    title="Geo Address Italy API",
    description="Geocoding service using Nominatim + Shapefile queries",
    version="2.0.0"
)

# Configuration
NOMINATIM_URL = os.getenv("NOMINATIM_URL", "http://nominatim:8080")
SHAPEFILE_DIR = Path(os.getenv("SHAPEFILE_DIR", "/shapefiles"))


# ============================================
# Models
# ============================================

class GeocodeRequest(BaseModel):
    """Request model for geocoding"""
    address: str = Field(..., description="Address to geocode")
    city: Optional[str] = Field(None, description="City filter")
    country: str = Field("IT", description="Country code (default: IT for Italy)")


class ReverseGeocodeRequest(BaseModel):
    """Request model for reverse geocoding"""
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lon: float = Field(..., ge=-180, le=180, description="Longitude")


class ShapefileQueryRequest(BaseModel):
    """Request model for shapefile point-in-polygon query"""
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lon: float = Field(..., ge=-180, le=180, description="Longitude")
    shapefile_name: Optional[str] = Field(None, description="Specific shapefile to query (optional)")


# ============================================
# Helper Functions
# ============================================

def list_shapefiles() -> List[str]:
    """List all .shp files in the shapefile directory"""
    if not SHAPEFILE_DIR.exists():
        return []
    return [f.name for f in SHAPEFILE_DIR.glob("*.shp")]


def query_shapefile_point(shapefile_path: Path, lat: float, lon: float) -> Optional[Dict]:
    """
    Query a shapefile to find which polygon contains the point

    Returns the feature properties if found, None otherwise
    """
    try:
        point = Point(lon, lat)

        with fiona.open(shapefile_path) as src:
            for feature in src:
                polygon = shape(feature['geometry'])
                if polygon.contains(point):
                    # Return properties (exclude geometry for simplicity)
                    return dict(feature['properties'])

        return None
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error querying shapefile: {str(e)}")


# ============================================
# Health Check
# ============================================

@app.get("/")
async def root():
    """Root endpoint - API info"""
    return {
        "service": "Geo Address Italy API",
        "version": "2.0.0",
        "status": "running",
        "endpoints": {
            "health": "/health",
            "geocode": "/geocode",
            "reverse": "/reverse",
            "shapefile_query": "/shapefile/query",
            "geocode_and_query": "/geocode-and-query",
            "shapefiles": "/shapefiles"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        # Check Nominatim
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{NOMINATIM_URL}/status", timeout=5.0)
            nominatim_ok = response.status_code == 200

        # Check shapefile directory
        shapefile_count = len(list_shapefiles())

        return {
            "status": "healthy",
            "nominatim": "available" if nominatim_ok else "unavailable",
            "shapefile_dir": str(SHAPEFILE_DIR),
            "shapefiles_found": shapefile_count
        }
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "error": str(e)}
        )


# ============================================
# Geocoding Endpoints
# ============================================

@app.post("/geocode")
async def geocode(request: GeocodeRequest):
    """
    Geocode an address using Nominatim

    Returns coordinates (lat, lon) for the given address
    """
    try:
        # Build Nominatim search query
        params = {
            "q": request.address,
            "format": "json",
            "limit": 5,
            "countrycodes": request.country.lower(),
            "addressdetails": 1
        }

        if request.city:
            params["city"] = request.city

        # Query Nominatim
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{NOMINATIM_URL}/search",
                params=params,
                timeout=10.0
            )
            response.raise_for_status()
            results = response.json()

        if not results:
            raise HTTPException(status_code=404, detail="Address not found")

        # Return formatted results
        return {
            "query": request.address,
            "results": [
                {
                    "lat": float(r["lat"]),
                    "lon": float(r["lon"]),
                    "display_name": r.get("display_name"),
                    "address": r.get("address", {}),
                    "importance": r.get("importance"),
                    "type": r.get("type"),
                    "osm_id": r.get("osm_id")
                }
                for r in results
            ]
        }

    except httpx.HTTPError as e:
        raise HTTPException(status_code=503, detail=f"Nominatim error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/reverse")
async def reverse_geocode(request: ReverseGeocodeRequest):
    """
    Reverse geocode coordinates using Nominatim

    Returns address for the given coordinates
    """
    try:
        # Query Nominatim
        params = {
            "lat": request.lat,
            "lon": request.lon,
            "format": "json",
            "addressdetails": 1
        }

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{NOMINATIM_URL}/reverse",
                params=params,
                timeout=10.0
            )
            response.raise_for_status()
            result = response.json()

        if "error" in result:
            raise HTTPException(status_code=404, detail="Location not found")

        return {
            "coordinates": {
                "lat": request.lat,
                "lon": request.lon
            },
            "address": result.get("address", {}),
            "display_name": result.get("display_name"),
            "osm_id": result.get("osm_id"),
            "type": result.get("type")
        }

    except httpx.HTTPError as e:
        raise HTTPException(status_code=503, detail=f"Nominatim error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================
# Shapefile Query Endpoints
# ============================================

@app.get("/shapefiles")
async def list_available_shapefiles():
    """
    List all available shapefiles

    Returns list of .shp files found in the shapefile directory
    """
    shapefiles = list_shapefiles()

    return {
        "shapefile_dir": str(SHAPEFILE_DIR),
        "count": len(shapefiles),
        "shapefiles": shapefiles
    }


@app.post("/shapefile/query")
async def query_shapefile(request: ShapefileQueryRequest):
    """
    Query shapefile(s) to find which polygon contains the given coordinates

    If shapefile_name is provided, queries only that file.
    Otherwise, queries all shapefiles until a match is found.
    """
    try:
        # Get list of shapefiles to query
        if request.shapefile_name:
            # Query specific shapefile
            shapefile_path = SHAPEFILE_DIR / request.shapefile_name
            if not shapefile_path.exists():
                raise HTTPException(
                    status_code=404,
                    detail=f"Shapefile '{request.shapefile_name}' not found"
                )
            shapefiles_to_query = [shapefile_path]
        else:
            # Query all shapefiles
            shapefiles_to_query = [SHAPEFILE_DIR / name for name in list_shapefiles()]

        if not shapefiles_to_query:
            raise HTTPException(
                status_code=404,
                detail="No shapefiles found in directory"
            )

        # Query each shapefile
        for shapefile_path in shapefiles_to_query:
            result = query_shapefile_point(shapefile_path, request.lat, request.lon)

            if result:
                return {
                    "found": True,
                    "coordinates": {"lat": request.lat, "lon": request.lon},
                    "shapefile": shapefile_path.name,
                    "data": result
                }

        # No match found in any shapefile
        return {
            "found": False,
            "coordinates": {"lat": request.lat, "lon": request.lon},
            "shapefiles_queried": [p.name for p in shapefiles_to_query],
            "message": "Point not found in any polygon"
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query error: {str(e)}")


@app.post("/geocode-and-query")
async def geocode_and_query_shapefile(
    address: str = Query(..., description="Address to geocode"),
    city: Optional[str] = Query(None, description="City filter"),
    shapefile_name: Optional[str] = Query(None, description="Specific shapefile to query")
):
    """
    Combined endpoint: Geocode address AND query shapefile

    1. Geocodes the address using Nominatim
    2. Takes the first result's coordinates
    3. Queries shapefile(s) to find containing polygon

    This is the main workflow: address → coordinates → shapefile data
    """
    try:
        # Step 1: Geocode address
        geocode_result = await geocode(GeocodeRequest(
            address=address,
            city=city,
            country="IT"
        ))

        if not geocode_result["results"]:
            raise HTTPException(status_code=404, detail="Address not found")

        # Get first result's coordinates
        first_result = geocode_result["results"][0]
        lat = first_result["lat"]
        lon = first_result["lon"]

        # Step 2: Query shapefile with those coordinates
        shapefile_result = await query_shapefile(ShapefileQueryRequest(
            lat=lat,
            lon=lon,
            shapefile_name=shapefile_name
        ))

        # Return combined result
        return {
            "address": {
                "query": address,
                "found": first_result["display_name"],
                "coordinates": {"lat": lat, "lon": lon}
            },
            "shapefile": shapefile_result
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================
# Startup/Shutdown Events
# ============================================

@app.on_event("startup")
async def startup_event():
    """Run on startup"""
    print("🚀 Geo Address Italy API starting...")
    print(f"📍 Nominatim URL: {NOMINATIM_URL}")
    print(f"📁 Shapefile directory: {SHAPEFILE_DIR}")

    shapefiles = list_shapefiles()
    print(f"📄 Found {len(shapefiles)} shapefiles:")
    for sf in shapefiles:
        print(f"   - {sf}")


@app.on_event("shutdown")
async def shutdown_event():
    """Run on shutdown"""
    print("👋 Geo Address Italy API shutting down...")
