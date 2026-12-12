#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""只重同步 E-R 图（图3-3）到 StarUML 工程：打开工程 -> 删除旧图 -> 重建 -> 回写几何 -> 保存。"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import staruml_api as S
import staruml_apply as APPLY
import sync_staruml as SY

MDJ = os.path.join(os.path.dirname(HERE), "知课平台.mdj")


def main():
    # 1) 打开工程
    js = ("(function(){ try { app.commands.execute('project.open', %s);"
          " return JSON.stringify({opened: true}); }"
          " catch(e){ return JSON.stringify({error: String(e)}); } })()"
          % json.dumps(MDJ.replace("\\", "/"), ensure_ascii=False))
    r, _ = S.script(js, timeout=240)
    print("打开工程:", SY._decode(r))

    # 2) 删除旧的图3-3
    names = ["图3-3_系统ER图", "图3-3_系统ER图.png", "图3-3"]
    print("删除旧图:", SY.delete_diagrams(names))

    # 3) 重建
    n, e = SY.er_nodes_edges()
    spec = {"title": "图3-3_系统ER图", "nodes": n, "edges": e}
    js = SY.ER_BUILD_JS % json.dumps(spec, ensure_ascii=False)
    r, _ = S.script(js, timeout=240)
    data = SY._decode(r)
    if isinstance(data, dict) and "error" in data:
        raise RuntimeError(data["error"])
    res = APPLY.apply_geometry(data["diagramId"], data["nodes"], data["edges"])
    SY.set_direct_lines(data["diagramId"])
    print(f"重建图3-3: nodes={res.get('nodes')} edges={res.get('edges')}")

    # 4) 保存
    r, _ = S.script("""(function(){ try { app.commands.execute('project.save'); return 'saved'; }
                        catch(e){ return String(e); } })()""", timeout=180)
    print("保存工程:", r)


if __name__ == "__main__":
    main()
