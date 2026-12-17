# 一键拉起前后端（各开一个 PowerShell 窗口）
$root = Split-Path $PSScriptRoot -Parent

Start-Process powershell -ArgumentList @(
  '-NoExit', '-Command',
  "Set-Location '$($root -replace "'","''")\backend'; Write-Host 'Backend :8000' -ForegroundColor Green; python run.py"
)

Start-Process powershell -ArgumentList @(
  '-NoExit', '-Command',
  "Set-Location '$($root -replace "'","''")\frontend'; Write-Host 'Frontend :5173' -ForegroundColor Green; npm run dev"
)

Write-Host "已在两个新窗口启动前后端，浏览器访问 http://127.0.0.1:5173" -ForegroundColor Cyan
