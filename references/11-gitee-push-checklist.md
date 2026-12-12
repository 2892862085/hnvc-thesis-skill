# Gitee 推送清单

**当前状态：两端都已发布完毕。**

| 平台 | 地址 | 状态 |
| --- | --- | --- |
| GitHub | https://github.com/2892862085/hnvc-thesis-skill | ✅ 已推送，公开仓库 |
| Gitee | https://gitee.com/small-dish-521/hnvc-thesis-skill | ✅ 已推送，公开仓库（默认分支 `main`） |

下面这份清单是**给后续维护者/换号发布时用的操作手册**——本仓库已按此流程实际跑通一遍，记录在此以备复用。

---

## 一、必须先完成的三件事

### 1. 实名认证（**Gitee 的硬性要求**）

未实名认证的账号**不能创建公开仓库、不能推送**。这是 Gitee 与 GitHub 最大的区别。

- 入口：https://gitee.com/small-dish-521 → 头像 → 设置 → 实名认证
- 需要：真实姓名 + 身份证号（认证后不可修改）
- 认证类型选**个人**即可，免费

> 你的账号 `small-dish-521`（小小菜521）已通过令牌建仓并推送成功，`public_repos` 已从 0 变为可见公开仓库。若后续换号，请先确认新号已完成实名。

### 2. 生成私人令牌（Personal Access Token）

Gitee 已停止用登录密码做 Git 推送，必须用令牌。

- 入口：https://gitee.com/small-dish-521/profile/personal_access_tokens
- 点「生成新令牌」
- **权限勾选 `projects`**（读写仓库权限，**这个必须勾**，否则推上去报 403）
- 备注随便填，如 `hnvc-thesis-skill`
- 设有效期（建议 1 年）
- 生成后**立刻复制**——页面只显示一次，存到密码管理器

### 3. 配好 git 提交身份（已完成）

```bash
git config --global user.name "xiaocai"
git config --global user.email "xiaocai@users.noreply.github.com"
```

> 注意：Gitee 上显示的提交邮箱要和账号绑定的邮箱一致，否则提交记录可能不关联到你的 Gitee 账号（不影响推送成功，但头像不显示）。想显示头像就把 `user.email` 改成 Gitee 绑定的那个邮箱。

---

## 二、推送方式（二选一）

### 方式 A：令牌（HTTPS，推荐）

```bash
cd "D:/Users/a2892/Documents/biyesheji/.workbuddy/skills/湖南工程职业技术学院任务书和说明书skill作者xiaocai"

# 建远端
git remote add gitee https://gitee.com/small-dish-521/hnvc-thesis-skill.git

# 推送（会提示输入凭据）
git push -u gitee main
```

提示时：

| 提示项 | 填什么 |
| --- | --- |
| Username | `small-dish-521` |
| Password | **粘贴你的私人令牌**（不是登录密码！） |

> ⚠️ **Username 必须和令牌所属账号一致**。令牌是哪个账号签发的就填哪个，别想当然写仓库作者名——
> 填错会报 `Incorrect username or password (access token)`，看不出是用户名问题。

> 直接用脚本也行：`python scripts/publish.py push --gitee --owner small-dish-521 --repo hnvc-thesis-skill`

**免交互技巧**（令牌已经在手里，不想每次提示）：

```bash
git remote set-url gitee https://small-dish-521:<你的令牌>@gitee.com/small-dish-521/hnvc-thesis-skill.git
```

> ⚠️ 这样令牌会明文存在 `.git/config` 里。仓库推完后改回去：
> `git remote set-url gitee https://gitee.com/small-dish-521/hnvc-thesis-skill.git`

> 更干净的做法：**不写进 config**，推送时临时拼 URL，推完远端地址保持干净：
> ```bash
> git push "https://small-dish-521:<令牌>@gitee.com/small-dish-521/hnvc-thesis-skill.git" main
> ```

### 方式 B：SSH 密钥（更省心）

```bash
# 1. 生成（已有 ed25519 密钥可跳过）
ssh-keygen -t ed25519 -C "xiaocai@gitee.com"

# 2. 复制公钥
cat ~/.ssh/id_ed25519.pub
```

- 入口：https://gitee.com/small-dish-521/profile/sshkeys → 添加公钥 → 粘贴 → 确定
- 然后：

```bash
git remote add gitee git@gitee.com:small-dish-521/hnvc-thesis-skill.git
git push -u gitee main
```

> Gitee 的 SSH 公钥支持 `ed25519`，但**不接受**部分老算法的密钥。你这台机器已有 `~/.ssh/zhike_github_ed25519`、`zhike_deploy_ed25519` 等密钥，复用其中一个的公钥即可。

---

## 三、推送前的准备

### 方式一：用 API 自行建仓（无需点网页，**本仓库实际采用的方式**）

令牌在手就能全自动建仓 + 推送，适合换号或批量发布：

