# 部署、备份与回滚

V1.1 先按 [SQLite 迁移说明](MIGRATION_V1_1.md) 演练恢复和升级。候选使用独立的 `-p`、回环端口与持久卷。执行 Compose 时显式指定基础 `-f docker-compose.yml`，候选无需加载生产反代覆盖。

通过 XPipe 核实目标 ECS、Docker、磁盘、端口、DNS 和 TLS 后，在 `/opt/cz-tennis-club` 使用独立 Compose 项目 `cz-tennis-club`。默认绑定 `127.0.0.1:18080`，可经 SSH 端口转发验收，保留共享反代现有设置。

## 构建与配置

将审核过的 Commit SHA 写入 `.env` 的 `RELEASE_SHA`，从该 SHA 的干净工作树运行 `docker compose build`。构建的两张镜像都以 SHA 为标签，OCI 注解也记录该 SHA。目标服务器无镜像拉取条件时，可使用 `docker save` 传输归档，以 SHA-256 校验后执行 `docker load`。运行 `docker compose up -d --no-build --pull never --wait`。

在首次启动前，用权限 0600 创建 `.env.secrets`，将随机的至少 16 位密码写入 `BOOTSTRAP_ADMIN_PASSWORD`。登录并接管后，移除首次初始化变量，重建后端容器以移除环境中的初始秘密。需要找回密码时配置 SMTP，并从真实客户端检查投递。微信秘密配置见 [微信接入](WECHAT_AUTH.md)。

通过 `docker compose ps` 和 `curl -fsS http://127.0.0.1:18080/healthz` 检查健康。用 `docker image inspect` 核对运行镜像的 `org.opencontainers.image.revision` 与 `RELEASE_SHA`。真实备份在独立 Compose 卷恢复并启动，核对迁移、数据关系和完整性，重启后重复核对。报名、候补、转让及签到写入验收使用另一个只含虚构数据的库。

## 公网验收

运营方核对备案及服务范围、发布隐私说明，并确认安全组、共享反代和镜像扫描结果符合发布要求。为 `club.tennis.autokraft.cn` 配置专用路由并保持源站端口私有。用可信代理来源恢复客户端 IP，验证来自不同客户端的地址和限流计数独立。确认 HTTP 跳转 HTTPS、证书覆盖该域名并能通过信任链校验，再验证手机会员端、管理后台和账号登录。正式库需确认没有测试会员、测试球局、弱口令或公开的敏感配置。

ECS 使用 `COMPOSE_FILE` 加载基础 Compose 与版本目录内的 `compose.public.yml`。该文件仅将网关接入现有 `netbird_netbird` 网络，以域名匹配专用 Traefik 路由，并使用现有 Let's Encrypt 解析器签发与续期。后端与持久卷留在项目私网，宿主机网关端口绑定回环。Nginx 仅信任 Traefik 在共享网络上的单个地址。Traefik 容器重建或网络地址变更后，核对 `set_real_ip_from`，再从两个来源复测客户端 IP 与 `429`。认证限流为每客户端每分钟 12 次，突发额度为 12 次。站点入口提供 [隐私说明](https://club.tennis.autokraft.cn/privacy)。

