#!/bin/sh
set -e

# Ensure db folder exists
mkdir -p /app/db

# Seeding is now handled inside the app itself
echo "🚀 Starting app (DB seeding handled by Flask)"

# Hand off to CMD (gunicorn)
exec "$@"
