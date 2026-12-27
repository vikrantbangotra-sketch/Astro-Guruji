# Deploying `thegajakesari.com` on Railway or Render

This package ships one shared `Dockerfile`, dual database engine (`db.py` supporting PostgreSQL and SQLite), and health endpoint (`/health`) so you can launch on either **Railway** or **Render** and switch between them at any time.

## What Is Included

* **`Dockerfile` and `.dockerignore`:** Slim Python 3.11 container with OpenCV headless, SciKit Image, Swiss Ephemeris, ReportLab, and PostgreSQL driver (`psycopg`), excluding the large raw book archive (`Astrology/`).
* **`render.yaml`:** One click Render Blueprint linking the web service to managed PostgreSQL (`gajkesari-db`).
* **`railway.json`:** Railway Dockerfile build configuration with `/health` monitoring and automatic restarts.
* **Guest Mode Plus Optional Accounts:** Visitors can use every module immediately as a guest (saved in browser storage). When someone registers or signs in, their birth profiles, consented non reversible Palm Memory descriptors, and Home Vastu maps sync securely to PostgreSQL. Raw palm images are never stored on the server.

## Option A: Deploy on Railway

1. Push this repository to GitHub.
2. In Railway, select **New Project**, choose **Deploy from GitHub Repo**, and select your repository. Railway detects `Dockerfile` and `railway.json` automatically.
3. Click **New**, choose **Database**, and add **PostgreSQL**. Railway provides `DATABASE_URL` inside the project.
4. Open your web service **Variables** tab and confirm:
   * `DATABASE_URL` references the PostgreSQL service (`${{Postgres.DATABASE_URL}}`)
   * `APP_DOMAIN` is set to `https://thegajakesari.com`
   * Optional: `GEMINI_API_KEY` or `OPENAI_API_KEY` for live LLM tool calling
5. Open **Settings**, then **Networking**, and add custom domains `thegajakesari.com` and `www.thegajakesari.com`.
6. Copy the displayed DNS target into your domain registrar panel (`CNAME` for `www` and `ALIAS` or `A` record for the root domain). Railway provisions free HTTPS automatically.

## Option B: Deploy on Render

1. Push this repository to GitHub.
2. In Render, choose **New**, then **Blueprint**, and select your repository. Render reads `render.yaml` and creates both `gajkesari-web` and `gajkesari-db`.
3. Optionally fill in `GEMINI_API_KEY` or `OPENAI_API_KEY` inside the Render dashboard.
4. Open `gajkesari-web`, choose **Settings**, then **Custom Domains**, and add `thegajakesari.com` and `www.thegajakesari.com`.
5. Update your registrar DNS records with the values Render provides. Render provisions free HTTPS automatically.

## Local Production Smoke Check

* Default local mode stores data in `data/gajkesari.db` using SQLite WAL when `DATABASE_URL` is unset.
* Check health at `http://127.0.0.1:8765/health`.
* Mobile live camera palm scanning and live compass sensors require HTTPS in production (automatically provided once DNS points to Railway or Render).
