# FRC_Bet

我自己的 FRC 小项目合集。当前主线是一个 **只预测接下来两小时比赛** 的 FRC 预测游戏：**FRCBET Live**（Flask + SQLite）；另外保留了 2026 上海区域赛回放，以及一个独立开源的 Past Paper Tracker。

> 无真实金钱，只是学习项目。预测积分没有现金价值。

![FRCBET Live](docs/screenshots/frc-live-home.png)

## Live

- **FRCBET Live**：<https://shuibuxing.com.cn/frc/>
- 入口页：<https://shuibuxing.com.cn/>
- 旧版 2026 上海回放：<https://shuibuxing.com.cn/frc/replay/>

> 2026-12-22 晚些时候确认域名 HTTPS 已可正常使用（Let's Encrypt 证书有效，`www` 也跳转到主域名）。旧的 `http://47.117.60.253/...` 链接现在只做 301 跳转到对应的 `https://shuibuxing.com.cn/...`，公开访问请统一用 HTTPS 域名。

## FRCBET Live — 玩法

- 只显示 **官方赛程中未来 2 小时开始** 的比赛（使用官网的 `Start Time`；中国区赛事以 Asia/Shanghai 为准）；
- 登录后，每场比赛选 **红方** 或 **蓝方**；开赛前可以改选，开赛后自动锁定；
- **猜中 +1 分，猜错 0 分**；无真钱、无下注、无赔率；
- 排行榜按：积分 → 准确率 → 命中数 → 更早注册排序；
- **每小时 :05（服务器时间，Asia/Shanghai）** 自动结算一次：同步官方赛果、把预测更新为猜中 / 未猜中、刷新实时榜；
- **每个赛事结束定榜**：赛事全部比赛都有结果且官方结束日期已到后，保存最终榜快照（`event_final_standings`）；之后这个赛事的榜单不再改变；
- 总榜包含全部比赛的已结算预测；也可以按单个赛事查看实时榜 / 最终榜；
- 账号、预测、积分、结算记录都在服务器 SQLite 中；密码只保存 Werkzeug 加盐哈希；支持 CSRF、HttpOnly/SameSite/Secure Cookie、登录限流等。

目前 2027 赛季中国区有 **CNGU1 Guangzhou Regional（3 月 11–14 日）** 和 **CNGU2 Tiangong Regional（3 月 18–21 日）**。2026-12-22 时官方还没有公布比赛时间，所以页面会显示「接下来两小时没有可预测的比赛」；官网公布后，同步任务会自动填入。2026 年的真实上海回放仍在 `apps/frc-demo/`（页面上是 `/frc/replay/`）。

### 数据来源与同步

