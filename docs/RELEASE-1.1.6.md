# StreamVault v1.1.6 · Windows / NAS 统一发布说明

日期：2027-01-02。版本：`1.1.6`。Windows 桌面版（安装包与便携版）和 NAS 容器版（`linux/amd64`、`linux/arm64`）使用同一个版本号与同一组业务源码。本版在 2027-01-02 上午的首轮 v1.1.6 资产之后，因主分支加入了本地一键反馈与脱敏诊断提交 `31509e0`，故**以同一版本号重新构建并发布全部关联产物**；旧的 Windows 构建不包含该提交，已由本说明对应资产替换，旧文件仅保留在构建工作目录用于追溯，不对外发布。在最终容器镜像与 Windows 资产定稿后，维护者又在自有 ARM64 fnOS 真机上把原先的 `1.1.5` 入口壳原位升级到同号重建的 `StreamVault_1.1.6_arm.fpk`，因此本 Release 进一步追加该 ARM64 桌面入口包、对应侧车，并刷新包含五个二进制文件的 `StreamVault-1.1.6-SHA256SUMS.txt`。该入口包仍只是未签名的桌面入口壳，不包含业务后端；实际服务版本由最终 Docker 镜像、`/api/health` 与发布记录确定。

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
| fnOS ARM64 桌面入口 fpk | `StreamVault_1.1.6_arm.fpk`（manifest `version` / `fpk_version` = `1.1.6`；仅入口壳） |
| NAS 固定标签 | `ghcr.io/sadsaio/streamvault:nas-1.1.6` |
| NAS 浮动标签 | `ghcr.io/sadsaio/streamvault:nas-latest` |
| `compose.yaml` / `Dockerfile` 默认版本 / smoke test 期望 | `1.1.6` |
| OCI label `org.opencontainers.image.version` | `1.1.6` |

`nas-1.1.5` 标签不移动。因为本版保留版本号 `1.1.6` 而重新构建，`nas-1.1.6` 与 `nas-latest` 的 OCI 索引 digest 会从首轮构建值更新为新最终值，Windows 文件字节与 SHA-256 也会变化；**同名标签的 digest 变更和同名 Windows 资产的最终哈希记录在 GitHub Release 说明、随附的 `.sha256` 侧车以及仓库 `docs/release-records/v1.1.6.json`**。下载后应核对当前发布记录中的值，而不是沿用上午旧构建的哈希或旧镜像 digest。用户自有 NAS 即使原本运行首轮 `nas-1.1.6`，也需要拉取本次新 digest 才能获得 `31509e0` 的反馈功能。下午追加的同号重建 ARM64 入口壳同样更新了 `StreamVault_1.1.6_arm.fpk` 与总清单；它与容器镜像、Windows 文件属于不同资产，彼此独立核验 digest。

### 1.4 fnOS“暂无授权记录”排查结论（仅文档说明，不修改权限模型）

在自有 fnOS 的 v1.1.6 新版容器上实测：`streamvault` 服务以 `uid=1000(streamvault)` 运行，`/data`、`/recordings` 是 btrfs `rw` trim/ACL bind mount；以同一 UID 在 `/recordings` 执行写入、读回、删除探针成功，`/data/streamvault.db` 的 mtime 持续推进。同一 NAS 上的原生 `bililive-go 0.8.2` 对 `authorization-paths?appName=` 查询同样返回空，但仍正常写自己的应用数据目录；因此“可访问文件／授权记录为空”不是 Docker 绑定卷不能写的证据，也不代表本应用被 fnOS 的 ACL 授权门控阻挡。

边界：当时数据库 `tasks=1` 但直播源离线、`recordings=0`，所以实测覆盖的是容器健康、UID／挂载、`/recordings` 读写删与 SQLite 写盘链；**真实直播流录像落盘尚未实测**，不要把写盘探针说成实流录像通过。本次不新增 `data-share`、不改变 `config/resource` 或 `config/privilege`，避免安装目录提示与权限副作用需要另做真机验证；排查步骤已写入 `docs/NAS-FNOS.md` 与 README 的问题反馈／部署说明。

## 2. 发布产物

