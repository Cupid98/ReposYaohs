# 启动 FastAPI 后端（端口 8000）
$root = Split-Path $PSScriptRoot -Parent
Set-Location (Join-Path $root 'backend')
Write-Host "启动后端: http://127.0.0.1:8000/docs" -ForegroundColor Green
python run.py