- **赛程时间 + 赛果 + 队名**：[The Blue Alliance API v3](https://www.thebluealliance.com/apidocs)（`/event/<key>/matches` 的 `time` 是 UTC 计划开始时间，另有 `winning_alliance` 与两队 score；`/event/<key>/teams/simple` 给队伍昵称）。API key 只放在服务器 `/etc/frc-game.env`（root 600）并通过 `TBA_API_KEY` 环境变量注入，不进入仓库；
- **赛事元数据 / 后备来源**：[FIRST FRC Event Web](https://frc-events.firstinspires.org/) 的公开页面（`/<season>/Events/EventList`、`qualifications`、`playoffs`）。有 `TBA_API_KEY` 时比赛数据走 TBA；没有 key 时回退到 `frc_sync.py` 的 HTML 解析；
- 赛事卡片仍提供 [The Blue Alliance](https://www.thebluealliance.com/) 与 FIRST 官方页面的跳转链接；
- 同步任务每 5 分钟运行一次（`frc-game-sync.timer`），只对中国区赛事、且离赛事开始 5 天内 / 比赛期间拉取赛程和赛果；
- 结算任务每小时 :05 运行（`frc-game-settle.timer`），执行 `app.py sync-and-settle`；
- 赛程 / 赛果是官方页面快照；预测锁定按官网公布的开始时间，赛程调整以最新同步为准。

### 后台构成

- `app.py` — Flask 应用、注册 / 登录 / CSRF、比赛窗口、预测、排行榜、同步与结算命令；
- `frc_tba.py` — TBA API v3 的 match / team 读取与映射；
- `frc_sync.py` — FRC Events 官方页面抓取与解析（没有 TBA key 时的后备）；
- `templates/index.html` + `static/` — 原生 HTML / CSS / JS 前端，无需构建；
- `app.py sync` — 拉取赛事列表和（临近赛事的）官方赛程 / 赛果；
- `app.py settle` — 结算已知赛果并冻结到期赛事的最终榜；
- `app.py sync-and-settle` — 两者一起做（timer 用）；
- `deploy/` — systemd 服务 / timer 示例。

## 本地运行 FRCBET Live

```bash
cd apps/frc-game
python3 -m pip install -r requirements.txt

# 本地 HTTP 开发：Cookie 改成非 Secure + 根路径（生产默认 Secure + /frc）
export FRC_GAME_DATA_DIR=./data
export FRC_GAME_COOKIE_SECURE=0
export FRC_GAME_COOKIE_PATH=/
gunicorn --workers 1 --threads 4 --bind 127.0.0.1:8001 app:app
# 浏览器打开 http://127.0.0.1:8001/

# 可选：设置 TBA Read API key 后，sync 会改走 TBA API（不设置就用官方页面后备）
export TBA_API_KEY='your-tba-read-api-key'   # 千万别提交或写进 README
```

首次启动会自动建 SQLite schema；注册 / 登录都在页面里完成。同步真实官方数据：

```bash
FRC_GAME_DATA_DIR=./data python3 app.py sync
FRC_GAME_DATA_DIR=./data python3 app.py settle
```

只想本地验证「两小时窗口 / 结算 / 排行榜」而不想注册人：`tests/test_frc_game.py` 用临时数据库 + 假时钟覆盖了注册、CSRF、2 小时边界、开赛锁定、每小时结算、event 最终榜；`tests/ui_check_frc_game.py` 用 Playwright 做端到端测试。

### 生产部署（当前这台服务器）

- Gunicorn 监听 `127.0.0.1:8001`，Caddy 的 `/frc/*` 反代到它；`/frc/replay/*` 仍指向旧的静态回放；`/private/*` 指向 Private Space；
- systemd：`frc-game.service`、`frc-game-sync.timer`、`frc-game-settle.timer`；
- TBA key：`/etc/frc-game.env`（root:root 600，`TBA_API_KEY=…`），由 sync / settle 的 systemd 单元通过 `EnvironmentFile` 读取；
- 数据目录 `/srv/apps/frc-game/data/`（`frcbet.db`、`secret_key`，属 `frcapp`，700）；
- HTTPS 域名已生效：`frc-game.service` 的 `FRC_GAME_COOKIE_SECURE=1`（代码默认也是 True），Tracker 原先临时关闭 Secure Cookie 的 drop-in 已移除；旧的 HTTP IP 入口只保留 301 跳转到 HTTPS 域名；
- 备份：服务器的夜间脚本 `frc-backup.sh` 会为 `frcbet.db` 做一致性 SQLite 快照，并排除运行中的 DB / WAL / `secret_key`（快照保留 14 天）。

## 旧版：2026 上海区域赛数据回放

`apps/frc-demo/` 是上一版纯前端 Demo，仍然保留：

- 2026 Shanghai Regional（`2026cnsh`）的 50 支队伍、74 场比赛（59 资格赛 + 15 淘汰赛）；
- 赛程、比分、胜者来自 TBA / FIRST 官方记录，初始评分来自 Statbotics 赛前 EPA；
- 原来的模拟下注、回放游标、钱包全部在浏览器 localStorage（`frcbet-demo-v2`），不参与 Live 的积分 / 排行榜。

<details>
<summary>数据与旧回放详情</summary>

- 数据快照：`apps/frc-demo/data.js`；生成脚本：`scripts/build_frc_demo_data.py`（输入原始抓取文件不进仓库）；
- 旧模型：`p = clip(1/(1+e^(−Δ/80)), .2,.8)`，赔率 `1/p`，74 场回测 Brier≈0.229、命中率≈64.9%；
- 2027 CNGU1 / CNGU2 是两场独立的广州区域赛（Guangzhou Regional / Tiangong Regional），不是房间；
- 旧版入口为 `/frc/replay/`。

</details>

## Private Space — Past Paper Tracker

已独立开源：[Chyyshuai/pastpaper-tracker](https://github.com/Chyyshuai/pastpaper-tracker)（MIT）。

- `apps/private/` 是这个 monorepo 里保留的早期副本；
- 单用户私密实例地址为 <https://shuibuxing.com.cn/private/>；不开放注册、不把数据放进仓库；
- 现在可以直接点击表格列头筛选：单元 / 年份 / 月份 / 卷别 / 分数 / 完成日期 / Status / 备注；同一列多选取并集、不同列取交集，完成日期支持范围；有筛选 chips 和“清除全部”；还支持把当前筛选结果导出 CSV；
- 每个单元可以设一个目标（年份范围 + 可选月份/卷别 + 可选固定份数；例如「2023–2026 所有卷子」）：留空份数时按范围内已录入试卷数自动计算；只有 `已完成 · Done` 计入完成数，状态改动后进度立即更新；总览显示所有目标的总进度，目标达成后显示完成样式。API：`PUT /api/units/<id>/goal`、`DELETE /api/units/<id>/goal`；
- **每日学习计划**：在 EDX 顶部按每门考试日期和每周可用时间自动排每天该刷哪些卷子（默认统计 2023 年及以后，按学年/月份/卷别排序）；跨单元按考试顺序均匀分配，避开考试日和课表时间，并用颜色提示紧张天数。点计划里的「完成」或直接改表格 Status，计划会立刻重排；每天 20:00 后自动显示下一天的计划。设置 API：`PUT /api/study-plan`（保存在 `settings.study_plan` JSON）；
- 该应用自己的本地启动 / 测试 / 部署说明在独立仓库 README 中。HTTPS 域名已生效，线上 Cookie 使用 Secure。

## 目录

```text
.
├─ apps/
│  ├─ frc-game/            # FRCBET Live：Flask + SQLite（当前主线）
│  │  ├─ app.py / frc_tba.py / frc_sync.py / requirements.txt
│  │  ├─ templates/index.html
│  │  ├─ static/{app.js,style.css,theme.js,favicon.svg}
│  │  └─ deploy/*.service / *.timer
│  ├─ frc-demo/            # 旧版静态 2026 上海回放
│  ├─ private/             # Past Paper Tracker 的 monorepo 副本
│  └─ root/index.html      # 服务器入口页
├─ scripts/build_frc_demo_data.py
├─ tests/
│  ├─ test_frc_game.py     # auth / window / settlement / final board
│  ├─ test_frc_sync.py     # 官方页面解析器（后备）
│  ├─ test_frc_tba.py      # TBA API v3 映射
│  ├─ ui_check_frc_game.py # 临时 DB + 假时钟的 Playwright E2E
│  ├─ ui_check_frc_demo.py # 旧回放（已部署地址）
│  ├─ test_private_app.py / test_migration.py
│  ├─ test_tracker_goals.py / ui_check_tracker_filters.py
│  ├─ test_tracker_plan.py / ui_check_tracker_planner.py
├─ docs/screenshots/
├─ README.md
└─ .gitignore
```

## 测试

```bash
python3 tests/test_frc_game.py
python3 tests/test_frc_sync.py
python3 tests/test_frc_tba.py
python3 tests/ui_check_frc_game.py   # 需 Playwright + Edge，自动起临时服务，不动线上数据
python3 tests/test_private_app.py
python3 tests/test_migration.py
python3 tests/test_tracker_goals.py
python3 tests/ui_check_tracker_filters.py  # tracker 列筛选 / 目标进度 E2E（临时库）
python3 tests/test_tracker_plan.py
python3 tests/ui_check_tracker_planner.py  # 学习计划 E2E（临时库 + 假时钟）
```

UI 测试默认用本机 Edge 的可执行文件；其他平台请改脚本顶部的 `EDGE` 路径。`tests/shots/` 不入库。

## 安全 / 隐私

- 仓库不包含 `.ssh/`、`.tools/`、`.secrets/`、部署脚本、`SERVER.md`、线上数据库、备份或真实用户数据；
- Live 的密码哈希、CSRF token、会话 cookie 全在服务器；初始没有预设账号，所有账号由访问者自己注册；
- 公共页面只显示用户名、积分、命中数、准确率；不显示密码或邮箱；
- 公开访问请使用 HTTPS 域名；旧的 HTTP IP 入口已改为 301 跳转。本地 HTTP 开发测试才把 Cookie 设为非 Secure，不要复用线上密码。
