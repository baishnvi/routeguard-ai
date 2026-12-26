# Weather-Aware Truck Routing

A React and Django app that helps a truck driver choose the safest route. It compares up to three real
routes by the weather the truck will meet **when it reaches each point**, adjusts the risk for load
weight, and recommends one route with the reason.

## Features

- City, state and postal code search with suggestions
- Up to three real driving routes, compared side by side
- A weather checkpoint every 10, 25 or 50 road miles, always including both ends
- An arrival time at every checkpoint, in that place's own timezone
- Wind, rain, snow and load rules exactly as given in the assessment
- A recommendation that never picks a No Travel route, with a reason for every ranking
- A map with all routes, clickable checkpoints, and a corridor weather heatmap for 0-48 hours
- Missing or old forecasts are shown as such, never as low risk

## Run it locally

You need Python 3.10 or later and Node.js 20.19 or later (or 22.12 or later). No API key is needed.

**Windows PowerShell, first time**, from this folder:

```powershell
Copy-Item .env.example .env

cd backend
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py check_providers

cd ..\frontend
npm install
```

`check_providers` calls the three live services once and prints what each returned.

**Start it**, in two PowerShell windows:

```powershell
cd backend
.\.venv\Scripts\python manage.py runserver
```

```powershell
cd frontend
npm run dev
```

Open http://localhost:5173.

On macOS or Linux, use `cp`, `python3 -m venv .venv` and `.venv/bin/python` instead.

## Tests

```powershell
cd backend
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check .

cd ..\frontend
npm test
npm run build
```

Tests make no network calls. Parser tests use trimmed copies of real OSRM and Open-Meteo responses.

## Architecture

In production everything is **one web service on one domain**. Django serves the built React app at `/`
and the API under `/api/`, so the browser never calls a second host. Locally, Vite serves the page on port
5173 and Django the API on port 8000.

```text
React (Vite)  ->  Django REST API  ->  geocoding   Open-Meteo Geocoding, or Mapbox
                                   ->  routing     OSRM, or Mapbox Directions
                                   ->  weather     Open-Meteo Forecast
```

Planning a trip runs these steps (`backend/planning/service.py`):

1. Resolve both places and read the departure as local time at the origin.
2. Get routes and normalize them to one internal type.
3. Sample checkpoints along the road and calculate arrival times.
4. Load every forecast needed, for arrival times and for the slider, in one batched pass.
5. Classify each checkpoint, apply the load rules and add up risk miles.
6. Rank the routes and store the result for 24 hours.

```text
backend/
  config/            settings, URLs, serving the built React app
  common/            errors, HTTP client, timezones
  routing/           providers, normalizing, corridor search, checkpoints, geocoding
  weather/           provider, unit conversion, batching and caching
  risk/              thresholds, load rules, route aggregation
  recommendations/   ranking
  planning/          API views, validation, the planning use case, storage
  tests/
frontend/src/
  components/        form, cards, slider, details; map/ holds the map and heatmap
  hooks/  services/  utils/  types/  styles/  test/
docs/                deployment guide, walkthrough outline
Dockerfile           builds React, then the Django image that serves it
render.yaml          the single Render service
```

**Stack:** Django 5.2, Django REST Framework, React 19, TypeScript, Vite, Tailwind CSS, Leaflet with
React Leaflet, WhiteNoise, Gunicorn, Docker, Pytest, Vitest and React Testing Library.

## How risk is calculated

### Thresholds

| Risk (score)  | Wind, mph    | Rain, in/hr      | Snow, in/hr    |
| ------------- | ------------ | ---------------- | -------------- |
| Low (1)       | below 25     | below 0.10       | below 0.5      |
| Moderate (2)  | 25 to < 35   | 0.10 to < 0.25   | 0.5 to < 1.0   |
| High (3)      | 35 to < 45   | 0.25 to < 0.50   | 1.0 to < 2.0   |
| Severe (4)    | 45 to < 55   | 0.50 to 1.00     | 2.0 to 3.0     |
| No Travel (5) | 55 or more   | above 1.00       | above 3.0      |

The ranges in the assessment share their end points. A shared value goes to the higher class, except
that exactly 1.00 in/hr of rain and 3.0 in/hr of snow stay Severe, because the assessment defines No
Travel there as strictly "more than".

A checkpoint's weather risk is the worst of the three. The load rules can then raise it:

- 55 mph or more: No Travel with any load
- 45 to < 55 mph with **more than** 30,000 lb: No Travel
- 35 to < 45 mph with **more than** 40,000 lb: Severe

### Arrival times

OSRM and Mapbox return a driving time for each short piece of road. Those are added up, so a slow city
section delays everything after it. If a provider sends no such data, time is spread evenly over
distance and the app says so.

Each arrival uses the closest hourly forecast, so the two are at most 30 minutes apart. The checkpoint
panel shows the exact difference.

### Risk miles

Each checkpoint's risk covers the road from it to the next checkpoint, so every mile is counted once,
including the shorter last piece. Average risk is weighted by those distances. The destination adds no
miles, but No Travel weather there still makes the route unsafe.

