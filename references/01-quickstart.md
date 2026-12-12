# 01 · 环境与一键复现

## 前置门禁（先于本页所有命令）

运行任何脚本之前，先确认用户已提供湖南工程职业技术学院的**任务书模板**与**说明书模板**，并已询问姓名、学号和项目路径。缺模板就停止，不要生成文档。备份模板后再在副本上操作。详见 `07-template-gate.md`。

## 目录布局

```
zhike-thesis-repro/
├── SKILL.md
├── scripts/
│   ├── build_all.py              # 一键渲染 24 张图
│   ├── build_docx.py             # 一键装配说明书
│   └── renderers/                # v2 渲染器（从 outputs/毕设图/v2 原样内置）
│       ├── mono.py               # 单色高分辨率基础库
│       ├── fig_usecase.py        # 图2-x 用例图
│       ├── fig_arch.py           # 图3-1 架构图
│       ├── fig_func.py           # 图3-2 功能模块结构图
│       ├── fig_er.py             # 图3-3 E-R 图
│       ├── fig_class.py          # 图3-4/3-7/3-10 类图
│       ├── fig_seq.py            # 图3-5/3-6/3-8/3-9/3-11 时序图
│       ├── fig_update_podium.py  # 图2-11/3-12/3-13 + 更新版图3-1/3-2
│       ├── insert_images.py      # 向占位符插图（空模板用）
│       ├── replace_existing.py   # 按图注替换已有图片（已扩展支持 2-x）
│       ├── update_docx_podium.py # 向旧版说明书插入讲台图注与段落
│       ├── sync_staruml.py       # 几何同步到 StarUML（可选）
│       └── staruml_api.py / staruml_apply.py / staruml_extract.py
└── references/
```

本 skill 自带渲染器副本，不依赖原仓库的 `outputs/毕设图/`。若要同步回原仓库，把 `renderers/` 内文件覆盖过去即可；注意原版 `replace_existing.py` 只支持图3-x，skill 内版本已扩展到全部 24 张。

## 依赖

```bash
python -m pip install pillow lxml python-docx
```

Windows 字体路径硬编码在 `mono.py`：`simsun.ttc`（宋体）、`simhei.ttf`（黑体）。Linux/macOS 需改为系统中文字体，否则中文会退化成默认字体、宽高测量失准，进而造成线条穿字。

## 标准流程

```bash
SKILL=/abs/path/to/zhike-thesis-repro
FIGS=/abs/path/to/figures
DOCX=/abs/path/to/毕业设计说明书.docx

python "$SKILL/scripts/build_all.py" "$FIGS"
python "$SKILL/scripts/build_docx.py" "$DOCX" "$FIGS" "${DOCX%.docx}-装配版.docx"
```

旧版说明书缺图2-11 / 图3-12 / 图3-13 时，第二步追加 `--ensure-podium`。

## 单独运行某个渲染器

| 脚本 | 参数 | 输出 |
| --- | --- | --- |
| `fig_usecase.py` | 输出目录 | 图2-1~2-10 共 10 张 |
| `fig_arch.py` | 输出 PNG 路径 | 图3-1 |
| `fig_func.py` | 输出 PNG 路径 | 图3-2 |
| `fig_er.py` | 输出 PNG 路径 | 图3-3 |
| `fig_class.py` | 输出目录 | 图3-4 / 3-7 / 3-10 |
| `fig_seq.py` | 输出目录 | 图3-5 / 3-6 / 3-8 / 3-9 / 3-11 |
| `fig_update_podium.py` | 输出目录 | 图2-11 / 3-12 / 3-13 + 更新版 3-1 / 3-2 |
| `insert_images.py` | `<源docx> <图目录>` | 把图写进带 `【问题图片在此插入图片】` 占位符的模板 |
| `replace_existing.py` | `<源docx> <图目录> [输出docx]` | 按图注替换已有图片（24 张全支持） |
| `update_docx_podium.py` | `<源docx> <图目录> <输出docx>` | 插入讲台图注与图片段落 |

## 输入输出契约

- 图片文件名必须与 `CAPTION_MAP` / `SPECS` / `FIGS` 中的键完全一致（含中文、连字符、无空格）。
- 图注段落必须以 `图N-M` 开头（`replace_existing.py` 用正则 `^图\s*(\d+-\d+)` 匹配）。
- 装配脚本按图注**往前**最多找 5 段内的图片；若中间隔了太多空段或表格会报 `前找不到图片段落`。
- 装配只改图片二进制与 `wp:extent` / `a:ext` 两组尺寸，不改图注文字、段落样式、页眉页脚、目录域。

## 与原仓库的关系

原管线在 `outputs/毕设图/v2/`，v1（`build_all.py`、`uc_layout.py`、`render_*.py` 等）已废弃：用例关联线画成直角总线、include 标签被竖线穿字、类图多重性显示 `none`、时序消息跨生命线。**只用 v2**。
