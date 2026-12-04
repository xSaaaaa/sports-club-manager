# 微信登录

| 访问方式 | 接入方式 |
| --- | --- |
| 微信内打开站点 | 使用具备网页授权权限的服务号，配置授权域名和校验文件。站点使用 snsapi_base 获取登录所需标识。 |
| 桌面浏览器 | 网站应用和微信登录权限审核通过后，使用官方二维码和 snsapi_login。 |
| 手机普通浏览器 | V1 提供账号密码登录。也可在微信内打开站点走服务号网页授权。 |

仅持个人微信号、小程序凭据或个人订阅号时，先使用账号密码。运营方应从微信后台确认本主体能否开通对应权限。以平台审核结果和当前要求为准。官方参考包括 [网站应用登录](https://developers.weixin.qq.com/doc/oplatform/Website_App/WeChat_Login/Wechat_Login.html)、[开放平台网页应用授权](https://developers.weixin.qq.com/doc/oplatform/developers/dev/auth/h5.html) 和 [服务号网页授权](https://developers.weixin.qq.com/doc/service/guide/h5/auth.html)。

1. 将 `PUBLIC_ORIGIN` 设为正式 HTTPS 源，例如 `https://club.tennis.autokraft.cn`。平台回调域填写 `club.tennis.autokraft.cn`，授权回调路径使用 `/api/wechat/callback`。如平台要求校验文件，将其部署到指定路径。
2. 网站应用设置 `WECHAT_WEB_APP_ID`，服务号设置 `WECHAT_OA_APP_ID`。在私密的 `.env.secrets` 中分别设置 `WECHAT_WEB_SECRET` 和 `WECHAT_OA_SECRET`。两种授权可独立启用。
3. 两个 AppID 确认归入同一开放平台账号后，才设置稳定的 `WECHAT_UNION_NAMESPACE`。默认使用 AppID 与 OpenID。如果渠道未返回 UnionID，用户仍可通过账号密码显式绑定。
4. 在真实 HTTPS 地址验证允许和取消授权、凭有效邀请码首次注册并直接登录、绑定已有账号、同身份重复登录、解除绑定、退出和密码备用登录。未配置的渠道隐藏入口。
5. 自动测试在测试进程内注入模拟交换结果。生产代码只连接官方接口。

浏览器使用 Secure、HttpOnly 的短期授权 Cookie。服务端保存摘要并一次性消费 state 和授权交接。不依据昵称、头像或微信号文本合并账号。

V1.1 微信新账号申请同样需要有效邀请码、昵称及自评水平。拒绝后的重新申请可使用原账号、密码与新邀请码。2026-12-03 正式容器的两组 AppID 和 Secret 均未启用，真实微信内网页和桌面扫码需在平台配置完成后验收。

## 微信球局卡片分享

1. 在有「微信 JS-SDK - 分享接口」权限的公众号中绑定 JS 接口安全域名，并将后端出口 IP 加入 API IP 白名单。正式站使用 `club.tennis.autokraft.cn`，候选填写候选域名。按微信要求部署原始校验文件。 [微信开放文档](https://developers.weixin.qq.com/doc/service/guide/h5/jssdk.html)
2. 设 `PUBLIC_ORIGIN=https://club.tennis.autokraft.cn`、`WECHAT_OA_APP_ID` 和 `WECHAT_SHARE_ENABLED=true`，在权限为 `0600` 的 `.env.secrets` 中设置 `WECHAT_OA_SECRET`。仅启用分享时设 `WECHAT_OA_LOGIN_ENABLED=false`。应用配置变更需重建后端容器。
3. 公网网关覆盖沿用仓库 `deploy/nginx.conf` 的会员入口 CSP，允许微信官方 SDK 的主、备用 CDN。网关绑定校验文件时只开放公众号生成的具体根路径。

球局详情在正常会员的数据加载后异步调用 `POST /api/wechat/js-sdk`，使用会员 Cookie 和 `X-Club-Request: 1`。接口按配置的精确 HTTPS 源校验页面 URL，保留微信附加的查询参数，去掉片段。单进程在内存中按有效期缓存公众号 token 和 ticket，并合并并发刷新。iOS 微信使用 Vue 接管前的首个 URL 签名，其他微信使用当前 URL。切换球局时更新卡片，离开详情时恢复俱乐部通用分享。

在权限为 `0600` 的 `.env.secrets` 中设置独立的 `EVENT_SHARE_SECRET`，使用至少 32 字符的随机秘密。正常会员的分享按钮会获取指定球局的签名邀请链接。FastAPI 对匿名访客直接返回含 Open Graph 的邀请 HTML，展示标题、北京时间、场馆、类型、水平和俱乐部球场封面。同一个邀请 URL 供浏览器系统分享、微信 SDK 和复制链接使用。分享按钮在微信内直接打开邀请页，可从右上角转发。

持邀请链接即可预览。点「查看详情并报名」才进入会员详情，未登录者按现有流程登录后回到原球局。邀请页只显示摘要和球局状态，禁止索引，链接在球局结束七天后失效。关闭或取消球局立即在邀请页显示，微信已发卡片可能沿用先前快照。缺少邀请密钥时保留旧会员详情链接。轮换密钥会使此前生成的邀请链接失效。

发布验收使用两条不同球局链接，在 iOS 和 Android 微信分别尝试发给好友、微信群和朋友圈，再用已登录、未登录及待审核账号点击。另验从列表进入、从卡片直接打开、同一文档切换球局，以及取消、结束和不存在的球局。保留设备系统、微信版本、接收端截图及跳转结果。浏览器模拟只验证数据、降级和路由，微信接收端结果以真机为准。
