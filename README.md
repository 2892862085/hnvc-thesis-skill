# 湖南工程职业技术学院任务书和说明书 skill（作者 xiaocai）

> 仅适用于**湖南工程职业技术学院**的毕业设计「任务书 + 说明书」模板，其他学校模板**不适配**。

一个跨平台 Agent Skill：按学校模板生成毕业设计任务书与说明书，配图走 StarUML 语义 + 单色高分辨率渲染，正文与数据库信息全部来自用户真实项目，表格样式严格继承模板。

## 它解决什么

- **模板已内置** —— `assets/模板/` 里放好了两份 docx（任务书 + 说明书），下载即用，不上传也能开工。
- **表格样式不统一也不怕** —— 模板里蓝底用例表、灰底数据库表、无底纹环境表三类并存，本 skill 逐表实测读取并克隆继承，绝不抹平。
- **配图是工程活不是美术活** —— 用例图、架构图、E-R 图、类图、时序图全部走「StarUML 管语义 + Pillow 单色渲染」，直线就是直线，虚线就是虚线，零穿字。
- **正文不许有 AI 味** —— 内置 31 类 AI 写作痕迹清单（源自 `op7418/Humanizer-zh` 等开源项目），逐段清扫，但**不编造事实**。
- **跨平台** —— WorkBuddy / 豆包 / DeepSeek Harness / Qoder / Trae / CodeBuddy / Claude Code / Codex 通用。

## 前置条件

| 依赖 | 版本 | 说明 |
| --- | --- | --- |
| Python | 3.9+ | 需 `pillow`、`numpy` |
| StarUML | **v8.1.0+** | v8.1.0 才有 `execute_script` |
| Node.js | **v22+** | StarUML MCP Server 的硬性要求 |

```bash
pip install pillow numpy
```

### StarUML MCP 配置

StarUML → Preferences → API Server → 勾选 **Run on Start**，端口设 `58330`（`58321` 常落在 Windows 保留端口段里），然后在 Agent 的 MCP 配置里加：

```json
{
  "mcpServers": {
    "staruml-mcp-server": {
      "command": "npx",
      "args": ["-y", "staruml-mcp-server@latest", "--api-port=58330"],
      "disabled": false
    }
  }
}
```

一键体检（装完先跑这个）：

```bash
python scripts/preflight.py
```

## 安装

### 一句话（Windows / PowerShell）

```powershell
irm https://raw.githubusercontent.com/2892862085/hnvc-thesis-skill/main/install.ps1 | iex
```

### 一句话（macOS / Linux）

```bash
curl -fsSL https://raw.githubusercontent.com/2892862085/hnvc-thesis-skill/main/install.sh | bash
```

### 一句话（任一支持 `npx skills` 的宿主）

```bash
npx skills add https://github.com/2892862085/hnvc-thesis-skill -g -a '*' --copy
```

> 国内网络优先用 Gitee 镜像：
> ```powershell
> irm https://gitee.com/small-dish-521/hnvc-thesis-skill/raw/main/install.ps1 | iex
> ```
> ```bash
> curl -fsSL https://gitee.com/small-dish-521/hnvc-thesis-skill/raw/main/install.sh | bash
> ```
>
> ⚠️ Gitee 的 raw 地址会 **302 跳到 `raw.giteeusercontent.com`**（带签名参数）。
> `curl -fsSL` 自带 `-L` 会自动跟随，没问题；但 **PowerShell 的 `irm` 默认不跟随重定向**，
> 直接 `irm ... | iex` 会拿到重定向页而不是脚本。两种解法任选：
> ```powershell
> irm -UseBasicParsing https://gitee.com/small-dish-521/hnvc-thesis-skill/raw/main/install.ps1 | iex
> # 或显式跟随
> (irm -MaximumRedirection 5 https://gitee.com/small-dish-521/hnvc-thesis-skill/raw/main/install.ps1) | iex
> ```
> 不确定就直接用 GitHub 那两条命令，最省心。

### 手动 / 离线

