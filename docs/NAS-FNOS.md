# 飞牛 fnOS README · 部署与登录指南

## 首次登录先看这里

| 项目 | 值 |
| --- | --- |
| 访问地址 | `http://NAS_ADDRESS:8765/`（把 `NAS_ADDRESS` 换成你的飞牛局域网 IP 或主机名） |
| 首次管理员用户名 | `admin` |
| 首次管理员密码 | **`admin123`** |

**从本版起，全新安装的初始管理员口令固定为 `admin123`，不随每次安装随机变化。** 初始口令是公开的，只适合在可信局域网内完成第一次登录；**首次登录后请立即打开「设置 → NAS 访问保护（管理员登录）」改成只有你知道的强密码（至少 12 个字符）**。修改后旧会话失效、初始凭据文件自动删除；之后重启或升级不会把已修改的密码重置。已有安装已经设置的管理员凭据同样不会被覆盖。

StreamVault `1.1.7` 的 NAS 发行形态是一个**无桌面窗口的 Linux 容器**：浏览器访问暖纸色工作台，FFmpeg、Python、中文字体、streamget 与 yt-dlp 都在镜像内。它面向飞牛 fnOS（以及任何支持 Docker Compose 的 Linux NAS），不是把 Windows 安装包放进容器，也不需要 Wine、WebView2 或 Windows 许可证。

- 镜像：`ghcr.io/sadsaio/streamvault:nas-1.1.7`（版本固定）；`ghcr.io/sadsaio/streamvault:nas-latest`（随 main 主干更新）。
- 架构：`linux/amd64`、`linux/arm64`，由 GitHub Actions 构建并发布到 GHCR。
- 所有业务页面、API、录制与 OpenList 归档都留在同一个进程；容器只额外负责启动时降权、健康检查与重启。
- 仓库内 [`compose.yaml`](../compose.yaml) 是推荐部署入口，不需要克隆整套源码，也不需要在本机构建。

## 1. 准备目录

用 SSH 登录 NAS，或从 fnOS 的终端进入一个普通账号。下面以 `~/streamvault` 为例；想放到 `/vol1/1000/docker/StreamVault` 等位置时，自行替换并为该账号准备可写目录。

```bash
mkdir -p ~/streamvault/data ~/streamvault/recordings
cd ~/streamvault
curl -fL --retry 3 https://raw.githubusercontent.com/sadsaio/StreamVault/main/compose.yaml -o compose.yaml
```

也可以只从浏览器下载这一份 `compose.yaml`，在 fnOS 的 Docker / Compose 界面新建项目并粘贴内容。`data` 是应用数据库、配置、认证、日志所在卷；`recordings` 单独存放录像。两者都必须持久化，重建容器不会自动迁移或删除它们。

确认 fnOS 的架构与 Docker：

```bash
uname -m                  # x86_64 -> amd64；aarch64 -> arm64
docker --version
docker compose version
```

x86_64 与 ARM64 都使用同一个 Compose 文件；Docker 会自动拉取匹配架构的镜像。若系统只有旧版 `docker-compose`，可将下文命令中的 `docker compose` 改为带连字符的版本；也可以直接在 fnOS 的 Compose 项目界面执行同样的启动、日志与停止操作。

## 2. 启动

默认配置直接启动即可：

```bash
cd ~/streamvault
docker compose pull
docker compose up -d
docker compose ps
```

默认监听 `0.0.0.0:8765`，容器名 `streamvault`，重启策略 `unless-stopped`。首次启动会下载 / 解压镜像、创建环境并自检，通常几十秒；可用下面命令等待健康状态并观察日志：

```bash
docker inspect --format '{{.State.Health.Status}}' streamvault
docker compose logs --tail=80 -f streamvault
```

`healthy` 且日志出现“星舷录播后端启动”“录制引擎已启动”后，在同一局域网的浏览器打开 `http://NAS_ADDRESS:8765/`。把 `NAS_ADDRESS` 换成 NAS 的实际局域网 IP 或主机名；不需要给 NAS 配显示器。

### 可选：环境变量

