#!/usr/bin/env pwsh
# 星梦智能助手 · 本地一键启动（后端 8000 + 前端 5173）
# 前置：已安装 uv，已配置 backend/.env，MySQL 已初始化。
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

if (-not (Test-Path "$root/backend/.env")) {
    Write-Host "[!] 缺少 backend/.env，请先复制 .env.example 并填入真实值： cp backend/.env.example backend/.env" -ForegroundColor Yellow
    exit 1
}

Write-Host "[1/2] 启动后端 http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process pwsh -ArgumentList @(
    "-NoExit", "-Command",
    "cd '$root/backend'; uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
)

Start-Sleep -Seconds 3
Write-Host "[2/2] 启动前端 http://127.0.0.1:5173 ..." -ForegroundColor Cyan
Start-Process pwsh -ArgumentList @(
    "-NoExit", "-Command",
    "cd '$root/frontend'; python -m http.server 5173"
)

Start-Sleep -Seconds 2
Write-Host "打开 http://127.0.0.1:5173/login.html 开始使用" -ForegroundColor Green
