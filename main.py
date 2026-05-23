from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import psycopg2
import psycopg2.extras
import json
import os

app = FastAPI(title="WebSIG PostGIS API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": os.getenv("DB_PORT", 5432),
    "dbname": os.getenv("DB_NAME", "Man"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "Men"),
}

def get_connection():
    try:
        return psycopg2.connect(**DB_CONFIG)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur connexion DB: {str(e)}")

def query_geojson(sql, params=None):
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
            features = []
            for row in rows:
                geom_raw = row.pop("geom")
                if isinstance(geom_raw, str):
                    geom = json.loads(geom_raw)
                else:
                    geom = geom_raw
                props = dict(row)
                features.append({
                    "type": "Feature",
                    "geometry": geom,
                    "properties": props
                })
            return {"type": "FeatureCollection", "features": features}
    finally:
        conn.close()

@app.get("/")
def root():
    return {"message": "WebSIG PostGIS API", "status": "ok"}

@app.get("/plan_global")
def get_plan_global(layer: str = None, limit: int = 500):
    sql = """
        SELECT ST_AsGeoJSON(geom)::json as geom,
               id, layer, paperspace, subclasses, linetype, entityhand, text
        FROM public.plan_global
        WHERE geom IS NOT NULL
    """
    params = []
    if layer:
        sql += ' AND layer ILIKE %s'
        params.append(f"%{layer}%")
    sql += f" LIMIT {limit}"
    return query_geojson(sql, params if params else None)

@app.get("/points")
def get_points(layer: str = None, limit: int = 500):
    sql = """
        SELECT ST_AsGeoJSON(geom)::json as geom, id, layer, entityhand
        FROM public.points
        WHERE geom IS NOT NULL
    """
    params = []
    if layer:
        sql += ' AND layer ILIKE %s'
        params.append(f"%{layer}%")
    sql += f" LIMIT {limit}"
    return query_geojson(sql, params if params else None)

@app.get("/fosse")
def get_fosse(limit: int = 200):
    sql = """
        SELECT ST_AsGeoJSON(geom)::json as geom, id, layer, entityhand
        FROM public.fosse
        WHERE geom IS NOT NULL
        LIMIT %s
    """
    return query_geojson(sql, (limit,))

@app.get("/layers")
def list_layers():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            result = {}
            for table in ["plan_global", "points", "fosse"]:
                try:
                    cur.execute(f"SELECT DISTINCT layer FROM public.{table} WHERE layer IS NOT NULL ORDER BY layer")
                    result[table] = [row[0] for row in cur.fetchall()]
                except:
                    result[table] = []
            return result
    finally:
        conn.close()

@app.get("/extent")
def get_extent():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            extents = []
            for table in ["plan_global", "points", "fosse"]:
                try:
                    cur.execute(f"SELECT ST_AsGeoJSON(ST_Extent(geom)) FROM public.{table}")
                    row = cur.fetchone()
                    if row and row[0]:
                        extents.append(json.loads(row[0]))
                except:
                    pass
            return {"extents": extents}
    finally:
        conn.close()
