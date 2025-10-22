import os
from datetime import datetime
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from argon2 import PasswordHasher

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(BASE_DIR, ".env"))

DB_URL = os.getenv("DB_URL", f"sqlite:///{os.path.join(BASE_DIR, 'db', 'storage.db')}")
engine = create_engine(DB_URL, echo=False, future=True)
ph = PasswordHasher()

def seed():
    with engine.begin() as conn:
        now = datetime.utcnow()

        # --- Users (admin) ---
        conn.execute(
            text("""
            INSERT INTO users (username, email, is_admin, created_at, updated_at)
            VALUES (:username, :email, 1, :now, :now)
            ON CONFLICT(username) DO UPDATE SET email = excluded.email
            """),
            {"username": os.getenv("ADMIN_USERNAME", "admin"),
             "email": os.getenv("ADMIN_EMAIL", "admin@local"),
             "now": now}
        )

        user_id = conn.execute(
            text("SELECT id FROM users WHERE username=:u"),
            {"u": os.getenv("ADMIN_USERNAME", "admin")}
        ).scalar()

        # --- Identity (admin local login) ---
        pw_hash = ph.hash(os.getenv("ADMIN_PASSWORD", "admin123"))
        try:
            conn.execute(
                text("""
                INSERT INTO identities (user_id, provider, password_hash, password_algo, password_updated_at, created_at)
                VALUES (:user_id, 'local', :pw_hash, 'argon2id', :now, :now)
                """),
                {"user_id": user_id, "pw_hash": pw_hash, "now": now}
            )
        except Exception:
            pass

        # --- Groups ---
        admins_gid = conn.execute(
            text("INSERT INTO groups (name, created_at) VALUES ('admins', :now) "
                 "ON CONFLICT(name) DO UPDATE SET name=excluded.name RETURNING id"),
            {"now": now}
        ).scalar()

        users_gid = conn.execute(
            text("INSERT INTO groups (name, created_at) VALUES ('users', :now) "
                 "ON CONFLICT(name) DO UPDATE SET name=excluded.name RETURNING id"),
            {"now": now}
        ).scalar()

        # --- User → Group mapping ---
        conn.execute(
            text("INSERT OR IGNORE INTO user_groups (user_id, group_id) VALUES (:uid, :gid)"),
            {"uid": user_id, "gid": admins_gid}
        )

        # --- Default permissions ---
        # 🚫 Skip here — storages don’t exist yet
        # Admins will be auto-granted full perms when new storages are created
        print("ℹ️ Skipping permissions seeding (no storages yet).")

        # --- Settings (all defaults) ---
        settings = {
            "general.timezone": os.getenv("DEFAULT_TIMEZONE", "UTC"),
            "general.language": os.getenv("DEFAULT_LANGUAGE", "en"),
            "general.ui_theme": os.getenv("DEFAULT_UI_THEME", "dark"),
            "general.session_timeout_minutes": int(os.getenv("SESSION_TIMEOUT", 30)),
            "auth.oidc.enabled": os.getenv("OIDC_ENABLED", "false").lower() == "true",
            "auth.oidc.issuer": os.getenv("OIDC_ISSUER", ""),
            "auth.oidc.client_id": os.getenv("OIDC_CLIENT_ID", ""),
            "auth.oidc.client_secret": os.getenv("OIDC_CLIENT_SECRET", ""),
            "auth.oidc.groups_claim": os.getenv("OIDC_GROUPS_CLAIM", "groups"),
            "auth.oidc.username_claim": os.getenv("OIDC_USERNAME_CLAIM", "preferred_username"),
            "auth.local.enabled": os.getenv("LOCAL_AUTH_ENABLED", "true").lower() == "true",
            "auth.password_policy.min_length": int(os.getenv("PASSWORD_MIN_LENGTH", 8)),
            "auth.password_policy.require_special": os.getenv("PASSWORD_REQUIRE_SPECIAL", "true").lower() == "true",
            "auth.login_attempts.max": int(os.getenv("LOGIN_ATTEMPTS_MAX", 5)),
            "auth.login_attempts.window_minutes": int(os.getenv("LOGIN_WINDOW_MINUTES", 15)),
            "storage.default_quota_mb": int(os.getenv("STORAGE_DEFAULT_QUOTA_MB", 10240)),
            "storage.max_upload_mb": int(os.getenv("STORAGE_MAX_UPLOAD_MB", 512)),
            "storage.allowed_extensions": os.getenv("STORAGE_ALLOWED_EXTS", "pdf,docx,jpg,png").split(","),
            "storage.recycle_bin.enabled": os.getenv("RECYCLE_BIN_ENABLED", "true").lower() == "true",
            "storage.recycle_bin.retention_days": int(os.getenv("RECYCLE_RETENTION_DAYS", 30)),
            "logging.level": os.getenv("LOG_LEVEL", "INFO"),
            "logging.retention_days": int(os.getenv("LOG_RETENTION_DAYS", 90)),
            "logging.external_syslog": os.getenv("LOG_SYSLOG", ""),
            "logging.audit_enabled": os.getenv("LOG_AUDIT_ENABLED", "true").lower() == "true",
            "api.rate_limit.requests_per_minute": int(os.getenv("API_RATE_LIMIT", 120)),
            "api.allow_cors_origins": os.getenv("API_CORS", "*").split(","),
            "api.enable_graphql": os.getenv("API_GRAPHQL", "false").lower() == "true",
            "api.token_expiry_days": int(os.getenv("API_TOKEN_EXPIRY_DAYS", 30)),
            "notify.email.enabled": os.getenv("EMAIL_ENABLED", "false").lower() == "true",
            "notify.email.smtp_host": os.getenv("EMAIL_SMTP_HOST", ""),
            "notify.email.smtp_port": int(os.getenv("EMAIL_SMTP_PORT", 587)),
            "notify.email.smtp_user": os.getenv("EMAIL_SMTP_USER", ""),
            "notify.email.smtp_password": os.getenv("EMAIL_SMTP_PASS", ""),
            "notify.email.from_address": os.getenv("EMAIL_FROM", "noreply@example.com"),
            "notify.slack.webhook_url": os.getenv("SLACK_WEBHOOK", ""),
            "notify.discord.webhook_url": os.getenv("DISCORD_WEBHOOK", ""),
            "system.maintenance_mode": os.getenv("SYSTEM_MAINTENANCE", "false").lower() == "true",
            "system.backup.enabled": os.getenv("BACKUP_ENABLED", "true").lower() == "true",
            "system.backup.schedule_cron": os.getenv("BACKUP_CRON", "0 3 * * *"),
            "system.update_channel": os.getenv("UPDATE_CHANNEL", "stable"),
        }

        for key, val in settings.items():
            if "sqlite" in DB_URL:
                conn.execute(
                    text("""
                    INSERT INTO settings (key, value, updated_by, updated_at)
                    VALUES (:key, :value, :user_id, :now)
                    ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
                    """),
                    {"key": key, "value": str(val), "user_id": user_id, "now": now}
                )
            else:
                conn.execute(
                    text("""
                    INSERT INTO settings (key, value, updated_by, updated_at)
                    VALUES (:key, :value::jsonb, :user_id, :now)
                    ON CONFLICT (key) DO UPDATE
                      SET value = EXCLUDED.value,
                          updated_at = EXCLUDED.updated_at,
                          updated_by = EXCLUDED.updated_by
                    """),
                    {"key": key, "value": f"\"{val}\"", "user_id": user_id, "now": now}
                )

        print("✅ Seed complete: admin + groups + settings ready.")


if __name__ == "__main__":
    seed()
