# AeroCalculator

面向航空航天学习、科研和工程初步设计的开源桌面计算工具。将二维翼型、三维机翼、热力循环和航空发动机计算放在一个可以离线使用的工程里。

[下载预览版 / Downloads](https://github.com/lawrencez2225/AeroCalculator/releases) · [使用手册](docs/USER_GUIDE.md) · [English guide](docs/ENGLISH.md) · [模型和验证](docs/NUMERICS.md) · [构建](docs/BUILD.md) · [GPL-3.0-only](LICENSE)

![中文入门模式，九个计算模块](docs/screenshots/home.png)

## 安装与使用

在 [GitHub Releases](https://github.com/lawrencez2225/AeroCalculator/releases) 选择标有 **Pre-release** 的版本。每个安装包都带有运行环境、工程示例、XFOIL 和 AVL，无需配置 Python、编译器、XQuartz 或环境变量。

| 平台 | 下载文件 | 开始使用 |
| --- | --- | --- |
| Windows x64 | `AeroCalculator-Windows-x64-Portable.zip` | 解压到可写目录，运行 `AeroCalculator.exe`。数据保存在同级 `AeroData` |
| Windows x64 | `AeroCalculator-Windows-x64-Setup.exe` | 选择空目录，完成当前用户安装 |
| Apple Silicon Mac | `AeroCalculator-macOS-arm64.dmg` | 打开磁盘映像，将应用拖到 Applications |

本预览版没有商业签名或 Apple 公证。请从本仓库获取，按 [发布说明](docs/RELEASE.md) 核对 SHA-256。保留操作系统安全保护。预览版用于教学和初步分析，重要工程决策需独立验证。

## 三分钟上手

1. 从工作台进入 **翼型分析**，保持 NACA 2412 的示例参数。
2. 点 **下一步** 核对输入，或直接点 **计算**。在 **图表** 选择 **压力分布**，查看 0° 工况。
3. 按 F6 切换至专业模式。修改一个参数再计算，在 **对比** 查看差异。
4. 从 **文件** 另存工程，移动时一并带走同级 `runs-…` 数据目录。用 **导出** 生成表格、图、完整 JSON 或离线交互报告。

![英文专业模式，NACA 2412 上下表面压力系数](docs/screenshots/professional.png)

## 能计算什么

| 模块 | 方法与输出 |
| --- | --- |
| 翼型分析 | 双精度 XFOIL 6.996。NACA 四位数、DAT、攻角和 Re/Mach 扫描、指定 CL、Cp、边界层与可信度诊断 |
| 机翼分析 | AVL 3.40b。翼段配置、三维预览、展向载荷、稳定性导数、诱导阻力、给定或逐条带估算的型阻 |
| 热力循环 | CoolProp 变物性空气，理想和实际 Brayton 循环、温熵图、效率和净比功热图 |
| 总静参数与喷管 | 定比热等熵关系、堵塞、出口面积、速度和压力推力 |
| 简化涡喷与涡扇 | 压气与膨胀、两股喷流、推力分解、油耗和涵道比扫描 |
| 完整发动机 | 双轴分排设计点、Cantera 平衡燃烧、有限速率分析、轴功平衡和三种双参数扫描 |
| 模型校核 | 三个独立解析算例，逐项显示 75 个指标的误差与容差 |

![双轴分排涡扇的站位温度和性能摘要](docs/screenshots/engine.png)

内置燃料机理为正十二烷，不预测 NOx。可选的 UIUC 翼型坐标与 Stanford HyChem Jet-A 由用户在资源页单独下载，经过校验后安装，不随安装包分发。

## English

AeroCalculator is a bilingual, offline Qt desktop workbench for aerodynamic and propulsion studies. Start with the included examples, switch between guided and professional modes, and inspect raw data, charts and solver diagnostics. Windows x64 and macOS arm64 packages are offered through [Releases](https://github.com/lawrencez2225/AeroCalculator/releases). See the [English guide](docs/ENGLISH.md) for installation, model limits and project storage.

## 来源和许可

本项目整体采用 GPL-3.0-only。两个原始仓库各自保留，建模代码的提交版本、改动和数值基准见 [来源记录](docs/SOURCES.md)。Apache-2.0 声明、求解器及其他依赖的原有许可见 [第三方声明](Third-Party-Notices.txt)。机器学习代理、反设计与多学科优化不在本版功能范围内。

[首版验收记录 / Beta test results](docs/ACCEPTANCE.md) · [自动检查](https://github.com/lawrencez2225/AeroCalculator/actions/workflows/tests.yml) · [双平台打包](https://github.com/lawrencez2225/AeroCalculator/actions/workflows/packages.yml)
