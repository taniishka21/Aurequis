# AUREQIS — Production Deployment Guide

## 1. Frontend Deployment (Netlify)

The frontend is an optimized SPA built with Vite, React 18, and TypeScript.

### Netlify Configuration
Configuration is automated via `netlify.toml` in project root:
```toml
[build]
  base = "frontend"
  command = "npm run build"
  publish = "dist"

[build.environment]
  NODE_VERSION = "20"
  VITE_API_BASE_URL = "https://aureqis-backend.onrender.com"

[[redirects]]
  from = "/*"
  to = "/index.html"
  status = 200
```

### Steps:
1. Connect Git repository to Netlify.
2. Select base directory `frontend` and publish directory `frontend/dist`.
3. Set environment variable `VITE_API_BASE_URL` to point to the live Render backend URL.
4. Deploy site.

---

## 2. Backend Deployment (Render)

The backend is configured via declarative Infrastructure-as-Code in `render.yaml`.

### Render Web Service Specification:
- **Runtime:** Python 3.12.10
- **Build Command:**
  ```bash
  pip install --upgrade pip && pip install -r requirements.txt && alembic upgrade head
  ```
- **Start Command:**
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port $PORT
  ```
- **Health Check Path:** `/api/health`

### Environment Variables:
- `ENVIRONMENT`: `production`
- `DEBUG`: `false`
- `DATABASE_URL`: Connection string provided by Render PostgreSQL database
- `JWT_SECRET_KEY`: High-entropy 32+ character secret string
- `CORS_ORIGINS`: `https://aureqis.netlify.app,http://localhost:5173`
- `RATE_LIMIT_PER_MINUTE`: `180`
- `MAX_UPLOAD_MB`: `20`

---

## 3. Database Migration & Persistence

- Render manages persistent PostgreSQL instances.
- On every deployment, Alembic runs migrations (`alembic upgrade head`) ensuring schema tables are synchronized without dropping data.
