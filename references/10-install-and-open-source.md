# 10 · 安装、平台适配与开源发布

本文件解决三件事：**怎么装**、**装到各平台后怎么调整**、**怎么开源发布到 GitHub / Gitee**。

---

## 一、前置体检（动手前必跑）

```bash
python scripts/preflight.py
```

体检项与判定：

| 检查项 | 通过标准 | 不通过怎么办 |
| --- | --- | --- |
| Pillow / numpy | 均可 import | `pip install pillow numpy` |
| StarUML | 已安装且 **v8.1.0+** | 到 https://staruml.io 下载；v8.1.0 以下没有 `execute_script` |
| Node.js | **v22+** | 到 https://nodejs.org 下载 v22 LTS（StarUML MCP Server 的硬性要求） |
| StarUML MCP Server | 本地已装 `staruml-mcp-server` | 首次调用会用 `npx -y` 自动拉取，无需手动装 |
| MCP 配置 | 目标 Agent 的 mcp.json 里已有 `staruml-mcp-server` | `python scripts/preflight.py --install-mcp --agent <键>` |
| StarUML API 端口 | `:58330` 在监听 | 启动 StarUML 并打开工程；Preferences → API Server 勾选 Run on Start |

退出码：`0` 可以开工；`1` 有致命缺失；`2` 仅有软性问题。

### 端口为什么是 58330 不是 58321

StarUML 默认 API 端口是 **58321**，但 Windows 的保留端口段（`netsh interface ipv4 show excludedportrange protocol=tcp`）常常把 58321 圈进去，导致绑不上。

**处理办法**：StarUML → Preferences → API Server → Port 改成 `58330`（并勾选 Run on Start），MCP 参数同步 `--api-port=58330`。preflight 脚本会自动检测这个冲突并给出提示。

### MCP 配置长什么样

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

写入规则：**只增不覆盖**。已有 `mcpServers` 的配置文件必须先读取、只追加本条目、再写回，绝不整份覆盖。

---

## 二、平台适配（最容易被忽略的一环）

**这个 skill 是跨平台的。同一套脚本在不同宿主上，路径、配置格式、命令语法都不一样。**

### 技能目录对照表

| 宿主 | 用户级技能目录 | 项目级技能目录 |
| --- | --- | --- |
| WorkBuddy | `~/.workbuddy/skills/` | `<项目>/.workbuddy/skills/` |
| 豆包桌面版（Windows） | `%LOCALAPPDATA%/Doubao/User Data/Default/.doubao/agent_mode/workspace/.user_skills/` | — |
| 豆包工作（macOS） | `~/Library/Application Support/DoubaoWork/.doubaowork/agent_mode/workspace/.user_skills/` | — |
| 豆包内置工作模式（macOS） | `~/Library/Application Support/Doubao/.doubao/agent_mode/workspace/.user_skills/` | — |
| DeepSeek Harness (DSH / Hermes) | `~/.dsh/skills/`（也认 `~/.agents/skills/`） | `<项目>/.dsh/skills/` |
| Qoder 国际版 | `~/.qoder/skills/` | `<项目>/.qoder/skills/` |
| Qoder 国内版 | `~/.qoder-cn/skills/` | `<项目>/.qoder-cn/skills/` |
| Trae 国际版 | `~/.trae/skills/` | `<项目>/.trae/skills/` |
| Trae 国内版 | `~/.trae-cn/skills/` | `<项目>/.trae-cn/skills/` |
| CodeBuddy | `~/.codebuddy/skills/` | `<项目>/.codebuddy/skills/` |
| Claude Code | `~/.claude/skills/` | `<项目>/.claude/skills/` |
| Codex / Cursor / Gemini CLI | `~/.agents/skills/` | `<项目>/.agents/skills/` |

> 路径经本机实测，并与 `skills` CLI（vercel-labs/skills v1.10.1）内置的 79 个 agent 注册表交叉验证。

### 豆包的特殊情况

豆包**不读本地 mcp.json**，它的 MCP 在客户端的设置界面里配。所以：

- 技能文件照常放进 `.user_skills/`；
- MCP 要在豆包设置界面手动加一个 stdio 服务（命令 `npx`，参数 `-y staruml-mcp-server@latest --api-port=58330`）；
- 豆包会校验 SKILL.md 的 YAML frontmatter（`name` 必须是英文小写连字符），这正是本 skill 保留 `zhike-thesis-repro` 作为内部标识的原因。

### 通用安装器

```bash
python scripts/install.py --list           # 看检测到哪些宿主
python scripts/install.py --all             # 装到全部已检测到的宿主
python scripts/install.py --all --with-mcp  # 同时写入 StarUML MCP
python scripts/install.py --agent workbuddy,qoder
python scripts/install.py --all --dry-run   # 演练
python scripts/install.py --all --uninstall # 卸载
```

安装器会自动备份同名旧目录（`<name>.bak`）再覆盖，不会静默丢东西。

### 一句话安装

**Windows（PowerShell）**

```powershell
irm https://raw.githubusercontent.com/<owner>/<repo>/main/install.ps1 | iex
```

**macOS / Linux**

```bash
curl -fsSL https://raw.githubusercontent.com/<owner>/<repo>/main/install.sh | bash
```

**通用（Node.js ≥ 20，任一支持 `npx skills` 的宿主）**

