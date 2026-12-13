## AeroCalculator v0.1.0-beta.2

中英文桌面应用，内置九个计算模块。基础算例可离线运行，无需安装 Python、编译器或 XQuartz。首次使用可在首页点 **新手教程**，也可以在任意模块按 **F1 → 新手教程**。

### 本次更新

- 九张模块插图和九套五步教程。入门与专业模式共用参数，统一了输入框和下拉框尺寸。
- 翼型和机翼分析新增五位普通及反弯 NACA、6 系列和 6A 系列。可直接试用 `23012`、`23112`、`63-412`、`653218` 或 `64A410`。
- 翼型分析可导出 DAT，开启 **高级参数 → 面板敏感性检查** 后，可在 **数据** 中查看两套面板的结果差异。
- 修正部分 DAT 导入时的弦线偏转和 AVL 的面板上限、边界点及中弧线插值问题。详见[几何检查与风洞对照](https://github.com/lawrencez2225/AeroCalculator/blob/v0.1.0-beta.2/docs/NACA_VALIDATION.md)。

### 下载

- **Windows 便携版** `AeroCalculator-Windows-x64-Portable.zip`。完整解压到可写目录，保留 `portable.flag`，运行 `AeroCalculator.exe`。希望应用数据也放在 D 盘时，可选这个版本并解压到 D 盘。
- **Windows 安装版** `AeroCalculator-Windows-x64-Setup.exe`。安装到当前用户，可选安装路径。
- **Apple Silicon Mac** `AeroCalculator-macOS-arm64.dmg`。将应用拖入 Applications 再打开。Intel Mac 不在本次构建范围内。
- **源代码** `AeroCalculator-Source.tar.gz`。包含求解器、构建脚本及 Qt 对应源码。另附 `Third-Party-Notices.txt` 和 `SHA256SUMS.txt`。

### 从 beta.1 升级

先关闭软件，备份工程文件及同级的 `runs-…` 目录。Windows 安装版使用原安装位置，Mac 用户替换应用即可。

便携版的最近工程列表记录了完整路径。建议将旧程序目录改名保留，把新版本解压到原路径，首次启动前将旧版的整个 `AeroData` 复制到新版可执行文件旁。若改用新路径，点 **文件 → 打开** 选择新目录中的 `.aero` 工程。

旧工程保留已保存的坐标和结果。如果旧版曾把 DAT 弦线转偏，请重新导入原始文件。使用坐标定义的机翼，重新计算后的攻角和俯仰力矩可能因插值修正而变化。

### 文件校验和系统提示

在下载目录中执行相应命令，对照同一发布页的 `SHA256SUMS.txt`。若摘要不符，请勿运行。预览版没有商业代码签名。文件校验不能替代发布者身份认证。

Windows PowerShell

```powershell
Get-FileHash .\AeroCalculator-Windows-x64-Portable.zip -Algorithm SHA256
Get-FileHash .\AeroCalculator-Windows-x64-Setup.exe -Algorithm SHA256
```

macOS Terminal

```sh
shasum -a 256 AeroCalculator-macOS-arm64.dmg
```

Windows 可能显示 [SmartScreen 提示](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)。Mac 使用本地临时签名，未经 Developer ID 公证，首次启动可能遇到 [macOS 安全提示](https://support.apple.com/en-us/102445)。请先核实下载来源，遵循系统提示和所在组织的设备政策。无需关闭安全保护。

### 适用边界

二维和薄升力面计算不提供实测失速边界。发动机模型求解设计点，未做固定几何非设计点匹配。基本燃料机理不预测 NOx。无效扫描点保留原因和空值。请核对单位和诊断信息。

[中文使用手册](https://github.com/lawrencez2225/AeroCalculator/blob/v0.1.0-beta.2/docs/USER_GUIDE.md) · [模型验证](https://github.com/lawrencez2225/AeroCalculator/blob/v0.1.0-beta.2/docs/NUMERICS.md) · [完整变更](https://github.com/lawrencez2225/AeroCalculator/compare/v0.1.0-beta.1...v0.1.0-beta.2)

### English

Download the Windows x64 portable ZIP or per-user installer, or drag the Apple Silicon app from the DMG into Applications. No Python, compiler, XQuartz or server is required. Check the SHA-256 digest before use. Windows builds are unsigned. The Mac application is ad-hoc signed and has no Developer ID notarization.

Beta 2 adds nine offline tutorials, new illustrations, aligned input fields, five-digit and 6/6A-series NACA sections, DAT export and a panel sensitivity check. It corrects DAT chord alignment and AVL mesh and camber handling. Reimport the original DAT if earlier normalization rotated the chord. Recomputed wing results may change.

Back up projects and their adjacent `runs-…` folders before upgrading. For portable installations, rename the old folder, extract the new build to the original location and copy the previous `AeroData` beside the new executable before first launch. If you change the path, reopen the copied project using **File → Open**. See the [English guide](https://github.com/lawrencez2225/AeroCalculator/blob/v0.1.0-beta.2/docs/ENGLISH.md) for examples and model limits.
