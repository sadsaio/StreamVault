# StreamVault v1.1.7 · Windows / NAS 统一发布说明

日期：2027-01-02。版本：`1.1.7`。Windows 桌面版（安装包与便携版）、NAS 容器版（`linux/amd64` / `linux/arm64` 与多架构索引）、以及飞牛 fnOS 的 ARM64 / x86_64 桌面入口壳统一升级到同一版本。本版是一次新的补丁发布：修复 v1.1.6 中连接 OpenList 失败时后端错误包装自身抛出 `TypeError` 的回归，并同步刷新全部应用与入口产物；`v1.1.6` 的固定镜像标签与历史 Release 资产不移动。v1.1.6 的原有扫码登录、悬浮反馈与云归档功能保持不变。

## 1. 本版修复与行为

### 1.1 OpenList 连接错误不再被 TypeError 掩盖

- 现象：在「连接 OpenList」表单提交后，页面出现 `TypeError: OpenListClient._failure() got an unexpected keyword argument 'transient'`。这掩盖了真正的连接问题，也不代表 OpenList 的账号、密码或网盘权限错误。
- 根因：`streamvault/openlist.py` 的 `OpenListClient._failure()` 原型没有接收 `transient`，但连接失败与超时分支在构造可读错误时传入了该关键字参数。结果异常处理路径自己抛出了 `TypeError`，而不是返回业务层认识的 `OpenListError`。
- 修复：`_failure(self, message: str, code=None, http_status=None, auth=False, transient=False) -> OpenListError` 显式接收并保留 `transient`、`auth` 等语义。除调用方传入外，HTTP 429、500、502、503、504 或业务码 `>= 500` 也归为可重试；原异常链由调用处 `raise ... from exc` 保留。
- 现在连接被拒绝等错误显示 `无法连接 OpenList：ConnectionError`（同类网络异常保留其类型名，例如 `TimeoutError`），超时显示 `连接 OpenList 超时，请检查 NAS 与端口`；上传阶段连接中断使用专门的 `上传连接中断` 提示。`OpenListError` 保存 `code`、`transient`、`http_status`，页面可以展示真实原因并区分是否适合重试。
- **NAS 用户注意**：容器里的 `127.0.0.1:5244` 指容器自己，不是 fnOS 主机或另一台运行 OpenList 的设备。请填写 NAS 实际可访问的局域网地址（例如 `http://NAS_IP:5244`），并确认 OpenList 监听地址允许 NAS 访问。改成局域网地址后，若网络确实不可达，v1.1.7 会如实提示连接失败而不是 TypeError；修复本身不会自动启动 OpenList 或改动其密码。

### 1.2 新增三项回归

`tests/test_nas.py` 新增并随 Windows 便携版、源码树和容器测试一起交付：

- `test_connection_error_wrapped_as_transient_openlisterror`：连接拒绝被包装为 `transient=True` 的 `OpenListError`，不抛 `TypeError`，保留原异常链。
- `test_timeout_is_transient_openlisterror`：超时提示包含检查 NAS 与端口的说明，并标为可重试。
- `test_upload_connection_error_uses_upload_message`：上传连接中断显示专门的「上传连接中断」提示。

### 1.3 版本统一

| 位置 | v1.1.7 取值 |
| --- | --- |
| `streamvault/__init__.py` → `/api/version`、`/api/health`、`--version` | `1.1.7` |
| `streamvault/constants.py` | `1.1.7` |
| `web/index.html` 初始版本角标 | `v1.1.7` |
| `Dockerfile`、`compose.yaml`、容器烟测期望 | `1.1.7` |
| Windows 安装包 / 便携包 | `StreamVault-Setup-1.1.7.exe` / `StreamVault-1.1.7.zip` |
| fnOS 桌面入口 fpk | `StreamVault_1.1.7_arm.fpk` / `StreamVault_1.1.7_x86.fpk`（仅入口壳，manifest `version` 与 `fpk_version` 为 `1.1.7`） |
| GHCR 固定标签 / 浮动标签 | `ghcr.io/sadsaio/streamvault:nas-1.1.7` / `:nas-latest` |
| OCI label `org.opencontainers.image.version` | `1.1.7` |

## 2. 发布产物

### 2.1 Windows 桌面版

- `StreamVault-1.1.7.zip` 与 `StreamVault-Setup-1.1.7.exe` 来自同一份 **2,607 条目、未压缩总计 170,740,664 字节**的暂存目录（顶层含 `python`、`vendor`、`streamvault`、`web`、`tests` 与许可证/说明）。便携包内嵌 Python，无需系统 Python；不包含 `runtime/`、DPAPI 密文、日志、录像或测试数据库。
- 安装包由 Inno Setup 6.7.4（官方签名编译器）生成，沿用 v1.1.5 的 AppId `{749725AA-62B2-48F0-ADAF-B3BD374E5DB5}`，支持按用户原位升级；当前产物没有商业 Authenticode 代码签名，SmartScreen 可能提示未知发布者，请核对 SHA-256。
- 每个产物附同名 `.sha256` 侧车；另有 `StreamVault-1.1.7-SHA256SUMS.txt` 总清单覆盖五个二进制。

