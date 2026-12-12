#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
把 v2 渲染器的精确几何同步到 StarUML 工程，使 StarUML 里的图与最终 PNG 一致。

做法：
  1. 用例图（10 张）：删除旧图 -> 用 Scripting API 重建 UMLActor / UMLUseCase /
     UMLAssociation / UMLInclude / UMLExtend -> 回写节点矩形与边折线（直线）
  2. 架构图 / 功能模块图：重建为 UMLPackageDiagram 的包 + 依赖边
  3. E-R 图：重建为 ERDDiagram 的实体 + 关系

注意：绝不调用 diagram-layout:auto（会打乱坐标）。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import staruml_api as S
import staruml_apply as APPLY

import fig_usecase as FU
import fig_func as FF
import fig_arch as FA
import fig_er as FE

# ---------------------------------------------------------------------------
# 通用：删除指定名称的旧图
# ---------------------------------------------------------------------------
DELETE_JS = r"""
(function(){
  var NAMES = NAMES_JSON;
  var all = app.repository.getAll();
  var targets = all.filter(function(e){
    return NAMES.indexOf(e.name) >= 0 && /Diagram$/.test(e._type);
  });
  if (!targets.length) return JSON.stringify({deleted: 0});
  app.engine.deleteElements(targets, []);
  return JSON.stringify({deleted: targets.length, names: targets.map(function(t){return t.name;})});
})()
"""


def _decode(result):
    """StarUML 的 execute_script 可能返回双重 JSON 字符串。"""
    data = result
    for _ in range(3):
        if not isinstance(data, str):
            break
        try:
            data = json.loads(data)
        except json.JSONDecodeError:
            break
    return data


def delete_diagrams(names):
    js = DELETE_JS.replace("NAMES_JSON", json.dumps(names, ensure_ascii=False))
    r, _ = S.script(js, timeout=180)
    return _decode(r)


# ---------------------------------------------------------------------------
# 用例图
# ---------------------------------------------------------------------------
UC_BUILD_JS = r"""
(function(spec){
  var model = app.repository.select('@UMLModel')[0];
  if (!model) return JSON.stringify({error: 'no UMLModel'});

  var pkg = null;
  app.repository.select('@UMLPackage').forEach(function(p){
    if (!pkg && p.name === 'UseCases') pkg = p;
  });
  if (!pkg) {
    pkg = app.factory.createModel({
      id: 'UMLPackage', parent: model, field: 'ownedElements',
      modelInitializer: function(m){ m.name = 'UseCases'; }
    });
  }

  var diagram = app.factory.createDiagram({
    id: 'UMLUseCaseDiagram', parent: pkg,
    modelInitializer: function(d){ d.defaultDiagram = true; }
  });
  diagram.name = spec.title;

  var views = {};
  function addNode(id, name, x, y, w, h) {
    var el = app.factory.createModel({
      id: id, parent: pkg, field: 'ownedElements',
      modelInitializer: function(m){ m.name = name; }
    });
    var v = app.factory.createViewOf({diagram: diagram, model: el, x: x, y: y});
    if (!v) return null;
    try { v.width = w; v.height = h; } catch (e) {}
    views[name] = {view: v, model: el};
    return v;
  }

  spec.nodes.forEach(function(n){
    addNode(n.kind === 'actor' ? 'UMLActor' : 'UMLUseCase',
            n.name, n.left, n.top, n.width, n.height);
  });

  var rels = [];
  spec.edges.forEach(function(e){
    var f = views[e.from], t = views[e.to];
    if (!f || !t) return;
    var id = 'UMLAssociation';
    if (e.type === 'include') id = 'UMLInclude';
    else if (e.type === 'extend') id = 'UMLExtend';
    var ev = app.factory.createModelAndView({
      id: id, parent: pkg, field: 'ownedElements', diagram: diagram,
      tailView: f.view, headView: t.view,
      tailModel: f.model, headModel: t.model,
      x1: e.points[0][0], y1: e.points[0][1],
      x2: e.points[e.points.length-1][0], y2: e.points[e.points.length-1][1],
      modelInitializer: function(d){
        d.name = (e.type === 'assoc') ? '' : e.type;
        d.source = f.model; d.target = t.model;
        if (e.type === 'include') d.stereotype = 'include';
        if (e.type === 'extend') d.stereotype = 'extend';
      }
    });
    if (ev) rels.push({id: ev._id, points: e.points});
  });

  var nodes = [];
  spec.nodes.forEach(function(n){
    if (views[n.name]) nodes.push({id: views[n.name].view._id,
      left: n.left, top: n.top, width: n.width, height: n.height});
  });
  return JSON.stringify({diagramId: diagram._id, nodes: nodes, edges: rels});
})(%s)
"""


