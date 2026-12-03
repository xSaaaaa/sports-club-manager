# 上游同步

`origin` 指向 `xSaaaaa/sports-club-manager`，`upstream` 指向 `JosephHu04/sports-club-manager`。业务默认分支为 `cz-tennis-club`。

1. `git fetch --all` 后用 `git rev-list --left-right --count main...upstream/main` 核实差异，先处理或保留本地改动。
2. 在 `main` 执行 `git merge --ff-only upstream/main`，然后推送到 `origin main`。快进失败时保留现有分支并检查历史差异。
3. 从 `cz-tennis-club` 创建 `sync/*`，合并 `main`，解决冲突并完成构建、数据迁移及球局回归。
4. 推送同步分支并以 `cz-tennis-club` 为 PR 目标。功能和修复分支也使用此目标。
