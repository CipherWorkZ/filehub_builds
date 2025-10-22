# Getting Started

This guide will walk you through setting up FileHub for the first time.

---

## 1. Prerequisites
- Docker & Docker Compose installed
- At least one directory to mount (e.g., `/mnt/deven`, `/mnt/schme`)

---

## 2. Configuration
FileHub requires a `.env` file for initial setup (admin account, DB connection, etc.).  
See [Configuration](config.md) for the full list of variables.

---

## 3. Running FileHub
1. Create a `docker-compose.yaml` and `.env` file in your project folder.  
2. Start FileHub:

   ```bash
   docker compose up -d
