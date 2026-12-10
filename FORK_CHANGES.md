# Fork 修改清单

后续变更直接追加到对应分节末尾。每条记录写明日期、标题、核心改动和关联提交。同一改动的设计文档、实现、测试和后续修正可归入同一条目。纯版本号递增省略。

## Features（新增特性）


- 2026-12-10 | Unity 本地 Jev 配置 | 移除旧账户登录与计费流程，改用 `preferences.json` 配置界面，保留本地 Agent Service、运行历史和项目工具流程，并同步更新 Unity 测试与 README。关联提交 `refactor(unity): remove Aura login and add preferences.json Jev config in runtime and editor`、`test(unity): update Unity tests and README for local Jev config`。

## Bugfixes（问题修复）

