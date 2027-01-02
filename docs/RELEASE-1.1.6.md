# StreamVault v1.1.6 · Windows / NAS 统一发布说明

日期：2027-01-02。版本：`1.1.6`。Windows 桌面版（安装包与便携版）和 NAS 容器版（`linux/amd64`、`linux/arm64`）使用同一个版本号与同一组业务源码。本版在 2027-01-02 上午的首轮 v1.1.6 资产之后，因主分支加入了本地一键反馈与脱敏诊断提交 `31509e0`，故**以同一版本号重新构建并发布全部关联产物**；旧的 Windows 构建不包含该提交，已由本说明对应资产替换，旧文件仅保留在构建工作目录用于追溯，不对外发布。

## 1. 本版内容

### 1.1 B 站扫码登录轮询修复

- `streamvault/api.py` 的 `/api/bili/qr/poll` 显式注册为 `POST`：`Route("/api/bili/qr/poll",self.bili_poll,methods=["POST"])`。修复前 Starlette 默认仅允许 GET，浏览器 POST 轮询得到纯文本 405，前端把它显示成“网络波动，稍后自动重试...”。
- 前端轮询失败提示改为“状态查询失败，稍后自动重试：<具体错误>”，不再把非网络错误伪装成网络波动。
- 回归测试挂载真实 Starlette 路由，用合成 key 断言 POST 200、JSON `waiting` 以及参数原样传入；测试不访问 B 站、不使用真实账号或二维码 key。
- 该修复最早提交于 `0e50bda`，由后续版本提交 `40b03b2` 统一发布。

### 1.2 悬浮一键反馈与本地脱敏诊断（提交 `31509e00548bad384e3288e156bdf1127349f960`）

- 登录后右下角新增悬浮「反馈」按钮，可点选问题环节、填写可选说明，预览在本机生成的结构化报告；支持「仅复制」「保存诊断包」「复制并去 GitHub」打开预填的新 Issue，**不会自动上传**。
- 新增 `streamvault/feedback.py` 的报告构建与脱敏逻辑：汇总版本、系统、FFmpeg／提取器状态及最近错误现场（异常类型、8 位错误编号与堆栈），尝试脱敏链接、常见凭据字段、本地路径、内网地址、邮箱与手机号。报告不打包配置、Cookie、认证数据、数据库或录像；自动脱敏可能遗漏，公开提交前必须检查预览并删改，完整日志走私密渠道。
- 新增 `POST /api/feedback/report` 与 `Api.collect_diagnostics()`；`AppLog.emit` 对 error 级别日志记录 8 位 `error_id` 与 traceback；前端 `web/assets/app.js`、`web/assets/flat-ui.css`、`web/index.html` 增加悬浮按钮、反馈弹窗与无障碍交互。
- 新增 `tests/test_feedback.py` 7 项离线测试（包括脱敏与真实路由 POST 参数回归），原有测试保持通过。
- README 中英文均增加问题反馈说明、数据隐私边界与项目结构中的 `feedback.py`；`tests/test_feedback.py` 随官方资产中的源码／测试归档一同交付。

### 1.3 版本统一

| 位置 | 版本／取值 |
| --- | --- |
| `streamvault/__init__.py` → `/api/version`、`/api/health`、`--version` | `1.1.6` |
| `streamvault/constants.py` | `1.1.6` |
| `web/index.html` 初始版本角标 | `v1.1.6` |
| Windows 安装包／便携包 | `StreamVault-Setup-1.1.6.exe` / `StreamVault-1.1.6.zip` |
| NAS 固定标签 | `ghcr.io/sadsaio/streamvault:nas-1.1.6` |
| NAS 浮动标签 | `ghcr.io/sadsaio/streamvault:nas-latest` |
| `compose.yaml` / `Dockerfile` 默认版本 / smoke test 期望 | `1.1.6` |
| OCI label `org.opencontainers.image.version` | `1.1.6` |

`nas-1.1.5` 标签不移动。因为本版保留版本号 `1.1.6` 而重新构建，`nas-1.1.6` 与 `nas-latest` 的 OCI 索引 digest 会从首轮构建值更新为新最终值，Windows 文件字节与 SHA-256 也会变化；**同名标签的 digest 变更和同名 Windows 资产的最终哈希记录在 GitHub Release 说明、随附的 `.sha256` 侧车以及仓库 `release-records/v1.1.6.json`**。下载后应核对当前发布记录中的值，而不是沿用上午旧构建的哈希或旧镜像 digest。用户自有 NAS 即使原本运行首轮 `nas-1.1.6`，也需要拉取本次新 digest 才能获得 `31509e0` 的反馈功能。

### 1.4 fnOS“暂无授权记录”排查结论（仅文档说明，不修改权限模型）

在自有 fnOS 的 v1.1.6 新版容器上实测：`streamvault` 服务以 `uid=1000(streamvault)` 运行，`/data`、`/recordings` 是 btrfs `rw` trim/ACL bind mount；以同一 UID 在 `/recordings` 执行写入、读回、删除探针成功，`/data/streamvault.db` 的 mtime 持续推进。同一 NAS 上的原生 `bililive-go 0.8.2` 对 `authorization-paths?appName=` 查询同样返回空，但仍正常写自己的应用数据目录；因此“可访问文件／授权记录为空”不是 Docker 绑定卷不能写的证据，也不代表本应用被 fnOS 的 ACL 授权门控阻挡。

