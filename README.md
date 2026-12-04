# 常网俱乐部 · CZ Tennis Club

面向常州网球会员的内部约球平台。使用有效邀请码注册后即成为普通会员，可以自主发起球局、直接报名或候补，并查询场馆参考价格。管理员负责会员、场馆和异常治理。球局按实际时间结束，签到可选。

本项目基于 [Sports Club Manager](https://github.com/JosephHu04/sports-club-manager)，保留 [MIT 许可证](LICENSE) 和原版权。

- [常网俱乐部会员端](https://club.tennis.autokraft.cn/)、[管理后台](https://club.tennis.autokraft.cn/admin/)及[隐私说明](https://club.tennis.autokraft.cn/privacy)
- [版本记录](CHANGELOG.md)和[公网部署验收](docs/DEPLOYMENT.md#公网验收)

## 启动

复制 `.env.example` 为 `.env`。在仓库根目录创建未跟踪的 `.env.secrets`，设置 `BOOTSTRAP_ADMIN_PASSWORD` 为随机生成的至少 16 位密码，再运行 `docker compose up -d --build --wait`。管理员账号为 `admin`。

- [会员端](http://127.0.0.1:18080/) 和 [管理后台](http://127.0.0.1:18080/admin/)
- [部署及恢复](docs/DEPLOYMENT.md)
- [管理员运营手册](docs/OPERATIONS.md)
- [架构](docs/ARCHITECTURE.md)
- [V1.1 产品规格](docs/PRD.md)
- [V1.1 API](docs/API_V1_1.md)与[数据库迁移](docs/MIGRATION_V1_1.md)
- [微信登录接入](docs/WECHAT_AUTH.md)
- [微信球局卡片分享](docs/WECHAT_AUTH.md#微信球局卡片分享)
- [分支与上游同步](docs/UPSTREAM_SYNC.md)

管理员在「俱乐部维护 → 邀请码」设置北京时间的有效期和可用次数（1–300 次），签发后当场复制，之后可查看余量和停用。每次成功注册消耗一次，签发新码立即停用旧码。管理员可在「场馆管理」上架经复核的场馆。会员和管理员可在会员端使用账号密码登录。

凭有效邀请码注册成功后自动登录。历史待审核会员可以登录查看进度，审核通过后可继续访问原球局。修改或重置密码会退出该账号在各端的会话。新密码需为 8–128 个字符，并包含大写和小写英文字母。会员会话默认滚动 90 天、最长 365 天、保留 5 个设备。管理后台独立登录，默认滚动 12 小时、最长 7 天、保留 2 个设备。升级后旧会话需要登录一次，原账号和密码可继续使用。详见 [账号和会话](docs/ACCOUNT_AUTH.md)。

会员端通过「我的 → 历史球局」查阅历史记录，通过「账号设置」修改密码和联系方式。管理端统一使用「俱乐部维护」。旧页面地址会转到现行页面。

开发时将 `PYTHONPATH` 设为 `python`、`DB_TYPE` 设为 `sqlite`，用独立的 `SQLITE_PATH` 安装 `python/requirements.txt` 及 pytest、httpx、ruff 后执行 `python -m ruff check python tests --select F401,F821` 和 `python -m pytest`。两个前端各执行 `npm ci` 与 `npm run build`。浏览器验收和恢复证据见 [V1.1 验收报告](docs/ACCEPTANCE_V1_1.md)。