### Missing forecasts

Miles without a forecast are counted separately and left out of the average. If only some values are
missing, a High or worse reading still counts, because the missing value could only make it worse. A
Low reading does not, because it cannot be confirmed.

### Unit conversion

Open-Meteo is asked for its own units, and the conversion follows the unit names in its response:
1 km/h = 0.621371 mph, 1 mm = 0.0393701 in, 1 cm = 0.393701 in.

Its precipitation figure includes melted snow. Rain is therefore precipitation minus the water in the
snowfall (snow depth divided by 7, Open-Meteo's own ratio), so that snow is not scored twice.

## How routes are ranked

Criteria are compared one at a time, never as a weighted sum:

1. Fewest Severe miles
2. Fewest High miles
3. Lowest average risk
4. Shortest travel time

Values are compared at the precision shown on screen (0.1 mile, 0.01 risk, 1 minute).

Two safety rules come before that order:

- A route with a No Travel checkpoint ranks last and is never recommended. If every route has one, the
  app says that no safe route is available.
- A route with no forecast for more than 10% of its miles is not recommended, because it could look
  calm only for lack of data.

### Where the third route comes from

Routing services often return fewer than three routes. For Chicago to Dallas, OSRM returned two when
this was built. When that happens, the app asks the same service for a route through a freight hub on a
different corridor. The road, distance and time are the provider's own. Such a route is labelled
with its hub, such as "via Little Rock, AR", and is kept only if:

- at least 20% of it is different road, and
- it takes at most 35% longer than the fastest route.

If nothing qualifies, the app shows fewer routes and says so. Short trips and trips outside North
America usually show fewer. Set `CORRIDOR_SEARCH_ENABLED=False` to use only the provider's alternatives.

## The two time views

- **Checkpoint dots, cards and ranking** use the forecast for when the truck reaches each point.
- **The heatmap and slider** show the whole corridor at one moment, 0 to 48 hours after departure.

All 49 hours load once, so moving the slider makes no requests. The heatmap is a small canvas layer
rather than a density plugin. Density plugins add up overlapping points, which would make the colour
depend on zoom level instead of risk.

## API

| Method and path                          | Purpose                                          |
| ---------------------------------------- | ------------------------------------------------ |
| `GET /api/health/`                       | Status and any missing configuration             |
| `GET /api/geocode/?q=chicago`            | Place suggestions                                |
| `POST /api/routes/plan/`                 | Plan and rank a trip                             |
| `GET /api/routes/{id}/`                  | One route                                        |
| `GET /api/routes/{id}/checkpoints/`      | Its checkpoints                                  |
| `GET /api/routes/{id}/forecast/?hour=12` | Corridor forecast; without `hour`, all 49 hours  |

```json
{
  "origin": "Chicago, IL",
  "destination": { "label": "Dallas", "latitude": 32.78, "longitude": -96.81 },
  "departure_datetime": "2026-12-28T08:00",
  "load_weight_lb": 42000,
  "sampling_interval_miles": 25
}
```

A place is text or coordinates. A departure without a UTC offset is local time at the origin.

Errors always have the same form, and `fields` names the inputs to correct:

```json
{ "error": { "code": "invalid_input", "message": "Check the highlighted fields.", "fields": { "load_weight_lb": "Load weight must be more than 0 lb." } } }
```

Status codes: 400 invalid input, 404 unknown or expired route, 422 place or route not found, 429 too many
requests, 502 provider error, 503 provider rate limit or missing key, 504 provider timeout.

## Using Mapbox

Create a token at https://account.mapbox.com, then set these in `.env` and restart the backend:

```text
MAPBOX_ACCESS_TOKEN=your-token
ROUTING_PROVIDER=mapbox
GEOCODING_PROVIDER=mapbox
```

Mapbox adds street-address search. If the token is missing or rejected, the app shows a configuration
error. It does not switch provider without telling you.

The Mapbox code follows its documentation but has not been run against the live API, because no token was
available.

## Limitations

- **Not truck-legal routing.** Both providers calculate car routes. Low bridges, weight limits and
  hazmat rules are not considered. The app shows this warning.
- **Non-stop driving.** Rest breaks required by hours-of-service rules are not added to arrival times.
- **Sustained wind.** The rules are applied to 10 m wind speed, not to gusts.
- **Forecast range.** Open-Meteo covers 16 days. Later arrival times are shown as unavailable.
- **Location rounding.** Forecast points are rounded to 0.05 degrees (within about 2.4 miles). Very long
  trips use a coarser grid, and the app says so.
- **Free services.** The OSRM server is a public demo with no uptime guarantee. Open-Meteo's free tier is
  for non-commercial use: 600 calls a minute, 5,000 an hour and 10,000 a day.

## Deployment

The whole application runs as one Render web service, defined by `render.yaml` and `Dockerfile`. No API key
is needed. Details, environment variables and troubleshooting are in
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