def set_direct_lines(diagram_id):
    """把图内所有边设为 LS_DIRECT（按回写的折线点原样绘制，不让 StarUML 重算路由）。"""
    js = r"""
(function(){
  var dia = app.repository.get(DIA);
  if (!dia) return JSON.stringify({error: 'not found'});
  var n = 0;
  function walk(c){
    (c.ownedViews || []).forEach(function(v){
      if (/Edge|Relationship|Association|Dependency|Include|Extend/.test(v._type)) {
        try { v.lineMode = type.EdgeView.LS_DIRECT; n++; } catch (e) {}
      }
      walk(v);
    });
  }
  walk(dia);
  return JSON.stringify({changed: n});
})()
""".replace("DIA", json.dumps(diagram_id))
    r, _ = S.script(js, timeout=120)
    return _decode(r)


def sync_usecase(title, groups):
    lay = FU.build(groups)
    nodes, edges = [], []
    for g in lay["groups"]:
        a = g["actor"]
        nodes.append({"kind": "actor", "name": a["name"],
                      "left": a["x"], "top": a["y"],
                      "width": a["w"], "height": a["h"]})
        for n, gg in g["geo"].items():
            nodes.append({"kind": "usecase", "name": n,
                          "left": gg["x"], "top": gg["y"],
                          "width": gg["w"], "height": gg["h"]})
        for e in g["assoc"]:
            edges.append({"from": a["name"], "to": e["to"], "type": "assoc",
                          "points": [list(e["p0"]), list(e["p1"])]})
        for e in g["dep"]:
            edges.append({"from": e["from"], "to": e["to"], "type": e["type"],
                          "points": [list(e["p0"]), list(e["p1"])]})

    spec = {"title": title, "nodes": nodes, "edges": edges}
    js = UC_BUILD_JS % json.dumps(spec, ensure_ascii=False)
    r, _ = S.script(js, timeout=240)
    data = _decode(r)
    if isinstance(data, dict) and "error" in data:
        raise RuntimeError(data["error"])
    res = APPLY.apply_geometry(data["diagramId"], data["nodes"], data["edges"])
    set_direct_lines(data["diagramId"])
    return data["diagramId"], res


# ---------------------------------------------------------------------------
# 架构图 / 功能模块图：包 + 依赖
# ---------------------------------------------------------------------------
PKG_BUILD_JS = r"""
(function(spec){
  var model = app.repository.select('@UMLModel')[0];
  if (!model) return JSON.stringify({error: 'no UMLModel'});

  var pkg = null;
  app.repository.select('@UMLPackage').forEach(function(p){
    if (!pkg && p.name === 'StructureDiagrams') pkg = p;
  });
  if (!pkg) {
    pkg = app.factory.createModel({
      id: 'UMLPackage', parent: model, field: 'ownedElements',
      modelInitializer: function(m){ m.name = 'StructureDiagrams'; }
    });
  }

  var diagram = app.factory.createDiagram({
    id: 'UMLPackageDiagram', parent: pkg,
    modelInitializer: function(d){ d.defaultDiagram = true; }
  });
  diagram.name = spec.title;

  var views = {};
  spec.nodes.forEach(function(n){
    var el = app.factory.createModel({
      id: 'UMLPackage', parent: pkg, field: 'ownedElements',
      modelInitializer: function(m){ m.name = n.name; }
    });
    var v = app.factory.createViewOf({diagram: diagram, model: el,
                                      x: n.left, y: n.top});
    if (!v) return;
    try { v.width = n.width; v.height = n.height; } catch (e) {}
    views[n.name] = {view: v, model: el};
  });

  var edges = [];
  spec.edges.forEach(function(e){
    var f = views[e.from], t = views[e.to];
    if (!f || !t) return;
    var ev = app.factory.createModelAndView({
      id: 'UMLDependency', parent: pkg, field: 'ownedElements', diagram: diagram,
      tailView: f.view, headView: t.view,
      tailModel: f.model, headModel: t.model,
      x1: e.points[0][0], y1: e.points[0][1],
      x2: e.points[e.points.length-1][0], y2: e.points[e.points.length-1][1],
      modelInitializer: function(d){ d.source = f.model; d.target = t.model; }
    });
    if (ev) edges.push({id: ev._id, points: e.points});
  });

  var nodes = [];
  spec.nodes.forEach(function(n){
    if (views[n.name]) nodes.push({id: views[n.name].view._id,
      left: n.left, top: n.top, width: n.width, height: n.height});
  });
  return JSON.stringify({diagramId: diagram._id, nodes: nodes, edges: edges});
})(%s)
"""


