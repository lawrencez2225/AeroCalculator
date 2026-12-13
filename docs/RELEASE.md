## AeroCalculator v0.1.0-beta.1

中文和英文原生桌面应用，内置九个计算模块。基础算例无需联网。计算使用批处理版 XFOIL 和 AVL、CoolProp 以及 Cantera。支持工程续算、对比和离线报告。

### 下载

- **Windows 便携版** `AeroCalculator-Windows-x64-Portable.zip`。先完整解压至可写目录，保留 `portable.flag`，运行 `AeroCalculator.exe`。升级前备份 `AeroData` 和另存的工程。
- **Windows 安装版** `AeroCalculator-Windows-x64-Setup.exe`。安装到当前用户，可选安装路径。
- **Apple Silicon Mac** `AeroCalculator-macOS-arm64.dmg`。将应用拖入 Applications 再打开。Intel Mac 不在本次构建范围内。
- **源代码** `AeroCalculator-Source.tar.gz`。包含求解器、构建脚本及 Qt 对应源码。另附 `Third-Party-Notices.txt` 和 `SHA256SUMS.txt`。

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

[中文使用手册](https://github.com/lawrencez2225/AeroCalculator/blob/v0.1.0-beta.1/docs/USER_GUIDE.md) · [模型验证](https://github.com/lawrencez2225/AeroCalculator/blob/v0.1.0-beta.1/docs/NUMERICS.md)

### English

Download the Windows x64 portable ZIP or per-user installer, or drag the Apple Silicon app from the DMG into Applications. No Python, compiler, XQuartz or server is required. Check the SHA-256 digest before use. Windows builds are unsigned. The Mac application is ad-hoc signed and has no Developer ID notarization. This beta is intended for education and preliminary analysis. See the [English guide](https://github.com/lawrencez2225/AeroCalculator/blob/v0.1.0-beta.1/docs/ENGLISH.md) for model limits and project storage.