需要在 Compose 项目旁新建 `.env` 时才写以下项；不改则全部取默认值。

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `STREAMVAULT_HTTP_PORT` | `8765` | NAS 对外 HTTP 端口；在 fnOS 设置反向代理后可改映射。 |
| `STREAMVAULT_BIND` | `0.0.0.0` | 主机监听地址。如果本机有反向代理，可改 `127.0.0.1` 避免绕过 TLS。 |
| `STREAMVAULT_DATA_PATH` | `./data` | 主机 `/data`：DB、配置、管理员哈希、加密密钥、日志。可改为绝对路径。 |
| `STREAMVAULT_RECORDINGS_PATH` | `./recordings` | 主机 `/recordings`：完成的录像、字幕与压制产物。可改为绝对路径。 |
| `PUID` / `PGID` | `1000` / `1000` | 容器后台进程与输出文件的数字 UID / GID。填 `id -u`、`id -g` 的数值，方便通过 SMB/ACL 访问录像。启动脚本会把 `/data` 递归和 `/recordings` 根目录归到该用户。 |
| `TZ` | `Asia/Shanghai` | 日志、计划录制与文件时间使用的时区。 |
| `STREAMVAULT_COOKIE_SECURE` | `0` | 登录 Cookie 是否仅通过 HTTPS 发送。**只有**用户已经通过可信 HTTPS 访问时才改 `1`；纯 HTTP 局域网保持 `0`，否则浏览器不会回传登录态。 |

例如：

```dotenv
STREAMVAULT_HTTP_PORT=8765
STREAMVAULT_DATA_PATH=/vol1/1000/docker/StreamVault/data
STREAMVAULT_RECORDINGS_PATH=/vol1/1000/docker/StreamVault/recordings
PUID=1000
PGID=1000
TZ=Asia/Shanghai
```

修改 `.env` 后执行 `docker compose up -d --force-recreate`。如果您的 fnOS 存储池把目录挂到其他路径，以实际挂载点为准，不要机械照抄示例路径。

## 3. 第一次登录

从 `1.1.5` 起，监听非回环地址默认强制管理员认证。全新安装（`/data/auth/nas_admin.json` 尚不存在）固定使用 **用户名 `admin`、初始密码 `admin123`**，不再随机生成。固定的公开初始口令不可当作长期密码：它只负责让首次部署可预期地登录，请立即改密。

首次启动会把它写入私有数据卷的 `/data/auth/initial_admin_password.txt`（文件本身为 `0600`，文件里给出同样的用户名和初始密码，便于核对），不会出现在浏览器或 API 响应里。终端查看：

```bash
docker exec streamvault sh -c 'cat /data/auth/initial_admin_password.txt'
```

打开 `http://NAS_ADDRESS:8765/`，用 `admin` / `admin123` 登录；随后到 **设置 → NAS 访问保护（管理员登录）** 修改为自己的强密码（至少 12 个字符）。修改成功会自动删除初始口令文件、轮换会话密钥并注销旧浏览器会话。密码以加盐 PBKDF2-HMAC-SHA256 校验值保存，不保存明文。

- **不要把初始文件、自己的密码、`/data/auth/session_secret` 或任何备份贴到 Issue、聊天或公开网盘。** 公开仓库只需要知道固定初始口令是 `admin123`，永远不需要知道修改后的私人密码。
- **已有安装不重置。** 升级或重启时只要 `/data/auth/nas_admin.json` 已存在，就沿用已保存的管理员凭据；只能通过当前密码验证后的改密接口更新，不会退回 `admin123`。
- 改密后不需要重启；以后管理员用户名、PBKDF2 校验值、会话密钥都从 `/data/auth/` 持久化读取。首次口令不读取 `STREAMVAULT_ADMIN_PASSWORD` 环境变量，也不接受随机回退，避免环境里遗留的旧值改变初始口令。
- 忘记密码时：先 `docker compose stop streamvault`，备份并移走主机数据卷的 `auth/nas_admin.json` 与 `auth/session_secret`，再启动会重新创建 **`admin` / `admin123`** 初始凭据。这是管理员权限级别的恢复操作，会让旧会话全部失效；不要把旧文件交给他人，恢复后立即改密。
- 不要把 `8765` 明文端口直接映射到公网；远程访问请用 VPN，或在反代终止 TLS 并设置 `STREAMVAULT_COOKIE_SECURE=1`。

