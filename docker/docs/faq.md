# FAQ

**Q: How do I reset the admin password?**  
A: Update `ADMIN_PASSWORD` in `.env` and restart FileHub. It will not overwrite existing users unless you wipe the database.

---

**Q: Can I use PostgreSQL instead of SQLite?**  
A: Yes. Set `DB_BACKEND=postgres` and provide `DB_URL` in `.env`.

---

**Q: How do I update FileHub?**  
A: Pull the latest Docker image and restart your container:
```bash
docker pull patgames36/filehub:latest
docker compose up -d
