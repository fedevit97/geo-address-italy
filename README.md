# Geo Address Italy - Nominatim + Shapefile API

Sistema di geocoding per l'Italia usando **Nominatim** (OSM) + **Shapefile** query.

## 🎯 Cosa Fa

1. **Geocoding**: Converte indirizzi in coordinate (lat, lon) usando Nominatim
2. **Reverse Geocoding**: Converte coordinate in indirizzi
3. **Shapefile Query**: Data una coordinata, trova in quale poligono si trova (es: regione, provincia, etc.)
4. **Geocode + Query**: Workflow completo - da indirizzo a dati shapefile

## 🏗️ Architettura

```
┌─────────────────┐
│  FastAPI (8000) │  ←  Python API
└────────┬────────┘
         │
    ┌────┴─────────────────┐
    │                      │
┌───▼──────┐      ┌────────▼───────┐
│Nominatim │      │   Shapefiles   │
│  (8080)  │      │   (filesystem) │
└───┬──────┘      └────────────────┘
    │
┌───▼───────┐
│ PostgreSQL│
│  + PostGIS│
└───────────┘
```

## 🚀 Quick Start

### 1. Preparazione

Metti i tuoi file nella struttura:

```bash
geo-address-italy/
├── osm-data/
│   └── italy-latest.osm.pbf    # Scarica da Geofabrik
├── shapefiles/
│   ├── regioni.shp              # I tuoi shapefile
│   ├── regioni.shx
│   ├── regioni.dbf
│   └── regioni.prj
└── docker-compose.yml
```

**Scarica OSM data Italia:**
```bash
cd osm-data
wget https://download.geofabrik.de/europe/italy-latest.osm.pbf
```

### 2. Avvio

```bash
# Prima volta - build + import Nominatim (~2-3 ore)
docker-compose up -d

# Monitora import Nominatim
docker-compose logs -f nominatim
```

**Import Nominatim**: La prima volta impiega **2-3 ore** per importare tutta l'Italia in Nominatim.

### 3. Test API

```bash
# Health check
curl http://localhost:8000/health

# Geocode un indirizzo
curl -X POST "http://localhost:8000/geocode" \
  -H "Content-Type: application/json" \
  -d '{"address": "Via Roma 1, Milano"}'

# Query shapefile (reverse lookup)
curl -X POST "http://localhost:8000/shapefile/query" \
  -H "Content-Type: application/json" \
  -d '{"lat": 45.4642, "lon": 9.1900}'

# Workflow completo: indirizzo → coordinate → shapefile
curl -X POST "http://localhost:8000/geocode-and-query?address=Milano&city=Milano"
```

### 4. Documentazione API

Apri nel browser:
```
http://localhost:8000/docs
```

Swagger UI interattivo con tutti gli endpoint.

## 📡 Endpoint API

| Endpoint | Metodo | Descrizione |
|----------|--------|-------------|
| `/` | GET | Info API |
| `/health` | GET | Health check |
| `/geocode` | POST | Geocode indirizzo → coordinate |
| `/reverse` | POST | Reverse geocode coordinate → indirizzo |
| `/shapefiles` | GET | Lista shapefile disponibili |
| `/shapefile/query` | POST | Query shapefile con coordinate |
| `/geocode-and-query` | POST | **Workflow completo** |

## 🔧 Configurazione

### docker-compose.yml

```yaml
services:
  postgis:      # Database per Nominatim
  nominatim:    # Geocoding OSM
  api:          # Python FastAPI
```

### Variabili Ambiente

```bash
# API
NOMINATIM_URL=http://nominatim:8080
SHAPEFILE_DIR=/shapefiles
```

## 💾 Requisiti Sistema

### Prima Volta (Import Nominatim)
- **RAM**: 8 GB minimo (16 GB raccomandati)
- **Disco**: 50 GB liberi
- **Tempo**: 2-3 ore import

### Uso Normale
- **RAM**: 4 GB
- **Disco**: ~30 GB (dopo import)

## 📊 Dimensioni