## 4. 在飞牛上怎样使用

NAS 版保留与 Windows 版相同的浏览器工作台、暖纸 / 墨色 / 信号橙界面、监控录制、分片、录像库与播放、FFmpeg 压制、水印 / 时间戳 / ASS 弹幕、计划录制、OpenList 云归档与自动队列。界面通过浏览器访问，没有 Windows 原生标题栏或 WebView2，也没有浏览器弹窗式登录窗口。

| 项目 | NAS 容器现状 |
| --- | --- |
| 无界面运行 / 自动重启 / 健康检查 | 支持；`tini` 转发信号，后端直接运行在降权用户下。 |
| Python 3.13、FFmpeg + libx264/AAC、Noto CJK 字体、Node.js | 内置。 |
| 监控、录制、压制、字幕、OpenList 加密存储 | Linux 代码路径已接入；自动化工作流在真实容器内验证导入、运行状态、认证与媒体工具。 |
| B 站投稿 | NAS 镜像**没有内置 biliup 上传内核**；投稿页停留在“未配置上传内核”时只影响向 B 站投递，录制、压制、弹幕与 OpenList 归档仍可用。Windows 版有独立投稿内核。 |
| 硬件编码 | 默认软件编码 libx264/AAC，不要求直通核显；硬件加速不是本镜像的默认配置。 |
| 公网 | 默认是可信局域网自托管服务。没有内置 HTTPS，不应直接把 8765 明文映射到公网；远程访问请走 VPN 或正确配置 TLS 的反向代理。 |

OpenList 的管理员密码在 Linux 上使用 AES-256-GCM 加密后落盘，密钥文件与密文分开存放并限制为当前 UID 可读（目录/密钥 `0600`）。这避免 `/data` 备份里出现明文密码，但**不是硬件保险箱**：拥有整个数据卷与本机 root 权限的人仍可读取密钥，请限制 fnOS 共享权限并保护备份。接口仍只把凭据发往您填写的 OpenList 地址。

### 飞牛桌面入口（ARM64 / x86_64 可选安装壳）

