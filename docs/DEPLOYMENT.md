# Deployment

The application is **one Render web service with one public URL**.

| Address          | Served by                                                                  |
| ---------------- | -------------------------------------------------------------------------- |
| `/`              | The built React app, through WhiteNoise                                    |
| `/assets/...`    | Its JavaScript, CSS and fonts, compressed and cached for good              |
| `/api/...`       | Django REST Framework                                                      |
| `/api/health/`   | Health check                                                               |
| anything else    | The React app again, so refreshing or sharing an address never gives a 404 |

The page calls `/api` on its own domain, so there is no API URL to configure and no CORS setup.

## How it is built

`Dockerfile` has two stages:

1. **Node 22** runs `npm ci` and `npm run build`.
2. **Python 3.13** installs `requirements.txt`, copies the built frontend in and compresses it. When the
   container starts, it runs the migrations and then Gunicorn on Render's `PORT`.

Docker is used because the build needs both Node.js and Python, and this fixes the version of each.

## Deploy

1. In the Render dashboard, choose **New > Blueprint** and select this repository. Render reads `render.yaml`.
2. Choose **Apply**. There is nothing to fill in.
3. When the deploy is live, open `/api/health/` on the service's address. It should show `"status": "ok"`.

Later pushes to `main` deploy by themselves.

## Environment variables

`render.yaml` sets everything the service needs.

| Variable                                  | Value         | Notes                                        |
| ----------------------------------------- | ------------- | -------------------------------------------- |
| `DEBUG`                                   | `False`       |                                              |
| `DJANGO_SECRET_KEY`                       | generated     | Created by Render, never in the repository   |
| `ROUTING_PROVIDER`                        | `osrm`        | No key                                       |
| `GEOCODING_PROVIDER`                      | `open_meteo`  | No key                                       |
| `PORT`, `RENDER_EXTERNAL_HOSTNAME`        | set by Render | The host name is added to `ALLOWED_HOSTS`    |
| `ALLOWED_HOSTS`                           | not set       | Add your own domain here if you attach one   |
| `MAPBOX_ACCESS_TOKEN`                     | not set       | Only if you switch to the Mapbox providers   |
| `WEATHER_API_KEY`, `WEATHER_API_BASE_URL` | not set       | Only for a paid Open-Meteo plan              |

## Run the same image locally

```powershell
docker build -t routeguard-ai .
docker run --rm -p 10000:10000 -e DEBUG=True routeguard-ai
```

Open http://localhost:10000. `DEBUG=True` turns off the redirect to HTTPS, which a local container cannot serve.

## Known limitations

- **Sleeping service.** A free Render service sleeps when idle, so the first visit can take about a minute.
  Open the site shortly before a demo.
- **Storage.** Planned routes are kept in SQLite inside the container for up to 24 hours. A restart clears them,
  and planning the trip again brings them back. No database service is needed.
- **One worker.** The forecast cache is in process memory, so there is one worker with eight threads. Before
  adding workers, set up a shared cache such as Redis in `CACHES`.
- **Shared IP limits.** Open-Meteo warns that apps on hosts such as Render may reach the free limit early,
  because the address is shared. If forecasts show as unavailable, wait a few minutes.
- **Public routing server.** The OSRM demo server has no uptime guarantee.

## If something fails

| Symptom                                  | Likely cause                                                  |
| ---------------------------------------- | ------------------------------------------------------------- |
| `400 Bad Request` on every page          | A custom domain that is missing from `ALLOWED_HOSTS`          |
| Service stops at start with a key error  | `DJANGO_SECRET_KEY` is not set                                |
| "The frontend is not built"              | The service is not using the `Dockerfile`                     |
| Red banner that names a variable         | That variable is missing or has an unknown value              |
