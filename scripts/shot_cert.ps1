# ============================================================================
# 体检康 P3-1 证件打印中心截图（Edge headless）
# 1) 候选列表页  2) ?reg_id=1 自动预览证件卡
# 用法：pwsh -File scripts/shot_cert.ps1
# ============================================================================
$ErrorActionPreference = 'Continue'
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$docs = "F:\DouBao\health-check-system\docs"
$base = "http://127.0.0.1:5173/__shot.html?to="

$shots = @(
  @{ to = '/business/cert-print';                 out = 'preview-p3-cert-list.png'; w = 1600; h = 1020; prof = '.edge-prof-cert-list-1' },
  @{ to = '/business/cert-print?reg_id=1';        out = 'preview-p3-cert-card.png'; w = 1600; h = 1560; prof = '.edge-prof-cert-card-1' }
)

function Wait-Shot($p, $timeoutSec = 25) {
  $deadline = (Get-Date).AddSeconds($timeoutSec); $last = -1
  while ((Get-Date) -lt $deadline) {
    if (Test-Path $p) { $len = (Get-Item $p).Length; if ($len -gt 10000 -and $len -eq $last) { return $len }; $last = $len }
    Start-Sleep -Milliseconds 800
  }
  return 0
}

foreach ($s in $shots) {
  $enc = [uri]::EscapeDataString($s.to)
  $url = $base + $enc
  $out = Join-Path $docs $s.out
  if (Test-Path $out) { Remove-Item $out -Force }
  $prof = Join-Path "F:\DouBao\health-check-system\scripts" $s.prof
  $ok = $false
  for ($try = 1; $try -le 2 -and -not $ok; $try++) {
    & $edge --headless=new --disable-gpu --no-sandbox --user-data-dir="$prof" --no-first-run --no-default-browser-check `
      --disable-dev-shm-usage --hide-scrollbars --force-prefers-reduced-motion --force-device-scale-factor=1 --high-dpi-support=1 `
      --window-size=$($s.w),$($s.h) --virtual-time-budget=20000 --screenshot="$out" "$url" 2>$null
    $len = Wait-Shot $out
    if ($len -gt 0) { $ok = $true; Write-Output ("OK {0} {1} bytes (try {2})" -f $s.out, $len, $try) }
    else { Write-Output ("RETRY {0} try {1}" -f $s.out, $try); Start-Sleep -Seconds 2 }
  }
  if (-not $ok) { Write-Output ("FAIL " + $s.out) }
}
Write-Output "SHOT DONE"
