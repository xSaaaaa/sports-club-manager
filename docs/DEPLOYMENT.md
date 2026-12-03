# 部署、备份与回滚

通过 XPipe 核实目标 ECS、Docker、磁盘、端口、DNS 和 TLS 后，在 `/opt/cz-tennis-club` 使用独立 Compose 项目 `cz-tennis-club`。默认绑定 `127.0.0.1:18080`，可经 SSH 端口转发验收，保留共享反代现有设置。

## 构建与配置

将审核过的 Commit SHA 写入 `.env` 的 `RELEASE_SHA`，从该 SHA 的干净工作树运行 `docker compose build`。构建的两张镜像都以 SHA 为标签，OCI 注解也记录该 SHA。目标服务器无镜像拉取条件时，可使用 `docker save` 传输归档，以 SHA-256 校验后执行 `docker load`。运行 `docker compose up -d --no-build --pull never --wait`。

在首次启动前，用权限 0600 创建 `.env.secrets`，将随机的至少 16 位密码写入 `BOOTSTRAP_ADMIN_PASSWORD`。登录并接管后，移除首次初始化变量，重建后端容器以移除环境中的初始秘密。需要找回密码时配置 SMTP，并从真实客户端检查投递。微信秘密配置见 [微信接入](WECHAT_AUTH.md)。

通过 `docker compose ps` 及 `curl -fsS http://127.0.0.1:18080/healthz` 检查健康。候选验收验证会员端、后台、回环绑定，确认真实生产数据库中没有测试账号或球局。正式公开前由运营者核对备案及服务范围、隐私说明、现有安全组、共享反代路由和有效 TLS。配置反代时保持源站端口私有，并使用可信代理来源恢复客户端 IP 或在边缘完成按客户端限流。

## 备份、升级和恢复

以下在 Linux 部署目录运行。备份包含会员数据，使用私密加密存储并限制访问。

```sh
umask 077
docker compose exec -T backend python -m app.backup backup > club.sqlite3.backup
sha256sum club.sqlite3.backup > club.sqlite3.backup.sha256
sha256sum -c club.sqlite3.backup.sha256
```

升级前备份数据库并保留旧版镜像与旧 Compose 文件。在隔离副本检查目标版本启动、会员与球局数据，然后切换 RELEASE_SHA，执行同一启动和健康检查命令。测试恢复或回滚时，选择与恢复版本兼容的备份。恢复会清除旧登录会话、密码重置码及授权交接。

首次上线含唯一索引迁移的版本时，先对升级前快照演练。核对席位数、候补和 `club_history`。该迁移会归档重复及无法关联的业务行，并撤销有冲突的会话。需要回到迁移前版本时，先备份当前数据库，再根据数据保留要求选择兼容的快照。

```sh
docker compose stop gateway backend
docker compose run --rm --no-deps -T backend python -m app.backup restore < club.sqlite3.backup
docker compose up -d --no-build --pull never --wait
```
