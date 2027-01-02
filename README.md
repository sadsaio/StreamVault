<div align="center">
<img src="docs/screenshots/brand-icon-256.png" width="112" alt="StreamVault brandmark">
<h1>星舷录播 · StreamVault</h1>
<p><strong>把每一场直播，稳稳留下来。</strong><br><em>Your broadcast, safely archived.</em></p>
<p>
<img alt="Version" src="https://img.shields.io/badge/version-1.1.7-FF5C35">
<img alt="Windows desktop" src="https://img.shields.io/badge/Windows-desktop%2010%20%7C%2011-182328">
<img alt="飞牛 fnOS ARM64 版，真机实跑验证" src="https://img.shields.io/badge/%E9%A3%9E%E7%89%9B%20fnOS-ARM64%E7%89%88%20%C2%B7%20%E7%9C%9F%E6%9C%BA%E5%AE%9E%E8%B7%91-1F8A68">
<img alt="Docker" src="https://img.shields.io/badge/Docker-amd64%20%7C%20arm64-1F8A68">
<img alt="License" src="https://img.shields.io/badge/license-MIT-1F8A68">
</p>
<p><a href="#zh">简体中文</a> · <a href="#en">English</a> · <a href="../../releases/latest">全部 Releases</a></p>
</div>

> [!IMPORTANT]
> **飞牛 fnOS 用户直接看这里：v1.1.7 同步发布 Windows 桌面版、amd64 / arm64 NAS 镜像与 x86_64 / ARM64 桌面入口，修复连接 OpenList 时出现 `TypeError: OpenListClient._failure() got an unexpected keyword argument 'transient'` 的 1.1.6 回归。** Windows 便携包已用内置 Python 实跑回归；ARM64 容器版与 1.1.7 ARM64 入口壳均在维护者自有真实 ARM64 飞牛上验收：容器健康运行，应用中心入口从 1.1.6 实际升级为 1.1.7 / running；它和 Windows 桌面版是同一产品的两种正式形态，无需翻到文末找 NAS 说明。
>
> **首次登录（全新安装）：用户名 `admin`，初始密码 `admin123`。** 初始口令固定公开，仅用于可信局域网内的第一次登录；请登录后立即在 **设置 → NAS 访问保护** 改成只有你知道的强密码（至少 12 个字符）。已有安装修改过的密码不会被重置。

## 先选你的版本 · Choose your edition

