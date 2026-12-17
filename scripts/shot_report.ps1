# ============================================================================
# 体检康 P2-3 A4 报告预览截图（Edge headless，轮询落盘 + 重试）
# 用法：pwsh -File scripts/shot_report.ps1
# 前置：前端 5173、后端 8000 运行；report_id=1 存在
# ============================================================================
$ErrorActionPreference = 'Continue'
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$out = "F:\DouBao\health-check-system\docs\preview-p2-report-a4.png"
$url = "http://127.0.0.1:5173/__shot.html?to=%2Fbusiness%2Freport-preview%3Freport_id%3D1"
$prof = "F:\DouBao\health-check-system\scripts\.edge-prof-report-a4"

function Wait-Shot($path, $timeoutSec = 30) {
  $deadline = (Get-Date).AddSeconds($timeoutSec)
  $last = -1
  while ((Get-Date) -lt $deadline) {
    if (Test-Path $path) {
      $len = (Get-Item $path).Length
      if ($len -gt 10000 -and $len -eq $last) { return $len }
      $last = $len
    }
    Start-Sleep -Milliseconds 800
  }
  return 0
}

if (Test-Path $out) { Remove-Item $out -Force }
$ok = $false
for ($try = 1; $try -le 3 -and -not $ok; $try++) {
  & $edge --headless=new --disable-gpu --no-sandbox --user-data-dir="$prof" `
    --no-first-run --no-default-browser-check --disable-dev-shm-usage --hide-scrollbars `
    --window-size=1240,1780 --virtual-time-budget=18000 --screenshot="$out" "$url" 2>$null
  $len = Wait-Shot $out
  if ($len -gt 0) { $ok = $true; Write-Output ("OK   {0} bytes (try {1})" -f $len, $try) }
  else { Write-Output ("RETRY try {0}" -f $try); Start-Sleep -Seconds 2 }
}
if (-not $ok) { Write-Output "FAIL" }
