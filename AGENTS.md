# 常网俱乐部开发规范

- 常网俱乐部服务常州本地网球会员。正常会员自主发起和报名，管理员维护会员、场馆和异常治理。业务规则见 docs/PRD.md。
- 使用 FastAPI、SQLAlchemy、Vue 3、Vant、LayUI Vue 与 Docker Compose。界面使用简体中文和球场绿，采用移动优先布局。保留兼容 API 的旧名称。
- main 只快进同步 upstream/main。业务 PR 合入 cz-tennis-club。功能、修复及上游评估分别使用 feature/*、fix/*、sync/*。保留上游许可证和版权。
- 设置 PYTHONPATH=python 并执行 python -m pytest。两个前端分别执行 npm ci 和 npm run build。用 Docker Compose 验证完整环境。
- 业务 PR 的 CI 执行 Python 未定义和未使用导入检查、完整 pytest 及两个前端的锁定依赖安装与生产构建。
- 报名、候补、转让和签到在事务中写入。迁移要可重复执行，发布前用现存数据副本验收并发及恢复。
- 自主球局按服务端时间结束。发起人随球局记录关联，候补需要明确同意，补位和相应通知同事务提交。自主球局保留可选签到，旧转让仅用于兼容球局。
- 登录凭据走请求体或受保护的环境变量。密码采用独立随机盐，服务端校验权限。OAuth state 绑定发起浏览器并限制时效与重放。
- 从 XPipe 核实目标主机和现有服务。隔离候选使用独立 Compose 项目、持久卷及明确 SHA。共享服务与旧项目变更需独立授权。
- 行为变更同步更新 README 和相关 docs。提交前检查 diff，验证会员端、管理端和移动端，PR 提供 SHA、验收证据及外部阻塞。
