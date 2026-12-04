# V1.1.0 验收报告

长期会话及账号表单改造的补充矩阵见 [账号认证验收](ACCEPTANCE_ACCOUNTS.md)。

基线为 `origin/cz-tennis-club` 的 `42d030e`，包含已部署 V1.0.0 的业务提交 `742b722`。隔离环境运行镜像 SHA 为 `034d971cd4c4411749122fd904fb117dce1e3f6f`。其后提交验收用例、文档并删除未打包的旧首页和羽毛球图片。功能分支以 `cz-tennis-club` 为 PR 目标。

## 核心验收矩阵

| 编号 | 结果与证据 |
| --- | --- |
| 1–4 | pytest 与 Playwright 验证管理员签发和停用邀请码、凭码直接成为普通会员、默认 1/4、跨场非重叠报名及即时确认。 |
| 5–6 | SQLite HTTP 测试用 20 个并发客户端争抢第四席，19 个收到满员响应。相同请求键重放，球局、报名行和成功通知保持唯一。 |
| 7–9 | pytest 验证时间重叠、水平不符及满员未同意候补的拒绝。浏览器实测候补同意开关。 |
| 10–13 | pytest 验证两名候补按顺位补位，失格候补有审计，截止后保留原队列，重新开放优先补位。浏览器实测退出后第一候补转正、第二候补顺延。 |
| 14–15 | pytest 与 Playwright 验证加入后关键字段锁定、可编辑说明、取消通知及已读和跳转。 |
| 16 | pytest 将球局时间推进至结束。新球局无签到时显示已结束，缺席计数不变。另验收可选签到及管理员补签。 |
| 17–19 | pytest 验证非发起人无法编辑，普通管理员无法使用新旧接口自行提升权限，匿名和待审访问受保护 API 被拒绝。Playwright 验证登录深链回跳及待审路由拦截。 |
| 20–21 | pytest 验证地面和参考价过滤、91 天过期与可配置阈值、节假日独立规则与未核实金额隐藏。Playwright 验证地图入口和从场馆发起带入场馆。 |
| 22 | SQLite 升级用例重复执行迁移，并验证旧密码、状态、超管与管理员映射、场馆文本、发起人与签到时间。 |
| 23 | Playwright Chromium 模拟 390 × 844 触屏窗口，实测四 Tab、注册、场馆、表单、分享复制、报名、退出、候补、编辑、通知与页面宽度。 |
| 24 | 保留 V1.0 pytest 回归，以及 GitHub 推送和 PR 的 Python 与双端构建工作流。 |

## 执行结果

- 本地 Ruff 通过，完整 pytest 通过，共 53 项。两端锁定依赖安装与生产构建通过。生产等效的本地隔离 Compose 两容器均健康，Playwright 会员端和后台流程通过。
- XPipe 确认正式站服务在 ECS 的 `127.0.0.1:18080`，候选以项目 `cztc-v11-034d971`、独立卷及 `127.0.0.1:18081` 验证。远端 GitHub TLS 不通，使用 XPipe 传送本地镜像并校验 SHA-256。两个镜像 OCI revision 与候选 SHA 相同。
- 从正式 SQLite 制作一致快照并核对校验和，只在候选卷恢复。候选重启前后均通过完整性校验，逐行比较的原表内容一致。该快照有 3 个会员账号，原球局、报名、候补、转让、签到关联及场馆目录为空。验证超管映射和恢复后旧会话清除。候选会员页、后台、深链、清单和健康检查成功，匿名场馆 API 返回 HTTP 401。
- 用正式 V1.0 镜像在另一个隔离卷生成非空虚构快照。升级前后 4 个帐号、2 场（含历史及未来）、2 条报名及签到记录、1 条候补、1 条转让、1 条归档及 1 条微信关系保持一致。将同一升级前快照恢复到独立 V1.0 回滚卷，旧后端启动并通过 SQLite 完整性校验。
- 演练完成时正式后端仍运行原 SHA，健康检查正常。测试数据与生产快照副本分开。

## 复现命令

在命令环境设置 `PYTHONPATH=python`、`DB_TYPE=sqlite`，为 `SQLITE_PATH` 指定独立临时数据库。安装 `python/requirements.txt` 和 pytest、httpx、ruff。

```sh
python -m ruff check python tests --select F401,F821
python -m pytest
```

会员端和管理端各执行 `npm ci --no-fund --no-audit`、`npm run build`。管理端构建环境设置 `VUE_APP_ADMIN_BASE=/admin/`。项目 Dockerfile 使用 Node 22 构建两端。

浏览器测试需要独立 Compose 项目和测试数据卷。配置 `CLUB_PORT=18111`、独立的 `CLUB_SECRETS_FILE` 和候选 `RELEASE_SHA`，执行 `docker compose -f docker-compose.yml -p cztc-v11-e2e up -d --build --wait`。安装 `playwright` 并通过 `python -m playwright install chromium` 安装浏览器。将隔离管理员密码注入 `CZTC_E2E_ADMIN_PASSWORD`。如需覆盖 `CZTC_E2E_URL`，目标必须是本机回环。可预先创建失败截图目录并将其设为 `CZTC_E2E_SCREENSHOTS`。脚本会创建虚构场馆和球局及测试会员。

```sh
python tests/e2e/member_booking.py
```

## 发布边界

- 本页记录最初候选的隔离验收。最终复核和正式部署记录见 [v1.1.0 发布记录](https://github.com/xSaaaaa/sports-club-manager/releases/tag/v1.1.0)。正式场馆目录由运营人员核实后上架。
- 正式容器尚未配置微信公众号网页授权及开放平台网站应用扫码所需 AppID 和 Secret。微信真机 OAuth、聊天卡片增强依赖平台资质和配置。账号密码及受保护分享链接已通过核心验收。见 [微信接入说明](WECHAT_AUTH.md)。
- Vue CLI 仍有既有 vendor 体积和运行时打包提示。两端构建可完成。
