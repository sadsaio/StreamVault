# StreamVault v1.1.5 · 品牌焕新与 Windows 分发

日期：2027-01-01。版本 `1.1.5`。目标：不改业务功能、不改原生标题栏与系统最小化/最大化/关闭按钮，把原来辨识度弱的界面图标与应用图标升级为统一品牌系统，并交付可独立运行的 Windows 安装包。

## 1. 新品牌：星弦信号 / Signal Pulse

![星弦信号 256px](screenshots/brand-icon-256.png)

- **识别母题**：一根垂直的隐形信号轴叠合四段向外扩散的广播弧线，形似调音台上的双声道波形，也像一颗向深空发送脉冲的星；中间是实心信号源。轮廓只用圆端直线与圆弧，替代旧版行星轨道的手绘感。
- **色彩角色**：信号橙 `#FF5C35` 方形徽章承载品牌，墨色 `#182328` 绘制符号。在深墨侧栏中橙色徽章是导航锚点；在 Windows 任务栏和开始菜单里，橙色圆角方片与墨色脉冲标在浅色、深色底上都清晰。圆角只用于系统应用图标底层，应用内仍保持 0 圆角，系统标题栏按钮不改。
- **矢量母版**：`web/assets/brandmark.svg`，应用内联用同一 32px 几何；`work/redesign_icons.py` 是离线可复现生成器，不调用在线图标或字体服务。
- **Windows 图标**：`web/favicon.ico` 含 16/20/24/32/40/48/64/96/128/256 十个分辨率；256px 预览是 `docs/screenshots/brand-icon-256.png`。安装器文件、开始菜单快捷方式、卸载项、原生窗口与 `/favicon.ico` 使用同一品牌。原生窗体验证截图见 `docs/screenshots/native-icon-1.1.5.png`。

## 2. 应用内图标系统

保留原有 DOM 位置、`ICON` / `ICONS` 键与外层 `.btile` / `.stic` / `.navbtn` 尺寸，不重排页面、不改事件绑定。只重绘 SVG 几何并统一为 Lucide Static `1.98.0` 的 24px、1.8px 描边、圆端圆接风格；源码内联、运行时零网络依赖。Lucide 采用 ISC，源自 Feather 的部分沿用 MIT，原文见 `docs/third-party/lucide-LICENSE.txt`。

| 位置 | 处理 |
| --- | --- |
| 品牌标 ×1 | 新增“星弦信号”定制矢量，保留 `currentColor` 以便主题控制。 |
| HTML 静态图标 ×14 | 导航六项、录制引擎、刷新、链接粘贴、进入箭头、直播/广播/影片/存储/搜索等全部替换；按钮的 `data-*`、class、`aria-*` 原样。 |
| `app.js` 的 14 个图标 | 任务操作与弹窗统一为 plug、pause、play、square、check、pencil、trash-2、plus、refresh-cw、download、upload、folder、inbox、circle-play；`ICON` 键不变。 |
| `cloud.js` 的 17 个图标 | 云归档标题、文件/目录、字幕、刷新、重试、链接、锁定、上传/同步、展开收起、观看、告警、服务器、时间等统一为 Lucide 线性图标；`ICONS` 键及辅助函数不变。 |

顺带修正：`/favicon.ico` 旧实现返回 204，现返回真正图标文件并设置一天公共缓存；HTML 添加 favicon link，`theme-color` 更新为暖纸 `#F2EDE2`，pywebview 的背景色由冷蓝改为墨色 `#182328`。这些是外观与资源服务修复，不改变录制、压制、投稿、云归档接口。

## 3. 自包含运行时与启动

- 随包携带 64 位 CPython 3.13.5 embeddable（官方发行包，PSF-2.0）；解压到 `python/`，仅在副本的 `python313._pth` 中加入应用根目录 `..`，保留隔离，不启用全局 pip/site-packages。Chromium/WebView2 使用 Windows 系统运行时，不重复分发浏览器内核。
- `vendor/` 保留全部随包依赖与 FFmpeg，由 `streamvault/app.py` 按项目根目录插入 sys.path。分发文件树不包含开发机 `runtime/`、DPAPI 密文、日志、录像、OpenList token、测试临时文件或安装器源码。
- `start.bat` 调用包内 `python.exe`，安装器快捷方式调用 `python\pythonw.exe run.py --port 8765`；源码开发环境仍回退系统 Python。安装器只部署文件与快捷方式，不改变 GUI 框架。

## 4. 安装器实现

