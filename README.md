# FRC_Bet

一个围绕 FRC（FIRST Robotics Competition）的小项目合集：用真实赛事数据回放的竞猜 Demo，以及一个 Notion 风格的个人 Past Paper Tracker。

> 这是一个个人学习/娱乐项目，不涉及真实金钱。Demo 里的竞猜币没有现金价值，不能充值、提现或转让。

## Live Demo

- **FRCBET · 2026 上海区域赛数据回放**：<https://shuibuxing.com.cn/frc/>
- 入口页：<https://shuibuxing.com.cn/>

<img src="docs/screenshots/frc-demo-light.png" width="760" alt="FRCBET 回放 Demo（浅色）">

<img src="docs/screenshots/frc-demo-dark.png" width="760" alt="FRCBET 回放 Demo（深色）">

## 这个仓库里有什么

### 1. FRCBET — 真实赛事数据回放 Demo

`apps/frc-demo/` 是一个纯前端、零依赖的静态站点，状态只存在浏览器 `localStorage`。

- 用 **2026 Shanghai Regional（`2026cnsh`）** 的 50 支真实队伍、74 场真实比赛（59 场资格赛 + 15 场淘汰赛）做回放；
- 赛程、队伍、逐场比分、胜负、最终排名、Regional Winners 来自 **The Blue Alliance** 官方赛事页；
- 每队赛前初始评分来自 **Statbotics** 的 `epa.stats.start`；
- 每场同时显示 Statbotics 的赛前胜率作为对照，但它不参与赔率计算；
- 页面单独展示了 2027 年两场广州区域赛：`CNGU1`（Guangzhou Regional，2027-03-11 → 03-14）与 `CNGU2`（Tiangong Regional，2027-03-18 → 03-21）。它们是两场独立赛事，不是两个房间；官方页面目前未开赛，所以先用上海区域赛模拟。

**玩法**

- 初始 500 竞猜币，每天可领 100；单注 10 / 25 / 50 / 100，每场只能猜一次；
- 大厅显示接下来 4 场可竞猜的比赛；点「模拟下一场」会按 TBA 真实赛果结算，再放出下一场；
- 下注时锁定赔率；猜中返还 `floor(stake × odds)`，猜错返还 0；
- 右侧计分卡显示回放进度、个人命中、净收益、模型 Brier 与 Statbotics Brier；
- 主题与重置按钮在右上角，所有状态可用「重置演示」清空。

**评分模型（回测用）**

```text
初始：R(team) = Statbotics pre-event EPA (epa.stats.start)

每场：
  Δ = Σ R(red) − Σ R(blue)
  p = clip(1 / (1 + exp(−Δ / 80)), 0.2, 0.8)      // 红方胜率
  odds_red  = round(1 / p, 2)
  odds_blue = round(1 / (1 − p), 2)

赛后（TBA 官方结果 y ∈ {0,1}）：
  R(red team)  += 6 × (y − p)
  R(blue team) += 6 × ((1 − y) − (1 − p))
```

74 场全量回放：模型 Brier ≈ **0.229**、命中率 ≈ **64.9%**；Statbotics 逐场赛前概率的 Brier ≈ **0.194**（页面仅作对照）。

**数据来源（获取于 2026-12-22）**