```bash
TOK="<你的私人令牌>"

# 1) 先确认令牌属于哪个账号 —— 用户名必须与令牌所有者一致
curl -s "https://gitee.com/api/v5/user?access_token=$TOK"
#   → {"login":"small-dish-521", ...}  记住这个 login

# 2) 查仓库名是否可用（404 = 可用）
curl -s -o /dev/null -w "%{http_code}\n" "https://gitee.com/<login>/hnvc-thesis-skill"

# 3) 建仓：auto_init=false 避免远端自动生成 README 造成推送冲突
curl -X POST "https://gitee.com/api/v5/user/repos?access_token=$TOK" \
  -H "Content-Type: application/json" \
  -d '{"name":"hnvc-thesis-skill","path":"hnvc-thesis-skill","private":false,"auto_init":false,"description":"..."}'

# 4) 推送（用户名用第 1 步拿到的 login）
git remote set-url gitee "https://gitee.com/<login>/hnvc-thesis-skill.git"
git push "https://<login>:$TOK@gitee.com/<login>/hnvc-thesis-skill.git" main

# 5) 推完后把仓库改成公开（见下方坑位说明）
curl -X PATCH "https://gitee.com/api/v5/repos/<login>/hnvc-thesis-skill?access_token=$TOK" \
  -H "Content-Type: application/json" \
  -d '{"name":"hnvc-thesis-skill","private":false,"public":true,"default_branch":"main"}'
```

**建仓 API 的三个坑位（都实测踩过）**：

| 坑 | 现象 | 解法 |
| --- | --- | --- |
| 建仓时 `private:false` 可能被忽略 | 建出来 `private=True` | **先推一次代码再改公开** —— 空仓库不允许直接设公开，报错「空仓库不支持设置为公开仓库」 |
| `PATCH` 报 `name is missing` | 改可见性失败 | `PATCH` 必须同时带 `name` 字段 |
| `PATCH` 报 405 / `Not Found Project` | topics 之类接口不可用 | Gitee 的 topics API 与 GitHub 不兼容，标签在网页端手点即可 |

**Gitee 不提供 topics 的写入 API**（GitHub 有），所以标签需要去仓库网页「管理 → 标签」手动添加：
`graduation`、`thesis`、`skill`、`staruml`、`docx`、`chinese`。

### 方式二：在 Gitee 网页建空仓库

- 入口：https://gitee.com/projects/new
- 仓库名：`hnvc-thesis-skill`（**已确认此名可用**）
- 路径：`small-dish-521/hnvc-thesis-skill`
- 公开：**Public**
- ⚠️ **不要勾「使用 Readme 文件初始化这个仓库」**——勾了会导致首次推送冲突
- ⚠️ 不要勾任何 `.gitignore` / 许可证模板，同样会冲突

### 2. 本地仓库已就绪

skill 目录已初始化 git 仓库并完成首次提交：

```
仓库路径：D:\Users\a2892\Documents\biyesheji\.workbuddy\skills\湖南工程职业技术学院任务书和说明书skill作者xiaocai
分支：main
跟踪文件：118 个（含两份 docx 模板 + 76 张参考图）
仓库体积：约 27 MB
```

GitHub 端已经推上去了，所以这一步不用重复做。

---

## 四、推送完成后

双端维护：

```bash
git remote -v
git push origin main     # GitHub
git push gitee main      # Gitee
```

打 tag（两端同步）：

```bash
git tag -a v1.0.0 -m "首个可用版本"
git push origin v1.0.0
git push gitee v1.0.0
```

README 里的一键安装地址要同步改成 Gitee 版本：

```powershell
irm https://raw.githubusercontent.com/2892862085/hnvc-thesis-skill/main/install.ps1 | iex
```

```bash
curl -fsSL https://raw.githubusercontent.com/2892862085/hnvc-thesis-skill/main/install.sh | bash
```

> Gitee 的 raw 地址格式是 `https://gitee.com/small-dish-521/hnvc-thesis-skill/raw/main/install.ps1`，
> 国内访问 GitHub 慢的话可以把安装脚本地址换成 Gitee 的。

---

## 五、常见卡点

| 现象 | 原因 | 解决 |
| --- | --- | --- |
| `403` / 权限不足 | 令牌没勾 `projects` | 重新生成令牌并勾上 `projects` |
| 提示需要密码但输密码失败 | Gitee 不支持密码推送 | 密码位置填**令牌** |
| `remote: Repository not found` | 仓库没建 / 名字拼错 / 私有未授权 | 先在网页建空仓库 |
| 首次推送被拒 `rejected (non-fast-forward)` | 建仓库时勾了 README 初始化 | 删远端重建，或 `git push -u gitee main --force` |
| 提交后 Gitee 不显示头像 | `user.email` 与账号邮箱不一致 | 改 `git config --global user.email` 后重新提交 |
| `Support for password authentication was removed` | 平台策略变更 | 改用令牌或 SSH |

---

## 六、你现在只需要给我一样东西

**Gitee 私人令牌**（勾了 `projects` 权限）。

拿到后我可以帮你跑完最后的推送；或者你自己按上面方式 A/B 走一遍也行——脚本已经准备好了：

```bash
python scripts/publish.py push --gitee --owner xiaocai --repo hnvc-thesis-skill
```

如果你更想走 SSH，把公钥贴到 Gitee 后告诉我一声，我改成 SSH 远端再推。
