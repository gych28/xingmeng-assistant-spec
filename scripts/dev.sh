#!/usr/bin/env bash
# 星梦智能助手 · 本地一键启动（后端 8000 + 前端 5173）
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ ! -f "$ROOT/backend/.env" ]; then
  echo "[!] 缺少 backend/.env，请先： cp backend/.env.example backend/.env 并填入真实值"
  exit 1
fi

echo "[1/2] 启动后端 http://127.0.0.1:8000 ..."
( cd "$ROOT/backend" && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 ) &
BACK_PID=$!

echo "[2/2] 启动前端 http://127.0.0.1:5173 ..."
( cd "$ROOT/frontend" && python3 -m http.server 5173 ) &

echo "打开 http://127.0.0.1:5173/login.html 开始使用（Ctrl+C 退出）"
trap "kill $BACK_PID 2>/dev/null || true" EXIT
wait
