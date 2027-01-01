# StreamVault 验证记录（v1.0.0 基线 → v1.1.0 云归档）

验证日期：2027-01-01（Asia/Shanghai）。环境：Windows 11 10.0.22631 x64，Python 3.13.5 x64。验证在工作副本完成；发布包不携带测试数据库、测试录像和测试 Cookie。

## 1. 随包依赖与启动

- `python -S run.py --diagnose`（`-S` 禁用系统 site-packages）退出 0，定位到包内 FFmpeg `vendor/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe`。
- 同一隔离模式实际导入：Starlette、Uvicorn、Click、Pillow、qrcode、pywebview、proxy_tools、bottle、clr_loader、cffi、websockets、httpx、yt-dlp、streamget、imageio-ffmpeg，全部来自包内或标准库。
- 全新 `STREAMVAULT_HOME` 下以 `python -S -u run.py --headless --port 18081` 启动，0.51 秒就绪；`/api/state` 返回 `engine_running=true`、`ffmpeg_ready=true`，首页与 `assets/app.js` 均 HTTP 200。测试结束主动终止。
- 修正项：依赖整理时 pip 源码构建曾尝试拉取 Rust 工具链而停滞，该进程已终止；最终改为从本机已安装发行版补齐完整运行时到 `vendor/`，再用禁用 site-packages 的方式证明没有漏包。

## 2. 核心回归（离线）

命令：`python -S tests\test_core.py`，结果 **10/10 OK**，用时约 0.006 秒。

覆盖：配置白名单与值域收敛、未知项不会混入、相对程序目录的默认路径、关键词/Emoji/全局冷却/用户冷却/同秒速率过滤、ASS 时间舍入、花括号覆盖标签转义与多弹幕分区、四平台 URL 规范化/房间号识别、输出命名、H.264/缩放/AAC 参数构建、字节格式化与文件名净化、跨午夜录制窗口。首次运行发现合成测试的弹幕间隔小于设定的全局冷却，因此期望值写错；修正合成时间戳后全部通过，产品过滤逻辑未改。

## 3. 真实录制与媒体链路

使用本地直播测试源（回环 HTTP，FFmpeg 输出实时 MPEG-TS）而不是外部主播：

- 在工作台创建直播任务，引擎探测开播并自动录制；10 秒自动分片产生首、次段，暂停后末段正常收尾。三段大小：首段 1,116,720 B、次段 1,116,720 B、末段 886,232 B；媒体探测与原始 TS 解码通过。暂停后等待数秒没有新增录制。
- 媒体库读取原始 TS 缩略图/元数据，浏览器预览由后端 Range 支持；下载首选已完成压制的成品。
- 后台压制：启用 `encoding` 后 POST 处理首段，任务经历 processing → ready；输出 746,452 B。FFmpeg 解码退出 0、stderr 空；探测视频为 H.264 High，640×360，yuv420p，25 fps；音频 AAC LC，48 kHz，立体声。HTTP 下载实际返回 746,452 B，类型 `video/mp4`。
- 弹幕：用公开接口返回结构的本地合成事件测试过滤器与 ASS 生成；实际 FFmpeg 将 ASS、字体、水印和绘制滤镜烧录到 `danmaku_burn_demo.mp4`（1,371,859 B），解码退出 0、stderr 空。
- 修补并复测：文字水印与时间戳都在右下时会重叠，现当水印在 `bottom_right` 时时间戳自动移右上；实跑滤镜链输出 `stamp_position_test.mp4`（1,254,319 B），滤镜字符串确认水印 `y=h-th-32`、时间戳 `y=32`。

## 4. 上传降级与持久化

- 未配置真实 B 站账号：扫码状态接口返回未登录；对录像提交投稿后异步任务明确失败并提示先扫码登录，保留可重试记录；删除投稿记录成功。`biliup` 命令行参数中的版权选项已从错误的 `copyright=N` 改为 `--copyright N`。未把“任务入队/失败处理”说成“已上传成功”。
- 修改后的设置保存了 H.264/veryfast/CRF 28/480p、分片开启/10 秒、测试录像目录。
- 停止测试后端（监听 18080 的进程）并从同一 `STREAMVAULT_HOME` 重新启动：`/api/state` 仍返回 1 个 paused 任务、3 条 ready 录像、`engine_running=true`，配置保持启用 H.264/480p，日志出现“星舷录播后端启动 / 录制引擎已启动”。初次重启命令误用了不支持的 `--host/--no-browser`，CLI 正确拒绝；改用受支持的 `--headless --port` 后验证通过，属测试命令问题。

## 5. 真实浏览器 UI

用安装的 Microsoft Edge（headless Chromium + CDP）打开后端首页并主动点击页面，不使用静态 HTML 断言冒充交互：

