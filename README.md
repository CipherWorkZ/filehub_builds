# FileHub

**FileHub** is a self-hosted file and folder management service. Mount your directories, manage users/groups, and access everything via a clean web UI.  
Runs in Docker with zero setup required.

---

## 🚀 Quick Start

1. Create a folder for FileHub and inside it, create a file named **`docker-compose.yaml`**:

   ```yaml
   version: "3.9"

   services:
     filehub:
       image: patgames36/filehub:latest
       container_name: filehub
       restart: unless-stopped
       ports:
         - "8008:8000"   # host:container
       volumes:
         - ./db:/app/db
         - /mnt/deven:/mnt/deven
         - /mnt/schme:/mnt/schme
         - /plex1:/plex1
       environment:
         ADMIN_USERNAME: admin
         ADMIN_PASSWORD: changeme
         ADMIN_EMAIL: admin@local
         SECRET_KEY: supersecret
   ```

2. Start the service:

   ```bash
   docker compose up -d
   ```

3. Open your browser at:

   ```
   http://localhost:8008
   ```

   and log in with the admin credentials (`admin / changeme`).

---

## ⚙ Configuration

You can adjust settings via environment variables or an `.env` file:

| Variable          | Description                               |
|-------------------|-------------------------------------------|
| `ADMIN_USERNAME`  | Initial admin username                    |
| `ADMIN_PASSWORD`  | Initial admin password                    |
| `ADMIN_EMAIL`     | Admin email                               |
| `SECRET_KEY`      | Flask session secret (random string)      |
| `OIDC_ENABLED`    | Enable external login via OIDC (true/false) |
| `OIDC_ISSUER`     | OIDC provider issuer URL                  |
| `DB_URL`          | Database URL (defaults to SQLite)         |

---

## 🌐 Access

- Web UI: [http://localhost:8008](http://localhost:8008)  
- Admin dashboard: `/admin`  
- User login: `/auth/login`

---

## 📦 Data Persistence

- Database stored in `./db` (bind-mounted on host)  
- Mounted paths (e.g. `/mnt/deven`, `/plex1`) appear in FileHub for browsing and management  
# filehub_builds
