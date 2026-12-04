# 常网俱乐部版本记录

## 未发布

- 会员和管理员使用独立的持久化会话，注册成功后自动登录。登录、注册及密码表单提供持续可见的提示，原接口继续受会籍和权限校验。
- 球局分享按钮现在使用可匿名预览的签名邀请页，兼容外部浏览器转发到微信，报名保留登录和会员校验。
- 会员可从微信网页分享球局卡片，接收人打开后进入原球局并沿用现有会员鉴权。保留系统分享和复制链接。
- 增加公众号 JS-SDK 同源签名和凭据缓存，分享可独立于微信登录启用。

## V1.1.0

- 新增会员自主发布、直接报名、明确同意的 FIFO 候补、退出补位和自动结束。
- 加入独立场馆、场地、参考价格与核实历史，支持场馆导航和从场馆发起球局。
- 新增邀请码、可重新申请的审核流程、站内通知、分享深链及后台异常治理。
- 保留旧球局、组织与签到历史，增加可重复执行的 SQLite 迁移。

## V1.0.0 · 2026-12-03

- [PR #1](https://github.com/xSaaaaa/sports-club-manager/pull/1) 已合并。业务版本提交为 `742b722da0d8f5104a0197df9be839c0a5f5a718`。
- 合并提交通过 [GitHub Actions](https://github.com/xSaaaaa/sports-club-manager/actions/runs/47056731963)，并已部署至 [常网俱乐部正式入口](https://club.tennis.autokraft.cn/)。微信登录和邮件找回待配置真实凭据后启用。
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
