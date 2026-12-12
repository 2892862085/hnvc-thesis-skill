# 06 · 排错清单（按症状索引）

## 出图阶段

### 中文变成方块 / 字宽测量不对

`mono.py` 字体路径指向 Windows 的 `simsun.ttc` / `simhei.ttf`。非 Windows 或字体缺失时会退化到默认字体，宽高测量失准，进而线条穿字。改为系统中文字体后重跑。

### 线条穿过文字 / 用例图 include 标签被竖线穿过

这是 v1 管线的典型症状。确认使用的是 `scripts/renderers/` 内的 v2 脚本；v1（`build_all.py`、`uc_layout.py`、`render_*.py`）已废弃，不要混用。用例图必须满足：同列椭圆统一宽度、端点取最左/最右/最上/最下、依赖顺序单调。

### 类图多重性显示 `none`

v1 遗留问题，v2 已把多重性放到端点框外侧。若自行新增类图，检查 `rels` 的 `kind` 与多重性字段是否按 `fig_class.py` 的约定填写。

### 时序图消息文字跨生命线 / 组合片段压字

检查 `fig_seq.py` 的 `ALT_TOP=56 / ELSE_UP=22 / END_BOT=10`；返回消息必须画实线，不要改成虚线。

### E-R 图报"找不到布局" / 属性散得像复制粘贴

不要改成固定 8 方向或"最大最小角间隔"求解（均被否决）。调整 `BASE_POS` 的星座坐标、`TIERS=[0,12,24]` 的错落档位，或增大 `SAMPLES`。`SEED=20261209` 保证可复现，改动后要重跑确认零穿字。

### 图3-2 字太小

图宽必须压在约 900 逻辑像素内；单排 + `ITEM_W=22` / `ITEM_GAP=6`。改成多排会被否决，也会让条目更窄。

## 装配阶段

### `RuntimeError: <图号> 前找不到图片段落`

`replace_existing.py` 从图注往前最多找 5 段内的图片。图注与图片之间隔了表格或过多空段时会失败。把图片段落移到图注紧前方，或调大查找范围。

### Word 里图片被拉伸

必须同时改 `wp:extent` 和 `a:ext` 的 `cx`/`cy`。只改一处会导致 Word 按旧尺寸显示。装配脚本已处理；若手工改过 docx，检查两处是否一致。

### `PermissionError` / 写不进 docx

Word / WPS / 编辑器预览面板正持有文件锁。先把输出写到另一个文件，关闭预览后再覆盖。**不要强杀 `editor_sdk` / `wps` 进程**。

### 图注重复或错位

`--ensure-podium` 只能对旧版文档用一次。已含图2-11/3-12/3-13 的文档再加该参数会重复插入段落。

### 换了图但文档里还是旧图

确认输出 docx 路径不是源文件本身（被占用时脚本可能静默失败）；重新打开文档前检查文件修改时间。

## StarUML 阶段

### 58330 端口无响应

StarUML 未启动。启动后确认 `apiServer.runOnStart=true`，再重新申请 token 写入 `.staruml_token`。token 每次重启失效。

### `execute_script` 返回的是字符串不是对象

返回值可能是双重 JSON 字符串。循环 `json.loads` 解码（`sync_staruml.py` 的 `_decode()` 已处理最多 3 层）。

### 脚本保存了工程但下次打开还是旧的

`project.save`（点）不存在且静默无操作。必须用 `app.commands.execute('project:save')`；更稳妥的是在 GUI 里 Ctrl+S。`project:open` / `project:save-as` 在脚本里传路径无效（走 GUI 对话框）。

### 元素重叠 / 布局被打乱

调用了 `diagram-layout:auto`。禁止调用；节点坐标由渲染器计算后回写。

### 边线被重算 / 折线点写不进去

设 `lineMode = type.EdgeView.LS_DIRECT`（=4），不要用 `LS_RECTILINEAR`（=0）。端点会被强制吸附到节点边框属正常。

### `Invalid connection`

删掉 `createModelAndView` 产生的 view 后，旧 view 引用失效。删除后重新在 `dia.ownedViews` 里按模型名查视图。

### 导出的图能看到 "UNREGISTERED" 水印

不要从 StarUML 直接导出 PNG。走 Pillow 渲染链路；验证局部细节时要裁剪放大看。
