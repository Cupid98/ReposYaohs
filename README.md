# 体检康 · 体检管理系统

面向体检中心的数字化体检管理后台，覆盖 **登记 → 收费 → 分检 → 科室检查 → 总检审核 → 出报告 → 打印 / 发证** 主流程，
并包含职业禁忌黑名单、健康证 / 培训证发证、RBAC 权限、空闲锁屏、操作与登录审计、数字字典与 ICD-10 编码等支撑能力。
视觉采用墨绿 / 米白 / 哑金的高端医疗风格，支持亮色 / 灰色 / 护眼三套主题。

> 技术栈：Python FastAPI + python-oracledb（thin 模式，无需 Oracle 客户端）+ Oracle 19c；
> 前端 Vue3 + Vite + Element Plus + Pinia + Vue Router + ECharts。
>
> **当前状态（2026-12-17，v1.0.0）**：Oracle 19c 实例 ORCL19、业务用户 HCCHECK、**38 张表**（含科室小结表 `T_BIZ_EXAM_SUMMARY`）；
> 登记到出报告主链路 E2E 39 项断言通过，调离 → 黑名单分支 23 项通过；P0–P3-5 与空闲锁屏均已完成。
> 客户部署与打包见 **[docs/部署打包指南-客户交付版-2026-12-16.md](docs/部署打包指南-客户交付版-2026-12-16.md)**，
> 库表字段字典见 **[docs/数据库设计说明书-2026-12-16.md](docs/数据库设计说明书-2026-12-16.md)**，
> 开发与验收流水见 **[docs/部署与交付清单-2026-12-16.md](docs/部署与交付清单-2026-12-16.md)**。

---

## 一、目录结构

```
health-check-system/
├─ backend/
│  ├─ app/
│  │  ├─ api/            # auth/system/base_data/dict/icd/dashboard/biz_* 等接口
│  │  ├─ core/           # 配置、Oracle 连接、统一响应、异常、安全令牌、鉴权依赖、状态机、启动初始化
│  │  ├─ models/ schemas/ services/   # 预留分层目录
│  │  └─ main.py
│  ├─ .env               # 本机连接配置（含口令，勿外传；模板见 .env.example）
│  ├─ requirements.txt
│  └─ run.py             # 开发启动入口（python run.py，带 reload）
├─ frontend/
│  ├─ src/
│  │  ├─ layouts/MainLayout.vue        # 侧栏菜单（按权限过滤）+ 顶栏用户 / 主题
│  │  ├─ views/
│  │  │  ├─ Login.vue / Dashboard.vue / DictManage.vue / DiseaseCode.vue
│  │  │  ├─ business/                  # 登记/收费/分诊/检查/总检/报告预览/指引单/发证/黑名单
│  │  │  └─ setting/                   # 套餐/项目/科室/人员/区域/行业/证类/安全设置
│  │  ├─ components/                   # CrudPage、BlacklistMarkDialog、LockScreen 等
│  │  ├─ composables/                  # useIdleLock 空闲锁屏
│  │  ├─ api/ stores/ router/ styles/
│  │  └─ main.js / App.vue
│  ├─ public/            # 静态资源与自动登录截图辅助页 __shot.html
│  ├─ package.json / vite.config.js
│  └─ dist/              # 构建产物（交付前重新 npm run build）
├─ sql/                  # 01–14 初始化与增量脚本（见第四节顺序）
├─ scripts/              # start-*.ps1 启动、verify_*.py 验证、inspect/gen 文档工具、rollback_*.sql
└─ docs/                 # 设计文档、部署指南、验收截图、导入模板
```

## 二、环境要求

- Oracle 19c（本机实例 ORCL19，端口 1521，非 CDB，字符集 AL32UTF8）
- Python 3.10+（本机 3.13 已验证），后端驱动 `oracledb` 使用 thin 模式，**无需安装 Oracle 客户端**
- Node.js 18+（本机 v22 已验证）、npm 10+
- 现代浏览器（Edge / Chrome）；报告打印依赖浏览器打印能力

## 三、快速启动（开发环境）

### 1. 后端（端口 8000）