- 页面执行 `location.reload()` 后无 `Runtime.exceptionThrown`；任务视图从 `/api/state` 显示 1 个“已暂停”任务、状态/平台/收尾原因与三段录像统计；媒体库显示三张卡片与操作按钮；设置页真实生成 7 组、49 个 input、7 个 select、11 个 textarea。读取实际控件确认已勾选项与后端设置一致，无错误 toast。
- `docs/screenshots/dashboard.png`、`library.png`、`settings.png` 为 1470×851 的实机页面捕获（测试实例含本地测试数据；发布包首次运行是空的）。截图仅作界面证据，不含外部账号信息。

## 6. 明确未验证 / 不承诺

- 真正向 B 站扫码登录并上传成片：缺真实账号、凭证和外部网络联调；投稿依赖 biliup 登录态，不能替代平台授权。
- Bilibili/抖音/虎牙/斗鱼/快手/AcFun/TikTok/小红书等公网直播间的逐一实网录制、地区限制、DRM/付费墙绕过：不做也不承诺；通用解析由上游适配器支持，录制权限由使用者负责。
- 钉钉、Telegram 的真实外网送达。
- 原生 pywebview 窗口的完整人工点击验收：已验证随包导入、真实浏览器 UI 与自动回退代码路径；未把 headless Edge 结果写成原生窗口已验收。
- H.265/VP9 等所有预设组合：命令构建已覆盖，仅 H.264 + AAC 做了上述真实转码解码。硬件编码、推流分发、云存储不在本版范围。

## 7. 复现入口

```powershell
python -S tests\test_core.py
python -S run.py --diagnose
python -S run.py --headless --port 8765
# 另一个终端：Invoke-RestMethod http://127.0.0.1:8765/api/state
```

录制/压制真实测试需要本机 FFmpeg 输入或合法直播流；发布包不捆绑任何受版权保护的测试视频。


## 8. Apple 风格界面与空闲资源优化（2027-01-01 晚）

本次仅改 `web/index.html`、`web/assets/app.js`、`web/assets/style.css`；后端业务、数据库、录制/压制/投稿逻辑及原生 pywebview 标题栏（关闭/最小化等系统按钮）未改。

- **视觉**：重做浅色 Apple/macOS 风格设计系统：系统字体 SF Pro 优先、雾蓝/淡紫侧栏、白色半透明圆角卡片、克制阴影与 iOS 风格开关。保留全部页面 ID、表单字段与操作入口；无新增外部字体、图片或网络依赖。
- **渲染**：`tasks / recordings / uploads / bili / logs` 各自使用内容签名 + `paint()` 缓存，只有 HTML 变更才写 DOM；仪表盘只更新数值变化的 `textContent`，隐藏视图不重绘。原有业务函数、用户点击事件与二维码逻辑保持。
- **轮询**：有录制/压制/上传等活跃工作时 1 秒刷新；空闲退避 2.5 → 4 → 8 → 15 → 30 秒；窗口隐藏时取消 state/log 定时器，恢复可见立即刷新。指纹排除不断变化的 `uptime_seconds` 和 `disk_free_bytes`，否则空闲退避无法触发。日志仅在日志页可见时每 5 秒刷新，离开或隐藏即停。
- **语法与真实渲染**：测试环境 Node v24.18.0 `node --check web/assets/app.js` 通过。Microsoft Edge headless Chromium 1440×1000 + CDP 重新加载：CSP/console/runtime 诊断 0 错误、0 异常。
- **视图与交互实测**：Chromium 中真实点击依次打开直播监控（1 个暂停任务）、录像库（3 张就绪卡）、B 站投稿、设置（7 组、67 个 input/select/textarea）、运行日志；任务/日志筛选、录像搜索（3→0→3）、编辑任务弹窗（打开、字段齐全、Esc 关闭）、设置开关 dirty 提示与重新载入恢复全部通过。未点击保存，因此未改动后端配置、任务或录像。
- **响应式**：1440/1280/1024/780/430 宽度均无横向溢出；780/430 时侧栏收窄为 82 px 图标栏。截图：`docs/screenshots/dashboard.png`、`library.png`、`bilibili.png`、`settings.png`、`logs.png`（1440×1000，含本地测试数据；发布包首次运行是空的）。

### 空闲资源对照（同机、同一套测试状态；单位为 7 个应用进程合计）

| 指标 | 优化前 PID 6552 | 优化后 PID 26616 第一次 | 优化后复测第二次 |
|---|---:|---:|---:|
| 常驻集 RSS | 574.06 MiB | 524.84 MiB | 533.72 MiB |
| Private 汇总 | 665.13 MiB | 557.61 MiB | 559.52 MiB |
| 12 秒窗口内 CPU 时间 | 0.312 s | 0.016 s | 0.031 s |
| 折合单核平均占用 | 2.595% | 0.13% | 0.26% |

