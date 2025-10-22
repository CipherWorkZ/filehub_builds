# Configuration

FileHub is configured entirely through environment variables (or `.env` file).  
This section describes the most important options and provides a **full `.env` example** to help you get started.

---

## 📄 Example `.env` File

```dotenv
########################################################
# Database
########################################################
DB_BACKEND=sqlite
BROWSER_ROOT=/
DB_URL=sqlite:///./db/storage.db

# For Postgres (future)
# DB_BACKEND=postgres
# DB_URL=postgresql://user:pass@localhost:5432/storage_db

########################################################
# Admin Bootstrap (first-time seed user)
########################################################
ADMIN_USERNAME=admin
ADMIN_EMAIL=admin@local
ADMIN_PASSWORD=SuperSecret123

########################################################
# General Settings
########################################################
DEFAULT_TIMEZONE=UTC
DEFAULT_LANGUAGE=en
GENERAL_BRAND_NAME=FileHub
GENERAL_SESSION_TIMEOUT_MINUTES=30

########################################################
# Authentication & Security
########################################################
AUTH_OIDC_ENABLED=true
AUTH_OIDC_ISSUER=https://auth.example.com
AUTH_OIDC_CLIENT_ID=folder-service
AUTH_OIDC_CLIENT_SECRET=changeme
AUTH_OIDC_GROUPS_CLAIM=groups
AUTH_OIDC_USERNAME_CLAIM=preferred_username
AUTH_OIDC_AUTO_FLOW=false

AUTH_LOCAL_ENABLED=true
AUTH_PASSWORD_POLICY_MIN_LENGTH=8
AUTH_PASSWORD_POLICY_REQUIRE_SPECIAL=true
AUTH_LOGIN_ATTEMPTS_MAX=5
AUTH_LOGIN_ATTEMPTS_WINDOW_MINUTES=15

########################################################
# Storage / File Management
########################################################
STORAGE_DEFAULT_QUOTA_MB=10240
STORAGE_MAX_UPLOAD_MB=512
STORAGE_ALLOWED_EXTENSIONS=pdf,docx,jpg,png
STORAGE_RECYCLE_BIN_ENABLED=true
STORAGE_RECYCLE_BIN_RETENTION_DAYS=30

########################################################
# Audit / Logging
########################################################
LOGGING_LEVEL=INFO
LOGGING_RETENTION_DAYS=90
LOGGING_EXTERNAL_SYSLOG=
LOGGING_AUDIT_ENABLED=true

########################################################
# API / Integrations
########################################################
API_RATE_LIMIT_REQUESTS_PER_MINUTE=120
API_ALLOW_CORS_ORIGINS=*
API_ENABLE_GRAPHQL=false
API_TOKEN_EXPIRY_DAYS=30

########################################################
# Notifications
########################################################
NOTIFY_EMAIL_ENABLED=false
NOTIFY_EMAIL_SMTP_HOST=
NOTIFY_EMAIL_SMTP_PORT=587
NOTIFY_EMAIL_SMTP_USER=
NOTIFY_EMAIL_SMTP_PASSWORD=
NOTIFY_EMAIL_FROM_ADDRESS=noreply@example.com
NOTIFY_SLACK_WEBHOOK_URL=
NOTIFY_DISCORD_WEBHOOK_URL=

########################################################
# Maintenance / System
########################################################
SYSTEM_MAINTENANCE_MODE=false
SYSTEM_BACKUP_ENABLED=true
SYSTEM_BACKUP_SCHEDULE_CRON=0 3 * * *
SYSTEM_UPDATE_CHANNEL=stable
PROXY_MODE=true
```

---

## 🔑 Authentication Variables

- `ADMIN_USERNAME` → Initial admin username  
- `ADMIN_PASSWORD` → Initial admin password  
- `ADMIN_EMAIL` → Admin email  
- `AUTH_LOCAL_ENABLED` → Enable/disable local login (true/false)  
- `AUTH_OIDC_ENABLED` → Enable OpenID Connect login (true/false)  
- `AUTH_OIDC_ISSUER` → OIDC provider issuer URL  
- `AUTH_OIDC_CLIENT_ID` → OIDC client ID  
- `AUTH_OIDC_CLIENT_SECRET` → OIDC client secret  

---

## ⚙️ General Settings

- `SECRET_KEY` → Flask session secret (required for security)  
- `DEFAULT_TIMEZONE` → Default timezone (e.g., `UTC`)  
- `GENERAL_SESSION_TIMEOUT_MINUTES` → Session expiration  

---

## 💾 Storage

- `STORAGE_DEFAULT_QUOTA_MB` → Default quota per user  
- `STORAGE_MAX_UPLOAD_MB` → Max upload size  
- `STORAGE_ALLOWED_EXTENSIONS` → Allowed file types  
- `STORAGE_RECYCLE_BIN_ENABLED` → Enable recycle bin (true/false)  
- `STORAGE_RECYCLE_BIN_RETENTION_DAYS` → Days before deletion  

---

## 📊 Logging

- `LOGGING_LEVEL` → Log level (`DEBUG`, `INFO`, `WARNING`, `ERROR`)  
- `LOGGING_RETENTION_DAYS` → Days to keep logs  

---

## 🔌 API / Integrations

- `API_RATE_LIMIT_REQUESTS_PER_MINUTE` → Rate limit for API calls  
- `API_ALLOW_CORS_ORIGINS` → Allowed origins for CORS  
- `API_TOKEN_EXPIRY_DAYS` → Token expiration  

---

For most users, copying the example `.env` above and adjusting only `ADMIN_*` and `SECRET_KEY` is enough to get FileHub running.