### 2.2 最终资产与 SHA-256

| 资产 | 字节 | SHA-256 |
| --- | ---: | --- |
| `StreamVault-1.1.7.zip` | 66,433,958 | `59c4967bfd9b65bbab2a494644774badcce800d11b8d75973eae02c645f10364` |
| `StreamVault-Setup-1.1.7.exe` | 48,960,258 | `8f99ff25c230b147cee5495a9dd50addf6cc6a65826692675299978570c83cda` |
| `StreamVault_1.1.7_x86.fpk` | 363,334 | `42c64dc816eb3a4ed0fbae9b71c2028556bd0a56c8c9758b51176012afd3bc09` |
| `StreamVault_1.1.7_arm.fpk` | 363,326 | `ea35b05df5654daa73977bdec670ef4843fa3621d2df2001a829514ace899f65` |
| `StreamVault_1.1.5_arm.fpk`（历史入口兼容副本） | 363,289 | `ab55bc928f75891b5571b5ee8de73b181588af3690b9c624ee4a509894a38309` |

`StreamVault-1.1.7-SHA256SUMS.txt` 为 458 字节，SHA-256 `1ca6fde77128d04f6060af3f463a920f9dd20409eaee7ea9f9fb4d8ae1b98b0a`；五行分别对应上表五件，文件内容为各行的 SHA-256 与文件名。Windows 安装包与便携包各附一个 `.sha256` 侧车：`StreamVault-1.1.7.zip.sha256`（89 字节）的 SHA-256 为 `e4b256996584a86b30ff430590702a5c49b9a3cfe2311fe3ff79a212b450d955`，`StreamVault-Setup-1.1.7.exe.sha256`（95 字节）的 SHA-256 为 `76568570dc8e180a1a680b39e2e6ca27033fa68483ee425ce8cbce647973da23`。两份新 fpk 侧车为 92 字节：x86 的 SHA-256 为 `bf4282a578f54f066a708ed4e58878dda1d3832446dbe1049de029736516ce71`，ARM 为 `99d95fcc84180e87221ccefedec36b6c055da95bafba5441f2637bb64199bb68`；历史 `StreamVault_1.1.5_arm.fpk.sha256` 为 `d4aff03ce46c64c31dd39ff025d3144f722b319c774f6f67319eb903b44ea003`。

### 2.3 NAS 多架构容器

GHCR 由最终源码提交经 GitHub Actions `NAS container · amd64 + arm64` 从零构建并推送。`nas-1.1.7` 与 `nas-latest` 指向同一 OCI 索引：

```text
ghcr.io/sadsaio/streamvault:nas-1.1.7
ghcr.io/sadsaio/streamvault:nas-latest
└── OCI index  sha256:e03cab396dcf806a474e2f063e3be1cea2dd2c05560f66b96c8bfa47fa2f1e9e
    ├── linux/amd64 manifest sha256:3009ae0923ded0489eaddcd47237278f835ff41bed4b79a7c1d57df02836df95
    │   └── config sha256:57be61cb89c62605aa630ed7fe409336d5f3a8dd335133d715dd32bce80e44d8
    └── linux/arm64 manifest sha256:d113434287eee45515ce9a7906ce8293daedbea7273cfc6dc290839fe3dbbb22
        └── config sha256:88a0825ed7a04bfe492e1210618cee9f28e0129ce858386eae175c55abfc6b9c
```

索引中还包含两个架构平台的 attestation manifest；实际运行镜像为上面两个平台条目。两个标签均经 GHCR 查询返回 HTTP 200，且 `Docker-Content-Digest` 均为 `sha256:e03cab396dcf806a474e2f063e3be1cea2dd2c05560f66b96c8bfa47fa2f1e9e`。

`nas-1.1.6`、`nas-1.1.5` 等旧固定标签不移动。升级已有 NAS 时仅重启不会拉取新镜像：请拉取 `nas-1.1.7` 并核对摘要，然后以新镜像重建 `streamvault` 容器，继续使用原 `/data` 与 `/recordings` 绑定目录。

### 2.4 fnOS 入口壳（不承载业务后端）