```powershell
cd F:\DouBao\health-check-system\backend
python -m pip install -r requirements.txt
python run.py            # 等价于 python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- 接口文档：http://127.0.0.1:8000/docs
- 健康检查：http://127.0.0.1:8000/api/health （`db.ok=true` 即数据库连接正常）
- 内置管理员：`admin / Admin@123`（后端启动时幂等创建并绑定 ADMIN，**首次登录后请立即改密**）

### 2. 前端（端口 5173）

```powershell
cd F:\DouBao\health-check-system\frontend
npm install
npm run dev
```

浏览器打开 http://127.0.0.1:5173 ，`/api` 已通过 Vite 代理到 8000；未登录自动跳转 `/login`。

> 也可在项目根目录运行 `scripts\start-all.ps1` 一键拉起前后端（各开一个窗口）；
> 单独启动用 `scripts\start-backend.ps1` / `scripts\start-frontend.ps1`。

## 四、数据库初始化（空库）

连接：`127.0.0.1:1521/ORCL19`（非 CDB，SID 与服务名一致）；业务用户 `HCCHECK / <HCCHECK_PASSWORD>`，
管理用户 `system / <SYSTEM_PASSWORD>`（仅初始化与运维）。执行 SQL 前建议 `set NLS_LANG=AMERICAN_AMERICA.AL32UTF8` 防中文乱码。

| 顺序 | 脚本 | 执行身份 | 作用 | 说明 |
|---:|---|---|---|---|
| 1 | `sql/03_create_hccheck_user.sql` | system | 创建 HCCHECK 并授权 | 全新库执行一次；已存在则重置口令 |
| 2 | `sql/01_schema_mvp.sql` | HCCHECK | 首期 8 张表（科室/用户/角色/字典/ICD） | 空库首次执行 |
| 3 | `sql/02_seed_dict.sql` | HCCHECK | 22 类字典 + ICD 章与样本 | 可重复执行（先清后插） |
| 4 | `sql/05_system_rbac.sql` | HCCHECK | RBAC 5 表 + 扩展列 + 角色/科室/权限种子 | 幂等 |
| 5 | `sql/06_base_data.sql` | HCCHECK | 12 张基础数据表 + 演示种子 | 幂等 |
| 6 | `sql/07_biz_core.sql` | HCCHECK | 8 张业务核心表 + 演示人员 | 幂等 |
| 7 | `sql/08_demo_complete.sql` | HCCHECK | 完整演示业务数据 | **正式客户库可跳过** |
| 8 | `sql/09_p2_enhance.sql` | HCCHECK | 检查结果状态列、问诊病史表、意见范文表 | 幂等 |
| 9 | `sql/10_cert_issue.sql` | HCCHECK | 正式发证台账 T_BIZ_CERT | 幂等，回滚见 `scripts/rollback_cert_issue.sql` |
| 10 | `sql/11_blacklist.sql` | HCCHECK | 职业禁忌黑名单 T_BIZ_BLACKLIST | 幂等，回滚见 `scripts/rollback_blacklist.sql` |
| 11 | `sql/12_blacklist_demo.sql` | HCCHECK | 黑名单演示数据 | **正式客户库可跳过** |
| 12 | `sql/13_column_comments.sql` | HCCHECK | 全量表/字段中文注释 | 只写数据字典注释，幂等可重复执行 |
| 13 | `sql/14_exam_summary.sql` | HCCHECK | 科室小结表 + 检查所见列（方案 A） | 幂等，全新库必需 |
| 14 | `sql/04_verify.sql` | HCCHECK | 行数与中文抽样校验 | 只读 |

> 表与字段的完整字典、状态机、外键关系见 **[docs/数据库设计说明书-2026-12-16.md](docs/数据库设计说明书-2026-12-16.md)**。
> 实例损坏需重建时，按 `scripts/rebuild-stageA-cleanup.ps1 → rebuild-stageB-create.ps1 → rebuild-stageC-init.ps1` 执行，详见交付清单。

## 五、功能清单

| 模块 | 状态 | 说明 |
|---|---|---|
| 登录 / 认证 / 锁屏 | 已完成 | PBKDF2 密码哈希、自签 HMAC token（720 分钟）、失败 5 次锁定 30 分钟、登录日志；**空闲超时可配置自动锁屏**，解锁后回到原界面 |
| RBAC 权限 | 已完成 | 用户-角色-权限、按科室数据范围、21 个权限点；前端路由守卫 + 菜单过滤，后端接口鉴权兜底 |
| 基础数据维护 | 已完成 | 科室、人员、套餐、项目、行政区域、行业工种、证类与编号规则、培训、结论、模板、字典、ICD |
| 体检登记 | 已完成 | 人员档案复用、团体批次、套餐/证类/单位、登记详情时间线、指引单打印、Excel 导入 |
| 收费 / 分诊 | 已完成 | 收费/退费/发票、按套餐分检生成科室指引单、分诊叫号队列 |
| 科室检查 | 已完成 | 分科室批量录入、数值/文本结果、异常标记、结果状态（正常/复查/弃检）、本科室结果记录 |
| 总检审核 / 报告 | 已完成 | 主检意见范文、总体结论（合格/不合格/复查/调离）、A4 正式报告预览与打印、报告明细汇总 |
| 发证 | 已完成 | 健康证/培训证正式台账、证号规则、有效期、打印次数、批量打印、作废（台账） |
| 职业禁忌黑名单 | 已完成 | 登记 / 科室检查 / 总检报告三来源人工标识，人员回填、重复拦截、解除/撤销、软删、列表脱敏 |
| 报表统计 | 部分完成 | 科室工作量、到检等统计页已接部分真实数据；工作台总览计数仍为占位，待接 `/api/dashboard/summary` |
| 主题 / 体验 | 已完成 | 亮色 / 灰色 / 护眼三套主题，localStorage 持久化，支持 `?theme=` |
| ICD-10 全量 | 待数据 | 当前 10 条样本，全量约 35589 条需从授权数据源导入 |

## 六、端到端验证脚本

- `python scripts/verify_e2e_reg_to_report.py`：登记→收费→分检→检查→总检→出报告→打印，**39 项 PASS**（可重复运行，自测单带【E2E自测】前缀）。
- `python scripts/verify_e2e_transfer_blacklist.py`：调离 TRANSFER 分支 + 黑名单 REPORT 来源联动，**23 项 PASS**（自测黑名单自动软删）。
- `python scripts/verify_p35_reg_source.py --write`：黑名单登记来源与 reg_id 关联（自清理）。
- `python scripts/inspect_schema.py`：只读盘点数据字典并导出 `docs/schema-inventory.json` / `schema-columns.txt`。
- `python scripts/gen_schema_docs.py`：由盘点结果重新生成 `sql/13_column_comments.sql` 与数据库设计说明书。

## 七、生产部署

客户现场部署（Oracle 初始化、后端 venv 与 `.env`、前端 `npm run build` + Nginx/IIS 托管、
`/api` 反向代理、首次改密、备份恢复、验收清单、打包排除项）详见
**[docs/部署打包指南-客户交付版-2026-12-16.md](docs/部署打包指南-客户交付版-2026-12-16.md)**。

## 八、常见问题

- **ORA-01745（绑定名撞保留字）**：绑定变量名不能用 `:uid`、`:by`，统一用 `:user_id` / `:op_id` / `:op_name`。
- **ORA-01484（RETURNING 取值为 list）**：thin 模式 `RETURNING ... INTO :var` 需用 `core/db_utils.scalar_var()` 取首元素。
- **ORA-12154 / ORA-01005（口令含 `@`）**：连接串中密码的 `@` 会被当作分隔符；Python oracledb 用独立参数传密码不受影响，sqlplus 建议改用无特殊字符口令。
- **ORA-00001（INSERT ALL + IDENTITY 冲突）**：种子脚本已改为逐条 INSERT。
- **中文乱码**：sqlplus 执行前设置 `NLS_LANG=AMERICAN_AMERICA.AL32UTF8`，确认库字符集为 AL32UTF8。
- **前端刷新 404**：生产 Nginx/IIS 需配置 history 路由回退到 `index.html`（见部署指南）。
- **端口占用**：后端改 `backend/.env` 的 `APP_PORT`，前端改 `frontend/vite.config.js`。
- **ICD-10 全量导入**：当前为样本数据，全量导入前须确认数据源来源与授权。

## 九、安全与演示数据说明

- **演示数据均为虚构**：`sql/06`、`sql/07`、`sql/08`、`sql/12` 中的人员姓名、身份证号、手机号、单位与黑名单记录仅用于功能演示，不对应真实个人；**正式客户库请勿执行 `08_demo_complete.sql`、`12_blacklist_demo.sql`**。
- **默认口令仅限本机演示**：内置管理员初始密码 `admin / Admin@123`、开发库业务用户口令均为演示默认值。生产部署必须在 `backend/.env` 设置强 `ORACLE_PASSWORD`、`JWT_SECRET`、`ADMIN_DEFAULT_PASSWORD`，并在首次登录后立即修改 admin 密码；`APP_ENV=prod` 时若未设置 `JWT_SECRET`，后端将拒绝启动。
- **凭据不入库**：`backend/.env` 已被 `.gitignore` 排除；`scripts/` 下验证 / 诊断脚本统一从环境变量或 `backend/.env` 读取口令（见 `scripts/_env.py`），公开仓库不含真实口令。
- **公开仓库与商业交付**：本仓库用于产品演示、求职展示与客户部署参考；客户现场部署包、定制分支与运维脚本通过私有渠道交付，源码授权、实施与运维服务以双方合同约定为准。
