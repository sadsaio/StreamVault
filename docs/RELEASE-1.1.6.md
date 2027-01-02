# StreamVault v1.1.6 · B 站扫码登录修复与双端同步发布

日期：2027-01-02。版本 `1.1.6`。Windows 桌面版（安装包与便携版）与 NAS 容器版（`linux/amd64`、`linux/arm64`）从此共用同一版本号。业务内核、数据模型、配置文件格式与界面布局不变。

## 1. 修复：B 站扫码登录一直停在“网络波动，稍后自动重试...”

### 根因

`streamvault/api.py` 的 `Api.routes()` 中，`/api/bili/qr/poll` 注册时漏写了 `methods=["POST"]`。Starlette 的 `Route` 默认只接受 `GET`，因此浏览器按设计用 `POST {"qrcode_key": ...}` 轮询时收到纯文本 `405 Method Not Allowed`。前端 `api()` 无法按 JSON 解析该错误，`pollQr()` 的 `catch` 把它统一显示成“网络波动，稍后自动重试...”。二维码本身已经生成，B 站扫码接口故障并非原因。

### 修复

- 路由改为 `Route("/api/bili/qr/poll",self.bili_poll,methods=["POST"])`，与前端以及 `BiliClient.qr_poll()` 的语义一致。
- 前端轮询失败提示改为“状态查询失败，稍后自动重试：<具体错误>”，不再把非网络错误伪装成网络波动。
- `tests/test_nas.py::RouteRegistrationTests::test_frontend_post_to_qr_poll_reaches_handler`：挂载真实 `Starlette(routes=Api(stub).routes())`，用 `TestClient.post("/api/bili/qr/poll", json={"qrcode_key":"synthetic-key"})` 断言 200、JSON 状态 `waiting` 以及 `qrcode_key` 原样传入处理函数。测试不访问 B 站、不使用真实账号或真实二维码 key。
- 修复提交：`0e50bda`（“Fix B站扫码登录轮询：/api/bili/qr/poll 注册为 POST 并补回归测试”）。

## 2. 双端统一为 1.1.6

| 位置 | 版本 |
| --- | --- |
| `streamvault/__init__.py` → `/api/version`、`/api/health`、`--version` | `1.1.6` |
| `streamvault/constants.py` | `1.1.6` |
| `web/index.html` 初始版本角标 | `v1.1.6` |
| Windows 安装包 / 便携包 | `StreamVault-Setup-1.1.6.exe` / `StreamVault-1.1.6.zip` |
| NAS 固定镜像标签 | `ghcr.io/sadsaio/streamvault:nas-1.1.6` |
| NAS 浮动标签 | `ghcr.io/sadsaio/streamvault:nas-latest`（同一构建） |
| `compose.yaml` / `Dockerfile` 默认版本 / smoke test 期望 | `1.1.6` |
| OCI label `org.opencontainers.image.version` | `1.1.6` |

`nas-1.1.5` 标签不被移动，继续对应上一版；要获得修复请使用 `nas-1.1.6` 或之后同步的 `nas-latest`。ARM64 桌面图标 `StreamVault_1.1.5_arm.fpk` 只是独立未签名入口壳，继续从 v1.1.5 Release 获取，不属于应用代码版本。

## 3. 发布产物与校验

- Windows 安装包：`StreamVault-Setup-1.1.6.exe`，Inno Setup 6.7.4（官方签名编译器）构建；沿用 v1.1.5 的 AppId，可按用户升级覆盖旧安装；内嵌官方 CPython 3.13.5 embeddable、`vendor/`、FFmpeg 与同一份应用源码。仍未做商业 Authenticode 代码签名。
- Windows 便携版：`StreamVault-1.1.6.zip`，与安装包由同一暂存目录生成；保留内嵌 Python、`vendor/` 等运行依赖，解压即可用包内 `python.exe` 启动，无需系统 Python。目录内不包含 `runtime/`、DPAPI 密文、日志、录像、测试数据库或构建脚本。
- NAS 镜像：`ghcr.io/sadsaio/streamvault:nas-1.1.6` 与 `:nas-latest`，同一 OCI 索引含 `linux/amd64` 与 `linux/arm64` 及构建 attestation。
- 每个 Windows 产物与 `.sha256` 侧车文件一并上传到 GitHub v1.1.6 Release；校验值以 Release 附件和 `.sha256` 为准。`sha256sum -c` 或 PowerShell `Get-FileHash -Algorithm SHA256` 均可核对。
- 复现 Windows 产物：在项目根目录运行 `python work\build_release_116.py`。脚本断言运行时/页面版本为 `1.1.6`、POST 路由存在、包内无 `runtime/`/`recordings/`/`.db`/`.log` 等开发数据，并逐文件校验 ZIP 内容与暂存目录一致。

## 4. 验证记录

- 本地回归（2027-01-02）：`python -S tests\test_core.py` → Ran 10 tests, OK；`PYTHONPATH=vendor python -S tests\test_nas.py` → Ran 5 tests, OK (skipped=1，跳过项为 POSIX 权限相关用例)；`python -m py_compile` 通过；`node --check web/assets/app.js` 通过；`python run.py --version` → `星舷录播 StreamVault 1.1.6`。
- 修复提交 `0e50bda` 的 GitHub Actions run `53237034276`（NAS container · amd64 + arm64）已通过真实容器烟测，并发布真实索引 `sha256:665f0551517d2b8a039bfbd2148a4c0a8a8a1d6b8082af8919704ced7456a211`。该次为版本号 bump 前的 `1.1.5` 标签构建，不代替下面的 `1.1.6` 发布验证。
- Windows 产物构建与独立校验（2027-01-02）：`work\build_release_116.py` 使用官方签名 Inno Setup 6.7.4 编译成功；便携 ZIP SHA-256 `2da4f4a57c32cac15fa19305d153195b3c19f4c8a11d390450632b9170b0c2ca`（66,402,658 字节），安装包 SHA-256 `bea87bf90c6f0677cd1ebdd483fcdc0557054acbd3afc4dcdb7e521b0a8efa98`（48,940,081 字节），两者 `.sha256` 侧车均独立重算一致；安装包 VersionInfo ProductVersion=`1.1.6`，按设计未做 Authenticode 签名（`NotSigned`）。
- 便携包独立复验：2604 个 ZIP 条目 CRC 全通过、0 个禁用开发文件，内嵌 Python 的 `run.py --version` 输出 `星舷录播 StreamVault 1.1.6`，`--diagnose` 报告 win32 / ffmpeg 可用；以该解压目录的内嵌运行时无界面启动后，`GET /api/health` 返回 HTTP 200 JSON `version:"1.1.6"`，`POST /api/bili/qr/poll` 携带合成测试 key 返回 HTTP 200 JSON（`ok:true,status:"expired"`，说明请求到达真实轮询处理而非 405 路由拒绝；未使用真实账号）；首页包含 `v1.1.6`。原始报告见 `work/verify_release_116_report.json`。
- `1.1.6` 的 GitHub Actions 镜像发布与用户自有 NAS 更新的最终验收结果见下方追加记录；不把未运行的远端检查写成通过。

## 5. 已知边界

- B 站登录成功后的 Cookie 仅保存在当前运行实例的数据目录；是否需要重新扫码由 B 站会话有效期决定。本次自动化验证覆盖路由与轮询请求链路，不代替用户本人用手机扫码确认。
- NAS 更换应用版本不会清除既有 `/data` 与 `/recordings`；升级前仍建议备份数据卷与配置。
