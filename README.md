# Fuel Route Optimizer API (Django)

Backend API that accepts a start and finish location in the USA and returns:
- driving route geometry
- cost-optimized fuel stops along the route
- estimated total fuel cost at 10 MPG

## Tech Stack

- Python + Django + Django REST Framework
- SQLite (current local setup)
- OpenRouteService (geocoding + directions)

## Requirements

- Python 3.11+ (tested on 3.13)
- OpenRouteService API key

## Setup

```bash
python -m venv venv
./venv/Scripts/pip install -r requirements.txt
copy .env.example .env
```

Set values in `.env`:

```env
SECRET_KEY=your-dev-secret
DEBUG=True
ORS_API_KEY=your-openrouteservice-api-key
```

Run migrations:

```bash
./venv/Scripts/python manage.py migrate
```

## Import Fuel Data

CSV expected at `data/fuel-prices-for-be-assessment.csv`.

Quick test import:

```bash
./venv/Scripts/python manage.py import_fuel_prices --limit 100
```

Full import:

```bash
./venv/Scripts/python manage.py import_fuel_prices --clear
```

Notes:
- full import can take a while due to geocoding
- geocode cache is persisted in `data/geocode_cache.json`

## Run API

```bash
./venv/Scripts/python manage.py runserver
```

Health check:
- `GET /api/health/`

Main endpoint:
- `POST /api/route/`

Request:

```json
{
  "start": "Los Angeles, CA",
  "finish": "New York, NY"
}
```

Response includes:
- `route` (GeoJSON feature)
- `fuel_stops` (selected stations and stop costs)
- `summary` (distance, duration, gallons, total fuel cost, stop count)

## Test Commands

Run tests:

```bash
./venv/Scripts/python manage.py test routes
```

Route-only smoke check:

```bash
./venv/Scripts/python manage.py test_route --start "Los Angeles, CA" --finish "Phoenix, AZ"
```

Route + fuel planning smoke check:

```bash
./venv/Scripts/python manage.py plan_fuel_route --start "Los Angeles, CA" --finish "Phoenix, AZ"
```