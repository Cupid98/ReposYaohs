# ============================================================
# 体检康 · 客户交付包构建脚本（完整演示包 v1.0.0）
# 用法：powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1
# 产物：F:\DouBao\体检康-部署包-v1.0.0-2026-12-17.zip 与同名 .sha256
# 说明：只做本地复制/压缩，不写数据库、不对外上传；已存在的暂存目录/zip 不自动覆盖。
# ============================================================
[CmdletBinding()]
param(
    [string]$Version = "v1.0.0",
    [string]$Date = "2026-12-17",
    [string]$Root = "F:\DouBao\health-check-system",
    [string]$ReleaseRoot = "F:\DouBao\health-check-system-release",
    [string]$ZipDir = "F:\DouBao"
)

$ErrorActionPreference = "Stop"
$stageName = "体检康-$Version"
$stage = Join-Path $ReleaseRoot $stageName
$zip = Join-Path $ZipDir ("体检康-部署包-{0}-{1}.zip" -f $Version, $Date)
$sha = "$zip.sha256"

function Invoke-RoboCopy {
    param([string]$Src, [string]$Dst, [string[]]$XD = @(), [string[]]$XF = @())
    if (-not (Test-Path -LiteralPath $Src)) { throw "源目录不存在：$Src" }
    $rcArgs = @($Src, $Dst, "/E", "/NFL", "/NDL", "/NJH", "/NJS", "/NP", "/R:1", "/W:1")
    if ($XD.Count -gt 0) { $rcArgs += "/XD"; $rcArgs += $XD }
    if ($XF.Count -gt 0) { $rcArgs += "/XF"; $rcArgs += $XF }
    Write-Host ("  robocopy {0} -> {1}" -f $Src, $Dst) -ForegroundColor DarkGray
    & robocopy @rcArgs | Out-Null
    $code = $LASTEXITCODE
    if ($code -ge 8) { throw "robocopy 失败（退出码 $code）：$Src -> $Dst" }
}

Write-Host "==> 1/5 检查产物与暂存目录" -ForegroundColor Cyan
if (-not (Test-Path -LiteralPath (Join-Path $Root "frontend\dist\index.html"))) {
    throw "frontend\dist\index.html 不存在，请先在 frontend 执行 npm run build。"
}
if (Test-Path -LiteralPath $stage) {
    throw "暂存目录已存在：$stage ；为避免覆盖请先确认后手动删除，或更换 -Version。"
}
if (Test-Path -LiteralPath $zip) {
    throw "zip 已存在：$zip ；为避免覆盖请先确认后手动删除，或更换 -Date/-Version。"
}
New-Item -ItemType Directory -Path $stage -Force | Out-Null

Write-Host "==> 2/5 按白名单复制" -ForegroundColor Cyan
# 后端：排除真实 .env、虚拟环境、缓存
Invoke-RoboCopy (Join-Path $Root "backend") (Join-Path $stage "backend") `
    -XD @("venv", ".venv", "__pycache__") -XF @(".env", "*.pyc")
# 前端：保留 dist，排除 node_modules 与截图辅助页
Invoke-RoboCopy (Join-Path $Root "frontend") (Join-Path $stage "frontend") `
    -XD @("node_modules") -XF @("__shot.html", "*.log")
# 数据库脚本（01–14，含演示 08/12）
Invoke-RoboCopy (Join-Path $Root "sql") (Join-Path $stage "sql")
# 脚本：排除临时浏览器配置、日志、done 标记
Invoke-RoboCopy (Join-Path $Root "scripts") (Join-Path $stage "scripts") `
    -XD @(".edge-prof-*") -XF @("*.log", "*.done")
# 文档：排除临时调试图
Invoke-RoboCopy (Join-Path $Root "docs") (Join-Path $stage "docs") -XF @("probe.png")
# 根目录文件
foreach ($f in @("README.md", "部署说明.txt", ".gitignore")) {
    $srcFile = Join-Path $Root $f
    if (Test-Path -LiteralPath $srcFile) { Copy-Item -LiteralPath $srcFile -Destination (Join-Path $stage $f) -Force }
}

Write-Host "==> 3/5 压缩 zip" -ForegroundColor Cyan
Get-ChildItem -LiteralPath $stage -Force | Compress-Archive -DestinationPath $zip -CompressionLevel Optimal

Write-Host "==> 4/5 计算 SHA256" -ForegroundColor Cyan
$hash = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash
$shaLine = "{0}  {1}" -f $hash, [System.IO.Path]::GetFileName($zip)
[System.IO.File]::WriteAllText($sha, $shaLine + "`n", (New-Object System.Text.UTF8Encoding($false)))

Write-Host "==> 5/5 校验包内容" -ForegroundColor Cyan
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zipObj = [System.IO.Compression.ZipFile]::OpenRead($zip)
try {
    $names = $zipObj.Entries | ForEach-Object { ($_.FullName -replace '\\', '/') }
    $required = @(
        "sql/14_exam_summary.sql",
        "sql/03_create_hccheck_user.sql",
        "frontend/dist/index.html",
        "backend/app/main.py",
        "backend/.env.example",
        "scripts/init_db.ps1",
        "部署说明.txt",
        "README.md",
        "docs/部署打包指南-客户交付版-2026-12-16.md"
    )
    foreach ($r in $required) {
        if (-not ($names -contains $r)) { throw "zip 缺少必需文件：$r" }
    }
    $forbidden = $names | Where-Object {
        $_ -match "(^|/)\.env$" -or $_ -match "node_modules/" -or $_ -match "__pycache__/" -or
        $_ -match "\.edge-prof-" -or $_ -match "\.log$" -or $_ -match "__shot\.html$" -or $_ -match "\.pyc$"
    }
    if ($forbidden) { throw ("zip 含应排除文件：`n" + ($forbidden -join "`n")) }
    $fileCount = $zipObj.Entries.Count
}
finally {
    $zipObj.Dispose()
}

$sizeMB = [math]::Round((Get-Item -LiteralPath $zip).Length / 1MB, 2)
Write-Host ""
Write-Host "打包完成：" -ForegroundColor Green
Write-Host "  zip    : $zip ($sizeMB MB, $fileCount 个条目)"
Write-Host "  sha256 : $sha"
Write-Host "  hash   : $hash"
Write-Host "  暂存目录: $stage（确认 zip 无误后可自行删除）"
# robocopy 成功时退出码可能为 1（有文件复制），显式以 0 结束，避免被误判为失败
exit 0