- **Windows 安装包** `StreamVault-Setup-1.1.6.exe`：Inno Setup 6.7.4（官方签名编译器）构建，沿用 v1.1.5 的 AppId `{749725AA-62B2-48F0-ADAF-B3BD374E5DB5}`，支持按用户原位升级；内嵌官方 CPython 3.13.5 embeddable、`vendor/`、FFmpeg 与最终应用源码；未做商业 Authenticode 代码签名。
- **Windows 便携版** `StreamVault-1.1.6.zip`：与安装包由同一暂存目录、同一最终源码树生成；自带 `python\python.exe`、`vendor/`、FFmpeg 等依赖，解压即用且无需系统 Python；不包含 `runtime/`、DPAPI 密文、日志、录像、测试数据库或构建脚本。
- **每个 Windows 产物都附 `.sha256` 侧车**，同时上传到 GitHub `v1.1.6` Release；以 Release 附件与侧车为准，可用 `sha256sum -c` 或 PowerShell `Get-FileHash -Algorithm SHA256` 校验。
- **NAS 多架构镜像** `ghcr.io/sadsaio/streamvault:nas-1.1.6` 与 `:nas-latest`：GitHub Actions 由最终提交重新构建，同一 OCI 索引包含 `linux/amd64`、`linux/arm64` 及 attestation；容器烟测与最终索引 digest 见发布记录。
- **fnOS 桌面入口 fpk**：未签名的轻量入口，只负责应用注册、桌面图标和打开 URL；真实录制后端、数据与升级由 Docker 容器 `streamvault` 管理，不是 fpk 内又打包一套 Python 服务。两种架构的包都沿用 `run-as=package`、用户／组 `streamvault`，`config/resource` 只有 `port-config` 与 `systemd-unit`，没有 `data-share`，不额外申请用户共享文件夹授权。
  - `StreamVault_1.1.6_arm.fpk`（ARM64，363,325 字节，SHA-256 `ea9eae8a9dc910bbf235679366de4a85b278ef9019de43a4743b1049297e56c9`）：由曾在真机验证图标、桌面入口和打开登录页的 1.1.5 入口模板更新 manifest 的 `version` / `fpk_version` 为 `1.1.6`、`platform=arm` 后重打包，仍为未签名入口壳，不含业务后端。**2027-01-02 维护者在自有 ARM64 fnOS 的应用中心把已安装的 1.1.5 入口原位升级到本包并实测成功**：安装器如实报告 `signature_missing`，维护者核对本地指纹 `21f8d0cce00aebe87c339d28f4304a6790ec893fc6d7ac85f81849965bfa0271` 后确认继续；任务 `1798862017567995116-streamvault` 进度从 0→25→30→35→100、状态从进行中到完成，安装信息与查询结果均返回 `version=1.1.6`、`status=running`，应用中心显示 1.1.6。这是入口壳的签名提示／指纹确认、应用注册、元数据更新与运行状态的真实 ARM64 真机证据；不是业务后端功能测试，也不表示该本地包经过飞牛商店商业签名。
  - `StreamVault_1.1.6_x86.fpk`（x86_64，363,336 字节，SHA-256 `791a60685875bf085f50ab01c8e002ea51b953f1fadeb47b262685070707b84a`）：与首轮 1.1.6 同字节；构建器记录其已在本地 Linux 兼容模拟器完成 install/config/start/stop 钩子与启动验证，**非 x86 飞牛真机实测**。
  - `StreamVault_1.1.5_arm.fpk`（363,289 字节，SHA-256 `ab55bc928f75891b5571b5ee8de73b181588af3690b9c624ee4a509894a38309`）：v1.1.5 历史入口壳的逐字节兼容副本，保留用于追溯与旧链接；新装或升级应优先选择上方的 1.1.6 ARM64 包。它不会升级后端，实际功能版本始终以最终 Docker 镜像 digest 与 `/api/health`（或 `/api/version`）为准。每个 fpk 的最终字节数、SHA-256 见下表、Release 附件、侧车文件及 `docs/release-records/v1.1.6.json`。

### 2.1 最终 Windows 与 fpk 资产

| 资产 | 字节 | SHA-256 | 来源 |
| --- | ---: | --- | --- |
| `StreamVault-Setup-1.1.6.exe` | 48,946,057 | `b4a25c004a491d74b547ddf955d1e4465975e6c79bb94595f08aae07906b1985` | 最终代码树 `9390365`，与便携包同一 stage |
| `StreamVault-1.1.6.zip` | 66,421,466 | `a1e1a46d907ccd6b842c8cc144d103da91a8e2b1834df013964f1ab55d4b5dcb` | 最终代码树 `9390365`，2606 个条目 |
| `StreamVault_1.1.6_x86.fpk` | 363,336 | `791a60685875bf085f50ab01c8e002ea51b953f1fadeb47b262685070707b84a` | 仅入口壳，与首轮 1.1.6 同字节；不含业务后端；x86 仅模拟器验证 |
| `StreamVault_1.1.6_arm.fpk` | 363,325 | `ea9eae8a9dc910bbf235679366de4a85b278ef9019de43a4743b1049297e56c9` | 由真机验证的 1.1.5 ARM 入口模板升版重建的 1.1.6 入口壳；不含业务后端；维护者自有 ARM64 fnOS 应用中心从 1.1.5 实测升级为 1.1.6 / running |
| `StreamVault_1.1.5_arm.fpk` | 363,289 | `ab55bc928f75891b5571b5ee8de73b181588af3690b9c624ee4a509894a38309` | v1.1.5 历史入口壳的原字节兼容副本；不含业务后端 |