```bash
npx skills add https://github.com/<owner>/<repo> -g -a '*' --copy
```

`skills` CLI 支持 79 个 agent（qoder / qoder-cn / trae / trae-cn / codebuddy / hermes-agent / codex / cursor / gemini-cli / claude-code …），但**豆包不在其中**，豆包仍需用上面的 `install.py` 或手工拷贝。

**最省事的一种**：把仓库链接直接丢给你的 Agent，说"读一下这个仓库的 README，按里面的步骤把这个 skill 装好"。

---

## 三、开源发布（GitHub / Gitee）

已发布地址：

| 平台 | 地址 |
| --- | --- |
| GitHub | https://github.com/2892862085/hnvc-thesis-skill （已推送，公开） |
| Gitee | https://gitee.com/small-dish-521/hnvc-thesis-skill （**已推送**，公开仓库，账号 `small-dish-521`） |

一键推送：

```bash
python scripts/publish.py init                                   # 初始化 + 首次提交
python scripts/publish.py push --github                          # 推 GitHub
python scripts/publish.py push --gitee --repo hnvc-thesis-skill  # 推 Gitee（给令牌则自动建仓）
python scripts/publish.py push --github --gitee                  # 两端一起推
python scripts/publish.py status                                # 看状态
```

**Gitee 带令牌全自动（建仓 + 推送 + 转公开，一条命令）**：

```bash
export GITEE_TOKEN="<你的私人令牌>"
python scripts/publish.py push --gitee --repo hnvc-thesis-skill
```

脚本会：调 API 查令牌所属账号 → 仓库不存在就建（`auto_init=false`）→ 用临时 URL 推送
（**令牌不落进 `.git/config`**）→ 推送成功后把仓库改为公开。
空仓库不允许直接设公开，所以「先推后改」这个顺序是必须的。

细节与坑位见 `references/11-gitee-push-checklist.md`。

### 仓库应该长什么样

```
<repo>/
├── SKILL.md              # 技能入口（frontmatter + 工作流）
├── README.md             # 给人看的介绍 + 安装方式
├── LICENSE               # MIT
├── .gitignore
├── references/           # 10 份参考文档
├── scripts/              # preflight / install / build_all / build_docx / compare_figure
│   └── renderers/        # v2 渲染器
└── assets/
    ├── 模板/             # 内置的两份 docx 模板
    └── 模板参考图/       # 76 张参考图
```

**注意**：资产目录里含两份 docx（说明书模板约 14 MB，因为里面嵌了 76 张图）与 76 张参考图，整个仓库约 30 MB。这个体积对 GitHub / Gitee 都不构成问题，但首次 clone 会慢，README 里要说明。

### 准备提交

```bash
cd <repo>
git init
git add .
git commit -m "feat: 湖南工程职业技术学院任务书与说明书 skill 初版"
```

`.gitignore` 至少排除：

```gitignore
__pycache__/
*.pyc
*.bak
.work/
dist/
node_modules/
.DS_Store
```

### 推到 GitHub

```bash
# 方式一：gh CLI（需先 gh auth login）
gh repo create <repo-name> --public --source=. --remote=origin --push

# 方式二：网页建空仓库后
git remote add origin https://github.com/<owner>/<repo-name>.git
git push -u origin main
```

GitHub 需要的凭据：**Personal Access Token**（classic 勾 `repo`，或 fine-grained 勾 Contents:Read&write）或 SSH 密钥。SSH 方式：

```bash
ssh-keygen -t ed25519 -C "your@email"
cat ~/.ssh/id_ed25519.pub    # 粘到 GitHub → Settings → SSH and GPG keys
ssh -T git@github.com        # 验证
```

### 推到 Gitee —— 需要准备什么

> 完整清单见 `references/11-gitee-push-checklist.md`。三件必须先做的事：
>
> 1. **实名认证**（Gitee 硬性要求，未认证不能建公开仓库、不能推送）
> 2. **个人访问令牌**：设置 → 私人令牌 → 勾选 **`projects`** 权限（不勾会 403）
> 3. **git 身份**：`git config --global user.name` / `user.email`
>
> 推送时：用户名填 Gitee 用户名，**密码位置填令牌**（不是登录密码）。

Gitee 常见卡点：

- 报 `403` 且提示权限不足 → 令牌没勾 `projects`，或仓库名已存在。
- 报 `remote: Support for password authentication was removed` 类错误 → 必须用令牌或 SSH，不能用登录密码。
- 提交作者信息为空 → `user.email` 没配，`git log --format='%an <%ae>'` 确认。

### 双端同时维护

```bash
git remote -v                       # 确认两个 remote
git push origin main                # GitHub
git push gitee main                 # Gitee
```

给两个远端打同一个 tag：

```bash
git tag -a v1.0.0 -m "首个可用版本"
git push origin v1.0.0
git push gitee v1.0.0
```

### 在 README 里必须写清的三件事

1. **适用边界**：仅适用于湖南工程职业技术学院的任务书与说明书模板，其他学校模板不适配。
2. **StarUML 前置条件**：v8.1.0+、Node.js v22+、MCP 配置（本文档第一节）。
3. **模板已内置**：两份 docx 在 `assets/模板/`，用户仍可上传自己的模板覆盖。