```bash
python scripts/install.py --list        # 看检测到哪些宿主
python scripts/install.py --all          # 装到全部已检测到的宿主
python scripts/install.py --all --with-mcp   # 同时写入 StarUML MCP
```

### 各平台技能目录

| 宿主 | 技能目录 |
| --- | --- |
| WorkBuddy | `~/.workbuddy/skills/` |
| 豆包桌面版 | `%LOCALAPPDATA%/Doubao/User Data/Default/.doubao/agent_mode/workspace/.user_skills/` |
| DeepSeek Harness | `~/.dsh/skills/`、`~/.agents/skills/` |
| Qoder 国际 / 国内 | `~/.qoder/skills/`、`~/.qoder-cn/skills/` |
| Trae 国际 / 国内 | `~/.trae/skills/`、`~/.trae-cn/skills/` |
| CodeBuddy | `~/.codebuddy/skills/` |
| Claude Code | `~/.claude/skills/` |
| Codex / Cursor / Gemini | `~/.agents/skills/` |

豆包不读本地 `mcp.json`，MCP 要在客户端设置界面里手动加 stdio 服务。

## 用法

装好后重启 Agent（或新开一个对话），直接说：

> 用湖南工程职业技术学院任务书和说明书 skill，帮我写毕业设计说明书

Agent 会问你：**姓名、学号、项目名称、项目根目录路径**（这三项必须你直接给，不许它从 README 猜）。

然后它会：体检环境 → 备份模板 → 勘察你的项目和数据库 → 写正文 → 画配图 → 装配回 docx → 去 AI 味 → 交付。

## 目录结构

```
SKILL.md                    技能入口：门禁、平台适配、工作流
references/                 10 份参考文档（模板门禁、去 AI 味、绘图规则、StarUML、安装发布…）
scripts/
  preflight.py              环境体检
  install.py                多平台一键安装器
  build_all.py              渲染全部配图
  build_docx.py             装配回 docx
  compare_figure.py         生成图 vs 参考图自比对
  renderers/                v2 渲染器
assets/
  模板/                     内置两份 docx 模板
  模板参考图/                76 张参考图（按图注编号命名）
```

## 配图规范速览

| 图种 | 关联/结构线 | 依赖线 | 端点 |
| --- | --- | --- | --- |
| 用例图 | 放射直线，实线 | include / extend 虚线直线 | 实心 / 开放箭头 |
| 功能模块图 | 正交直角实线 | — | 实心箭头 |
| 架构图 | 竖直直线，数据库圆柱 | — | 实心箭头 |
| E-R 图 | 联系直线并标基数 1/n | — | 无箭头 |
| 类图 | 关联实线 + 两端多重性 | 依赖虚线 | 开放箭头 / 空心三角 |
| 时序图 | 同步与返回消息都是实线 | 生命线虚线 | 实心箭头 |

铁律：**直线就是直线，虚线就是虚线；线条不歪、不重叠、不穿字而过。**

## 许可

MIT。见 [LICENSE](LICENSE)。

内容由 AI 生成仅作参考，正式提交前请自行核对格式与内容。

## 发布

| 平台 | 地址 |
| --- | --- |
| GitHub | https://github.com/2892862085/hnvc-thesis-skill |
| Gitee | https://gitee.com/small-dish-521/hnvc-thesis-skill |

## 致谢

去 AI 味规则参考了这些开源项目：

- [`op7418/Humanizer-zh`](https://github.com/op7418/Humanizer-zh) —— 31 类中文 AI 写作痕迹清单
- [`LifelongLazyLearner/qu-ai-wei`](https://github.com/LifelongLazyLearner/qu-ai-wei) —— 去 AI 味重写流程
- [`blader/humanizer`](https://github.com/blader/humanizer)、[`hardikpandya/stop-slop`](https://github.com/hardikpandya/stop-slop)

StarUML 语义模型 + 单色高分辨率渲染的双段管线，参考了湖南工程职业技术学院公开的毕业设计文档排版惯例。
