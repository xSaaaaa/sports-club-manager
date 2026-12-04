# V1.1 Web API

新业务接口在 SQLite 部署启用，使用同源 JSON 请求和响应。登录通过 `Set-Cookie` 签发持久 HttpOnly Cookie，后续由浏览器发送。写请求携带 `X-Club-Request: 1` 并校验来源。用户主动访问可携带 `X-Club-Activity: 1` 续期。球局时间接受带时区的 ISO 8601 或按北京时间解释的本地日期时间，排期字段返回 `+08:00`。通知和审计时间使用 UTC 数据库时间。日期和星期按北京时间。金额单位为人民币分，场馆和灯光费用按场、小时计，球局金额按人计。

新增接口通过 HTTP 401、403、404、409、422、429 等状态与 `{"detail":"中文说明"}` 返回错误。参数验证另附 `fields`。旧 `/api/user`、`/api/action`、`/api/staff` 等兼容接口保留原信封及行为约束，邀请码申请使用新入口。自主球局使用下列专用报名、管理和签到 API。

## 会员和场馆

以下路径相对于 `/api/club`。

| 方法和路径 | 参数与行为 |
| --- | --- |
| POST `/login` | `username, password`，签发成员 Cookie 并返回 `membership`。待审或未通过审核的账号可查看状态，确认账号密码后发现停用返回 HTTP 403。 |
| POST `/apply` | `username, password, invite_code, name, tennis_level`，可选 `district, email`。首次注册或拒绝后使用原密码重新入会，成功后签发 Cookie 并返回 `membership, username`，角色为 `member`。业务字段错误通过 `detail.message` 和 `detail.errors` 返回。 |
| GET / PUT `/me` | 查看本人资料。正常会员可更新 `name, tennis_level, district`。 |
| GET `/notifications` | 选填 `before` 通知 ID，最多 50 项，返回 `items, unread`。 |
| POST `/notifications/{id}/read` | 将本人通知标为已读，可安全重试。 |
| GET `/venues` | 可选 `district, indoor, surface, court_type, min_price, max_price, offset`，返回 `items, more`。 |
| GET `/venues/{id}` | 场馆档案及上架场地、参考价，未核实价格的金额为 `null`。`freshness` 为 `unverified/verified/stale`。 |

## 球局

| 方法和路径 | 参数与行为 |
| --- | --- |
| GET `/events` | `category` 可取 `organized/confirmed/waitlisted/history`。不选分类时查询尚未开场的自主球局，`status` 可选 `open`（默认）或 `closed`。旧球局归入历史分类。其余筛选为 `day, district, format, level, offset`，返回 `items, more`。 |
| GET `/events/{id}` | 详情、发起人、报名者昵称和水平、本人顺位及版本。发起人可见候补名单。 |
| POST `/events` | 发布即生效并写入本人席位，返回 `id, confirmed, max_num`。 |
| PUT `/events/{id}` | 发送完整发布字段及当前 `version`。有其他参与者时仅可修改当前说明、预订状态及费用等非关键字段。 |
| POST `/events/{id}/join` | `accept_auto_promotion` 默认为 `false`。成功返回 `{"participation":"confirmed"}` 或 `{"participation":"waitlisted"}`。 |
| POST `/events/{id}/leave` | 活动开始前退出，返回临近开始标记 `late`。发起人使用取消操作。 |
| POST `/events/{id}/registration` | `operation=close/reopen/cancel` 和当前 `version`。重新开放可附 `deadline`，取消必填 `reason`。 |
| POST `/events/{id}/report` | `reason`。同一用户每场最多提交一次。 |
| POST `/events/{id}/checkin` | 使用发起人会话。自主球局进行中，传空码开启签到，之后提交参与者 `code` 签到。 |

发布字段为 `title, format, venue_id, court_type_id, court_number, open_time, close_time, max_num, level_min, level_max, booking_status, fee_min, fee_max, fee_note, description`。水平和费用区间成对提交，单一费用可令上下限相等，`null` 表示不设范围。`booking_status` 可取 `pending/confirmed`。球局业务状态为 `open/closed/playing/ended/canceled`。

发布、修改、报名、退出、报名状态管理及举报须发送 UUID `Idempotency-Key`。超时重试应复用原 UUID。同键同参数返回原回执，同键异参返回 409。并发编辑遇到版本冲突后读取详情再修改。

## 平台维护

以下路径相对于 `/admin/api/club`。向 `POST /admin/api/user/login` 提交表单账号密码，由服务端签发独立的后台 Cookie。通过 `GET /admin/api/user/session` 验证，后台退出使用 `POST /admin/api/user/logout`。

| 方法和路径 | 参数与行为 |
| --- | --- |
| GET `/overview` | 待审、正常会员、近期球局、待处理举报及待核实或已过期场馆计数。 |
| GET `/members` | 可选 `query, membership, offset`。 |
| POST `/members/{id}/membership` | `action=approve/reject/suspend/restore`，拒绝和停用必填 `reason`。 |
| PUT `/members/{id}/role` | 超管专用，`role=member/admin`。 |
| GET `/invites` | 管理员可查询当前邀请码的 `id, expires, max_uses, uses, remaining, status`。状态为 `active/expired/exhausted`，无当前码时返回 `{"invite":null}`。 |
| POST `/invites` | 管理员传入 `expires, max_uses`（1–300），停用旧码并返回 `id` 和仅此时显示的明文 `code`。 |
| DELETE `/invites/{id}` | 管理员停用指定码，可安全重试。 |
| GET / PUT `/rules` | `signup_minutes, price_stale_days`。更新截止规则用于新球局和修改开场时间的球局。 |
| GET `/venues` | 完整运维目录，包括下架内容和待核实价格。 |
| POST `/venues`、`/courts`、`/prices` | 新建或以查询参数 `item_id` 更新。场馆 `verification`、`verified_on`、`source` 用于核实。场地以 `venue_id` 关联场馆，价格以 `court_type_id` 关联场地。价格必填 `weekday`（周一 1 至周日 7）、`start_time`、`end_time`、`amount`，另有 `lighting, conditions, holiday, active`。 |
| GET `/venues/history/{kind}/{id}` | `kind=venues/court_types/venue_prices`。 |
| GET `/events` | 可选 `query, status, offset`。 |
| GET `/events/{id}/participants` | 正式报名和候补名单。 |
| POST `/events/{id}/cancel`、`/events/{id}/participants/{uid}/remove`、`/events/{id}/participants/{uid}/checkin` | 管理员异常取消、移除、补签，必填 `reason`。 |
| GET `/reports`、POST `/reports/{id}/resolve` | 举报列表可选 `offset, resolved`。处理提交 `reason`。 |
| GET `/audit`、`/export` | 超管查看审计和导出非敏感业务统计。 |

完整字段和必填约束可通过直接运行非生产 FastAPI 的 `/docs` 查看。
