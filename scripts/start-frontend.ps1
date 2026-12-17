# 启动 Vue3 前端开发服务器（端口 5173）
$root = Split-Path $PSScriptRoot -Parent
Set-Location (Join-Path $root 'frontend')
Write-Host "启动前端: http://127.0.0.1:5173" -ForegroundColor Green
npm run dev
