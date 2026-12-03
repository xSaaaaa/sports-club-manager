# 常网俱乐部版本记录

## V1.0.0（待发布验收）

- [PR #1](https://github.com/xSaaaaa/sports-club-manager/pull/1) 已合并。业务版本提交为 `742b722da0d8f5104a0197df9be839c0a5f5a718`。
- 合并提交通过 [GitHub Actions](https://github.com/xSaaaaa/sports-club-manager/actions/runs/47056731963)，并已部署在 ECS 的回环入口。公网开放需完成 [部署验收](docs/DEPLOYMENT.md#公网验收) 后再创建版本标签及 Release。
- 增加常州网球会员端、球局管理与微信 OAuth 配置。
- 串行化席位变更，校验组织者签到权限，升级密码哈希与凭据传输。
- 恢复报名时按候补顺位补位。缺席统计以实际开启签到的球局为准。
- 统一球局时间边界、会员状态联动和密码找回流程，新增 SQLite 数据约束迁移及业务分支 CI。
- 提供同源 Compose 部署、健康检查及 SQLite 备份恢复。

# Changelog

All notable changes to this project will be documented in this file.

## [1.0.0] - Initial Release

### Added
- 👥 Member registration & login (email, phone, member ID, device-based)
- 📅 Event browsing, booking, and auto waitlist when full
- ↔️ Spot transfer between members
- 📱 QR-code attendance check-in system
- 🔍 Account recovery & password reset (SMTP)
- 🛡️ Admin dashboard with member CRUD, event management, stats
- ⚠️ No-show tracking & auto-restriction system
- 🗄️ Dual database support: SQLite (dev) + MySQL 8 (prod)
- 🐳 Docker + docker-compose one-click deployment
- 🧪 pytest test suite with SQLite integration tests
- 📖 Bilingual documentation (中文 / English)
- 📄 API interactive docs (Swagger UI at /docs)
