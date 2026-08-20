#!/usr/bin/env bash
# Starts the RISKOS backend (FastAPI) and frontend (Next.js) together.
# Assumes you've already run the one-time setup in README.md
# (pip install, data generation, model training, npm install, npm run build).
set -e

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Starting RISKOS backend on :8000 ..."
(cd "$ROOT_DIR/backend" && python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000) &
BACKEND_PID=$!

echo "Starting RISKOS frontend on :3000 ..."
(cd "$ROOT_DIR/frontend" && npm start) &
FRONTEND_PID=$!

trap "echo 'Stopping...'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null" EXIT INT TERM

echo ""
echo "Backend:  http://localhost:8000/docs"
echo "Frontend: http://localhost:3000"
echo "(first backend request will be slow ~15-20s while models/data load)"
echo ""

wait
