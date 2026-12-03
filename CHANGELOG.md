# 常网俱乐部 V1.0 候选版

- 完成 PR 复审整改，统一球局时间边界、会员状态联动和密码找回流程，新增 SQLite 数据约束迁移及业务分支 CI。

- 增加常州网球会员端、球局管理与微信 OAuth 配置。
- 串行化席位变更，校验组织者签到权限，升级密码哈希与凭据传输。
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
