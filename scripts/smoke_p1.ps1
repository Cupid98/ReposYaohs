# ============================================================================
# 体检康 P1 端到端冒烟：登记 -> 收费 -> 分检 -> 科室批量录入 -> 总检 -> 出报告
# 用法：pwsh -File scripts/smoke_p1.ps1
# 前置：后端已在 127.0.0.1:8000 运行，07_biz_core.sql 已执行
# 说明：在开发库创建一条完整演示单（保留作为前端截图/演示数据），不做删除
# ============================================================================
$ErrorActionPreference = 'Stop'
$Base = 'http://127.0.0.1:8000/api'

function Invoke-Api($method, $path, $body, $token) {
  $h = @{ 'Content-Type' = 'application/json; charset=utf-8' }
  if ($token) { $h['Authorization'] = "Bearer $token" }
  $json = $null
  if ($null -ne $body) { $json = ($body | ConvertTo-Json -Depth 8) }
  return Invoke-RestMethod -Uri "$Base$path" -Method $method -Headers $h -Body $json -TimeoutSec 30
}
function Check($name, $cond, $detail) {
  if ($cond) { Write-Host "[PASS] $name  $detail" -ForegroundColor Green }
  else { Write-Host "[FAIL] $name  $detail" -ForegroundColor Red; throw "冒烟失败：$name" }
}

# 1) 登录（管理员口令从环境变量 ADMIN_PASSWORD 或 backend/.env 的 ADMIN_DEFAULT_PASSWORD 读取，勿硬编码）
$adminPwd = $env:ADMIN_PASSWORD
if (-not $adminPwd) {
  $envFile = Join-Path $PSScriptRoot '..\backend\.env'
  if (Test-Path $envFile) {
    $envLine = Get-Content $envFile | Where-Object { $_ -match '^\s*ADMIN_DEFAULT_PASSWORD\s*=' } | Select-Object -First 1
    if ($envLine) { $adminPwd = ($envLine -split '=', 2)[1].Trim('"').Trim("'") }
  }
}
if (-not $adminPwd) { throw '未找到管理员密码：请设置环境变量 ADMIN_PASSWORD，或在 backend/.env 配置 ADMIN_DEFAULT_PASSWORD' }
$login = Invoke-Api 'POST' '/auth/login' @{ username = 'admin'; password = $adminPwd } $null
$token = $login.data.token
Check '登录获取 token' ($token.Length -gt 20) "token 长度=$($token.Length)"

# 2) 从业人员套餐
$pkgs = Invoke-Api 'GET' '/base/packages?page=1&page_size=200' $null $token
$pkg = $pkgs.data.list | Where-Object { $_.package_code -eq 'PKG_PRACT' } | Select-Object -First 1
Check '从业人员套餐 PKG_PRACT' ($null -ne $pkg) "package_id=$($pkg.id) price=$($pkg.price)"

# 3) 演示人员张三
$persons = Invoke-Api 'GET' '/biz/persons?keyword=%E5%BC%A0%E4%B8%89&page=1&page_size=20' $null $token
$person = $persons.data.list | Select-Object -First 1
Check '演示人员张三' ($null -ne $person) "person_id=$($person.id)"

# 4) 体检登记
$regBody = @{
  person_id   = $person.id
  exam_type   = 'PRACTITIONER'
  package_id  = $pkg.id
  unit_name   = '西安康检演示单位'
  region_code = '610102'
  cert_type   = 'CERT_HEALTH'
  batch_no    = 'SMOKE-P1'
  remark      = 'P1 端到端冒烟脚本创建'
}
$reg = Invoke-Api 'POST' '/biz/registrations' $regBody $token
$regId = $reg.data.id
$regNo = $reg.data.reg_no
Check '体检登记' ($regId -gt 0) "reg_id=$regId reg_no=$regNo"

# 5) 收费（不附明细，后端按套餐价收取）
$charge = Invoke-Api 'POST' "/biz/registrations/$regId/charge" @{ pay_type = '现金'; discount = 0; items = @() } $token
Check '收费' ($charge.data.charge_no) "charge_no=$($charge.data.charge_no) total=$($charge.data.total) paid=$($charge.data.paid)"

# 6) 分检（套餐展开为科室指引单）
$assign = Invoke-Api 'POST' "/biz/registrations/$regId/assign" @{} $token
Check '分检生成指引单' ($assign.data.order_count -gt 0) "order_count=$($assign.data.order_count)"

# 7) 拉取指引单
$ordersResp = Invoke-Api 'GET' "/biz/exam-orders?reg_id=$regId&page=1&page_size=200" $null $token
$orders = @($ordersResp.data.list)
Check '指引单可查询' ($orders.Count -gt 0) "count=$($orders.Count)"

# 8) 按科室分组批量录入（与前端“当前科室”提交口径一致）
$savedTotal = 0
foreach ($g in ($orders | Group-Object dept_id)) {
  $items = @($g.Group | ForEach-Object {
    @{
      reg_id          = $regId
      order_id        = $_.id
      exam_item_id    = $_.exam_item_id
      item_name       = $_.item_name
      result_value    = '正常'
      result_num      = $null
      unit            = $null
      reference_range = $null
      is_abnormal     = 0
      conclusion_code = $null
    }
  })
  $r = Invoke-Api 'POST' '/biz/exam-results/batch' @{ dept_id = [int]$g.Name; doctor_id = $null; batch_no = 'SMOKE-P1'; items = $items } $token
  $savedTotal += [int]$r.data.saved
}
Check '科室批量录入' ($savedTotal -eq $orders.Count) "saved=$savedTotal / orders=$($orders.Count)"

# 9) 全部项目完成 -> 自动待总检
Start-Sleep -Milliseconds 300
$detail = Invoke-Api 'GET' "/biz/registrations/$regId" $null $token
Check '状态自动推进到 PENDING_AUDIT' ($detail.data.status -eq 'PENDING_AUDIT') "status=$($detail.data.status)"

# 10) 总检审核
$audit = Invoke-Api 'POST' "/biz/registrations/$regId/audit" @{ overall_result = 'PASS'; chief_opinion = '各科室检查结果未见明显异常，符合从业人员健康检查合格标准。' } $token
Check '总检审核生成报告' ($audit.data.report_id -gt 0) "report_id=$($audit.data.report_id)"

# 11) 出具报告
$issue = Invoke-Api 'POST' "/biz/registrations/$regId/report" @{} $token
Check '出具报告' ($issue.code -eq 0) $issue.message

# 12) 报告可查询
$reps = Invoke-Api 'GET' "/biz/reports?keyword=$regNo&page=1&page_size=20" $null $token
$rep = $reps.data.list | Select-Object -First 1
Check '报告列表可查' ($null -ne $rep -and $rep.report_no) "report_no=$($rep.report_no) report_status=$($rep.report_status)"

Write-Host ""
Write-Host "===== P1 端到端冒烟全部通过 =====" -ForegroundColor Cyan
Write-Host "reg_id=$regId  reg_no=$regNo  report_id=$($audit.data.report_id)  report_no=$($rep.report_no)"