| Componente | Dimensione |
|------------|------------|
| OSM data PBF | ~2 GB |
| Database Nominatim | ~25 GB |
| Shapefiles | Variabile |
| Immagini Docker | ~2 GB |

## 🛠️ Comandi Utili

```bash
# Avvio
docker-compose up -d

# Stop
docker-compose down

# Logs
docker-compose logs -f api
docker-compose logs -f nominatim

# Rebuild API (dopo modifiche codice)
docker-compose up -d --build api

# Accesso database
docker exec -it geo-postgis psql -U geo -d nominatim
```

## 📁 Struttura Progetto

```
geo-address-italy/
├── api/                         # Python FastAPI
│   ├── app/
│   │   ├── main.py             # API endpoints
│   │   └── __init__.py
│   ├── Dockerfile
│   └── requirements.txt
├── osm-data/
│   └── italy-latest.osm.pbf    # Dati OSM Italia
├── shapefiles/                  # I tuoi shapefile
│   ├── *.shp
│   ├── *.shx
│   ├── *.dbf
│   └── *.prj
├── docker-volumes/
│   ├── postgis-data/           # Database PostgreSQL
│   └── nominatim-flatnode/     # Cache Nominatim
├── docker-compose.yml
└── README.md
```

## 🔍 Esempio Workflow Completo

```python
import requests

# 1. Geocode indirizzo
response = requests.post("http://localhost:8000/geocode-and-query", params={
    "address": "Piazza del Duomo",
    "city": "Milano"
})

result = response.json()

# Result:
{
    "address": {
        "query": "Piazza del Duomo",
        "found": "Piazza del Duomo, Milano, ...",
        "coordinates": {"lat": 45.464, "lon": 9.190}
    },
    "shapefile": {
        "found": true,
        "shapefile": "regioni.shp",
        "data": {
            "nome": "Lombardia",
            "codice": "03",
            ...
        }
    }
}
```

## ❓ FAQ

**Q: Quanto tempo per il primo avvio?**
A: ~2-3 ore per import Nominatim Italia. Successivamente ~2 minuti.

**Q: Posso usare solo una regione italiana?**
A: Sì! Scarica OSM regionale da Geofabrik (es: `lombardia-latest.osm.pbf`). Molto più veloce.

**Q: Come aggiorno i dati OSM?**
A: Nominatim ha replication automatica configurata. Oppure ri-scarica il PBF e riavvia.

**Q: Shapefile deve essere in database?**
A: No! L'API legge direttamente dal filesystem. Basta metterli in `./shapefiles/`.

**Q: Quale SRID per gli shapefile?**
A: WGS84 (EPSG:4326) è raccomandato. L'API gestisce automaticamente.

## 🐛 Troubleshooting

### Nominatim import fallisce
```bash
# Aumenta shared memory
# In docker-compose.yml: shm_size: 2gb → 4gb
```

### API non trova shapefile
```bash
# Verifica mount
docker exec geo-api ls -la /shapefiles

# Deve mostrare i tuoi .shp
```

### Out of memory
```bash
# Aumenta RAM Docker Desktop
# Settings → Resources → Memory → 8GB+
```

## 📝 Note

- **Nominatim** richiede molto spazio e tempo per import iniziale
- **Shapefiles** vengono letti on-the-fly, nessun import necessario
- **API FastAPI** ha hot-reload in development mode
- **PostgreSQL** usa database `nominatim` (non `geodb`)

## 🔗 Link Utili

- [Geofabrik Downloads](https://download.geofabrik.de/europe/italy.html) - OSM data Italia
- [Nominatim Docker](https://github.com/mediagis/nominatim-docker) - Immagine Docker usata
- [FastAPI Docs](https://fastapi.tiangolo.com/) - Documentazione FastAPI
- [Shapely](https://shapely.readthedocs.io/) - Libreria geometrie Python

---

**Versione**: 2.0.0
**Stack**: Python 3.12 + FastAPI + Nominatim + PostGIS + Shapefile