每个二进制都附 `.sha256` 侧车（共 5 份），另有总清单 `StreamVault-1.1.6-SHA256SUMS.txt`（458 字节，SHA-256 `fa4bb5b782b0de91eb8c3c61a57c5976fdb3c15a275fd38a00e306c38d06f19d`），其中五行覆盖最终 Windows 两件、两份 1.1.6 入口包及历史兼容副本。新 ARM64 侧车 `StreamVault_1.1.6_arm.fpk.sha256` 为 92 字节，SHA-256 `01af55c6fbb4050f12432fd0af9a7667402004bbab4321d4bd8ed656b593d494`。GitHub Release API 对全部 11 个上传资产（5 个二进制、5 个侧车、1 个总清单）报告的 `size` 与 `digest` 逐项和本地文件一致。

## 3. 复现构建

在项目根目录执行（源码树不提交 `vendor/`、`python` 运行时下载缓存或 `work/`，构建机需已有对应发布流水线输入）：

```powershell
python work\build_release_116.py
python work\verify_release_116.py
```

构建脚本断言：运行时与页面版本为 `1.1.6`；扫码轮询 POST 路由存在；反馈 POST 路由、`feedback.py`、前端反馈按钮与 README 反馈章节均在暂存目录；包内无 `runtime/`、`recordings/`、`.db`、`.log` 等开发数据；ZIP 全部条目 CRC 与暂存文件逐字节一致；安装包与便携包由同一 stage 生成。独立校验脚本核对侧车哈希、ZIP 版本与功能标记，并用解压后的内置 Python 实际运行 `--version`、`--diagnose`、无界面服务健康检查、扫码 POST 与反馈路由可达性。

## 4. 已验证范围（最终代码与发布产物）

