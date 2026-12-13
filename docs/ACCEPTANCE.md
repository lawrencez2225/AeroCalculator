# v0.1.0-beta.1 验收记录

[公开预览版](https://github.com/lawrencez2225/AeroCalculator/releases/tag/v0.1.0-beta.1) 于 2026-12-13 发布。标签指向 [188f535](https://github.com/lawrencez2225/AeroCalculator/commit/188f535410e856d59155892ffdccf8167ea2b7f4)。本页记录该版本实际执行的检查和未覆盖的情况。基准输入、数值容差、求解修正和适用范围详见 [模型验证](NUMERICS.md)。

## GitHub 托管机器

| 检查 | 实际结果 |
| --- | --- |
| [Windows x64 与 macOS arm64 源码测试](https://github.com/lawrencez2225/AeroCalculator/actions/runs/49073219648) | 每端通过 331 项，因未下载 HyChem 各跳过 8 项。两端都运行了离线桌面自测。Windows 另测清理与保留规则。 |
| [原生 XFOIL、AVL](https://github.com/lawrencez2225/AeroCalculator/actions/runs/49074466914) | 两端 NACA 2412 结果均为 CL 0.2384、CD 0.00569、CM −0.0522。目标 CL 0.5 的机翼均给出 CDind 0.0100725。源码测试还在 Mac 对照原始程序，240 个 Cp 的最大绝对差为 0。 |
| [Windows 发布包](https://github.com/lawrencez2225/AeroCalculator/actions/runs/49074466979/job/150955176632) | Windows Server 2025 上解压便携版，在带中文和空格的路径中运行。安装版完成自定义路径安装、启动、同版重装与卸载。保留项目文件并移除卸载注册项。 |
| [Mac 发布包](https://github.com/lawrencez2225/AeroCalculator/actions/runs/49074466979/job/150955176614) | macOS 15 arm64 上校验、挂载 DMG，复制应用，验证临时签名，运行、替换、移除并检查工程保留。 |
| [发布校验](https://github.com/lawrencez2225/AeroCalculator/actions/runs/49074466979/job/150957049166) | 验证源码提交、便携 ZIP 内容、校验和、第三方声明与必要许可。发布后，公开校验清单中的 5 份文件摘要与标签构建记录和 GitHub 附件摘要逐一相符。 |

打包测试移除了开发环境路径，使用随包提供的计算程序。桌面运行期间，Python 审计钩子拒绝联网请求和地址查询，未对整台机器实施网络隔离。云端 Qt 使用离屏绘制。两个平台均从包内完成 9 个模块、双语帮助、模式切换、历史对比、六种导出及工程恢复。Windows 便携版和 Mac 应用还中断并恢复了 441 点扫描。

## Windows 11 本机复核

- 在 D 盘隔离开发环境加载校验过的可选 HyChem 机理，339 项源码测试全部通过。原始机理和 UIUC 坐标没有随软件分发。
- 从公开发布页下载 Windows 便携 ZIP 并核验 SHA-256。在带中文和空格的目录中逐文件比对 1,385 个文件，确认 210 个可执行文件及动态库均为 x64。未在本机运行安装程序。
- 在进程搜索路径中仅保留 Windows 系统目录，自动运行发布的 EXE。使用原生 Qt 窗口和 OpenGL 机翼预览。双进程扫描取消后复用 52 个点，完成全部 441 个工况。复用数量取决于取消时刻。
- 逐项对比源码与便携版的 12 次运行。覆盖 9 个模块、4,823 行表格和 41,714 个数值字段，没有数值差异。复查了工程及其另存副本的 24 条历史索引和对应结果文件摘要。参数、图表选择和导出另有 [桌面测试](../src/aerocalc/smoke.py)。
- 175% 缩放下，自测工具直接抓取整窗时，机翼网格的截图可能带彩点。单独检查正常绘制、旋转时的 OpenGL 缓冲均未复现彩点。发布后的自测工具先读取机翼帧，再抓取整窗。这个改动只影响测试截图，不改变已发布文件。

## 验证边界

本机检查使用自动化窗口交互并复核截图。尚未在用户实体 Mac 上检查硬件加速、Finder 拖放与首次启动提示。首版没有更早的公开版本可做跨版本升级测试。Windows 未进行商业签名，Mac 未经 Developer ID 公证。数值对照覆盖指定输入，无法代替实际风洞、发动机台架或适航验证。

## English summary

The Windows x64 and Apple Silicon runners each passed 331 tests. The eight tests that require the optional HyChem mechanism also passed on the local Windows machine, bringing the local total to 339. Both runners exercised the packaged apps with development tools removed from the search path. Python network requests were blocked during the offline self-test. The Windows installer and Mac disk image passed the installation, replacement and project retention checks linked above.

On Windows 11, the public portable ZIP ran all nine modules using the native Qt desktop and OpenGL. A comparison against the source build found no differences in 41,714 numeric fields across 12 runs. The post-release screenshot change affects only the self-test capture of the OpenGL preview. The published assets and tag are unchanged.

The hosted tests used offscreen Qt rendering. Mac hardware acceleration, drag-and-drop installation in Finder, first-launch security prompts and upgrades from a previous release still need hands-on checks. See the [English guide](ENGLISH.md) for model limitations.
