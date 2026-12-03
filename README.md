# 常网俱乐部 · CZ Tennis Club

面向常州网球俱乐部的会员、球局与签到系统。会员可报名、候补和转让名额，组织者可扫码签到，管理员负责会员审核与球局发布。

本项目基于 [Sports Club Manager](https://github.com/JosephHu04/sports-club-manager)，保留 [MIT 许可证](LICENSE) 和原版权。

- [常网俱乐部会员端](https://club.tennis.autokraft.cn/)、[管理后台](https://club.tennis.autokraft.cn/admin/)及[隐私说明](https://club.tennis.autokraft.cn/privacy)
- [版本记录](CHANGELOG.md)和[公网部署验收](docs/DEPLOYMENT.md#公网验收)

## 启动

复制 `.env.example` 为 `.env`。在仓库根目录创建未跟踪的 `.env.secrets`，设置 `BOOTSTRAP_ADMIN_PASSWORD` 为随机生成的至少 16 位密码，再运行 `docker compose up -d --build --wait`。管理员账号为 `admin`。

- [会员端](http://127.0.0.1:18080/) 和 [管理后台](http://127.0.0.1:18080/admin/)
- [部署及恢复](docs/DEPLOYMENT.md)
- [架构](docs/ARCHITECTURE.md)
- [微信登录接入](docs/WECHAT_AUTH.md)
- [分支与上游同步](docs/UPSTREAM_SYNC.md)

开发时将 `PYTHONPATH` 设为 `python`、`DB_TYPE` 设为 `sqlite`，安装 `python/requirements.txt` 和 pytest、httpx 后运行 `python -m pytest`。两个前端各执行 `npm ci` 与 `npm run build`。基于上游的 API 辅助文档见 [docs/api-list.md](docs/api-list.md)，浏览器认证调用使用请求体。