| 你的设备 | 版本形态 | 直接获取 |
| --- | --- | --- |
| **飞牛 fnOS ARM64** | **Docker 容器版 + 可选 1.1.7 品牌图标 fpk**。浏览器登录，7×24 无界面运行；支持开机自启与持久化数据、录像卷。ARM64 容器真机已验证；1.1.7 ARM64 入口壳已在自有真机应用中心从 1.1.6 实际升级成功、显示 1.1.7 / running。 | **[下载 ARM64 桌面图标 fpk（1.1.7 入口壳）](https://github.com/sadsaio/StreamVault/releases/download/v1.1.7/StreamVault_1.1.7_arm.fpk)** · [`compose.yaml`](compose.yaml) · **[飞牛部署指南](docs/NAS-FNOS.md)** |
| **飞牛 fnOS / 其他 Linux NAS，amd64 或 arm64** | 同一 Docker 镜像的原生 `linux/amd64` / `linux/arm64` 容器版，不依赖 Windows；x86_64 可选同号桌面图标 fpk（模拟器验证，非真机）。 | **[拉取 `ghcr.io/sadsaio/streamvault:nas-1.1.7`](https://github.com/sadsaio/StreamVault/pkgs/container/streamvault)** · **[x86_64 图标 fpk](https://github.com/sadsaio/StreamVault/releases/download/v1.1.7/StreamVault_1.1.7_x86.fpk)** · [`compose.yaml`](compose.yaml) · [部署指南](docs/NAS-FNOS.md) |
| **Windows 10 / 11 x64** | 原生桌面安装版或便携版，包含录制、压制、B 站投稿与 OpenList 云归档。 | **[Windows 安装包](https://github.com/sadsaio/StreamVault/releases/download/v1.1.7/StreamVault-Setup-1.1.7.exe)** · **[便携 ZIP](https://github.com/sadsaio/StreamVault/releases/download/v1.1.7/StreamVault-1.1.7.zip)** |

> **fnOS 三步启动：** ① 把 [`compose.yaml`](compose.yaml) 放到 NAS 的 `StreamVault` 目录并执行 `docker compose up -d`；② 浏览器打开 `http://NAS_IP:8765/`，首次登录用 **`admin` / `admin123`**（同一份明文记录在 `/data/auth/initial_admin_password.txt`）；③ ARM64 / x86_64 机型可在启动容器后安装上面的 **同号 fpk 桌面图标包**（ARM64 1.1.7 已在真机应用中心升级验证；x86_64 仅模拟器验证）。fpk 是未签名的桌面入口壳，只负责应用注册、图标与打开 URL；实际后端、启停、升级、数据和录像的持久化仍由 Docker 容器负责。[完整部署、登录与安全说明 →](docs/NAS-FNOS.md)

---

<a id="zh"></a>

## 星舷录播 · 中文

**星舷录播（StreamVault）** 是一套本地优先的直播录制与创作工作台，同时提供 **Windows 原生桌面版**与 **飞牛 fnOS / Linux NAS 容器版**。它把直播源监控、自动录制与分片、录像管理、FFmpeg 压制、弹幕与字幕处理、B 站投稿和可选云归档放进同一个产品：Windows 上在一个桌面窗口内完成，飞牛上则通过浏览器登录 7×24 运行。两个版本共用业务 API 与数据模型，但运行形态不同，按上表选择即可。


> **飞牛 fnOS / Linux NAS 容器版（v1.1.7）**：无界面运行、浏览器登录，内置 Python 3.13、FFmpeg、中文字体与直播提取器，提供 `linux/amd64` 与 `linux/arm64` 镜像 `ghcr.io/sadsaio/streamvault:nas-1.1.7`。在 fnOS 中下载 [`compose.yaml`](compose.yaml) 后执行 `docker compose up -d`，全新安装的首次登录用户名固定为 `admin`、初始密码固定为 `admin123`，同时记录在容器的 `/data/auth/initial_admin_password.txt`；登录后请立即改为自己的强密码。完整步骤、反向代理、数据迁移与功能边界见 **[飞牛 NAS 部署指南](docs/NAS-FNOS.md)**。启动容器后，ARM64 飞牛可选 [ARM64 桌面包 fpk（1.1.7 入口壳，真机应用中心实测升级）](https://github.com/sadsaio/StreamVault/releases/download/v1.1.7/StreamVault_1.1.7_arm.fpk)，x86_64 飞牛可选 [x86_64 桌面包 fpk（1.1.7，模拟器验证）](https://github.com/sadsaio/StreamVault/releases/download/v1.1.7/StreamVault_1.1.7_x86.fpk) 获得应用图标；它们只是未签名的桌面入口，不承载业务后端，启停/升级仍由 Docker 管理。`StreamVault_1.1.7_arm.fpk` 的 SHA-256 为 `ea35b05df5654daa73977bdec670ef4843fa3621d2df2001a829514ace899f65`；它在应用中心显示 1.1.7 是入口元数据已更新，不等于把后端打进 fpk，实际录制服务仍是前述已核验 digest 的最终 1.1.7 容器。Windows 桌面安装包与本文其余性能数据仍对应桌面版。

设计语言是 **Signal Ember · 暖纸、墨色、信号橙与纯直角**。暖纸色画布承载象牙白工作面，深墨色负责导航与主控区，朱橙色只强调正在发生的事。无需云端账户即可使用本地功能；所有前端资源、字体与图标离线可用。

![星舷录播 v1.1.7 工作台概览](docs/screenshots/dashboard.png)

### v1.1.7 发布重点

- **修复 OpenList 连接被错误类型掩盖的问题**：网页提交 OpenList 时若地址不可达或超时，后端在构造可读错误时误把 `transient` 传给不接受该参数的 `OpenListClient._failure()`，最终显示 `TypeError: OpenListClient._failure() got an unexpected keyword argument 'transient'`。现在该辅助函数显式接收并保留 `transient`、`auth` 等语义：连接拒绝会得到“无法连接 OpenList：ConnectionError”，超时会得到“连接 OpenList 超时，请检查 NAS 与端口”，由界面正常显示并供上层判断是否可重试。这不是 OpenList 密码或网盘权限故障；NAS 版请把 OpenList 地址写成 NAS 实际局域网地址（例如 `http://NAS_IP:5244`），而不是服务自己的 `127.0.0.1`。
- **新增 3 项回归**：分别覆盖连接失败包装为可重试 `OpenListError`（保留原异常链）、超时包装，以及上传连接中断时的专门提示。全部业务测试与 Windows 解压后的内置 Python 实跑均通过。
- **双端统一版本**：Windows 安装包、便携版与 `linux/amd64` / `linux/arm64` 容器镜像统一为 `1.1.7`；`/api/version`、`/api/health`、页面版本角标、镜像标签与 fnOS 入口元数据同步更新。
- **延续稳定内核**：完整保留 v1.1.6 的 B 站扫码轮询修复、悬浮脱敏反馈、v1.1.5 品牌图标与录制/转码/投稿/OpenList 云归档能力；NAS 镜像仍内置 Python 3.13、FFmpeg、中文字体与直播提取器。
> [!NOTE]
> 安装器由官方 Inno Setup 编译，但当前产物**没有商业 Authenticode 代码签名**。分发时 Windows SmartScreen 可能提示「未知发布者」。请以 Release 中的 SHA-256 校验下载完整性；这与软件功能无关。

### 下载与校验

安装版、绿色便携版、校验文件和发布说明统一放在 [GitHub Releases](../../releases/latest)。

| 选择 | 文件 | 适合谁 | 运行时 |
| --- | --- | --- | --- |
| **推荐 · Windows 安装包** | `StreamVault-Setup-1.1.7.exe` | 大多数用户；需要桌面／开始菜单入口 | 自带 Python 3.13.5、应用依赖与 FFmpeg，无需另装 Python |
| **绿色便携版** | `StreamVault-1.1.7.zip` | 不想安装、希望解压即用或自行检查内容 | 自带 Python 3.13.5、`vendor/`、FFmpeg 等运行依赖，无需另装 Python |

每次发布的安装程序与便携包均附带独立的 `.sha256` 校验文件，并与 Release 发布说明及校验清单一致。分发前请以对应版本的官方 Release 附件为准。

PowerShell 校验示例：

```powershell
Get-FileHash .\StreamVault-Setup-1.1.7.exe -Algorithm SHA256
# 或使用随 Release 提供的 .sha256 侧车文件
```

### 一分钟上手

**使用安装包**

1. 从 Releases 下载 `StreamVault-Setup-1.1.7.exe` 并核对 SHA-256。
2. 运行安装程序，选择安装目录并完成安装；可从开始菜单或桌面快捷方式启动「星舷录播」。
3. 首次打开后在「直播监控」粘贴直播间地址或直链，选择本机可写保存目录，然后添加监控。
4. 需要云备份时进入「云归档」，输入自己的 OpenList 地址、管理员用户名与密码，选择存储后连接。无需手工复制 token。

**使用绿色版或源码目录**（需要 Python 3.13 x64）

```powershell
python run.py                         # 桌面原生窗口；WebView2 不可用时回退默认浏览器
python run.py --browser               # 后端 + 默认浏览器
python run.py --headless --port 8765  # 只启动仅本机可访问的 HTTP 服务
python run.py --diagnose              # 打印版本、数据目录、数据库和 FFmpeg 定位
python run.py --version               # 打印版本号
```

Windows 下也可双击 `start.bat`。发布 ZIP 自带 `vendor/`，解压后即可使用；从 GitHub 克隆的源码树不提交这套大型二进制依赖，开发构建方式见下方「开发与构建」。

### 核心能力

```text
直播源 / 直链 ──► 取流与探测 ──► FFmpeg 封装、自动分片 ──► 本地录像库
                                                         ├──► 压制 / 水印 / 弹幕与 ASS 字幕
                                                         ├──► 可选投稿到 B 站
                                                         └──► OpenList 归档队列 ──► 你的云端存储
```

| 模块 | 能做什么 |
| --- | --- |
| **任务与监控** | 添加、编辑、删除直播任务；定时探测开播并暂停／恢复；展示主播、平台、房间、录制状态、分段和累计大小；支持录制时段、并发数、轮询周期、磁盘余量与自动分片阈值。 |
| **录制引擎** | 每任务独立录制句柄；直播可用时写入 TS、MKV、FLV 等容器；按时间或大小切片，检测断流并重连；区分录制中、收尾、就绪、失败、暂停等状态与原因。 |
| **媒体库** | 按状态筛选、搜索、封面与录像列表；浏览器内预览媒体；下载优先交付压制成品；查看时长、大小、来源和收尾原因；支持重新压制、清理与回收站式删除流程。 |
| **压制与合成** | 调用 FFmpeg 提供 H.264／H.265／VP9、CRF、预设、分辨率、码率、帧率等参数；支持水印、时间戳、ASS 弹幕烧录与 ASS 随录生成。H.264 + AAC 已做真实转码和解码验证。 |
| **弹幕与字幕** | 采集 B 站公开弹幕历史为 JSONL；支持关键词、Emoji、短消息、重复字符、冷却与同秒速率过滤；生成带描边、透明度和分区避让的 ASS。 |
| **B 站投稿** | 提供扫码登录状态／二维码接口及投稿队列；优先调用用户配置的 `biliup`。缺少工具、登录失效或上传失败时保留任务并记录明确错误，可重试或移除。 |
| **OpenList 云归档** | 内置 OpenList HTTP 客户端。管理员密码登录后自动获取并续期 token；凭据使用 Windows DPAPI 绑定当前用户保存。支持连接与挂载检查、云目录浏览和复制直链、自定义根目录与路径模板、新录像自动归档、可选 ASS 随传、手动归档、队列暂停／继续／重试。断开或移除队列记录不会删除云端文件或本地录像。 |
| **通知** | 提供钉钉机器人与 Telegram Bot 配置和管理接口，用于录制开始、结束或异常事件；未做真实外部账号送达验证。 |
| **本地工程** | SQLite 持久化任务、录像、投稿与日志；JSON 配置采用白名单、类型和范围收敛并原子写入；HTTP 仅监听 `127.0.0.1`；发布包附第三方许可清单。 |

### 云归档：一次登录，自动续期

进入「云归档」填写 OpenList 服务根地址、管理员用户名、管理员密码，选择后台挂载的存储名（例如 `baidu`），保存并连接即可。OpenList 地址填写带 `http(s)://` 的服务根地址，不要带 `/@manage` 管理页片段。

- **不复制手工 token**：登录 token 由本机后端向用户指定的 OpenList 获取，只在进程内存中缓存；过期或接口返回未授权时自动重新登录或刷新重试。
- **密码不回显、不入日志、不进浏览器存储**：管理员凭据以 Windows DPAPI 密文保存在当前用户的本机数据目录，只有同一 Windows 用户能解密。
- **归档偏好**：可选择远端根目录、按日期或来源组织路径的模板、自动归档新录像、同步上传 ASS 字幕、暂停或恢复队列。
- **失败可恢复**：暂时断网或权限失效时保留队列与错误原因，可重试或删除队列记录，不影响本地录像。

完整使用说明、边界与实测记录见 [云归档指南](docs/CLOUD-ARCHIVE.md)。
### 数据、隐私与安全

- **默认数据目录**：绿色版位于程序旁的 `runtime/`，包含 `config.json`、`streamvault.db`、`logs/`、`cache/`、`auth/`；可用环境变量 `STREAMVAULT_HOME` 指向其他可写目录。安装版写入所选安装目录内对应位置。
- **默认录像目录**：程序旁的 `recordings/`，可在「设置 → 录制引擎」更改；首次启动自动创建所需目录。
- **云归档凭据**：`runtime/openlist_secret.dat` 是 Windows DPAPI 密文，绑定保存它的当前 Windows 用户。它不随公开源码或 Release 包分发，也不要复制给他人。配置中只有服务地址、用户名、存储名和归档偏好，没有管理员密码或 token。
- **本地优先**：HTTP 服务仅绑定 `127.0.0.1`，默认不向局域网或公网提供监听。录制引擎和上传器只会访问你配置的直播源、通知服务、OpenList 和投稿目标。
- **不要公开运行数据**：配置可能含平台 Cookie、通知令牌或服务地址；日志可能记录本地路径或请求上下文。提交 Issue 前请脱敏，永远不要上传 `runtime/`、`recordings/`、`work/` 或 `dist/` 中的个人实例数据。

### 问题反馈

登录后右下角有悬浮的「反馈」按钮。点开后不用写长描述：可点选问题环节、补充一句可选说明；应用会在本机整理版本、系统、FFmpeg／提取器状态和最近错误现场（含异常类型、8 位错误编号与堆栈），并可预览报告。支持「仅复制」「保存诊断包」或「复制并去 GitHub」打开预填的新 Issue；**不会自动上传**。报告会尝试脱敏链接、常见凭据字段、本地路径、内网地址、邮箱与手机号，不会打包配置、Cookie、认证数据、数据库或录像；自动脱敏可能有遗漏，GitHub Issue 公开可见，提交前请检查预览并删改不想公开的内容。完整日志建议走私密渠道。

### 验证范围与边界（如实说明）

**已完成的真实动态验证**

- v1.1.5 发布时在隔离目录真实运行 Windows 安装器，不依赖系统 Python，使用包内 `pythonw.exe` 启动到原生 WebView2 窗口；验证 `/api/version` 返回 `1.1.5`、`GET /favicon.ico` 返回有效 ICO、Win32 `WM_GETICON` 取得新窗口图标、开始菜单快捷方式指向包内解释器，并验证正常卸载。
- 纯随包依赖、`python -S tests\test_core.py` 离线核心回归、真实 Edge 渲染六视图、创建本地直播监控任务、真实 FFmpeg 直播封装录制、按 10 秒自动分片、暂停收尾、播放与下载原始片段、后台压制为 H.264/AAC MP4 并优先下载成品、ASS 生成与真实弹幕烧录、水印和时间戳位置、投稿失败／重试队列降级、重启后配置／任务／录像／暂停状态保持。
- 云归档连接用户自己的 OpenList v4.2.9，实际登录取得 token 并浏览云目录、保存 DPAPI 凭据；通过界面断开后再次只用管理员用户名和密码建立新连接，刷新页面仍保持连接；后台对真实录像片段完成过上传，并验证连接／挂载状态、归档偏好保存、自动归档与队列操作。测试上传对象随后已从远端删除，队列历史已清理，本地录像保留。

**尚未覆盖的边界**

- 没有真实 B 站账号／投稿凭证，因此 B 站扫码登录和真正上传的端到端链路未做实网验证；`biliup` 是可选外部工具，需用户自行安装并登录。
- 第三方直播平台的公网开播探测与 CDN 兼容性未逐家长期实网测试；通用流能力依赖上游 `streamget`、`yt-dlp` 的持续适配。
- 钉钉机器人与 Telegram Bot 未做真实账号送达；OpenList 的长时间挂机、不同网盘供应商差异和各版本兼容性未穷尽。登录失效自动重登或 401 后重试路径已有代码与本地模拟验证。
- 最终安装器未做商业代码签名；不同 Windows 版本的 SmartScreen、杀毒软件或企业策略可能影响安装体验。软件自身 CPU／内存占用取决于任务数、录制码率、转码参数和机器，并非承诺对任意环境都降低固定倍数。
- 请只录制、下载、投稿和归档你有权保存的内容，并遵守目标平台条款与当地法律。本项目不绕过付费限制、访问控制或平台权限。

功能验证矩阵与复现方法见 [验证记录](docs/VERIFICATION.md)。最新 v1.1.7 的 OpenList 错误包装修复、回归与 Windows/NAS/入口壳同步发布记录见 [v1.1.7 发布说明](docs/RELEASE-1.1.7.md) 与 [v1.1.7 发布记录](docs/release-records/v1.1.7.json)，最终 SHA-256 以 Release 的 `.sha256` 侧车文件为准。v1.1.6 的扫码轮询修复、反馈功能与同步发布见 [v1.1.6 发布说明](docs/RELEASE-1.1.6.md) 与 [v1.1.6 发布记录](docs/release-records/v1.1.6.json)；v1.1.5 图标、安装器、运行时与哈希见 [v1.1.5 发布说明](docs/RELEASE-1.1.5.md)。

### 性能与界面工程

前端采用内容签名增量渲染：有活动时每秒更新，空闲时自适应退避到最长 30 秒；窗口隐藏时暂停界面轮询与日志拉取，从而减少空闲 CPU 与内存压力。在开发机历史空闲测量中，CPU 时间约为优化前的 1/10–1/20，常驻内存（RSS）约下降 7–9%；这不是跨设备保证，也不宣称「占用缩小 100 倍」。v1.1.5 仍坚持纯色、细边线、无装饰性阴影和统一直角，同时压缩了标题、卡片、表格和操作区的纵向密度。

### 项目结构

```text
run.py / start.bat          统一入口；安装版优先使用自带 python\python.exe
streamvault/                核心源码
  engine.py                 监控调度、录制、自动分片与状态机
  platforms.py              平台解析与取流
  postprocess.py            FFmpeg 压制、水印、字幕与时间戳
  danmaku.py                弹幕采集、过滤与 ASS 生成
  uploader.py               B 站扫码会话与投稿队列
  openlist.py               OpenList 登录、令牌续期、文件 API、DPAPI 凭据
  cloud_archive.py          云归档状态、路径模板、队列、重试与事件接线
  storage.py / config.py    SQLite、日志、配置校验与原子写入
  feedback.py               本地脱敏反馈报告（环境摘要、错误现场、GitHub 预填）
  api.py / app.py           HTTP API、ASGI 组合、原生窗口与启动
web/                        无构建步骤的自研 SPA
  index.html / assets/      app.js、cloud.js、flat-ui.css、cloud.css、品牌 SVG
docs/                       发布说明、验证、云归档、界面验收与第三方许可
tests/test_core.py          离线核心单元回归
tests/test_feedback.py      反馈脱敏、错误现场与路由回归
vendor/                     Release 包随附的第三方运行时、FFmpeg 与元数据（不提交进 Git）
THIRD_PARTY_NOTICES.md      第三方组件归属与再分发提示
requirements.txt            重建开发环境时的直接 Python 依赖
```

源码仓库不提交 `vendor/`、`runtime/`、`recordings/`、`work/`、`dist/`：前三类体积大或含本机数据，最后一类是可再生成的发布产物。官方 Release 的安装器与便携 ZIP 已包含运行所需的第三方二进制及许可。

### 开发与自定义

后端是 Python 3.13 + Starlette／Uvicorn，桌面壳为 pywebview + WebView2。Python 3.13 x64 开发环境可执行：

```powershell
python -m pip install -r requirements.txt
python run.py --headless --port 8765  # 或直接 python run.py 启动桌面窗口
```

录制取流还需要 `streamget`、`yt-dlp`，FFmpeg 由 `imageio-ffmpeg` 或系统 PATH 提供；Windows 离线使用建议直接以 Release ZIP 的 `vendor/` 为基线。其它 Python ABI 或非 Windows 平台需自行安装对应平台的编译扩展，不应沿用 Release 中 Windows／CPython 3.13 的二进制。前端无需打包器，修改 `web/assets/` 下脚本或样式后刷新即可。安装器构建使用 Inno Setup 6.7.4 与 CPython 3.13.5 embeddable；这些构建输入和中间脚本属于发布流水线，不随源码仓库分发。

### 许可与致谢

- **项目源代码**：MIT，详见 [LICENSE](LICENSE)。
- **第三方组件**：归属各自作者，详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。`vendor/` 随包 FFmpeg 为启用 GPL/version3 构件的二进制，再分发请遵守对应许可；Lucide Icons 为 ISC；pythonnet 为 MIT。
- **品牌与界面**：星弦信号品牌标记为本项目原创；界面线性图标来自 Lucide，许可文本随包保存于 `docs/third-party/`。

若这个项目对你有帮助，欢迎在 GitHub 提交 Issue、改进文档或分享自己的使用场景。请勿在公开 Issue 中粘贴 Cookie、密码、token、内网地址或未脱敏录像。

---

<a id="en"></a>

## StreamVault · English

**Windows or NAS — both are supported.** The [edition selector above](#先选你的版本--choose-your-edition) links directly to the Windows installer, the `linux/amd64` / `linux/arm64` NAS image, `compose.yaml`, the [fnOS deployment guide](docs/NAS-FNOS.md), and the optional fnOS desktop launcher fpk. The fnOS ARM64 container edition has been exercised on a real ARM64 device, not merely planned. On the maintainer's own ARM64 fnOS, the rebuilt v1.1.7 ARM64 entry-point fpk was installed as a real app-center update from the 1.1.6 entry shell and reports version 1.1.7 / running. The v1.1.7 x86_64 launcher fpk has only been exercised in a local Linux-compatible simulator, not on a real x86 fnOS machine.

> **fnOS / Linux NAS container edition (v1.1.7).** Run headless and sign in from a browser. The image bundles Python 3.13, FFmpeg, CJK fonts, and live-stream extractors, and is published for `linux/amd64` and `linux/arm64` as `ghcr.io/sadsaio/streamvault:nas-1.1.7`. Download [`compose.yaml`](compose.yaml), run `docker compose up -d`, and sign in with the fixed bootstrap credentials **username `admin`, password `admin123`** (a fresh install also records them in `/data/auth/initial_admin_password.txt`). Change the initial password to your own strong password immediately after signing in. See the **[fnOS deployment guide](docs/NAS-FNOS.md)** (Simplified Chinese) for HTTPS/cookie settings, persistent volumes, migration, and exact feature boundaries. After starting the container, ARM64 users can optionally install the [ARM64 desktop launcher fpk (1.1.7; real-device app-center update verified)](https://github.com/sadsaio/StreamVault/releases/download/v1.1.7/StreamVault_1.1.7_arm.fpk) and x86_64 users can install the [x86_64 desktop launcher fpk (1.1.7, simulator-verified only)](https://github.com/sadsaio/StreamVault/releases/download/v1.1.7/StreamVault_1.1.7_x86.fpk) to add an app icon. Both are unsigned launchers only and carry no application backend; Docker still owns the real service, data, start/stop, and upgrades. The ARM64 package's manifest reports 1.1.7, so fnOS App Center reports 1.1.7 for the entry; this does not mean the backend is inside the fpk. The Windows installer and desktop performance notes below are unchanged.

**StreamVault** is a local-first live-stream recording and creative workbench available in **two first-class editions: a native Windows desktop application and an ARM64-verified fnOS / Linux NAS container edition**. It brings stream monitoring, automatic recording and segmentation, media management, FFmpeg processing, danmaku and subtitle workflows, Bilibili uploads, and optional cloud archiving into one product. On Windows the core workflow stays in a desktop window; on fnOS you sign in from a browser and let the service run headlessly around the clock. Both editions share the business API and data model while using platform-appropriate runtime and secure credential storage.

The visual language is **Signal Ember**: warm paper, deep ink, signal orange, and deliberately square corners. A warm-paper canvas carries ivory working surfaces; ink anchors navigation and primary controls; signal orange is reserved for what is happening now. Local features work without a cloud account, and all front-end assets, fonts, and icons are available offline. Detailed annexes under [`docs/`](docs/) are currently written in Simplified Chinese; this README is fully bilingual.

![StreamVault v1.1.7 workbench overview](docs/screenshots/dashboard.png)

### What is new in v1.1.7

- **OpenList connection errors are no longer masked by a TypeError.** When the configured OpenList address was unreachable or timed out, building the readable error passed `transient` to `OpenListClient._failure()`, which did not accept it; the page showed `TypeError: OpenListClient._failure() got an unexpected keyword argument 'transient'`. The helper now accepts and preserves `transient`, `auth`, and related semantics. Connection refusal is reported as “无法连接 OpenList：ConnectionError”, and timeouts as “连接 OpenList 超时，请检查 NAS 与端口”, so the UI can display the real cause and retryability. This was not an OpenList password or cloud-drive permission failure; on NAS use the NAS LAN address (for example `http://NAS_IP:5244`), not the service's own `127.0.0.1`.
- **Three regressions added.** They cover wrapping a connection failure as a transient `OpenListError` with its original exception chained, wrapping timeouts, and the dedicated upload-interruption message. The full business suite and tests executed with the bundled Python from the extracted Windows portable archive pass.
- **One version across both editions.** The Windows installer, portable archive, and `linux/amd64` / `linux/arm64` images are all `1.1.7`; `/api/version`, `/api/health`, the in-page version label, image tags, and fnOS launcher metadata agree.
- **A stable core.** The v1.1.6 Bilibili QR polling fix and redacted floating feedback report, plus the v1.1.5 brand icons and recording, transcoding, publishing, and OpenList archive features, remain intact. The NAS image still bundles Python 3.13, FFmpeg, CJK fonts, and live-stream extractors.
> [!NOTE]
> The installer is compiled with the official Inno Setup compiler, but this build is **not commercially Authenticode-signed**. Windows SmartScreen may warn about an unknown publisher when you distribute it. Use the SHA-256 values in the Release to verify integrity; code signing is separate from application functionality.

### Download and verify

Installers, portable archives, checksums, and release notes live in [GitHub Releases](../../releases/latest).

| Option | File | Intended for | Runtime |
| --- | --- | --- | --- |
| **Recommended · Windows installer** | `StreamVault-Setup-1.1.7.exe` | Most users who want desktop and Start menu shortcuts | Includes Python 3.13.5, application dependencies, and FFmpeg; no separate Python installation is needed |
| **Portable archive** | `StreamVault-1.1.7.zip` | Users who prefer no installation or want to inspect the files | Includes Python 3.13.5, `vendor/`, FFmpeg, and other runtime dependencies; no separate Python installation is needed |

Each release publishes separate `.sha256` sidecar files for the installer and portable archive, together with the checksums in the release notes. Always compare a download against the official assets for that exact version.

Verify it in PowerShell:

```powershell
Get-FileHash .\StreamVault-Setup-1.1.7.exe -Algorithm SHA256
# Or compare against the .sha256 sidecar shipped with the Release.
```

### Quick start

**Using the installer**

1. Download `StreamVault-Setup-1.1.7.exe` from Releases and verify its SHA-256.
2. Run the installer, choose an installation directory, and finish setup. Launch **StreamVault** from the Start menu or desktop shortcut.
3. On first launch, open **直播监控 / Stream Monitoring**, paste a livestream URL or direct media URL, choose a writable local folder, and add the monitor.
4. For cloud backups, open **云归档 / Cloud Archive**, enter your OpenList base URL, administrator username, and password, then choose a storage mount and connect. There is no token to copy by hand.

**Using the portable archive or a source checkout** (Python 3.13 x64 required)

```powershell
python run.py                         # Native desktop window; falls back to the default browser if WebView2 is unavailable
python run.py --browser               # Backend plus the default browser
python run.py --headless --port 8765  # Local HTTP service only, bound to loopback
python run.py --diagnose              # Print version, data directories, database, and FFmpeg resolution
python run.py --version               # Print the version
```

On Windows you can also double-click `start.bat`. Release ZIPs include `vendor/` and work after extraction. The GitHub source tree omits these large third-party binaries; see [Development and customization](#development-and-customization) below.

### What it does

```text
Live source / direct URL ──► stream resolution ──► FFmpeg muxing and segmentation ──► local library
                                                                                    ├──► transcoding / watermark / danmaku and ASS subtitles
                                                                                    ├──► optional Bilibili publishing
                                                                                    └──► OpenList archive queue ──► your cloud storage
```

| Module | Capabilities |
| --- | --- |
| **Tasks and monitoring** | Add, edit, and remove live monitors; poll for broadcasts and pause or resume them. Shows streamer, platform, room, recording state, segments, and accumulated size. Supports recording windows, concurrency, polling interval, free-space reserve, and automatic segment thresholds. |
| **Recording engine** | Independent recording handles per task. Writes TS, MKV, FLV, and other containers when the stream is available; splits by time or size, detects interrupted streams, and reconnects. Distinguishes recording, finalizing, ready, failed, and paused states with reasons. |
| **Media library** | Filter and search by state; browse cover art and recordings; preview media in the browser. Downloads prefer the finished transcoded version. Shows duration, size, source, and finalization reason, with re-transcode, cleanup, and recycle-bin-oriented deletion flows. |
| **Processing and composition** | Drives FFmpeg with H.264, H.265, or VP9, CRF, presets, resolution, bitrate, and frame-rate settings. Supports watermarks, timestamps, ASS danmaku burn-in, and accompanying ASS generation. H.264 + AAC output has been transcoded and decoded in real tests. |
| **Danmaku and subtitles** | Captures public Bilibili danmaku history into JSONL. Filters cover keywords, Emoji, short messages, repeated characters, cooldowns, and per-second rate limits. Generates styled ASS with outlines, opacity, and lane collision avoidance. |
| **Bilibili publishing** | Provides QR login status and QR-code endpoints plus a publishing queue. Uses a user-configured `biliup` executable when available. Missing tools, expired login, and upload failures retain the job with a clear error so it can be retried or removed. |
| **OpenList cloud archive** | Built-in OpenList HTTP client. Logs in with the administrator password to obtain and renew tokens automatically, and protects saved credentials with Windows DPAPI scoped to the current user. Checks connection and storage mount, browses cloud folders, copies direct links, configures root and path templates, archives new recordings automatically, optionally uploads ASS files, and supports manual archive, pause, resume, and retry. Disconnecting or removing queue history deletes neither remote files nor local recordings. |
| **Notifications** | Configuration and management APIs for DingTalk robots and Telegram bots for recording start, finish, and error events. Delivery to real external accounts has not been verified. |
| **Local engineering** | SQLite persistence for tasks, recordings, publishing jobs, and logs; allow-listed, typed, range-checked JSON configuration with atomic writes; HTTP bound only to `127.0.0.1`; third-party notices included with release packages. |

### Cloud archiving: sign in once, renew automatically

Open **云归档 / Cloud Archive**, provide the OpenList service root, administrator username and password, and the storage mount name configured in OpenList (for example, `baidu`), then save and connect. Use the base URL including `http(s)://`; do not append the `/@manage` administration path.

- **No manual tokens.** The local backend obtains the login token from the OpenList instance you configure and keeps it in process memory only. On expiration or an unauthorized response it can log in again or refresh and retry automatically.
- **Passwords are not echoed, logged, or put in browser storage.** Administrator credentials are saved as Windows DPAPI ciphertext in the current user's local data directory and can only be decrypted by the same Windows user.
- **Archive preferences.** Configure a remote root, path templates by date or source, automatic archiving for new recordings, optional ASS upload, and a pausable queue.
- **Recoverable failures.** A temporary network or authorization failure keeps the job and its error reason for retry or removal without affecting local recordings.

See the [Cloud Archive guide](docs/CLOUD-ARCHIVE.md) for the complete workflow, boundaries, and measurements.
### Data, privacy, and security

- **Default data directory.** Portable builds use `runtime/` next to the program for `config.json`, `streamvault.db`, `logs/`, `cache/`, and `auth/`. Set `STREAMVAULT_HOME` to use another writable directory. Installed builds place it under the selected installation directory.
- **Default recording directory.** `recordings/` next to the program, configurable under Settings → Recording Engine. Required directories are created on first launch.
- **Cloud archive credentials.** `runtime/openlist_secret.dat` is Windows DPAPI ciphertext bound to the Windows user who saved it. It is never shipped in public source or Release archives, and should not be copied to another person. Configuration stores only service URL, username, storage name, and archive preferences, never the administrator password or token.
- **Local-first networking.** The HTTP service binds to `127.0.0.1` only and is not exposed to the LAN or Internet by default. The recording engine and uploader contact only the stream sources, notification endpoints, OpenList instance, and publishing destinations you configure.
- **Do not publish live instance data.** Configuration can contain platform cookies, notification tokens, or service addresses; logs can contain local paths or request context. Sanitize before opening an issue, and never upload `runtime/`, `recordings/`, `work/`, or personal `dist/` contents.

### Feedback

After signing in, use the floating **反馈 / Feedback** button at the bottom-right. The dialog lets you optionally pick an area and add a short note; StreamVault then prepares a previewable local report containing version, OS, FFmpeg/extractor status, and the recent error context (error type, short error ID, and traceback when available). You can copy it, save the diagnostic text file, or open a prefilled GitHub issue. **Nothing is uploaded automatically.** The report attempts to redact URLs, common credential fields, local paths, private IPs, emails, and phone numbers, and never bundles config, cookies, authentication data, the database, or recordings. Review the preview before submitting because redaction can miss something and GitHub issues are public; share full logs privately.

### Verified scope and limits

**Dynamically verified on real components**

- For v1.1.5, the Windows installer was actually run in an isolated directory. Without relying on system Python, the bundled `pythonw.exe` opened a native WebView2 window. Verified `/api/version` returns `1.1.5`, `GET /favicon.ico` returns a valid ICO, Win32 `WM_GETICON` returns the new window icons, Start menu shortcuts point to the bundled interpreter, and the configured uninstaller completes.
- Pure bundled-dependency startup, offline core regressions with `python -S tests\test_core.py`, real Edge rendering of six views, creation of a local live monitor, actual FFmpeg live mux recording, automatic ten-second segmentation, pause and finalization, playback and original-segment download, background H.264/AAC MP4 transcode with download preferring the finished file, ASS generation and real danmaku burn-in, watermark and timestamp placement, failed publishing and retry-queue degradation, and persistence of configuration, tasks, recordings, and paused state across restart.
- Cloud Archive connected to the user's own OpenList v4.2.9: real login and token acquisition, cloud directory browsing, DPAPI credential persistence, disconnecting through the UI and reconnecting using only the administrator username and password, and a page refresh retaining the connection. The background queue uploaded a real recorded segment. Connection/mount state, saved archive preferences, auto-archive behavior, and queue operations were exercised. The test upload was removed from the remote storage afterwards, queue history was cleaned, and the local recording was retained.

**Not yet covered**

- No real Bilibili account or publishing credentials were used, so QR login and the full real-world upload path are not end-to-end verified. `biliup` is an optional external tool you must install and authenticate yourself.
- Public live detection and CDN compatibility were not long-tested against every third-party platform. Generic stream support relies on continued upstream adaptation by `streamget` and `yt-dlp`.
- DingTalk and Telegram notifications were not delivered to real accounts. Long-running OpenList sessions and every storage provider or version are not exhaustively covered. Automatic re-login on expiry or 401 retry exists in code and local simulations.
- The final installer has no commercial code signature. SmartScreen, antivirus products, or enterprise policy may affect installation on different Windows systems. CPU and memory usage depend on task count, stream bitrates, transcode settings, and hardware; no fixed reduction is promised for every machine.
- Record, download, publish, or archive only content you have the right to save, and follow the target platform's terms and applicable law. This project does not bypass payment restrictions, access controls, or platform permissions.

The feature verification matrix and reproduction notes are in the [verification record](docs/VERIFICATION.md). The latest v1.1.7 OpenList error-wrapping fix, its regressions, and the synchronized Windows/NAS/launcher release are recorded in the [v1.1.7 release notes](docs/RELEASE-1.1.7.md) and [v1.1.7 release record](docs/release-records/v1.1.7.json); the authoritative SHA-256 values are the `.sha256` sidecars attached to the Release. The v1.1.6 QR polling fix, feedback feature, and rebuild are documented in the [v1.1.6 release notes](docs/RELEASE-1.1.6.md) and [v1.1.6 record](docs/release-records/v1.1.6.json). Icon, installer, runtime, and hash details for v1.1.5 remain in the [v1.1.5 release notes](docs/RELEASE-1.1.5.md).

### Performance and interface engineering

The front end uses content-signature incremental rendering: it updates at one-second intervals while activity exists, backs off adaptively to at most 30 seconds when idle, and pauses UI polling and log retrieval while the window is hidden. In historical idle measurements on the development machine, CPU time fell to roughly 1/10–1/20 of the earlier front end and resident memory (RSS) dropped by about 7–9%. Those figures are not a cross-device guarantee, and this project does not claim a “100× reduction.” The v1.1.5 visual language remains flat color, hairline dividers, no decorative shadows, and uniform square corners, with denser vertical rhythm in headings, cards, tables, and control areas.

### Project layout

```text
run.py / start.bat          Shared entry points; installed builds prefer bundled python\python.exe
streamvault/                Core source
  engine.py                 Monitor scheduling, recording, segmentation, state machine
  platforms.py              Platform parsing and stream resolution
  postprocess.py            FFmpeg processing, watermark, subtitles, timestamps
  danmaku.py                Danmaku capture, filters, ASS generation
  uploader.py               Bilibili QR session and publishing queue
  openlist.py               OpenList login, token renewal, file API, DPAPI credentials
  cloud_archive.py          Archive state, path templates, queue, retry, event wiring
  storage.py / config.py    SQLite, logs, validated configuration, atomic writes
  feedback.py               Local redacted feedback report (environment, error context, GitHub prefill)
  api.py / app.py           HTTP API, ASGI composition, native window and launch
web/                        Self-contained SPA with no build step
  index.html / assets/      app.js, cloud.js, flat-ui.css, cloud.css, brand SVG
docs/                       Release notes, verification, cloud guide, UI records, licenses
tests/test_core.py          Offline core regression tests
tests/test_feedback.py      Feedback redaction, context and route regressions
vendor/                     Third-party runtime, FFmpeg, metadata shipped with Releases (not tracked in Git)
THIRD_PARTY_NOTICES.md      Component attribution and redistribution notes
requirements.txt            Direct Python dependencies for a development environment
```

Git excludes `vendor/`, `runtime/`, `recordings/`, `work/`, and `dist/`: the first group is large or machine-specific, while release artifacts are reproducible outputs. Official Release installers and portable ZIPs already contain the third-party binaries required at runtime, together with their licenses.

### Development and customization

The backend uses Python 3.13 with Starlette/Uvicorn; the desktop shell uses pywebview with WebView2. In a Python 3.13 x64 development environment:

```powershell
python -m pip install -r requirements.txt
python run.py --headless --port 8765  # Or simply python run.py to open the desktop window
```

Stream resolution additionally uses `streamget` and `yt-dlp`; FFmpeg comes from `imageio-ffmpeg` or PATH. For offline Windows development, use the `vendor/` directory from a Release ZIP as the baseline. Other Python ABIs and non-Windows platforms require native wheels and compiled extensions for that platform; do not reuse the Windows/CPython 3.13 binaries from the Release. The front end has no bundler: edit scripts or styles under `web/assets/` and refresh. The installer was built with Inno Setup 6.7.4 and CPython 3.13.5 embeddable. Those build inputs and intermediate scripts belong to the release pipeline and are not distributed in the source repository.

### License and acknowledgements

- **Original code:** MIT; see [LICENSE](LICENSE).
- **Third-party components:** owned by their respective authors; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The bundled FFmpeg binary with GPL/version3 components must be redistributed under the corresponding license. Lucide Icons is ISC; pythonnet is MIT.
- **Brand and interface:** the Signal Arc brand mark is original to this project. Interface line icons come from Lucide, with license texts kept under `docs/third-party/`.

If this project helps you, please open an issue, improve the documentation, or share how you use it. Never paste cookies, passwords, tokens, private network addresses, or unredacted recordings into a public issue.