def sync_package(title, nodes, edges):
    spec = {"title": title, "nodes": nodes, "edges": edges}
    js = PKG_BUILD_JS % json.dumps(spec, ensure_ascii=False)
    r, _ = S.script(js, timeout=240)
    data = _decode(r)
    if isinstance(data, dict) and "error" in data:
        raise RuntimeError(data["error"])
    res = APPLY.apply_geometry(data["diagramId"], data["nodes"], data["edges"])
    set_direct_lines(data["diagramId"])
    return data["diagramId"], res


def func_nodes_edges():
    """功能模块图：StarUML 内建立标准层级依赖（根->分支->角色->条目）。

    母线结构由 Pillow 渲染层绘制；StarUML 的边路由由其自身决定，
    因此这里只保证语义与节点几何正确，不在 StarUML 内伪造母线节点。
    """
    lay = FF.layout()
    nodes, edges = [], []
    root = lay["root"]
    nodes.append({"name": root["name"], "left": root["box_x"], "top": root["y"],
                  "width": root["w"], "height": root["h"]})
    for b in lay["branches"]:
        nodes.append({"name": b["name"], "left": b["box_x"], "top": b["y"],
                      "width": b["w"], "height": b["h"]})
        edges.append({"from": root["name"], "to": b["name"],
                      "points": [[root["cx"], root["y"] + root["h"]],
                                 [b["cx"], lay["bus1_y"]], [b["cx"], b["y"]]]})
        for r in b["roles"]:
            nodes.append({"name": r["name"], "left": r["box_x"], "top": r["y"],
                          "width": r["w"], "height": r["h"]})
            edges.append({"from": b["name"], "to": r["name"],
                          "points": [[b["cx"], b["y"] + b["h"]],
                                     [r["cx"], lay["bus2_y"]], [r["cx"], r["y"]]]})
            for rg in r["rows_geo"]:
                for it in rg["items"]:
                    nm = f'{r["name"]}-{it["text"]}'
                    nodes.append({"name": nm, "left": it["x"], "top": it["y"],
                                  "width": it["w"], "height": it["h"]})
                    cx = it["x"] + FF.ITEM_W / 2
                    edges.append({"from": r["name"], "to": nm,
                                  "points": [[r["cx"], r["y"] + r["h"]],
                                             [cx, rg["bus_y"]], [cx, it["y"]]]})
    return nodes, edges


