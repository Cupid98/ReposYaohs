# ============================================================
# 体检康 · 空库一键初始化（以 HCCHECK 业务用户执行结构与种子脚本）
# ------------------------------------------------------------
# 前置：
#   1) 已用 system 执行 sql\03_create_hccheck_user.sql 创建 HCCHECK（脚本会交互提示设置密码）；
#   2) sqlplus 已在 PATH（Oracle 服务端或 Instant Client），且能连通 127.0.0.1:1521/ORCL19。
#
# 用法（正式客户库，默认跳过 08/12 演示数据）：
#   .\scripts\init_db.ps1 -Password "HCCHECK密码"
# 含演示数据（08 标杆单 + 12 黑名单演示）：
#   .\scripts\init_db.ps1 -Password "HCCHECK密码" -IncludeDemo
# 自定义连接：
#   .\scripts\init_db.ps1 -Dsn "127.0.0.1:1521/ORCL19" -User HCCHECK -Password "xxx"
#
# 说明：密码建议不要含 @ 符号（sqlplus 连接串分隔符）；如必须含，请改用 /nolog + CONNECT。
# ============================================================
[CmdletBinding()]
param(
    [string]$Dsn = "127.0.0.1:1521/ORCL19",
    [string]$User = "HCCHECK",
    [Parameter(Mandatory = $true, HelpMessage = "HCCHECK 数据库口令")]
    [string]$Password,
    [switch]$IncludeDemo,
    [string]$Sqlplus = "sqlplus"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$env:NLS_LANG = "AMERICAN_AMERICA.AL32UTF8"

# 正式库初始化顺序（01 结构 → 02 字典 → 05 RBAC → 06 基础数据 → 07 业务核心
#   → 09 P2 增强 → 10 发证 → 11 黑名单 → 13 注释 → 14 科室小结 → 04 校验）
$scripts = @(
    "01_schema_mvp.sql",
    "02_seed_dict.sql",
    "05_system_rbac.sql",
    "06_base_data.sql",
    "07_biz_core.sql"
)
if ($IncludeDemo) { $scripts += "08_demo_complete.sql" }
$scripts += @(
    "09_p2_enhance.sql",
    "10_cert_issue.sql",
    "11_blacklist.sql"
)
if ($IncludeDemo) { $scripts += "12_blacklist_demo.sql" }
$scripts += @(
    "13_column_comments.sql",
    "14_exam_summary.sql",
    "04_verify.sql"
)

foreach ($s in $scripts) {
    $path = Join-Path $root ("sql\" + $s)
    if (-not (Test-Path -LiteralPath $path)) {
        throw "缺少脚本：$path"
    }
    Write-Host ("==> 执行 " + $s) -ForegroundColor Cyan
    & $Sqlplus -S ("{0}/{1}@{2}" -f $User, $Password, $Dsn) ("@" + $path)
    if ($LASTEXITCODE -ne 0) {
        throw ("脚本执行失败：" + $s + "（sqlplus 退出码 " + $LASTEXITCODE + "），请按上方 ORA 报错排查后重跑（脚本均幂等）。")
    }
}

Write-Host ""
Write-Host "数据库初始化完成。" -ForegroundColor Green
Write-Host "下一步：复制 backend\.env.example 为 backend\.env，填写 ORACLE_PASSWORD / JWT_SECRET / ADMIN_DEFAULT_PASSWORD，然后启动后端。"
Write-Host "内置管理员 admin 在后端首次启动时幂等创建，初始密码取 backend\.env 的 ADMIN_DEFAULT_PASSWORD（未设置时为开发默认 Admin@123，仅限内网演示，生产务必修改）。"
