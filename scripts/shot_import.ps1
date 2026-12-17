# ============================================================================
# 体检康 P2-4 批量导入对话框截图（Edge headless，?import=1 深链自动打开）
# 用法：pwsh -File scripts/shot_import.ps1
# ============================================================================
$ErrorActionPreference = 'Continue'
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$docs = "F:\DouBao\health-check-system\docs"
$base = "http://127.0.0.1:5173/__shot.html?to="
$to = '/business/appointment?import=1'
$enc = [uri]::EscapeDataString($to)
$url = $base + $enc
$prof = "F:\DouBao\health-check-system\scripts\.edge-prof-import-1"
$out = Join-Path $docs 'preview-p2-import-dialog.png'
if (Test-Path $out) { Remove-Item $out -Force }

function Wait-Shot($p, $timeoutSec = 25) {
  $deadline = (Get-Date).AddSeconds($timeoutSec); $last = -1
  while ((Get-Date) -lt $deadline) {
    if (Test-Path $p) { $len = (Get-Item $p).Length; if ($len -gt 10000 -and $len -eq $last) { return $len }; $last = $len }
    Start-Sleep -Milliseconds 800
  }
  return 0
}

$ok = $false
for ($try = 1; $try -le 2 -and -not $ok; $try++) {
  & $edge --headless=new --disable-gpu --no-sandbox --user-data-dir="$prof" --no-first-run --no-default-browser-check `
    --disable-dev-shm-usage --hide-scrollbars --force-prefers-reduced-motion --window-size=1600,1150 `
    --virtual-time-budget=20000 --screenshot="$out" "$url" 2>$null
  $len = Wait-Shot $out
  if ($len -gt 0) { $ok = $true; Write-Output ("OK preview-p2-import-dialog.png {0} bytes (try {1})" -f $len, $try) }
  else { Write-Output ("RETRY try {0}" -f $try); Start-Sleep -Seconds 2 }
}
if (-not $ok) { Write-Output "FAIL" }
Write-Output "SHOT DONE"