def arch_nodes_edges():
    """架构图：数据库母线也建成节点，使 StarUML 里的边全部正交。"""
    lay = FA.layout()
    g = lay["geo"]
    nodes, edges = [], []
    for a in g["actors"]:
        nodes.append({"name": a["name"], "left": a["x"], "top": a["y"],
                      "width": a["w"], "height": a["h"]})
    for c in g["clients"]:
        nodes.append({"name": c["main"], "left": c["x"], "top": c["y"],
                      "width": c["w"], "height": c["h"]})
    gw = g["gateway"]
    nodes.append({"name": gw["main"], "left": gw["x"], "top": gw["y"],
                  "width": gw["w"], "height": gw["h"]})
    side = g["side"]
    nodes.append({"name": side["text"], "left": side["x"], "top": side["y"],
                  "width": side["w"], "height": side["h"]})
    for c in g["core"]:
        nodes.append({"name": c["main"], "left": c["x"], "top": c["y"],
                      "width": c["w"], "height": c["h"]})
    for d in g["data"]:
        nodes.append({"name": d["main"], "left": d["x"], "top": d["y"],
                      "width": d["w"], "height": d["h"]})

    # 客户端 <- 参与者
    for i, c in enumerate(g["clients"]):
        a = g["actors"][0] if i == 0 else g["actors"][-1]
        edges.append({"from": a["name"], "to": c["main"],
                      "points": [[c["x"] + c["w"] / 2, a["y"] + FA.ACT_H + FA.ACT_NAME_H],
                                 [c["x"] + c["w"] / 2, c["y"]]]})
    # 客户端 -> 网关
    for c in g["clients"]:
        edges.append({"from": c["main"], "to": gw["main"],
                      "points": [[c["x"] + c["w"] / 2, c["y"] + c["h"]],
                                 [c["x"] + c["w"] / 2, gw["y"]]]})
    # 网关 -> 控制层
    gx = gw["x"] + gw["w"] / 2
    core = g["core"]
    edges.append({"from": gw["main"], "to": core[0]["main"],
                  "points": [[gx, gw["y"] + gw["h"]], [gx, core[0]["y"]]]})
    # 核心层之间
    for i in range(len(core) - 1):
        cx = core[i]["x"] + core[i]["w"] / 2
        edges.append({"from": core[i]["main"], "to": core[i + 1]["main"],
                      "points": [[cx, core[i]["y"] + core[i]["h"]],
                                 [cx, core[i + 1]["y"]]]})
    # 横切关注点 -> 各层
    for c in core:
        edges.append({"from": side["text"], "to": c["main"],
                      "points": [[side["x"] + side["w"], c["y"] + c["h"] / 2],
                                 [c["x"], c["y"] + c["h"] / 2]]})
    # 数据访问层 -> 各数据库
    for d in g["data"]:
        edges.append({"from": core[-1]["main"], "to": d["main"],
                      "points": [[gx, lay["core_bottom"]], [gx, lay["bus_y"]],
                                 [d["x"] + d["w"] / 2, lay["bus_y"]],
                                 [d["x"] + d["w"] / 2, d["y"]]]})
    return nodes, edges


# ---------------------------------------------------------------------------
# E-R 图
# ---------------------------------------------------------------------------
ER_BUILD_JS = r"""
(function(spec){
  var model = app.repository.select('@UMLModel')[0];
  if (!model) return JSON.stringify({error: 'no UMLModel'});

  var pkg = null;
  app.repository.select('@UMLPackage').forEach(function(p){
    if (!pkg && p.name === 'ERModel') pkg = p;
  });
  if (!pkg) {
    pkg = app.factory.createModel({
      id: 'UMLPackage', parent: model, field: 'ownedElements',
      modelInitializer: function(m){ m.name = 'ERModel'; }
    });
  }

  var diagram = app.factory.createDiagram({
    id: 'ERDDiagram', parent: pkg,
    modelInitializer: function(d){ d.defaultDiagram = true; }
  });
  diagram.name = spec.title;

  var views = {};
  spec.nodes.forEach(function(n){
    var el = app.factory.createModel({
      id: 'ERDEntity', parent: pkg, field: 'ownedElements',
      modelInitializer: function(m){ m.name = n.name; }
    });
    var v = app.factory.createViewOf({diagram: diagram, model: el,
                                      x: n.left, y: n.top});
    if (!v) return;
    try { v.width = n.width; v.height = n.height; } catch (e) {}
    views[n.name] = {view: v, model: el};
  });

  var edges = [];
  spec.edges.forEach(function(e){
    var f = views[e.from], t = views[e.to];
    if (!f || !t) return;
    var ev = app.factory.createModelAndView({
      id: 'ERDRelationship', parent: pkg, field: 'ownedElements', diagram: diagram,
      tailView: f.view, headView: t.view,
      tailModel: f.model, headModel: t.model,
      x1: e.points[0][0], y1: e.points[0][1],
      x2: e.points[e.points.length-1][0], y2: e.points[e.points.length-1][1],
      modelInitializer: function(d){
        d.name = e.label || '';
        d.source = f.model; d.target = t.model;
      }
    });
    if (ev) edges.push({id: ev._id, points: e.points});
  });

  var nodes = [];
  spec.nodes.forEach(function(n){
    if (views[n.name]) nodes.push({id: views[n.name].view._id,
      left: n.left, top: n.top, width: n.width, height: n.height});
  });
  return JSON.stringify({diagramId: diagram._id, nodes: nodes, edges: edges});
})(%s)
"""


