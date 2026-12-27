<!-- auto-mas:i18n
{
  "display_name_i18n": {
    "de_DE": "ModAVD-Adapter",
    "sv_SE": "ModAVD-adapter",
    "zh_TW": "ModAVD 模擬器適配",
    "zh_CN": "ModAVD 模拟器适配",
    "en": "ModAVD Adapter",
    "ja": "ModAVD エミュレーター"
  },
  "description_i18n": {
    "de_DE": "Verwaltet ModAVD-Geräte und -Komponenten.",
    "sv_SE": "Hantera ModAVD-enheter och -komponenter.",
    "zh_TW": "ModAVD 模擬器生命週期、設定及元件管理",
    "zh_CN": "ModAVD 模拟器生命周期、设置及组件管理",
    "en": "ModAVD device and component management",
    "ja": "ModAVD デバイス管理"
  },
  "tags_i18n": {
    "de_DE": ["Emulator"],
    "sv_SE": ["Emulator"],
    "zh_TW": ["模擬器"],
    "zh_CN": [
      "模拟器"
    ],
    "en": [
      "emulator"
    ],
    "ja": [
      "エミュレーター"
    ]
  }
}
-->

<h1 align="center">AUTO-MAS · ModAVD 模拟器适配</h1>

<p align="center">通过 ModAVD 官方命令行管理安卓模拟器实例和组件。</p>

<p align="center">
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-game-modavd/stargazers"><img alt="Stars" src="https://img.shields.io/github/stars/AUTO-MAS-Project/auto-mas-plugin-game-modavd?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-game-modavd/forks"><img alt="Forks" src="https://img.shields.io/github/forks/AUTO-MAS-Project/auto-mas-plugin-game-modavd?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-game-modavd/commits/main"><img alt="最近提交" src="https://img.shields.io/github/last-commit/AUTO-MAS-Project/auto-mas-plugin-game-modavd?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-game-modavd/graphs/contributors"><img alt="贡献人数" src="https://img.shields.io/github/contributors/AUTO-MAS-Project/auto-mas-plugin-game-modavd?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-game-modavd/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/AUTO-MAS-Project/auto-mas-plugin-game-modavd/ci.yml?style=flat-square"></a>
  <a href="https://pypi.org/project/auto-mas-mod-avd-adapter/"><img alt="PyPI" src="https://img.shields.io/pypi/v/auto-mas-mod-avd-adapter?style=flat-square"></a>
  <a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-game-modavd/blob/main/LICENSE"><img alt="许可证" src="https://img.shields.io/github/license/AUTO-MAS-Project/auto-mas-plugin-game-modavd?style=flat-square"></a>
</p>