- **`StreamVault_1.1.6_x86.fpk` / `StreamVault_1.1.6_arm.fpk` 的历史包**只作为上一版发布记录保留在 v1.1.6 Release，不移动、不改写哈希。
- **`StreamVault_1.1.7_x86.fpk`**：x86_64／AMD64 入口，manifest `platform=amd64`、`appname=streamvault`、`version=fpk_version=1.1.7`。由已验证的 ARM 结构模板重打包，在本地 Linux 兼容模拟器完成 install/config/start/stop 钩子与启动验证，**不是 x86 飞牛真机实测**。
- **`StreamVault_1.1.7_arm.fpk`**：ARM64 入口，manifest `platform=arm`。维护者自有 ARM64 fnOS 真机已通过文件上传/应用中心任务，把入口从 1.1.6 实际升级为 1.1.7：安装任务进度 100%、应用状态 `running`。它仍只是桌面入口壳，业务后端由下面的真实容器单独验证。
- 两个新入口均为未签名的本地包；安装时飞牛可能提示 `signature_missing`，需要核对本说明与 Release 的 SHA-256 后由维护者确认。它们沿用 `run-as=package`、用户/组 `streamvault`，资源仅声明 `port-config` 与 `systemd-unit`，不新增 `data-share`、不改权限模型，也不包含后端程序或用户数据。
- `StreamVault_1.1.5_arm.fpk` 是历史 v1.1.5 图标来源的逐字节副本，仅便于旧链接，不升级后端。应用中心显示 `1.1.7` 只说明入口包元数据为 1.1.7；**实际录制后端版本以 Docker 镜像 digest、`/api/health` 与 `/api/version` 为准**。

## 3. 已验证范围

- **源码与离线回归**：最终源码树 `PYTHONPATH=vendor python -S -m unittest discover -s tests -v` → `Ran 25 tests … OK (skipped=1)`；跳过的是仅 POSIX 拥有的 AES-GCM 分支，Linux CI 真实容器覆盖。`tests/test_nas.py` 包含上述 3 个新增 OpenList 回归。
- **Windows 产物独立校验**：`work/verify_release_117.py` 在解压的便携包内用实际内置 Python 执行 `--version` / `--diagnose` / 无界面服务健康检查 / `POST /api/bili/qr/poll` 路由 / 内置打包版 `tests.test_nas`；报告 `ok=true`。实际内置解释器跑打包版 NAS/OpenList 测试 `Ran 8 tests … OK (skipped=1)`（1 项 POSIX AES-GCM 在 Windows 跳过），`/api/health` 返回 `version=1.1.7`，扫码 POST 返回 200 JSON，ZIP 2607 条目 CRC 全通过且无禁止开发数据。
- **容器构建链**：GitHub Actions run [53258784170](https://github.com/sadsaio/StreamVault/actions/runs/53258784170)，head `bc2598f8cf38f01ee095193aa8687af8ccf31ba7`，最终结论 `success`（2027-01-02T06:14:23Z 创建，06:19:51Z 完成）。验证作业真实构建容器并运行加密库/烟测（`success`，06:15:31Z）；发布作业产出上面的多架构索引（`success`，06:19:51Z）。
- **自有 ARM64 fnOS 真机**：后端侧，官方 `ghcr.io` 索引 e03cab… 的 arm64 config digest 为 `sha256:88a0825e…`；fnOS 直接拉官方仓库曾返回 `errno 52428822`，改用解析到同一 OCI 索引 digest 的 `ghcr.nju.edu.cn` 镜像源后拉取成功，Docker 镜像 ID 为 `sha256:88a0825ed7a04bfe492e1210618cee9f28e0129ce858386eae175c55abfc6b9c`。保留原挂载、环境变量、端口和重启策略重建 `streamvault` 容器，新容器 running 且 Docker health `healthy`，`/api/health` 返回 `{"ok":true,"status":"ok","service":"streamvault","version":"1.1.7","auth_required":true}`，登录页面主脚本 HTTP 200。入口侧，1.1.7 ARM fpk 从 1.1.6 升级成功并显示 `1.1.7 / running`。旧 1.1.6 镜像保留用于回滚。
- **未重做的验证**：没有在本轮重新进行真实直播流长时间录制、转码或 B 站投稿；这些属于继承功能，不将本轮健康检查/单测外推为全链路实测。x86 fpk 仍是模拟器验证而非真机。无商业代码签名。fnOS 曾对直接官方 `ghcr.io` 拉取返回 `errno 52428822`，故适用时使用解析出同一已核验 OCI digest 的镜像源；具体实测见发布记录。

## 4. 复现与发布记录

```powershell
python work\build_release_117.py
python work\repack_fpk_117.py
python work\verify_release_117.py
```

机器可读事实、各阶段构建报告、GitHub Release 资产 API 核对、OCI 平台 manifest/config 摘要与 NAS 升级前后状态见 [`docs/release-records/v1.1.7.json`](release-records/v1.1.7.json)。v1.1.6 的历史详情见 [`docs/RELEASE-1.1.6.md`](RELEASE-1.1.6.md)。