def er_nodes_edges():
    lay = FE.layout()
    nodes, edges = [], []
    ent = lay["ent"]
    for name, g in ent.items():
        nodes.append({"name": name, "left": g["x"], "top": g["y"],
                      "width": g["w"], "height": g["h"]})
        for a in g["attr_geo"]:
            nm = f'{name}·{a["name"]}'
            nodes.append({"name": nm, "left": a["x"], "top": a["y"],
                          "width": a["w"], "height": a["h"]})
            edges.append({"from": name, "to": nm, "label": "",
                          "points": [[g["cx"], g["cy"]], [a["cx"], a["cy"]]]})
    for r in lay["rels"]:
        ga, gb = ent[r["a"]], ent[r["b"]]
        edges.append({"from": r["a"], "to": r["b"], "label": r["name"],
                      "points": [[ga["cx"], ga["cy"]], [r["cx"], r["cy"]],
                                 [gb["cx"], gb["cy"]]]})
    return nodes, edges


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main():
    # 1) 删除要重建的旧图（按最终图名）
    targets = list(FU.SPECS.keys()) + ["图3-1_知课平台系统架构图.png",
                                       "图3-2_系统功能模块结构图.png",
                                       "图3-3_系统ER图.png"]
    names = [os.path.splitext(t)[0] for t in targets]
    # 旧工程里同名/近似名一并清理
    names += ["图3-1_系统架构图", "图3-2_系统功能模块结构图", "图3-3_系统ER图"]
    names = sorted(set(names))
    print("删除旧图:", delete_diagrams(names))

    ok, fail = [], []
    # 2) 用例图
    for fname, groups in FU.SPECS.items():
        title = os.path.splitext(fname)[0]
        try:
            did, res = sync_usecase(title, groups)
            ok.append(title)
            print(f"  OK  {title}  nodes={res.get('nodes')} edges={res.get('edges')}")
        except Exception as e:
            fail.append((title, str(e)[:160]))
            print(f"  FAIL {title}: {str(e)[:160]}")

    # 3) 架构图
    try:
        n, e = arch_nodes_edges()
        did, res = sync_package("图3-1_知课平台系统架构图", n, e)
        ok.append("图3-1_知课平台系统架构图")
        print(f"  OK  图3-1_知课平台系统架构图  nodes={res.get('nodes')} edges={res.get('edges')}")
    except Exception as ex:
        fail.append(("图3-1", str(ex)[:160]))
        print("  FAIL 图3-1:", str(ex)[:160])

    # 4) 功能模块图
    try:
        n, e = func_nodes_edges()
        did, res = sync_package("图3-2_系统功能模块结构图", n, e)
        ok.append("图3-2_系统功能模块结构图")
        print(f"  OK  图3-2_系统功能模块结构图  nodes={res.get('nodes')} edges={res.get('edges')}")
    except Exception as ex:
        fail.append(("图3-2", str(ex)[:160]))
        print("  FAIL 图3-2:", str(ex)[:160])

    # 5) E-R 图
    try:
        n, e = er_nodes_edges()
        spec = {"title": "图3-3_系统ER图", "nodes": n, "edges": e}
        js = ER_BUILD_JS % json.dumps(spec, ensure_ascii=False)
        r, _ = S.script(js, timeout=240)
        data = _decode(r)
        if isinstance(data, dict) and "error" in data:
            raise RuntimeError(data["error"])
        res = APPLY.apply_geometry(data["diagramId"], data["nodes"], data["edges"])
        set_direct_lines(data["diagramId"])
        ok.append("图3-3_系统ER图")
        print(f"  OK  图3-3_系统ER图  nodes={res.get('nodes')} edges={res.get('edges')}")
    except Exception as ex:
        fail.append(("图3-3", str(ex)[:160]))
        print("  FAIL 图3-3:", str(ex)[:160])

    # 6) 保存工程
    try:
        r, _ = S.script('''
        (function(){
          try { app.commands.execute('project.save'); return 'saved'; }
          catch(e){ return String(e); }
        })()
        ''', timeout=180)
        print("保存工程:", r)
    except Exception as ex:
        print("保存工程失败:", str(ex)[:160])

    print(f"\n=== StarUML 同步完成：成功 {len(ok)} / 失败 {len(fail)} ===")
    for t, err in fail:
        print("  FAIL", t, err)
    return 0 if not fail else 1


if __name__ == "__main__":
    sys.exit(main())