<!-- maintainers:start -->
**主要负责人**　[@DLmaster361](https://github.com/DLmaster361)
<!-- maintainers:end -->

## 功能介绍

在「游戏管理」中选择 ModAVD 安装后，可以创建实例、调整内存和帧率，并检查或更新所需组件。已有实例保留原有引擎。

## 首次使用

1. 在插件中心启用 ModAVD 适配，在「游戏管理」中查找已有安装，或手动选择 ModAVD 安装目录。
2. 检查组件，选择已有实例或按下方要求新建一个实例。
3. 在托管设置中选择设备，确认启动的是目标实例。

需要支持协议 2、`start --launch`、`launch`、`--resolution`、`--timeout` 和指定更新源的 ModAVD。旧版命令行不再适配。

### 查找已有安装

Windows 上查找安装时，先检查指向安装目录的 `MODAVD_ROOT`，再检查各本地固定盘根下的
`ModAVD` 文件夹（例如 `D:\ModAVD`）。只识别同时有 `ModAVD.exe` 和 `tools\modavd.exe`
的整包目录，不会启动程序或要求已下载 Android 组件。解压在其他自定义位置且未设置
`MODAVD_ROOT` 时，请手动选择该目录。

### 新建实例

新建默认选 **Android 17（新引擎）**。ModAVD 0.53.x 及以前仍可选 **Android 14（经典）**；
从 ModAVD 0.54 起只新建 Android 17。旧设置选过 Android 14 的，请在插件的新建设置中明确改成 Android 17。
插件不会自动改这个设置，也不改变已有实例的引擎或日常操作。

Android 17 需要 ModAVD 0.52.0 或更新版本。创建前会检查 Android 17 Google Play 镜像、ADB 平台工具、
新引擎的自编标记及随整包的 KernelSU。若提示缺少镜像，可到 ModAVD 补全 Android 17 组件；
若随包文件缺失或校验失败，请更新或重新安装 ModAVD 整包。适配不会替用户自动下载，也不会改用另一引擎。
新引擎的内存、CPU 和帧率由管理器校验，插件不把数值改成固定档位；管理器报告了范围或可用帧率时，
新建设置会照实显示。旧版经典实例的新建档位不变。

切换到仅能新建 Android 17 的 ModAVD 版本前，请先确认适配插件已更新；旧插件不显式指定引擎。

## 问题反馈

遇到问题或有功能建议，请前往 [AUTO-MAS 主仓 Issues](https://github.com/AUTO-MAS-Project/AUTO-MAS/issues) 反馈。

## 参与贡献

先阅读[插件开发与调试](https://doc.auto-mas.top/developer/plugins/fundamentals/develop.html)。设备发现、绑定与控制见[游戏适配指南](https://doc.auto-mas.top/developer/plugins/game-adapters.html)。插件源码位于 [src](https://github.com/AUTO-MAS-Project/auto-mas-plugin-game-modavd/tree/main/src)，SDK 和第三方依赖见 [pyproject.toml](https://github.com/AUTO-MAS-Project/auto-mas-plugin-game-modavd/blob/main/pyproject.toml)。历次更新见[更新日志](https://github.com/AUTO-MAS-Project/auto-mas-plugin-game-modavd/blob/main/CHANGELOG.md)。

<details>
<summary>开发、测试与发布说明</summary>

### 发行与安装

发行包为 `auto-mas-mod-avd-adapter`，插件 ID 为 `mod_avd_adapter`。
适用于 Python 3.12，宿主 SDK 版本须与 [pyproject.toml](pyproject.toml) 中的 `auto-mas-core` 依赖一致。
通过插件市场安装时由宿主提供 core，独立安装时需要提供兼容的 SDK wheel。

在 [PyPI 项目设置](https://pypi.org/manage/project/auto-mas-mod-avd-adapter/settings/publishing/) 核对可信发布者。
项目名填 `auto-mas-mod-avd-adapter`，仓库所有者填 `AUTO-MAS-Project`，仓库名填 `auto-mas-plugin-game-modavd`，工作流文件名填 `publish.yml`，环境名填 `pypi`。

默认分支和 PR 按插件声明匹配主仓的 `sdk/v*` 标签，验证构建和安装。手动运行 `publish.yml` 进行双平台严格验收，不上传。发布时，在默认分支的提交上打与 `pyproject.toml` 版本一致的 `v` 标签并推送；GitHub Actions 通过 Trusted Publishing 上传分发包。

</details>

## 关于

### 特别鸣谢

- 感谢 ModAVD 开发者提供实例管理、引擎选择和组件检查接口。

### 贡献者

感谢以下贡献者对本项目做出的贡献

<a href="https://github.com/AUTO-MAS-Project/auto-mas-plugin-game-modavd/graphs/contributors">

  <img src="https://contrib.rocks/image?repo=AUTO-MAS-Project/auto-mas-plugin-game-modavd" />

</a>

### Star History

[![仓库 Star 趋势](https://api.star-history.com/chart?repos=AUTO-MAS-Project/auto-mas-plugin-game-modavd&type=date)](https://www.star-history.com/?repos=AUTO-MAS-Project/auto-mas-plugin-game-modavd&type=date)

### 官方社区

欢迎加入 AUTO-MAS 项目组官方社群！

- QQ 交流群：[957750551](https://qm.qq.com/q/bd9fISNoME)
- QQ 开发者交流群：[1094208135](https://qm.qq.com/q/MJYbfjwScM)
- Telegram：[@AUTO_MAS_top](https://t.me/AUTO_MAS_top)
