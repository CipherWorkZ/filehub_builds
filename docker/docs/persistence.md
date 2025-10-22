# Data Persistence

FileHub stores data in both a database and host-mounted volumes.

---

## 📦 Database
- By default uses SQLite stored at `./db/storage.db`
- Can be switched to PostgreSQL via `DB_URL`(currently not implemented do not switch it will break filehub!!!)

---

## 📂 Mounted Directories
- Any directories bound into the container (`/mnt/deven`, `/mnt/schme`, etc.)  
- These are read directly by FileHub and exposed in the UI

---

## 🔄 Backups
- Use host-level backups of your `./db` folder and mounted paths
- Environment variable `SYSTEM_BACKUP_ENABLED` controls automated backup jobs