只拉取 Docker 镜像不会自动在飞牛桌面创建图标。桌面入口 fpk 是**未签名的轻量安装壳**，由飞牛应用中心管理应用注册与图标，本身不包含业务后端；它的 manifest 记录入口的软件版本，但不决定容器镜像版本。可从 [v1.1.7 Release](https://github.com/sadsaio/StreamVault/releases/tag/v1.1.7) 取得两份同号入口包：

- `StreamVault_1.1.7_arm.fpk`（363,326 字节，SHA-256 `ea35b05df5654daa73977bdec670ef4843fa3621d2df2001a829514ace899f65`）：ARM64，`manifest` 的 `version` / `fpk_version` 均为 `1.1.7`、`platform=arm`、`source=thirdparty`。它沿用已验证的 1.1.6 ARM64 入口模板、更新版本元数据后重打包，仍只是入口壳，不包含业务后端。2027-01-02 在维护者自有 ARM64 fnOS 上，应用中心从已安装的 1.1.6 入口直接升级该包成功：系统提示 `signature_missing`（未做商店签名，本地核对指纹后由维护者确认继续），任务进度到 100%，安装信息返回 `version=1.1.7`、`status=running`，应用中心显示 1.1.7。**这只是入口升级**；同机后端容器另行升级与验收见下文。
- `StreamVault_1.1.7_x86.fpk`（363,334 字节，SHA-256 `42c64dc816eb3a4ed0fbae9b71c2028556bd0a56c8c9758b51176012afd3bc09`）：x86_64／AMD64，仅在本地 Linux 兼容模拟器验证 install/config/start/stop 钩子与启动器，**不是 x86 飞牛真机实测**。

本 Release 还保留 `StreamVault_1.1.5_arm.fpk` 作为历史入口壳的逐字节兼容副本，方便仍引用旧文件的用户；新装或升级应优先用上面的 1.1.7 ARM64 包。v1.1.6 的 fpk 只保留在 v1.1.6 Release 历史记录，不移动、不改写。所有这些入口都打开本机 Docker 容器提供的 `http://127.0.0.1:8765/`，不会替代或升级后端。应用中心显示 1.1.7 只证明入口包元数据已更新；实际功能版本始终以 `docker inspect` 的镜像 digest 和 `/api/health`（或 `/api/version`）为准。每个 fpk 的 SHA-256 见 Release 的 `.sha256` 侧车、发布说明及发布记录。

1. 先用本指南第 1–3 节把 Docker 服务启动好，确认 `http://NAS_ADDRESS:8765/api/health` 返回 `ok: true`。
2. 在 fnOS 应用中心选择手动安装本地 fpk。该包是本地构建、**没有商店签名**；如果系统提示“签名缺失/未验证”，这是实际状态，仅在核对哈希且你信任该来源时继续。这里没有绕过或伪造飞牛签名。
3. 桌面会出现带 StreamVault 原始品牌图标的「星舷录播」。点击后由飞牛打开本机 `http://127.0.0.1:8765/`，进入 NAS 管理员登录页。若图标没有立即出现，刷新桌面或重新登录；也可在应用中心查看 `streamvault` 的安装项。

**边界要讲清楚**：fpk 只负责应用注册、桌面图标和打开 URL，供 fnOS 保持一个 `sv-launcher` 状态进程；**实际录制后端、数据与升级都由 Docker 容器 `streamvault` 管理，不是 fpk 内又打包了一套 Python 服务**。因此启停/卸载这个桌面入口不等于启停/删除容器或数据；请在 fnOS Docker 中操作 `streamvault`。容器创建策略若为 `--restart unless-stopped` 或 `always`，NAS 重启后由 Docker 自动拉起，不依赖打开桌面图标。

已验证范围要分开说：维护者在自己的 ARM64 飞牛设备上用 1.1.5 ARM64 入口 fpk 完成真实安装：应用中心安装进度 100%、桌面列表出现「星舷录播」且图标资源与包内 256px 品牌图一致，点击可打开带 NAS 专属登录页的真实 `8765` 服务；同时容器为 `running (healthy)`、重启策略 `always`、`/data` 与 `/recordings` 绑定到宿主机持久目录。**1.1.6 x86 fpk 只在本地 Linux 兼容模拟器中完成了 install/config/start/stop 钩子与启动器验证，不是 x86 飞牛真机实测**；它与 ARM64 入口共用同一套未签名应用注册、图标资源和 URL 打开机制，权限配置保持 `run-as=package`、用户／组 `streamvault`，没有新增 `data-share` 或额外目录权限。**1.1.6 ARM64 fpk 已在维护者自有 ARM64 fnOS 应用中心完成真实增量升级**：从 1.1.5 入口升级为 `version=1.1.6`、`running`，验证的是入口壳的签名提示、指纹确认、应用注册/元数据更新与运行状态；它不是后端功能实测。1.1.6 ARM64 容器镜像在同一台真实 ARM64 飞牛设备上的独立运行验收（最终镜像 digest、健康、UI 标记、绑定卷）见 Release 发布记录。

**v1.1.7 真机验收（2027-01-02）**：维护者在同一台自有 ARM64 fnOS 上完成两层独立升级。① 原生应用中心入口：从 1.1.6 升级 `StreamVault_1.1.7_arm.fpk` 成功，安装任务 `progress=100`，安装信息为 `version=1.1.7`、`status=running`（`docker=false` 的原生入口壳）；它仍只验证入口注册、签名确认、元数据刷新和运行状态。② Docker 后端：经解析到已核验 OCI 索引 digest 的镜像源拉取 `nas-1.1.7`，新镜像 ID `sha256:88a0825ed7a04bfe492e1210618cee9f28e0129ce858386eae175c55abfc6b9c`，保留原 `/data`、`/recordings`、环境变量、端口与 `always` 重启策略重建容器；新容器 `running` 且 Docker health `healthy`，`/api/health` 返回 `version=1.1.7`、`ok=true`，登录页面主脚本 HTTP 200。旧 1.1.6 镜像保留可回滚。本次发布未把 x86_64 fpk 变成真机验证，也未在 1.1.7 上重新长时间实流录制，不能把健康与回归测试外推为全链路实测。

## 5. 运维与升级

```bash
cd ~/streamvault
docker compose logs --tail=100 streamvault       # 应用日志
docker logs streamvault                          # 含启动脚本信息；UID/GID 由 CI 直接读 /proc 校验
docker stats --no-stream streamvault             # CPU / 内存
docker compose restart streamvault               # 保留卷
docker compose down                              # 停止并移除容器，不删除绑定目录
```

**升级到 v1.1.7（2027-01-02）**：先备份数据卷与录像索引，再执行 `docker compose pull && docker compose up -d`。`nas-1.1.7` 与 `nas-latest` 的最终 OCI index digest 为 `sha256:e03cab396dcf806a474e2f063e3be1cea2dd2c05560f66b96c8bfa47fa2f1e9e`；amd64 config digest `sha256:57be61cb89c62605aa630ed7fe409336d5f3a8dd335133d715dd32bce80e44d8`，arm64 config digest `sha256:88a0825ed7a04bfe492e1210618cee9f28e0129ce858386eae175c55abfc6b9c`。维护者自有 ARM64 fnOS 上，直接从官方 `ghcr.io` 拉取曾返回 `errno 52428822`；改用 `ghcr.nju.edu.cn/sadsaio/streamvault:nas-1.1.7`（解析出同一 e03cab… 索引 digest）后拉取成功，Docker 镜像 ID 为 `sha256:88a0825e…`。随后停止并移除旧容器、以新镜像重建同名 `streamvault` 容器并保留原绑定，新容器 running/healthy，`/api/health` 显示 `1.1.7`。仅 `restart` 不会换镜像；请核对 OCI digest 或本机镜像 ID 后再重建。

**v1.1.6 的历史记录**：先备份数据卷与录像索引，执行 `docker compose pull && docker compose up -d`。固定版本标签适合稳定运行；`nas-latest` 随 main 自动发布，升级前请阅读提交说明。**v1.1.6 曾以同一版本号重打以纳入悬浮一键反馈**：`nas-1.1.6` / `nas-latest` 的最终 OCI index digest 为 `sha256:1493e7183ca754f03a56c1268f8875be5abd343dc4d2ad474210e9a0f005e237`。若本机运行的是首轮 1.1.6（本地 image ID `sha256:dbb9c9f03629f797950203264aeeedfe0761608cea177bae41c1c6ab08ebcbe1`），仅 `docker compose restart` 不会换镜像；请重新 `pull`，确认新镜像 ID 为 `sha256:35b5c834e61cf51c262be7911a4cab826f6d9807fcb931c89eaaf995b228835e` 后用新镜像重建容器，并保留原有数据卷。版本 `1.1.6` Windows 桌面版和 NAS 版共用 API / 数据模型，但 Windows DPAPI 密文不能直接解密到 Linux，迁移时建议将既有数据放在单独目录，重新在 NAS 上录入 OpenList 凭据；不要把旧安装器或 `.exe` 挂进容器。

### 端口或权限排错

- `port is already allocated`：改 `STREAMVAULT_HTTP_PORT`，或确认 8765 未被其他容器占用。
- 日志 `无法写入 /data` / UID 校验失败：检查 `.env` 中 PUID / PGID 是否为数字 1–60000，并确认数据卷位于支持 Linux 权限的本地文件系统。容器入口需要 chown（Compose 已授予最小 `CHOWN/SETUID/SETGID`，其他能力全部移除）。
- 大量历史数据导致首次启动较久：入口会递归给 `/data` 修正属主，可能随 SQLite、日志与缓存体量变慢；录像目录只处理根属主，不遍历全部录像。
- 登录页循环或 Cookie 不保存：先确认使用 `http://NAS_ADDRESS:8765` 且 `STREAMVAULT_COOKIE_SECURE=0`；只有配置 HTTPS 后启用 Secure。不要把含特殊字符的密码粘贴到 shell 变量。
- 云归档凭据加密异常或密钥丢失：停止容器，保留 `/data` 整卷备份再调查，不要删除 `openlist_secret.*` 后继续写入。
- OpenList 表单连接报错：容器里的 `127.0.0.1:5244` 指容器自己，不是 NAS 主机。请把 OpenList 地址改成 NAS 可访问的局域网地址（例如 `http://NAS_IP:5244`，`NAS_IP` 换成实际地址），并确认 OpenList 监听地址允许 NAS 访问。v1.1.7 修复了连接失败被 `TypeError` 掩盖的回归：真正不可达时会明确提示连接失败/超时，而不是误报 OpenList 账号或网盘权限错误。

### 常见问题：fnOS 显示“暂无授权记录”／可访问文件列表为空，是否意味着不能写盘或不能录制？

**不代表不能写盘，也不等于不能录制。** 2027-01-02 在自有 fnOS 的 v1.1.6 新版容器上检查：`streamvault` 服务以 `uid=1000(streamvault)` 运行，`/data` 与 `/recordings` 是 btrfs `rw`、带 trim/ACL 的 bind mount，并非只读或权限不足；以同一 UID 在 `/recordings` 实际执行写入、读回、删除探针全部成功，`/data/streamvault.db` 的 mtime 持续推进。同一 NAS 上，作为对照的原生 `bililive-go 0.8.2` 对 fnOS 的 `authorization-paths?appName=` 查询同样返回空，但仍可正常写自己的应用数据目录；说明“可访问文件／授权记录为空”是 fnOS 侧记录或展示状态，不能单独用来判定 Docker 绑定卷的读写权限，也不是本应用走 ACL 授权门控的证明。

**验证边界**：已实测的是容器健康运行、服务 UID 与挂载属性、`/recordings` 文件写入／读回／删除以及 SQLite 数据文件持续写入这条存储链路。当时测试库内 `tasks=1` 但直播源离线、`recordings=0`，因此**还没有完成真实直播流自动启动录制并把录像文件落盘的端到端实测**；不要把写盘探针等同于实流录像已通过。若界面仍提示无法保存，请按本节上方条目检查 `/data`、`/recordings` 的实际挂载和属主、磁盘余量，并查看容器日志中的具体写入错误，而不是仅凭“无授权记录”下结论。本次发布没有为了这个提示新增 `data-share` 或改变权限配置，以免引入未经真机验证的安装目录副作用。

## 6. 可信度与复现验证

NAS 容器不是仅凭 `Dockerfile` 语法推断可用。仓库工作流 [`.github/workflows/nas-image.yml`](../.github/workflows/nas-image.yml) 在 Linux 上：

1. 用 Python 3.13 安装 `requirements-nas.txt`，运行完整单元/集成回归，包括 POSIX AES-256-GCM 圆环与篡改拒绝。
2. 真正 `docker build` amd64 镜像，以非默认 UID/GID、`no-new-privileges` 与仅三个文件属主相关 capabilities 启动。
3. 检查后台 Python 进程实际 UID/GID、数据卷属主、密钥文件 `0600`、FFmpeg 的 libx264/AAC、Noto CJK 字体、Node.js 及 streamget / yt-dlp 导入。
4. 用无第三方依赖的黑盒 HTTP 脚本 [deploy/nas/smoke_test.py](../deploy/nas/smoke_test.py) 对运行中的真实容器测试匿名拒绝、防缓存头、Cookie、错误口令限速、正确登录、改密、旧会话失效、退出、诊断与云归档加密标签。
5. 仅验证通过后才构建并推送 `linux/amd64` 与 `linux/arm64` 镜像清单到 GHCR。

边界：自动化真实执行的是 amd64 容器并通过多架构构建清单发布 arm64；维护者另外在一台真实 ARM64 飞牛设备上实际完成了镜像拉取、容器健康检查、管理员登录页、fpk 图标与点击打开验收。这不等于已覆盖每一种飞牛硬件或所有外设。当前自动化不等于实际公网推流平台、长时间录制、硬件转码或 B 站上传任务已在 NAS 全量兼容；这些应以实际功能回归为准。镜像未包含 Windows 商业签名或杀软认证。GitHub Actions 的运行记录和 GHCR 清单是构建与测试状态的事实来源。

## 许可

StreamVault 项目源代码为 MIT；镜像中的 Python、FFmpeg、Noto 字体及其他依赖各自遵循其许可。参见仓库 [`LICENSE`](../LICENSE) 与 [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md)。本文件提供部署与运维说明，不改变任何第三方许可。
