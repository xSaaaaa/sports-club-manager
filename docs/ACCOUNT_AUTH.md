# 账号和会话

## 会员与管理员

会员凭有效邀请码注册后直接入会并自动登录。受理中的历史申请可以登录查看状态和审核通知。审核通过后用原会话刷新状态即可继续使用。审核拒绝后可查看通知并凭原账号、原密码和新邀请码重新入会。账号停用后，已签发的会话立即失效。校验密码成功后，登录页会说明停用状态。球局链接可在登录或注册完成后返回原球局，回跳目标限于允许的俱乐部路径。

注册、修改密码和重置密码使用同一规则。新密码为 8–128 个字符，至少包含一个大写英文字母和一个小写英文字母。数字、特殊字符与其他 Unicode 字符可选。现有账号密码仍可使用，旧密码哈希在验证成功后升级为 scrypt。运维初始化使用至少 16 个字符的随机密码。

## 会话期限

在 Compose 项目的 `.env` 配置以下变量。直接启动 FastAPI 时使用对应环境变量或 `python/.env`。

| 用途 | 滚动期限 | 从登录起的绝对期限 | 同时保留 | 常规续期间隔 |
| --- | --- | --- | --- | --- |
| 会员 | `MEMBER_SESSION_IDLE_DAYS=90` | `MEMBER_SESSION_ABSOLUTE_DAYS=365` | `MEMBER_SESSION_MAX_DEVICES=5` | `MEMBER_SESSION_TOUCH_INTERVAL_SECONDS=86400` |
| 管理 | `ADMIN_SESSION_IDLE_HOURS=12` | `ADMIN_SESSION_ABSOLUTE_DAYS=7` | `ADMIN_SESSION_MAX_DEVICES=2` | `ADMIN_SESSION_TOUCH_INTERVAL_SECONDS=900` |

浏览器保存独立的 host-only Cookie `club_member_session`（`/api`）及 `club_admin_session`（`/admin/api`）。两者均使用 `HttpOnly`、`Secure`、`SameSite=Lax` 和持久化 `Max-Age`。会话凭证由 32 字节安全随机数生成，SQLite 只保存 SHA-256 哈希、用途、会员 ID 及时间。生产环境只从相应 Cookie 读取身份。

访问页面及主动业务请求可续期。临近滚动到期时可提前写入，服务端与 Cookie 同时更新，绝对期限仍从签发时计算。后台未读数及微信签名请求不续期。签发时删除过期记录，按记录的最后活跃时间淘汰超额会话。退出只撤销当前用途与当前浏览器的会话。改密、重置、停用或角色变化撤销该账号相关会话。续期在写事务中重新检查会话及权限。

跨站写入通过 `X-Club-Request: 1`、同源校验和浏览器 Fetch Metadata 防护。正式环境配置 `PUBLIC_ORIGIN=https://club.tennis.autokraft.cn`。修改源或会话变量后重建后端容器以加载环境。网关继续对登录、注册、找回和修改密码按客户端限频。邀请码还按账号与来源限制失败次数，找回密码按账号限制邮件发送频率并使用短时一次性验证码。

## 数据迁移与版本回滚

启动时 SQLite 在事务内创建会话表并清除旧 `tokens` 数据。旧令牌曾可由 JavaScript 读取，数据库也无法判断它属于会员端或后台，因此升级后所有旧会话都需要重新登录一次。保留旧表结构以支持旧镜像启动。原有账号、密码哈希、状态、角色、球局、候补、通知和场馆继续使用现有数据。

发布前参照 [部署、备份与回滚](DEPLOYMENT.md) 备份、核对校验和并保留旧镜像与公网覆盖。预演时把备份恢复到独立项目和数据库卷。确认 `PRAGMA integrity_check` 返回 `ok`、`tokens` 为空、`club_sessions` 及索引存在、原业务数据逐表一致。重新登录后验证两端会话都能跨重启使用。恢复备份会清除会话、找回密码验证码及 OAuth 交接数据。

优先使用切换旧镜像的回滚方式，保留数据库中的新增业务数据。以下命令在正式部署目录执行，要求当前 `.env` 仍指向本次已经启动的候选 SHA 和对应的 Compose 文件，项目为 `cz-tennis-club`，卷为 `cz-tennis-club_club-data`。回滚前核实这三项。在维护窗口停止写入，用候选镜像备份当前数据，再清空候选会话，防止以后重新升级时恢复这些会话。按正式数据要求加密存放备份。

```sh
umask 077
live() { docker compose -p cz-tennis-club --env-file .env "$@"; }
live stop gateway backend
live run --rm --no-deps -T backend python -m app.backup backup > club.before-rollback.sqlite3
sha256sum club.before-rollback.sqlite3 > club.before-rollback.sqlite3.sha256
sha256sum -c club.before-rollback.sqlite3.sha256
live run --rm --no-deps -T backend python -c 'import sqlite3; from app.settings import settings; db=sqlite3.connect(settings.sqlite_path); db.execute("DELETE FROM club_sessions"); db.commit(); assert db.execute("SELECT count(*) FROM club_sessions").fetchone() == (0,); db.close()'
```

恢复上一版本的 `.env`、Compose 公网覆盖及镜像后，执行 `live up -d --no-build --pull never --wait`，核对运行 SHA、健康状态、会员与后台登录、分享链接和错误日志。如果确需恢复数据库，先确认快照之后产生的数据应如何保留，再按部署文档使用已校验的兼容快照。