- [The Blue Alliance · 2026 Shanghai Regional](https://www.thebluealliance.com/event/2026cnsh) — 官方结果、排名、奖项；
- [Statbotics · 2026cnsh](https://www.statbotics.io/event/2026cnsh) — 赛前 EPA、逐场胜率对照；
- 抓取时 Statbotics 官方 REST API 返回 500，因此数据取自社区镜像 `api-statbotics.iterativerefinement.com`；74 场的联盟、胜者、比分已与 TBA 页面逐场比对一致；
- [FRC Events · 2027 CNGU1](https://frc-events.firstinspires.org/2027/CNGU1)、[FRC Events · 2027 CNGU2](https://frc-events.firstinspires.org/2027/CNGU2) — 2027 广州两场赛事的日期、场馆与队伍数。

`apps/frc-demo/data.js` 是生成好的数据快照（22.8 KB，含 50 队、74 场及 2027 正赛信息）。`scripts/build_frc_demo_data.py` 是构建脚本，它从 TBA 活动页与 Statbotics JSON 提取、校验并生成该文件；原始抓取文件不提交在仓库里。

### 2. Private Space — Notion 风格 Past Paper Tracker

`apps/private/` 是一个 Flask + SQLite 的单用户应用，部署时挂在 `/private/` 路径下。

> 它也有一个独立的开源仓库（MIT）：[Chyyshuai/pastpaper-tracker](https://github.com/Chyyshuai/pastpaper-tracker)。日常开发、部署和 issue 以独立仓库为主；本仓库中的副本是早期 monorepo 版本。

- 侧边栏：`EDX` 大表（全部试卷）+ 小表 `S1` / `M1` / `D1` / `FP3`，可新建其他小表；
- 字段：单元、年份（2022–2027）、月份（`01` / `06` / `10`）、卷别（全球卷 / A卷·国内卷）、分数、完成日期、Status、备注；
- Status：待完成 · Pending、待批改 · To be marked、批改中 · Marking、待修正 · Under review、已修正 · Corrected、已完成 · Done；
- 表格内直接编辑（失焦/回车自动保存）、详情抽屉写长备注、行内垃圾桶删除（带确认）；
- 月份配色（01 蓝、06 绿、10 紫）、深浅色主题切换；搜索、按 Status 筛选、按考季排序；
- SQLite 在线备份脚本、登录限流、CSRF、会话版本失效、旧库迁移（缺列 / 旧 CHECK 约束重建表）等；
- 口令只以哈希保存在服务器数据库中，**仓库里不包含任何密码、密钥或线上数据**。

核心代码：

- `app.py` — Flask 路由、登录/CSRF、校验、SQLite schema 与迁移；
- `templates/index.html` + `static/app.js` + `static/style.css` + `static/dark.css` + `static/theme.js` — 前端；
- `frc-private.service` — 生产环境的 systemd 示例（Gunicorn，127.0.0.1:8000）。

## 目录结构

```text
.
├─ apps/
│  ├─ frc-demo/            # FRCBET 静态 Demo
│  │  ├─ index.html / style.css / app.js / theme.js / favicon.svg
│  │  └─ data.js           # 由 2026cnsh 真实数据生成的快照
│  ├─ private/             # Flask + SQLite Past Paper Tracker
│  │  ├─ app.py
│  │  ├─ requirements.txt
│  │  ├─ frc-private.service
│  │  ├─ templates/index.html
│  │  └─ static/
│  └─ root/index.html      # 服务器入口页（Demo 与 Private Space 卡片）
├─ scripts/
│  └─ build_frc_demo_data.py   # TBA + Statbotics → data.js（含逐场校验）
├─ tests/
│  ├─ test_private_app.py
│  ├─ test_migration.py
│  ├─ ui_check_frc_demo.py
│  └─ ui_check.py
├─ docs/screenshots/
├─ .gitignore
└─ README.md
```

## 本地运行

### FRCBET Demo（无需构建）

```bash
cd apps/frc-demo
python3 -m http.server 8000
# 浏览器打开 http://localhost:8000/
```

### Private Space（Flask + SQLite）

```bash
cd apps/private
python3 -m pip install -r requirements.txt

# 第一次运行：初始化数据库并设置访问密码（密码从 stdin 读取）
python3 app.py set-password

# 启动（默认数据目录为 ./data）
gunicorn --workers 1 --threads 4 --bind 127.0.0.1:8000 app:app
```

这个应用在生产环境由 Caddy 以 `/private/` 前缀反代（会话 Cookie 的 Path 也是 `/private`）。本地直连开发时，可以让 Caddy 替你做同样的路径剥离，例如：

```caddyfile
:8080 {
    handle_path /private/* {
        reverse_proxy 127.0.0.1:8000
    }
}
```

然后访问 `http://localhost:8080/private/`。也可以设置 `PRIVATE_DATA_DIR` 把 SQLite 数据放到别处，详见 `app.py` 顶部常量。

## 测试

```bash
# 纯本地 API / 校验 / 认证 / 迁移测试（无需线上环境）
python3 tests/test_private_app.py
python3 tests/test_migration.py
```

两个 UI 测试用 Playwright 驱动本机 Edge，默认访问线上已部署实例；可用环境变量覆盖：

```bash
# 公开 FRC Demo（无需登录）
python3 tests/ui_check_frc_demo.py

# Private Space：密码只通过环境变量传入，不落盘
PRIVATE_TEST_PASSWORD='...' python3 tests/ui_check.py
```

依赖：Python 3.12、Flask 3、Gunicorn 20、Playwright（测试用）、Edge。`tests/ui_check_frc_demo.py` 只会修改新浏览器上下文里的 localStorage；`tests/ui_check.py` 会通过真实 UI 新建并删除一条临时 Tracker 试卷（默认打向线上实例，请谨慎运行，密码用环境变量传入、不要写入文件）。

## 说明

- 线上私密看板只供项目所有者使用，仓库不包含其数据库、密码 hash、会话密钥或备份。
- `.ssh/`、`.tools/`、`.secrets/`、部署脚本、线上说明 `SERVER.md`、测试截图 `tests/shots/` 都通过 `.gitignore` 排除在仓库之外。
- FRC 数据版权归 FIRST / The Blue Alliance / Statbotics 各自所有；本仓库只做个人学习性质的数据回放实验。