- **本地离线回归（2027-01-02，最终代码）**：`PYTHONPATH=vendor python -S -m unittest tests.test_feedback tests.test_core tests.test_nas -v` → `Ran 22 tests ... OK (skipped=1)`，1 项 POSIX 专属 AES-GCM 用例在 Windows 宿主跳过；反馈报告／脱敏／路由 7 项通过，核心 10 项通过，NAS 相关 5 项中 4 项通过、1 项跳过。`python -m py_compile`、`node --check web/assets/app.js` 通过。
- **最终 Windows 构建与独立验证**：`build_release_116.py` 从提交 `9390365` 的工作树生成暂存目录并产出上表 ZIP、EXE；独立验证解压后确认 2606 个 ZIP 条目 CRC 与暂存文件逐项一致，含 `feedback.py`、`tests/test_feedback.py`、反馈路由与 `feedbackFab` UI 标记，不含 `runtime/`、数据库、日志、录像或构建脚本。用解压后的内置 Python 实跑 `--version`、`--diagnose`、无界面服务启动，`/api/health` 返回 `1.1.6`，`POST /api/bili/qr/poll` 返回 HTTP 200（合成 key），`POST /api/feedback/report` 返回 HTTP 200。验证结果见构建器的 `verify_release_116_report.json`；最终构建不含首轮旧 Windows 资产。
- **GitHub Actions 与镜像**：工作流 `NAS container · amd64 + arm64` 的 [run 53241673632](https://github.com/sadsaio/StreamVault/actions/runs/53241673632) 在提交 `93903653f47462047bea1f868b6a4e886d78d083` 上为 `push`、`completed/success`；两个 job「Python + encrypted vault + real container smoke」与「Publish verified multi-architecture GHCR image」均为 success。`ghcr.io/sadsaio/streamvault:nas-1.1.6` 与 `nas-latest` 的 OCI index digest 均为 `sha256:1493e7183ca754f03a56c1268f8875be5abd343dc4d2ad474210e9a0f005e237`；`linux/amd64` manifest `sha256:5edcd126efd377476bdaf72198e6d5e66b10d88145fe73082c1e11289f52d5e1`、config `sha256:0ea6028b4517f1e2a426678ada2fb753c2f039b326ebc1c50f638fe161bd3754`；`linux/arm64` manifest `sha256:857aa93b0cc29a67fce22a3d3e4632c47cdd4412a0b8177cb590c893f1be0624`、config `sha256:35b5c834e61cf51c262be7911a4cab826f6d9807fcb931c89eaaf995b228835e`。另含一个 attestation manifest。以上由 GitHub Actions 日志和直接向 registry 发起的只读校验交叉核对。
- **GitHub Release 发布验收**：正式 Release `v1.1.6`（id `507200779`）于 2027-01-02T03:37:12Z 发布，`draft=false`、`prerelease=false`、已设为 latest；tag 为指向 `9390365` 的轻量 commit tag。最终 **11 个附件（5 个二进制、5 个侧车、1 个总清单）** API 状态均为 `uploaded`，大小与 SHA-256 摘要逐项和本地文件一致；其中 `StreamVault_1.1.6_arm.fpk`（363,325B / `ea9eae8a…7e56c9`）及其 92B 侧车（`01af55c6…593d494`）和刷新后的 458B 总清单（`fa4bb5b7…8d06f19d`）为最终追加/替换，Windows 资产字节与旧容器 digest 不变。
- **维护者自有 ARM64 fnOS 最终运行验收**：升级前运行首轮 `1.1.6` 的本地 image ID `sha256:dbb9c9f03629f797950203264aeeedfe0761608cea177bae41c1c6ab08ebcbe1`，不含 `31509e0`。fnOS `imagePull` 对官方 `ghcr.io` 标签返回 errno `52428822`；改用 `ghcr.nju.edu.cn/sadsaio/streamvault:nas-1.1.6`，只读核对镜像站的 OCI index `Docker-Content-Digest` 同样为 `sha256:1493e718…f005e237` 后拉取成功。按审计过的原配置（`PUID=1000`、`PGID=1000`、`TZ=Asia/Shanghai`、`STREAMVAULT_AUTH=required`、端口 `8765`、`restart=always`、`/data` 与 `/recordings` 的 `rw` 绑定卷）重建，新容器实际运行于该镜像：本地 image ID `sha256:35b5c834e61cf51c262be7911a4cab826f6d9807fcb931c89eaaf995b228835e`（等于官方 arm64 config digest），RepoDigest `ghcr.nju.edu.cn/sadsaio/streamvault@sha256:1493e7183ca754f03a56c1268f8875be5abd343dc4d2ad474210e9a0f005e237`。实测新容器 `running (healthy)`、`/api/health` HTTP 200 且 `version=1.1.6`、`/assets/app.js` HTTP 200 且含 `feedbackFab`，两份 bind mount 的来源、目标与 `rw` 均保持。容器使用同摘要的镜像站标签，本机官方标签的旧记录不再被运行容器引用；镜像内容身份以 OCI digest 为准。该验收证明最终镜像已上线且反馈前端已随镜像提供，不等同于逐项人工操作新功能或真实直播流录像实测。
- **ARM64 桌面入口真机升级验收（入口元数据，不代替后端验证）**：维护者自有 ARM64 fnOS 在应用中心本地更新 `StreamVault_1.1.6_arm.fpk`，包指纹 `21f8d0cce00aebe87c339d28f4304a6790ec893fc6d7ac85f81849965bfa0271`；系统 `signature_missing` 提示后由维护者本地核指纹确认，任务 `1798862017567995116-streamvault` 进度到 100%，安装信息 `version=1.1.6`、`status=running`，应用中心界面显示当前版本 1.1.6。该入口仍只打开本机 Docker 容器 URL，不包含也不升级后端；后端的独立真机证据见上一条最终镜像验收，两者不能互相替代。
- **范围边界**：x86 fpk 只在本地 Linux 兼容模拟器验证；新 ARM64 1.1.6 fpk 在自有真机应用中心真实升级验收，但不等于其含业务后端或通过全部启动器/业务实流测试。历史 ARM 入口、最终容器真机运行与入口壳元数据升级是不同证据，未把模拟器结论写成真机结论；没有把写盘探针或静态功能标记说成真实直播录像、转码或上传全流程通过。

## 5. 已知边界

- B 站登录成功后的 Cookie 仅保存在当前运行实例的数据目录；是否需要重新扫码由 B 站会话有效期决定。自动化覆盖路由与轮询请求链路，不代替用户本人用手机扫码确认。
- 反馈报告仅在本机生成，脱敏为启发式，无法保证覆盖所有私有信息；预览是提交前最后一道人工检查。公开 Issue 可见，请勿附带未脱敏日志、Cookie、token、密码或个人路径。
- NAS 更换应用版本不会清除既有 `/data` 与 `/recordings`；升级前仍建议备份数据卷与配置。Docker 标签被重新指向新 digest 后，仅 `docker compose restart` 不会更新镜像，必须重新 pull 并重建容器。
- 最终 Windows 资产与 GHCR 镜像均未做商业代码签名；SmartScreen 或企业策略可能影响安装体验。
