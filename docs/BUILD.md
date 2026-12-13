# 构建、开发隔离与清理

用户请直接使用 [GitHub Releases](https://github.com/lawrencez2225/AeroCalculator/releases) 的安装包。以下步骤面向开发者。每个发布版本提供 `AeroCalculator-Source.tar.gz`。其中的 `SOURCE-COMMIT` 标识应用提交，`corresponding-source` 存放与打包版本匹配的 Qt 和 Qt for Python 源码。另见 [原始快照](SOURCES.md)、[求解器构建说明](../native/README.md)、[第三方声明](../Third-Party-Notices.txt)。

## Windows 上仅用 D 盘开发

使用本机已有的 PowerShell 7、Git 和 curl，在 D 盘的独立项目目录运行。脚本在执行前检查项目位置和链接。应用、工具和测试不需要修改现有 Conda 环境。请在单独的 PowerShell 进程内运行开发命令，完成后退出该进程。不要将环境设置写入个人配置文件。

```powershell
Set-Location -LiteralPath 'D:\Projects\AeroCalculator'
pwsh -NoProfile -File .\tools\bootstrap.ps1
```

引导脚本校验便携 uv 的 SHA-256，使用独立 Python 3.12.16、虚拟环境和二进制 wheel。只写 `.local-dev`，不注册 Python，不添加系统 PATH。下载失败会中止，可以重试。项目目录内的 `UserProjects` 和用户自己选择的工程目录均不在清理范围内。

### 使用现成求解器

无需安装本地 C 或 Fortran 工具链。从同一版本的 **Windows 便携 ZIP** 或同一源码对应的 [Native solvers 工作流](../.github/workflows/native.yml) 获取 Windows 求解器 ZIP。将下载保存在 D 盘。使用发布页 `SHA256SUMS.txt` 中便携 ZIP 对应的 SHA-256，或 GitHub 提供的工作流产物摘要。以下脚本直接从 ZIP 读取两个可执行文件，输入文件保持原样。

```powershell
$archive = Read-Host 'Path to the trusted ZIP on D'
$sha = Read-Host 'Expected SHA-256, 64 hex digits'
.\tools\import-solvers.ps1 -Archive $archive -Sha256 $sha
```

如果只为开发而保留下载，可在初始化后将 ZIP 放入 `.local-dev\temp`。外置的个人下载由使用者管理。`.local-dev\downloads` 只存放已由工具登记的文件。未知文件会阻止清理。

在独立的 PowerShell 窗口中进入项目，激活当前进程的隔离设置。变量 `$Py` 和 `$Dev` 由脚本提供。

```powershell
. .\tools\local.ps1
Enter-AeroToolIsolation
& $Py -B -m pytest -q
& $Py -B -m aerocalc
```

测试程序自动定位 `.local-dev\build\solvers`。默认开发数据位于 `.local-dev\preview\data`，完整清理时会一并删除。重要算例请用“另存为”保存到 `UserProjects`，保留 `.aero` 和对应的 `runs-…`。

### 清理工具

关闭测试与开发进程后，在项目根目录按需运行以下命令。预览、缓存清理和完整清理可单独使用，无需 Python。PowerShell 7 推荐用于包含长路径的构建目录。

```powershell
.\tools\local.ps1 -Action Preview
.\tools\local.ps1 -Action Cache
.\tools\local.ps1 -Action Clean
.\tools\local.ps1 -Action Preview
```

- `Preview` 检查真实绝对路径、目录所有权、下载清单和文件摘要，逐项显示字节数。
- `Cache` 仅清除 `cache` 和 `temp`。包含测试临时数据，保留运行环境。
- `Clean` 清除整个 `.local-dev`，包括其中的便携工具、Python、虚拟环境、下载、构建记录、预览及测试工程。保留源码、Git 目录和外部用户工程。成功后再次预览显示 `No project-managed environment remains.`。
- 如果发现未知顶层目录、链接、重解析点、下载内容变化或清单归属不符，脚本会停止。先核实文件归属并单独备份需要保留的内容。不要绕过归属检查。
- `.\tools\test_cleanup.ps1` 在独立的临时样本中演练清理和拒绝路径，验证模拟工程与源码保留。

D 盘约束覆盖开发工具主动管理的文件、缓存和临时数据。系统事件日志、桌面客户端内部记录及操作系统自身的运行痕迹由系统管理。清理工具不会改动这些记录。

## 托管构建

[Desktop checks](../.github/workflows/tests.yml) 验证主分支和拉取请求。[Desktop packages](../.github/workflows/packages.yml) 的手动触发只生成候选产物。发布时，先验证相同提交的检查与候选产物，再推送与 `aerocalc.__version__` 匹配的 `v` 前缀标签。工作流在 Windows x64 和 macOS arm64 分别构建、安装和验证，合并五个载荷并生成 `SHA256SUMS.txt`。只有标签触发且所有门槛通过时才创建 GitHub Pre-release。

[公共准备步骤](../.github/actions/prepare/action.yml) 固定 GitHub Actions 提交，并设置 Python 3.12。在托管环境安装依赖和编译工具。在新的构建目录中从仓库根目录执行下面的相同步骤。使用原生架构的 Python 与工具链，避免混用不同架构的库。

### Windows x64 构建机

Runner 采用 MSYS2 UCRT64 的 GCC 和 GNU Fortran。将同一工具链的 bin 放到当前构建进程 PATH 前部，并提供 NSIS。以下仅在专用构建机运行。

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = 'src'
$env:QT_QPA_PLATFORM = 'offscreen'
python tools/build_native.py
python -m pip install --only-binary=:all: -r requirements.txt pytest
python -m pytest -q
python -m pip install --only-binary=:all: -r packaging/requirements-build.txt
python packaging/package.py
python packaging/accept.py
```

### Apple Silicon 构建机

原生 macOS runner 需要 Apple 命令行工具、GNU Fortran 和 GCC。当前构建采用 GCC 15。`tools/build_native.py` 检查并重定位求解器所需的非系统库，`packaging/package.py` 校验架构、动态链接和签名。

```sh
export PYTHONUTF8=1 PYTHONPATH=src QT_QPA_PLATFORM=offscreen
FC=gfortran-15 CC=gcc-15 python tools/build_native.py
python -m pip install --only-binary=:all: -r requirements.txt pytest
python -m pytest -q
python -m pip install --only-binary=:all: -r packaging/requirements-build.txt
python packaging/package.py
python packaging/accept.py
```

[安装验收程序](../packaging/accept.py) 会真实安装、替换和卸载应用。请只在专用测试机器运行。程序以单独目录和精简 PATH 启动，检查中文及空格路径、工程保留、便携配置、导出、求解基准、多进程取消与恢复。自测期间 Python 网络访问受审计钩子限制。这里没有模拟系统级防火墙或操作系统的首次联网下载提示。

## Rebuilding and replacing libraries

The repository contains the Fortran, C and Python sources used for both solver executables. The common build script selects double precision for XFOIL, uses the headless graphics adapter and exercises the resulting binaries. Each platform builds a PyInstaller directory distribution from source. Versioned Python package records and license texts are included under the application's `licenses` folder. Build tools and package data are separate from user projects.

Qt, PySide6 and Shiboken are dynamically loaded. Use the matching upstream sources in `corresponding-source` and their build instructions to compile compatible modified shared libraries or Python bindings. Replace the corresponding libraries in a separate copy of `_internal` on Windows, or `Contents/Frameworks` on macOS, retaining plugin and framework layout. Alternatively, build compatible wheels, install them into the dedicated build environment and rerun `packaging/package.py`. No application check prohibits library replacement. On a Mac, sign your modified local copy and verify it before testing.

```sh
codesign --force --deep --sign - --timestamp=none dist/AeroCalculator.app
codesign --verify --deep --strict dist/AeroCalculator.app
```

`packaging/source.py` archives the checked-out Git commit and verifies each corresponding Qt source archive against `packaging/qt-sources.json`. Use a clean Git checkout to generate a new source distribution. The source tarball already contains this material for the released version.