- 构建工具：Inno Setup `6.7.4`，来自官方 `jrsoftware/issrc` GitHub Release；下载的编译器二进制有效签名者为 `CN=Pyrsys B.V., O=Pyrsys B.V., S=Noord-Holland, C=NL`，SHA-256 `a549929319f9120716677c685535ca4671e4b937b5fdc87e2585f32d8eb30e8c`。工具只装在开发工作区 `work/tools/innosetup`，不是运行时依赖。
- 安装脚本由 `work/build_installer_115.py` 生成：中文向导 `ChineseSimplified.isl`（Inno 官方语言文件仓库译文）；`PrivilegesRequired=lowest`、`ArchitecturesAllowed=x64compatible`、`MinVersion=10.0.17763`；默认目录 `%LOCALAPPDATA%\Programs\StreamVault`。
- 创建开始菜单快捷方式指向 `{app}\python\pythonw.exe "{app}\run.py" --port 8765`，工作目录为安装目录；桌面快捷方式可选且默认不勾；卸载器使用同一图标；支持安装完成后启动。LZMA2/max solid 压缩。
- 安装/卸载不主动终止无关 Python 进程（`CloseApplications=no`）。升级保留用户生成的 `runtime/` 与 `recordings/`；卸载只移除安装器登记的程序文件与快捷方式，用户数据/录像按需另行保留。安装器只含程序文件，不含密钥、证书或签名私钥。

## 5. 验收与分发边界

| 项目 | 证据 / 结果 |
| --- | --- |
| 语法与资源 | `python -m py_compile streamvault/app.py`、`node --check`（app.js、cloud.js）通过；ICO 10 帧；`/assets/brandmark.svg` 200，`/favicon.ico` 200 `image/x-icon`。 |
| 真实 Edge | `work/icons_ui_audit.log`：六桌面视图完成截图、无横向越界、无超大失控图标、控制台错误 `[]`；概览 75,930 B、录像库 67,563 B、投稿 59,074 B、云归档 115,466 B、设置 119,237 B、日志 45,522 B；页面只加载 `flat-ui.css`。 |
| 原生窗口 | `work/native_icon_probe.json`：Win32 EnumWindows 找到真实 pywebview 窗口，`WM_GETICON` 三种尺寸均返回非零 HICON；`docs/screenshots/native-icon-1.1.5.png` 是真实桌面捕获。 |
| 安装器 | 官方签名的 Inno Setup 编译器生成；安装/启动/卸载实测见交付校验记录。外部 SHA-256 侧车文件是传输完整性依据。 |
| 代码签名 | 安装器当前未做 Authenticode 商业签名，SmartScreen 可能显示未知发布者，这不是功能故障。分发时同时发送 `.sha256`，接收方运行前核对。要消除系统警告需另行用受信任代码签名证书签名，不应伪造签名。 |

## 6. 复现

```powershell
python work\redesign_icons.py
python work\build_installer_115.py
```

生成器只读本机项目与随包工具，运行产物写入工作区 `work/` 与 `dist/`。图标问题优先检查 `web/favicon.ico`、`web/assets/brandmark.svg` 与 `docs/screenshots/native-icon-1.1.5.png`。

## 7. 飞牛 fnOS / Linux NAS 增补

- 新增无界面浏览器版本：`ghcr.io/sadsaio/streamvault:nas-1.1.5`，同一 OCI 清单包含 `linux/amd64` 与 `linux/arm64`。使用步骤、认证与数据路径见 [飞牛 NAS 部署指南](NAS-FNOS.md)。
- 本 Release 另附 ARM64 飞牛桌面入口 `StreamVault_1.1.5_arm.fpk`（363,289 bytes；SHA-256 `ab55bc928f75891b5571b5ee8de73b181588af3690b9c624ee4a509894a38309`）。它是**未签名的可选本地安装壳**，仅供已安装 Docker 后添加桌面图标与 URL 快捷打开；不会替代或控制实际容器，数据、重启策略和升级由 Docker 管理。
- 真机证据：在 ARM64 fnOS 上该 fpk 安装进度达到 100%，桌面入口使用包内 256px 品牌图标，点击实际打开 `8765` 的 NAS 管理员登录页；容器健康状态 `healthy`，重启策略 `always`，数据与录像绑定到宿主机目录。自动化 Workflow 的 amd64 容器烟测与 GHCR 发布均通过。自动化不覆盖全部外设及所有推流平台，Windows 桌面包与 NAS 内核能力边界保持原说明。