- 测量命令：`work/bench/measure_tree.py`，用 `BENCH_PID` 指向新 PID；原始数据在 `work/bench/before.json`、`after.json`、`after_run2.json`。空闲 12 秒采样，包含 Python 服务及全部 6 个 WebView2 子进程。
- 实测 CPU 约降到原来的 **1/20–1/10**（空闲占用降低约一个数量级）；RSS 降低约 **7–9%**，Private 降低约 **16%**。
- **100 倍的系统占用缩小没有实现，也不能如实宣称实现**：仅 Chromium/WebView2 多进程常驻就约 370 MiB RSS，Python 服务约 157 MiB，这是为保留桌面网页渲染和各项功能必须支付的下限。100 倍要求总常驻降到约 6 MiB，或 CPU 降到约 0.026%，在保留当前架构和功能的前提下做不到；需要换成原生 Win32 等完全不同技术栈并重写产品，且内存仍不可能低到 6 MiB。本次没有用关闭功能、杀进程、空转不渲染或把共享内存算成零来伪造数字。

### UI 优化验收日志

- 空闲轮询实测（`work/ui_cdp_functional.mjs`）：约 0.38 s 首次 `/api/state`；约 2.95 s 第二次后 backoff=1；约 7.05 s 第三次后 backoff=2；约 14.7 s 第四次后 backoff=3，下一次 15 s。说明退避实际生效，而非仅写在代码里。
- 可见性实测：隐藏时 state/log 定时器均为 null，1.3 秒内两类请求计数均不增加；恢复可见后立即新增 state 与 logs 请求，空闲计数重置，下一次定时器重新挂起。
- 交互复测脚本：`work/ui_cdp_functional.mjs`、`work/ui_cdp_extra.mjs`；最终重测结果在 `work/ui_functional_results.txt`、`work/ui_extra_results.txt`。CDP 是自动化 Chromium，不冒称人工逐项点击了原生窗口；原生窗口已实际重启并确认响应正常、服务可访问。


## 9. v1.1.0 云归档（OpenList）验证补记（2027-01-01 晚）

本节只记录实际完成过的验证；上部 v1.0.0 的录制/压制结果与实测数字保留为历史基线，不重写成云归档测试。

| 检查 | 结果 | 证据边界 |
|---|---|---|
| 版本与离线回归 | 版本号 1.1.0；`python -S tests\test_core.py` 10/10 OK | 无系统 site-packages；不含外部账号依赖 |
| 真实 OpenList 服务 | v4.2.9：密码登录拿 token，`connected=true`、`mount_ok=true`，可列目录 | 用户自有的受信内网实例；不在文档写地址、账号、口令或 token |
| 真实录制文件上传 | FFmpeg 本地直播片段 886,232 字节上传到当次唯一测试目录，远端对象存在，队列状态 uploaded | 只验证该实例的百度存储；测试对象、空测试目录、测试队列记录随后清理 |
| OpenList 断开与重新登录 | Edge 真实点击断开（确认框 1 次），API 变 configured=false/connected=false；再用正确管理员凭据通过 UI 新建连接，connected/mount_ok=true，toast 成功 | `work/cloud_reconnect_only.mjs`，1440×1100，截图 `work/cloud_reconnected_1440.png`；输出只记长度与状态，不记凭据 |
| DPAPI 保存与自动重连 | `openlist_secret.dat` 由 Windows DPAPI 处理；整页刷新后无需重输，connected/mount_ok 仍真；password_not_in_config=true | 仅 Windows 当前用户可解；自动化脚本从临时测试 vault 解密到子进程环境变量，不写明文到文件/输出 |
| 云归档前端 | `node --check web/assets/cloud.js`；真实 Edge 渲染连接页、工作台、目录、队列；重连运行期错误 0、外显异常 0 | 截图与日志在 `work/cloud_*`；不随包分发含本机测试数据的截图 |
| 设置/队列/数据保持 | 自动归档 enabled、ASS upload_ass、根目录、模板可保存并回读；暂停/继续/重试/移除记录；重启后设置与历史保留 | “移除记录”不删云端对象或本地文件；常规 UI 没有清空远端网盘按钮 |

### 使用上的简化结论

普通管理员只需在“云归档”输入 OpenList 服务地址、管理员用户名、密码并连接；登录 token 由后端自动申请、缓存、401/403 自动重新登录并重试。没有手工 token、没有浏览器 localStorage token、没有二维码伪功能。为何做不到通用“扫码换 OpenList 管理员 token”、TOTP 二维码与云盘 OAuth 的区别，见 `docs/CLOUD-ARCHIVE.md` 第 2 节。

### 未覆盖 / 不宣称

- 未做数小时长时间挂机、自然到期计时、所有网盘驱动的逐家实网兼容；自动续期逻辑针对缺 token/401/403 重登，已有真实重开/刷新自动重连与代码路径验证，但不宣称永不断线。
- 未把 DPAPI 密文设计成可跨 Windows 用户或跨机器迁移；它不是端到端加密，运行中必须由本机后端持有明文以完成登录和上传。
- 未验证上游强制第二因素时的全自动登录；不会建议用户降低其安全设置来迁就自动化。