边界：当时数据库 `tasks=1` 但直播源离线、`recordings=0`，所以实测覆盖的是容器健康、UID／挂载、`/recordings` 读写删与 SQLite 写盘链；**真实直播流录像落盘尚未实测**，不要把写盘探针说成实流录像通过。本次不新增 `data-share`、不改变 `config/resource` 或 `config/privilege`，避免安装目录提示与权限副作用需要另做真机验证；排查步骤已写入 `docs/NAS-FNOS.md` 与 README 的问题反馈／部署说明。

## 2. 发布产物

- **Windows 安装包** `StreamVault-Setup-1.1.6.exe`：Inno Setup 6.7.4（官方签名编译器）构建，沿用 v1.1.5 的 AppId `{749725AA-62B2-48F0-ADAF-B3BD374E5DB5}`，支持按用户原位升级；内嵌官方 CPython 3.13.5 embeddable、`vendor/`、FFmpeg 与最终应用源码；未做商业 Authenticode 代码签名。
- **Windows 便携版** `StreamVault-1.1.6.zip`：与安装包由同一暂存目录、同一最终源码树生成；自带 `python\python.exe`、`vendor/`、FFmpeg 等依赖，解压即用且无需系统 Python；不包含 `runtime/`、DPAPI 密文、日志、录像、测试数据库或构建脚本。
- **每个 Windows 产物都附 `.sha256` 侧车**，同时上传到 GitHub `v1.1.6` Release；以 Release 附件与侧车为准，可用 `sha256sum -c` 或 PowerShell `Get-FileHash -Algorithm SHA256` 校验。
- **NAS 多架构镜像** `ghcr.io/sadsaio/streamvault:nas-1.1.6` 与 `:nas-latest`：GitHub Actions 由最终提交重新构建，同一 OCI 索引包含 `linux/amd64`、`linux/arm64` 及 attestation；容器烟测与最终索引 digest 见发布记录。
- **fnOS 桌面入口 fpk**：未签名的轻量入口，只负责应用注册、桌面图标和打开 URL；真实录制后端、数据与升级由 Docker 容器 `streamvault` 管理，不是 fpk 内又打包一套 Python 服务。本 Release 提供 `StreamVault_1.1.6_x86.fpk`（x86_64，构建器记录其已在本地 Linux 兼容模拟器完成 install/config/start/stop 钩子与启动验证，**非 x86 飞牛真机实测**；权限配置保持 `run-as=package`、用户／组 `streamvault`，未加 `data-share`）。ARM64 继续使用 v1.1.5 Release 的 `StreamVault_1.1.5_arm.fpk` 入口壳，该入口曾在真实 ARM64 飞牛设备验证图标与打开登录页；它不包含应用后端，不会使实际容器或功能版本降级。每个 fpk 的最终字节数、SHA-256 见 Release 附件、侧车文件及 `release-records/v1.1.6.json`。

## 3. 复现构建

在项目根目录执行（源码树不提交 `vendor/`、`python` 运行时下载缓存或 `work/`，构建机需已有对应发布流水线输入）：

```powershell
python work\build_release_116.py
python work\verify_release_116.py
```

构建脚本断言：运行时与页面版本为 `1.1.6`；扫码轮询 POST 路由存在；反馈 POST 路由、`feedback.py`、前端反馈按钮与 README 反馈章节均在暂存目录；包内无 `runtime/`、`recordings/`、`.db`、`.log` 等开发数据；ZIP 全部条目 CRC 与暂存文件逐字节一致；安装包与便携包由同一 stage 生成。独立校验脚本核对侧车哈希、ZIP 版本与功能标记，并用解压后的内置 Python 实际运行 `--version`、`--diagnose`、无界面服务健康检查、扫码 POST 与反馈路由可达性。

## 4. 已验证范围（构建前代码）

- 本地离线回归（2027-01-02）：`PYTHONPATH=vendor python -S -m unittest tests.test_feedback tests.test_core tests.test_nas -v` → 22 tests OK，1 项 POSIX 专属用例跳过（Windows 宿主）；反馈报告/脱敏/路由 7 项通过，核心 10 项通过，NAS 相关 5 项中 4 项通过、1 项跳过。`python -m py_compile`、`node --check web/assets/app.js` 通过。
- 首轮 v1.1.6 构建的 Windows ZIP 经独立检查不含反馈模块，是本次以同一版本重打的原因；新构建的真实字节数、SHA-256、ZIP 条目、内嵌运行 smoke、CI run、镜像 digest、自有 NAS 升级后的 health／version／容器镜像 digest 在构建与发布完成后写入 `release-records/v1.1.6.json`，并同步到 GitHub Release 说明与 `work/release_final_116_report.md`。
- x86 fpk 与此前/本轮 ARM fpk 的模拟器安装、启动、停止验证不等同于真机实测；真实 ARM64 飞牛设备已实际运行的是 Docker 容器版首轮/最终镜像以及历史 ARM fpk 入口。未把模拟器结论写成真机结论。

## 5. 已知边界

- B 站登录成功后的 Cookie 仅保存在当前运行实例的数据目录；是否需要重新扫码由 B 站会话有效期决定。自动化覆盖路由与轮询请求链路，不代替用户本人用手机扫码确认。
- 反馈报告仅在本机生成，脱敏为启发式，无法保证覆盖所有私有信息；预览是提交前最后一道人工检查。公开 Issue 可见，请勿附带未脱敏日志、Cookie、token、密码或个人路径。
- NAS 更换应用版本不会清除既有 `/data` 与 `/recordings`；升级前仍建议备份数据卷与配置。Docker 标签被重新指向新 digest 后，仅 `docker compose restart` 不会更新镜像，必须重新 pull 并重建容器。
- 最终 Windows 资产与 GHCR 镜像均未做商业代码签名；SmartScreen 或企业策略可能影响安装体验。
