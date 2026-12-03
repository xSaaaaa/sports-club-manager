# 常网俱乐部 · CZ Tennis Club

面向常州网球会员的内部约球平台。会员使用邀请码申请，审核通过后可自主发起球局、直接报名或候补，并查询场馆参考价格。管理员负责会员、场馆和异常治理。球局按实际时间结束，签到可选。

本项目基于 [Sports Club Manager](https://github.com/JosephHu04/sports-club-manager)，保留 [MIT 许可证](LICENSE) 和原版权。

本分支为 V1.1 候选。正式站当前运行 V1.0.0。 [常网俱乐部正式站](https://club.tennis.autokraft.cn/)

- [常网俱乐部会员端](https://club.tennis.autokraft.cn/)、[管理后台](https://club.tennis.autokraft.cn/admin/)及[隐私说明](https://club.tennis.autokraft.cn/privacy)
- [版本记录](CHANGELOG.md)和[公网部署验收](docs/DEPLOYMENT.md#公网验收)

## 启动

复制 `.env.example` 为 `.env`。在仓库根目录创建未跟踪的 `.env.secrets`，设置 `BOOTSTRAP_ADMIN_PASSWORD` 为随机生成的至少 16 位密码，再运行 `docker compose up -d --build --wait`。管理员账号为 `admin`。

- [会员端](http://127.0.0.1:18080/) 和 [管理后台](http://127.0.0.1:18080/admin/)
- [部署及恢复](docs/DEPLOYMENT.md)
- [架构](docs/ARCHITECTURE.md)
- [V1.1 产品规格](docs/PRD.md)
- [V1.1 API](docs/API_V1_1.md)与[数据库迁移](docs/MIGRATION_V1_1.md)
- [微信登录接入](docs/WECHAT_AUTH.md)
- [分支与上游同步](docs/UPSTREAM_SYNC.md)

首次使用时，超级管理员在「俱乐部维护 → 规则设置」签发邀请码，在「场馆管理」上架经复核的场馆。会员和管理员可在会员端使用账号密码登录。

开发时将 `PYTHONPATH` 设为 `python`、`DB_TYPE` 设为 `sqlite`，用独立的 `SQLITE_PATH` 安装 `python/requirements.txt` 及 pytest、httpx、ruff 后执行 `python -m ruff check python tests --select F401,F821` 和 `python -m pytest`。两个前端各执行 `npm ci` 与 `npm run build`。浏览器验收和恢复证据见 [V1.1 验收报告](docs/ACCEPTANCE_V1_1.md)。
