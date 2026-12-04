# 账号认证验收

## 会话与安全

| 检查 | 证据 |
| --- | --- |
| 浏览器关闭重开、两设备、两端同登、容器重启、后台单独退出 | 专项 Playwright 验收使用独立 Compose 卷和 HTTPS。复验时用同一桌面 Chromium 磁盘资料重新启动并访问球局，再用 iPhone 尺寸 WebKit 与 Android 尺寸 Chromium 分别登录。其中一个浏览器同时登录后台。重启容器并等待健康后刷新两端，最后退出后台并验证同一浏览器仍可访问会员球局。 |
| 续期、写入间隔、最长有效期、会话上限和并发 | `tests/integration/test_account_sessions.py` 固定时钟并使用并发请求，验证双端上限、按活跃时间淘汰、只提交一次续期及绝对截止。 |
| 改密、找回、停用、角色变化和旧令牌 | pytest 验证撤销、原密码升级、停用后恢复会籍仍须重新登录、重复迁移和旧令牌清空。 |
| 跨站写入和双端权限隔离 | pytest 验证缺少请求头、来源不符、会员凭证访问管理接口、反向尝试及生产令牌传输限制。 |

## 登录、注册与找回

| 检查 | 证据 |
| --- | --- |
| 登录失败保留错误提示，登录后返回分享球局 | [桌面 Chromium 截图](screenshots/accounts/desktop-login-error.png) |
| 注册字段错误、焦点定位、网络异常、原输入保留 | [iPhone 13 尺寸 WebKit 截图](screenshots/accounts/iphone-registration-errors.png) |
| 凭有效邀请码注册、结果反馈、自动登录及回跳 | [iPhone 13 尺寸 WebKit 截图](screenshots/accounts/iphone-registration-success.png) |
| 待审核保留登录、通过审核后继续原访问 | [Pixel 5 尺寸 Chromium 待审核](screenshots/accounts/android-pending.png) · [通过后返回球局](screenshots/accounts/android-approved-return.png) |
| 新旧密码兼容、长度与大小写边界、不同入口统一校验 | pytest 及浏览器注册和设置流程。 |
| 同账号重复提交或并发竞争邀请码 | pytest 验证事务内比较重复账号、单次消耗及邀请码剩余上限。 |

## 业务回归和生产核验

- 完整 pytest 包含会员审核、发起球局、报名与退出、候补自动补位、球局取消与结束、场馆、站内通知、微信授权及签名模拟、后台治理和密码重置。
- `tests/e2e/member_booking.py` 使用隔离项目执行实际页面操作。支持本机回环 URL 和自签发证书。具体启动流程见 [V1.1 浏览器验收](ACCEPTANCE_V1_1.md)。
- 预演在独立卷恢复并迁移生产副本。上线使用已获准使用的现有账号，确认两端新登录成功、后台退出后会员端仍有效，并核对 SHA、备份校验和、SQLite 完整性、HTTPS、微信签名、预览元数据和封面。涉及账号封禁、改密和恢复的验收使用隔离账号。
- iOS 和 Android 微信真机卡片展示按 [微信真机验收](WECHAT_AUTH.md#微信球局卡片分享) 记录。人工核对系统自动填充、密码可见性切换及软键盘打开时是否可读到错误并触达按钮。自动化浏览器和 JS-SDK 模拟只证明页面与协议行为。真实 SMTP 投递需可用的生产邮件配置及获准使用的已登记邮箱，验证验证码送达且只能消费一次。
