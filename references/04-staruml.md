# 04 · StarUML 建模与同步

## 为什么是双段管线

StarUML 承载**语义模型 + 节点几何**，Pillow 负责**单色高分辨率渲染**。原因：

1. StarUML 评估版直接导出 PNG 带 "UNREGISTERED" 水印，进论文不合格；
2. StarUML 的边路由不可控，`modifyEdge` 写入的折线点会被重算，端点强制吸附节点边框。

因此**出图不依赖 StarUML**；同步到 StarUML 只是为了工程里也有一份与 PNG 一致的模型。

## 环境与连接

- StarUML v8.1.0 + staruml-mcp-server 0.3.x，配置在 `~/.workbuddy/staruml/`。
- API 端口 **58330**（默认 58321 落在 Windows 保留端口段，不可用）。
- 未启动时 58330 无响应；启动后 `apiServer.runOnStart=true` 自动就绪。
- token 每次 StarUML 重启失效：向 `POST /request_api_token` 发送
  `{"appName": "...", "appDescription": "..."}`，把返回的 token 写入 `renderers/.staruml_token`。
- `staruml_api.py` 已封装：`script(code)`、`generate(code)`、`diagrams()`、`image(diagram_id)`。
  调用走 `http://127.0.0.1:58330`，`Authorization: Bearer <token>`。

## 同步脚本

`sync_staruml.py` 的流程：

1. 按图名删除旧图（`app.engine.deleteElements(models, views)`）。
2. 用 `app.factory.createModel` / `createDiagram` 重建 UMLActor、UMLUseCase、
   UMLAssociation、UMLInclude、UMLExtend、UMLPackageDiagram、ERDDiagram。
3. 回写节点矩形与边折线，使 StarUML 视图与渲染器几何一致。
4. **绝不调用 `diagram-layout:auto`**——它会覆盖手写坐标，元素立刻重叠。

`sync_er_only.py` 只同步 E-R 图；`staruml_extract.py` / `staruml_apply.py` 用于提取与应用几何。

## 关键 API 事实（别再试错）

| 事实 | 说明 |
| --- | --- |
| 保存工程 | 必须用 `app.commands.execute('project:save')`（冒号命令 id）。`project.save`（点）**不存在且静默无操作**，曾导致工程几个月没落盘 |
| 打开工程 | 新版用 `app.commands.execute('project.open', path)`；`app.repository.readProject` 已不存在 |
| 脚本内传路径 | `project:open` / `project:save-as` 传路径参数**在脚本里无效**（走 GUI 对话框）；`app.project.getFilename()` 恒为 null |
| 载入工程 | `app.project.loadFromJson(整份mdj文本)` 可载入，但仍不设 filename；渲染进程无 `require` / `fs` |
| 结论 | **StarUML 只能靠 GUI（Ctrl+S / 另存为）落盘**；要脚本改工程只能直接改 `.mdj` JSON |
| 图枚举 | `app.project.name` 为 `undefined` 属正常；用 `app.repository.getAll()` 过滤 `/Diagram$/` |
| 边路由 | 要按给定折线画，必须设 `lineMode = type.EdgeView.LS_DIRECT`（=4），不是 `LS_RECTILINEAR`（=0） |
| 母线 | 把母线建成节点反而更乱，不要尝试 |
| 返回值 | `execute_script` 返回可能是**双重 JSON 字符串**，需循环 `json.loads` 解码（`sync_staruml.py` 的 `_decode()` 已处理） |
| 删后重建 | `createModelAndView` 删后旧 view 引用失效，会报 `Invalid connection`；必须删除后重新在 `dia.ownedViews` 里按模型名查视图 |
| 导出图验证 | 必须裁剪放大局部看，细线会被水印淹没 |

## 原工程文件

- `outputs/毕设图/知课平台.mdj`（3.4MB），备份 `知课平台_备份20261209-0955.mdj`。
- 若手工改 `.mdj` JSON，改完在 StarUML GUI 里打开并 Ctrl+S，避免脚本保存失效。
