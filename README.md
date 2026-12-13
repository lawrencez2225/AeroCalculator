# AeroCalculator

面向航空航天学习、科研和工程初步设计的开源桌面计算工具。将二维翼型、三维机翼、热力循环和航空发动机计算放在一个可以离线使用的工程里。

[下载预览版 / Downloads](https://github.com/lawrencez2225/AeroCalculator/releases) · [使用手册](docs/USER_GUIDE.md) · [English guide](docs/ENGLISH.md) · [模型和验证](docs/NUMERICS.md) · [构建](docs/BUILD.md) · [GPL-3.0-only](LICENSE)

![中文入门模式，九个计算模块](docs/screenshots/home.png)

**[下载 v0.1.0-beta.2](https://github.com/lawrencez2225/AeroCalculator/releases/tag/v0.1.0-beta.2)**　新版加入九张插图、[新手教程](docs/screenshots/tutorial.png)、五位和 6/6A 系列翼型、DAT 导出、面板敏感性检查和统一尺寸的输入框。截图来自发布前的测试构建。

[深色首页](docs/screenshots/home-dark.png) · [Windows 参数栏](docs/screenshots/naca.png) · [小窗口中的专业模式](docs/screenshots/compact.png) · [插图与生成说明](resources/illustrations/README.md)

## 安装与使用

在 [GitHub Releases](https://github.com/lawrencez2225/AeroCalculator/releases) 选择标有 **Pre-release** 的版本。每个安装包都带有运行环境、工程示例、XFOIL 和 AVL，无需配置 Python、编译器、XQuartz 或环境变量。

| 平台 | 下载文件 | 开始使用 |
| --- | --- | --- |
| Windows x64 | [便携版 ZIP](https://github.com/lawrencez2225/AeroCalculator/releases/download/v0.1.0-beta.2/AeroCalculator-Windows-x64-Portable.zip) | 解压到可写目录，运行 `AeroCalculator.exe`。数据保存在同级 `AeroData` |
| Windows x64 | [安装版 EXE](https://github.com/lawrencez2225/AeroCalculator/releases/download/v0.1.0-beta.2/AeroCalculator-Windows-x64-Setup.exe) | 首次安装选择空目录，完成当前用户安装 |
| Apple Silicon Mac | [安装包 DMG](https://github.com/lawrencez2225/AeroCalculator/releases/download/v0.1.0-beta.2/AeroCalculator-macOS-arm64.dmg) | 打开磁盘映像，将应用拖到 Applications |

本预览版没有商业签名或 Apple 公证。请从本仓库获取，按 [发布说明](docs/RELEASE.md) 核对 SHA-256。保留操作系统安全保护。预览版用于教学和初步分析，重要工程决策需独立验证。

## 三分钟上手

1. 在工作台点 **新手教程**，从 NACA 2412 开始。也可以选择任意模块，按 **F1 → 新手教程**。切换模块会换到对应的练习，已有参数会保留。
2. 点 **下一步，核对参数** 或直接点 **计算**。在 **图表** 选择 **压力分布**，查看第 2 点 0° 工况的 CL 和 CD。教程中的 **下一步** 只翻页。
3. 按 F6 切换至专业模式。修改一个参数再计算，在 **对比** 查看差异。
4. 从 **文件** 另存工程，移动时一并带走同级 `runs-…` 数据目录。用 **导出** 生成表格、图、完整 JSON 或离线交互报告。

![英文专业模式，NACA 2412 上下表面压力系数](docs/screenshots/professional.png)

## 能计算什么

| 模块 | 方法与输出 |
| --- | --- |
| 翼型分析 | 双精度 XFOIL 6.996。NACA 四位、五位普通和反弯、6 和 6A 系列、DAT 导入导出、攻角和 Re/Mach 扫描、指定 CL、Cp、边界层诊断和面板复算 |
| 机翼分析 | AVL 3.40b。翼段配置、三维预览、展向载荷、稳定性导数、诱导阻力、给定或逐条带估算的型阻 |
| 热力循环 | CoolProp 变物性空气，理想和实际 Brayton 循环、温熵图、效率和净比功热图 |
| 总静参数与喷管 | 定比热等熵关系、堵塞、出口面积、速度和压力推力 |
| 简化涡喷与涡扇 | 压气与膨胀、两股喷流、推力分解、油耗和涵道比扫描 |
| 完整发动机 | 双轴分排设计点、Cantera 平衡燃烧、有限速率分析、轴功平衡和三种双参数扫描 |
| 模型校核 | 三个独立解析算例，逐项显示 75 个指标的误差与容差 |

![双轴分排涡扇的站位温度和性能摘要](docs/screenshots/engine.png)

在翼型或机翼参数中输入 `23012`、`23112`、`63-412`、`653218` 或 `64A410`，也可点 **NACA** 选取。翼型计算可在高级参数中打开 **面板敏感性检查**，查看[两套面板的差值](docs/screenshots/sensitivity.png)。阅读[复算步骤](docs/USER_GUIDE.md#选择-naca-翼型)、[坐标检查及风洞对照](docs/NACA_VALIDATION.md)与[机翼网格检查](docs/NACA_VALIDATION.md#机翼的网格与坐标)，了解哪些结论仍需实验验证。

内置燃料机理为正十二烷，不预测 NOx。可选的 UIUC 翼型坐标与 Stanford HyChem Jet-A 由用户在资源页单独下载，经过校验后安装，不随安装包分发。

## English

AeroCalculator is a bilingual, offline Qt desktop workbench for aerodynamic and propulsion studies. Start with the included examples, switch between guided and professional modes, and inspect raw data, charts and solver diagnostics. Windows x64 and macOS arm64 packages are offered through [Releases](https://github.com/lawrencez2225/AeroCalculator/releases). See the [English guide](docs/ENGLISH.md) for installation, model limits and project storage.

In [v0.1.0-beta.2](https://github.com/lawrencez2225/AeroCalculator/releases/tag/v0.1.0-beta.2), choose **Tutorial** on the home screen or **F1 → Tutorial** in any module. This version adds nine illustrated exercises, five-digit and 6/6A-series section generators, DAT export, panel comparisons and aligned input fields.

## 来源和许可

本项目整体采用 GPL-3.0-only。两个原始仓库各自保留，建模代码的提交版本、改动和数值基准见 [来源记录](docs/SOURCES.md)。Apache-2.0 声明、求解器及其他依赖的原有许可见 [第三方声明](Third-Party-Notices.txt)。机器学习代理、反设计与多学科优化不在本版功能范围内。

[首版验收记录 / Beta test results](docs/ACCEPTANCE.md) · [自动检查](https://github.com/lawrencez2225/AeroCalculator/actions/workflows/tests.yml) · [双平台打包](https://github.com/lawrencez2225/AeroCalculator/actions/workflows/packages.yml)
