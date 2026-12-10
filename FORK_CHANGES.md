# Fork 修改清单

后续变更直接追加到对应分节末尾。每条记录写明日期、标题、核心改动和关联提交。同一改动的设计文档、实现、测试和后续修正可归入同一条目。纯版本号递增省略。

## Features（新增特性）


- 2026-12-10 | 全栈移除 Aura 并接入自定义 Jev 配置 | 移除 Aura 登录、计费、云端记忆和数据分享流程，保留 `typesafe-sdk`，统一从 `preferences.json["jev"]` 读取自定义 Jev 提供商配置。变更覆盖 Python 核心、Unreal/Unity/Godot/Roblox 四个引擎插件、工具、打包配置和文档，并同步更新各插件的本地设置、运行模型和协议测试。关联提交 `b3f7a83`、`0b20965`、`ae6e975`、`6b738ba`、`2360b2c`、`6f719af`、`2d2350b`、`f689458`、`e4b2a09`、`400faa4`、`817a4b8`、`b3ec1fe`、`1869853`、`cb16f95`、`8563e98`。

## Bugfixes（问题修复）

- 2026-12-10 | 对齐 Roblox 与 Unreal 本地 Jev 重构测试 | 恢复 Roblox Instructions 和 Bug detectors 的跨插件文案与旧版服务状态处理，更新本地 Jev 设置页及移除 `share_data` 后的镜像断言。Unreal 运行模型解析补齐 `playable` 与 `reason`，保留项目级 `RunPickOwnKeys` 和点击/直接选择交互测试，移除过时的 Aura 专属断言。关联提交 `69fb13b`。

- 2026-12-10 | 修复 Python 核心配置、沙箱超时与 Benchmark 设置隔离 | 移除 Jev 模型环境变量回退，account 帧返回不含密钥的配置错误并明确无效配置未就绪，沙箱代理继承配置超时，Benchmark 使用结果目录外临时 Jev 配置并拒绝无效宿主配置。关联提交 `b5c4b67`。

- 2026-12-10 | 修复四端插件剩余阻塞与高优先级缺陷 | 恢复 Unreal Windows 进程测试辅助函数并补齐三步 setup stepper，修复 Unity setup 与布局测试的失效符号，四端展示 Jev 配置错误并修正 Roblox 就绪判断；本地偏好文件写入采用私有权限，Godot 停止通过 WebSocket 转发本地密钥，Roblox 拒绝向非 loopback 服务发送密钥。关联提交 `46d26ba`。

- 2026-12-11 | 修复 UE 5.8 实机编译的两处 C++ 漏闭合语法错误 | 补齐 `PlaytestSubsystem.cpp` `account` 分支缺失的 `}` 与 `SPlaytestPanel.cpp` `SWrapBox::Slot()` 缺失的 `]`，并通过 UE 5.8 `ModelTestEditor` 全部 66 步编译链接验证。关联提交 `c7974d1`。

