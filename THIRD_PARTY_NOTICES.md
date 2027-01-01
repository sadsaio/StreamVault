# 第三方组件与许可提示

StreamVault 自有源码和界面按 MIT 许可提供（见 LICENSE）。`vendor/` 中的第三方组件仍是各自作者的财产并适用各自许可；大部分发行版的许可证原文随 `*.dist-info/` 保存。以下为随包主要组件，版本取自实际 `vendor/`。

| 组件 | 版本/形态 | 用途与许可提示 |
| --- | --- | --- |
| Starlette | 1.10.0 | ASGI Web 框架；BSD-3-Clause，见发行版 LICENSE.md。 |
| Uvicorn | 0.54.0 | ASGI 服务器；BSD-3-Clause。 |
| Click | 8.4.2 | Uvicorn CLI 依赖；BSD-3-Clause。 |
| httpx / httpcore / h11 | 0.29.0 / 1.0.9 / 0.16.0 | HTTP 客户端/协议；BSD 系。 |
| anyio | 4.17.0 | 异步兼容层；MIT。 |
| Pillow | 12.3.0（Windows CPython 3.13 扩展） | 封面/二维码栅格处理；HPND 许可。 |
| qrcode | 8.2 | 登录二维码；BSD。 |
| pywebview / proxy_tools / bottle / pythonnet（含 clr.py 加载器）/ clr_loader / cffi / pycparser | 6.2.1 / 0.1.0 / 0.13.4 / 3.2.1 / 0.3.1 / 2.1.0 / 3.11 | 原生桌面窗口及 .NET/FFI 桥；BSD-3-Clause、MIT、BSD 系等。Windows 扩展为 CPython 3.13 x64。 |
| websockets | 13.1 | 可选 ASGI WebSocket 支持；BSD-3-Clause。 |
| requests / urllib3 / certifi / charset-normalizer / idna | 2.34.2 / 2.8.1 / 2026.11.20 / 3.5.3 / 3.22 | 上游采集依赖；Apache-2.0 / MIT / MPL-2.0 / MIT / BSD。 |
| colorama / tqdm / loguru / deprecated / wrapt / six / typing_extensions | 见 vendor | 终端输出、进度及兼容工具；BSD/MIT/PSF 等。 |
| yt-dlp | 2026.12.12 | 通用直播流提取适配器；Unlicense。 |
| streamget | 4.0.10 及依赖 | 直播平台提取适配器；MIT；其依赖包含 pycryptodome、pyexecjs、httpx、loguru、tqdm 等。 |
| imageio-ffmpeg | 0.8.2 | 随包 FFmpeg 可执行文件；包为 BSD-2-Clause。 |
| Lucide Static | 1.98.0 | 界面线性图标（部分图标源自 Feather）；ISC，Feather 部分 MIT，许可证原文见 `docs/third-party/lucide-LICENSE.txt`。应用品牌标“星弦信号”、ICO 母版和界面组合为本项目自制。 |
| CPython | 3.13.5 embeddable amd64（自 v1.1.5 安装器随应用捆绑） | 独立运行后端与桌面入口，无需目标机预装 Python；PSF-2.0，许可证原文随运行环境保存为 `python/LICENSE.txt`。 |
| Inno Setup | 6.7.4 | 仅作为生成 Windows 安装程序的构建工具，不进入安装目录的应用文件；安装器引擎由 Inno Setup 生成，项目不冒称为自研安装器。 |
| FFmpeg | 9.0.2-essentials_build-www.gyan.dev，文件 ffmpeg-win-x86_64-v9.0.2.exe | 录制封装/转码/滤镜；此构建配置含 `--enable-gpl --enable-version3` 并链接 x264/x265 等库，按 GPLv3 条款分发；FFmpeg 本身为独立项目，不提供任何担保。 |

自 v1.1.5 起，发布 ZIP 与安装器均包含上述 CPython 运行环境；旧版便携包仍需系统 Python。

本文件是随附组件的工程清单，不替代各组件的完整许可证文本；再分发或商用前请按实际用途复核并从各项目/发行版元数据取得完整条款与源码获取方式。FFmpeg 的源码与构建信息见 https://ffmpeg.org/ 与构建提供方 https://www.gyan.dev/ffmpeg/builds/ 。
