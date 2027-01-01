# StreamVault Flat · Signal Ember 高密度验收（v1.1.4）

日期：2027-01-01。本版回应用户反馈：“你的所有部件都太大了，空白太多的感觉”。保留 v1.1.3 的暖纸、墨色、象牙白、朱橙配色与全局 0 圆角，只调整宽屏桌面上的组件尺寸、间距和留白；不改变业务逻辑、接口、DOM 事件、录制、播放、投稿或云归档功能。原生窗口标题栏及系统最小化、最大化、关闭按钮保持原样。

## v1.1.4 高密度修订

- `web/assets/flat-ui.css` 末尾追加 `v1.1.4 · HIGH-DENSITY DESKTOP`，全部规则限定在 `@media (min-width:1121px)`。没有使用 `zoom`、`transform:scale()`、浏览器缩放或粗暴全局字号压缩；改的是组件自身的宽高、内边距、间距、圆规尺寸和字阶。平板/手机断点仍沿用原有布局。
- 桌面壳层：侧栏 240 → 204px，品牌块高 71 → 54px，导航项高 46 → 38px，主内容顶部栏高 111 → 82px，页面标题 32 → 29px（概览页 29px），内容区内边距收紧为上下 10px、左右 32px、底部 36px。
- 控件：常规按钮高 36 → 34px，小按钮 32 → 30px，微型按钮 28px；输入框/下拉 42 → 38px；图标底板 48 → 38px；面板内边距由 24–26px 收紧到 18–21px。
- 概览：Hero 292 → 236px，统计卡 142 → 110px，统计数字 36 → 30px，任务卡头像 44 → 40px。
- 录像库：封面 184×104 → 152×86px，条目 134 → 108px。
- B 站投稿：左账户面板 247 → 203px，双栏间距收紧，账户区与二维码仍完整可用。
- 云归档：主控 Hero 174 → 139px（深墨底未变），统计条 125 → 98px，归档偏好面板与云端目录条目同步收紧；整页内容高度 1320 → 1038px。
- 设置与日志：设置输入高 38px，字段间距和卡片内边距同步收紧，底部粘性保存条 66 → 56px；日志行仍为三列对齐，消息字号约 12.3px、单行高约 19px。

## 前后实测（真实 Edge 149，1440×1000）

| 视图 / 组件 | v1.1.3 | v1.1.4 | 变化 |
| --- | ---: | ---: | ---: |
| 侧栏宽 | 240px | 204px | −15.0% |
| 顶部栏高 | 111px | 82px | −26.1% |
| 概览 Hero 高 | 292px | 236px | −19.2% |
| 概览统计卡高 | 142px | 110px | −22.5% |
| 概览统计数字字号 | 36px | 30px | −16.7% |
| 录像条目高 | 134px | 108px | −19.4% |
| 录像封面 | 184×104px | 152×86px | 宽 −17.4% |
| B 站左面板高 | 247px | 203px | −17.8% |
| 云归档主控卡高 | 174px | 139px | −20.1% |
| 云归档统计条高 | 125px | 98px | −21.6% |
| 云归档整页内容高 | 1320px | 1038px | −21.4% |
| 设置页整页内容高 | 4693px | 3843px | −18.1% |
| 设置首卡高 | 832px | 704px | −15.4% |
| 设置保存条高 | 66px | 56px | −15.2% |

概览、录像库、B 站单页本已填满 1000px 视口，整页高度不变，但主要卡片、封面、面板占用减少约两成。设置页字段很多，3843px 是完整表单内容长度，不是视口溢出；桌面截图是首屏，底部状态由交互脚本检查。日志页因当前日志条目内容与基线不同，没有用整页高度作夸口式对比，只验收实际行高、内边距与可读性。

## v1.1.4 验收

| 验收项 | 结果 |
| --- | --- |
| 启动版本 | 隔离开发实例 `GET /api/version` 返回 `1.1.4`；`GET /api/cloud/status?refresh=1` 返回已连接且存储为 `baidu`。 |
| 六视图真实浏览器 | `ui_flat_audit.mjs` 重新接入 v1.1.4 实例：概览、录像库、B 站、云归档、设置、运行日志全部截图；`over=[]`、`large=[]`、`ERRORS=[]`，活动样式表只有 `flat-ui.css`。 |
| 紧凑与结构 | `density_after.json` / `v114_ui_audit.log` 验证上述尺寸、换行和边界。1440px 下主标题不再因原始 OpenList 版本号过长而撑成多行巨块；播放器、上传弹窗、连接设置都正常显示。 |
| 直角保持 | 追加规则后重新运行 `square_radius_audit.mjs`，六个视图所有可见控件、伪元素的圆角实测 `nonzero: []`；未重新引入阴影、渐变或圆角。 |
| 交互回归 | `ui_flat_interactions.mjs` 退出 0：空任务校验 Toast、B 站投稿弹窗、录像预览 `readyState=4 / duration=11 / videoWidth=640 / error=null`、OpenList 连接设置弹窗、设置页、日志筛选与账号面板均通过；`RUNTIME_ERRORS=[]`。 |
| 响应式 | `ui_flat_responsive.mjs` 的 42 组检查（14 个宽度 × 3 个主要视图）`overflow_true=0`，最终 `ALL_NO_HORIZONTAL_OVERFLOW true`；360–1100px 仍走原平板/手机规则。 |
| 离线核心回归 | `python -S tests\test_core.py`：10 项全部通过（0.008s）。 |
| 功能边界 | 本轮没有改 `app.js` 事件与渲染逻辑、`cloud.js`、Python 后端、录制格式或接口；只追加 CSS，更新版本字符串、文档、截图与发布包。 |

## 设计取舍与历史

v1.1.1 的冷白/蓝灰被用户否决；v1.1.2 恢复 Signal Ember 暖纸/墨色/象牙白/朱橙辨识度；v1.1.3 把所有圆角统一为 0。v1.1.4 延续这一方向：墨色负责导航与控制台面板，暖纸负责画布，象牙白负责内容卡片，朱橙用于主操作与信号，所有层级由纯色、细描边和字阶表达。高密度不等于把字压到不可读：主标题、数据、输入框仍保持清晰字阶，最小文字保留约 12px，按钮仍满足可点击尺寸。

## 截图索引

- 六视图：`docs/screenshots/dashboard.png`、`library.png`、`bili.png`、`cloud.png`、`settings.png`、`logs.png`。
- 状态细节：`upload-dialog.png`（投稿弹窗）、`cloud-settings.png`（连接设置）、`settings-detail.png`（设置页下方开关）、`library-preview.png`（真实视频预览）。
- 移动端：`dashboard-mobile-390.png`、`dashboard-mobile-430.png`（未改的移动布局）。
- 所有当前截图均来自 v1.1.4 隔离环境真实 Edge；开发归档位于 `work/flat_ui_cool_archive/`，不属于交付外观。

## 复现证据

开发脚本不进入发布包：`work/ui_flat_audit.mjs`、`work/ui_flat_interactions.mjs`、`work/ui_flat_responsive.mjs`、`work/square_radius_audit.mjs`、`work/cdp_reload.mjs`。最终日志：`work/v114_ui_audit.log`、`work/v114_ui_interactions.log`、`work/density_responsive.log`、`work/density_square_radius.log`、`work/density_core_tests.log`。基线/当前尺寸：`work/density_before.json`、`work/density_after.json`。样式备份：`work/backups/`。发布包与 SHA-256 位于 `dist/StreamVault-1.1.4.zip` 和同名 `.sha256`。