每次更新版本目录的公网 Nginx 覆盖时，从目标 Git SHA 的 `deploy/nginx.conf` 复核站点特有的代理、隐私页和入口配置。公网覆盖保留 `/api/club/login` 与 `/api/club/apply` 的认证限流和来源地址覆盖，以及场馆和微信分享所需的 CSP。分享版本保留微信安全域名校验文件的单文件挂载。用 `nginx -t` 核验配置，再替换俱乐部网关。正式版本、镜像摘要和备份记录见 [发布记录](https://github.com/xSaaaaa/sports-club-manager/releases/tag/v1.1.0)。

微信卡片可用 `WECHAT_SHARE_ENABLED=false` 独立关闭，修改后重建后端即可恢复复制链接、系统分享和微信普通转发。镜像回滚使用旧版本和旧公网覆盖，保留现有 SQLite 卷。配置和验收见 [微信球局卡片分享](WECHAT_AUTH.md#微信球局卡片分享)。

分享邀请页需要公网覆盖保留 `/share/events/` 到 FastAPI 的代理、`/club-share.webp` 静态封面和邀请路径日志脱敏。保持 `EVENT_SHARE_SECRET` 在部署间一致，让有效期内已发送的链接继续可用。发布时用匿名 HTTP 请求核对邀请页的 Open Graph 和封面，再检查报名仍受登录与会籍保护。

微信和 SMTP 可独立启用。缺少真实凭据时保留账号密码登录，微信入口隐藏，邮件找回保持未启用。微信需配置微信平台审核过的 AppID、授权域名与回调，并将对应 Secret 放入 `.env.secrets`。详见 [微信登录接入](WECHAT_AUTH.md)。SMTP 需配置 `SMTP_HOST`、`SMTP_USER` 和 `SMTP_FROM`，将 `SMTP_PASSWORD` 写入 `.env.secrets`。需要指定端口时在 `.env.secrets` 设置 `SMTP_PORT`，默认 `587` 使用 STARTTLS，`465` 使用隐式 TLS。启用后使用真实邮箱验证投递及一次性验证码消费。

上线前由运营人员在独立场馆目录上架复核过的档案、确认管理员名录，并在「俱乐部维护 → 邀请码」签发首个邀请码。已有球局地点按原样保留。

## 备份、升级和恢复

长期会话版本升级前应告知会员需要重新登录一次，并按 [会话迁移与回滚](ACCOUNT_AUTH.md#数据迁移与版本回滚) 演练。公网覆盖需保留精确 HTTPS `PUBLIC_ORIGIN`、认证限频及微信分享配置。只切换俱乐部项目与版本目录。启用新版后验证独立会员与管理 Cookie，并确保重启后仍可访问。

以下在 Linux 部署目录运行。备份包含会员数据，使用私密加密存储并限制访问。

```sh
umask 077
docker compose exec -T backend python -m app.backup backup > club.sqlite3.backup
sha256sum club.sqlite3.backup > club.sqlite3.backup.sha256
sha256sum -c club.sqlite3.backup.sha256
```

升级前备份数据库并保留旧版镜像、Compose 文件及私密环境配置。记录旧 SHA 和镜像 ID，为备份及配置分别计算 SHA-256。先在隔离副本检查目标版本启动、会员与球局数据，再切换 `RELEASE_SHA`，执行同一启动和健康检查命令。回滚配置时先核对备份校验和、恢复旧 Compose 配置和旧 `RELEASE_SHA`。需要恢复数据库时选用与旧版本兼容的备份。数据库恢复会清除旧登录会话、密码重置码及授权交接。

备份公网配置时一并保存 `COMPOSE_FILE` 引用的覆盖文件、Nginx 配置和隐私页面。仅撤回公网入口时，从 `.env` 移除公网 Compose 覆盖并用基础配置重建网关，检查回环健康端点和公网 HTTPS 响应。该操作无需重启共享 Traefik 或恢复数据库。

首次上线含唯一索引迁移的版本时，先对升级前快照演练。核对席位数、候补和 `club_history`。该迁移会归档重复及无法关联的业务行，并撤销有冲突的会话。需要回到迁移前版本时，先备份当前数据库，再根据数据保留要求选择兼容的快照。

以下恢复命令以独立候选为例。在候选目录执行前，确认 `RELEASE_SHA` 指向候选镜像，当前目录含基础 Compose 和拟恢复的快照文件。

```sh
export CLUB_PORT=18111
export CLUB_SECRETS_FILE=./candidate.secrets
candidate() { docker compose -f docker-compose.yml -p cztc-v11-restore "$@"; }
sha256sum -c club.sqlite3.backup.sha256
candidate stop gateway backend
candidate run --rm --no-deps -T backend python -m app.backup restore < club.sqlite3.backup
candidate up -d --no-build --pull never --wait
```

以获准发布或回滚为目的恢复时，按确认过的方案使用指定项目、备份、镜像和端口。以下命令会操作当前选定部署。

```sh
sha256sum -c club.sqlite3.backup.sha256
docker compose stop gateway backend
docker compose run --rm --no-deps -T backend python -m app.backup restore < club.sqlite3.backup
docker compose up -d --no-build --pull never --wait
```
