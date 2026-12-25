# Deployment

The backend goes to Render and the frontend to Vercel or Netlify. Push the repository to GitHub first.

## 1. Backend on Render

1. In Render, choose **New > Blueprint** and select the repository. It reads `render.yaml`.
2. When asked for `CORS_ALLOWED_ORIGINS`, enter the frontend URL. If you do not have one yet, enter
   `https://example.com` and correct it in step 3.
3. After the deploy, open `https://<your-service>.onrender.com/api/health/`. It should show
   `"status": "ok"`.

To set it up by hand, or on another host, copy the build and start commands from `render.yaml`.

| Variable               | Production value                                                        |
| ---------------------- | ----------------------------------------------------------------------- |
| `DEBUG`                | `False`                                                                 |
| `DJANGO_SECRET_KEY`    | A long random value. The blueprint generates one                        |
| `ALLOWED_HOSTS`        | The backend's host name, without `https://`. Render's is added for you  |
| `CORS_ALLOWED_ORIGINS` | The exact frontend origin, with `https://` and no slash at the end      |
| `MAPBOX_ACCESS_TOKEN`  | Only with the Mapbox providers. Set it in the host's dashboard          |

## 2. Frontend on Vercel or Netlify

| Setting              | Value                                             |
| -------------------- | ------------------------------------------------- |
| Root/base directory  | `frontend`                                        |
| Build command        | `npm run build`                                   |
| Output directory     | `dist` (on Netlify: `frontend/dist`)              |
| `VITE_API_BASE_URL`  | `https://<your-service>.onrender.com/api`         |

Vite puts `VITE_API_BASE_URL` into the bundle at build time, so redeploy after changing it.

## 3. Connect them

Set `CORS_ALLOWED_ORIGINS` on the backend to the real frontend URL and let it redeploy. Then plan a trip on
the hosted site.

## Good to know

- **HTTPS.** With `DEBUG=False`, Django redirects HTTP to HTTPS and trusts the host's
  `X-Forwarded-Proto` header. Both hosts provide certificates.
- **One worker.** The forecast cache is in process memory, so the start command uses one worker with eight
  threads. Before adding workers, configure a shared cache such as Redis in `CACHES`.
- **Storage.** Planned routes are kept in SQLite for 24 hours. Losing the file on a redeploy only means
  planning the trip again.
- **Sleeping service.** A free Render service sleeps when idle, so the first request can take about a
  minute. Open the health URL before a demo.
- **Shared IP limits.** Open-Meteo warns that apps on hosts such as Render may reach the free limit early,
  because the address is shared. If forecasts show as unavailable, wait a few minutes, or use a paid
  Open-Meteo key through `WEATHER_API_KEY` and `WEATHER_API_BASE_URL`.

## If something fails

| Symptom                                     | Likely cause                                                    |
| ------------------------------------------- | --------------------------------------------------------------- |
| "Cannot reach the routing server"           | Wrong `VITE_API_BASE_URL`, or a CORS origin that does not match |
| `400 Bad Request` from every backend URL    | Host name missing from `ALLOWED_HOSTS`                          |
| Backend stops at start with a key error     | `DJANGO_SECRET_KEY` is not set                                  |
| Red banner that names a variable            | That variable is missing or has an unknown value                |
