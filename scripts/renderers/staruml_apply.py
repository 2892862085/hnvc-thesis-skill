#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
StarUML 几何回写器。

把 Python 侧计算好的精确几何（节点矩形 + 边折线）写回 StarUML 视图，
使 StarUML 里的模型与最终渲染出来的图完全一致。

关键 API：
  app.engine.deleteElements(models, views)              删除元素
  app.engine.modifyEdge(edge, type.Points)              改边折线
  app.repository.getOperationBuilder().fieldAssign(...)  改边折线（字符串写法）
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import staruml_api as S


APPLY_JS = r"""
(function(){
  var DIA = DIAGRAM_ID;
  var NODES = NODES_JSON;
  var EDGES = EDGES_JSON;

  var dia = app.repository.get(DIA);
  if (!dia) return JSON.stringify({error: 'diagram not found', id: DIA});

  var nodeMap = {};
  NODES.forEach(function(n){ nodeMap[n.id] = n; });
  var edgeMap = {};
  EDGES.forEach(function(e){ edgeMap[e.id] = e; });

  var hitN = 0, hitE = 0, miss = [];

  (dia.ownedViews || []).forEach(function(v){
    var n = nodeMap[v._id];
    if (n) {
      try {
        v.left = n.left; v.top = n.top;
        if (n.width !== null && n.width !== undefined) v.width = n.width;
        if (n.height !== null && n.height !== undefined) v.height = n.height;
        hitN++;
      } catch (e) { miss.push('node ' + v._id + ': ' + e); }
      return;
    }
    var e = edgeMap[v._id];
    if (e) {
      try {
        var points = new type.Points();
        e.points.forEach(function(p){
          points.add(new type.Point(p[0], p[1]));
        });
        app.engine.modifyEdge(v, points);
        hitE++;
      } catch (err) { miss.push('edge ' + v._id + ': ' + err); }
    }
  });

  return JSON.stringify({nodes: hitN, edges: hitE, miss: miss});
})()
"""


def apply_geometry(diagram_id, nodes, edges):
    """把几何写回指定图。

    nodes: [{id, left, top, width, height}]
    edges: [{id, points: [[x, y], ...]}]
    """
    js = (APPLY_JS
          .replace("DIAGRAM_ID", json.dumps(diagram_id))
          .replace("NODES_JSON", json.dumps(nodes, ensure_ascii=False))
          .replace("EDGES_JSON", json.dumps(edges, ensure_ascii=False)))
    result, _ = S.script(js, timeout=180)
    try:
        data = json.loads(result)
        if isinstance(data, str):
            data = json.loads(data)
    except Exception:
        return {"raw": result}
    return data


def pts_string(points):
    """[[x,y], ...] -> 'x:y;x:y'"""
    return ";".join(f"{int(round(p[0]))}:{int(round(p[1]))}" for p in points)


def delete_elements(ids):
    """按 id 删除模型元素（图/包等）。"""
    js = r"""
(function(){
  var IDS = IDS_JSON;
  var all = app.repository.getAll();
  var set = {};
  IDS.forEach(function(i){ set[i] = true; });
  var targets = all.filter(function(e){ return set[e._id]; });
  if (!targets.length) return JSON.stringify({deleted: 0});
  app.engine.deleteElements(targets, []);
  return JSON.stringify({deleted: targets.length});
})()
""".replace("IDS_JSON", json.dumps(list(ids)))
    result, _ = S.script(js, timeout=120)
    try:
        data = json.loads(result)
        if isinstance(data, str):
            data = json.loads(data)
    except Exception:
        return {"raw": result}
    return data


def auto_layout(diagram_id, direction="LD_LR", node=44, edge=24, rank=80):
    """调用 StarUML 自动布局（直角线型）。

    direction: 'LD_LR' | 'LD_TB' | 'LD_RL' | 'LD_BT'
    """
    js = r"""
(function(){
  var DIA = DIAGRAM_ID;
  var dia = app.repository.get(DIA);
  if (!dia) return JSON.stringify({error: 'diagram not found'});
  var dir = type.Diagram[DIR];
  try {
    app.engine.layoutDiagram(dia, dir, {node: NODE, edge: EDGE, rank: RANK}, type.EdgeView.LS_RECTILINEAR);
    return JSON.stringify({ok: true, dir: DIR});
  } catch (e) {
    return JSON.stringify({error: String(e)});
  }
})()
""".replace("DIAGRAM_ID", json.dumps(diagram_id)) \
   .replace("DIR", json.dumps(direction)) \
   .replace("NODE", str(node)).replace("EDGE", str(edge)).replace("RANK", str(rank))
    result, _ = S.script(js, timeout=180)
    try:
        data = json.loads(result)
        if isinstance(data, str):
            data = json.loads(data)
    except Exception:
        return {"raw": result}
    return data


def set_multiplicity_visible(diagram_id, visible=False):
    """显示/隐藏多重性标签（默认隐藏，避免出现无意义的 'none'）。"""
    js = r"""
(function(){
  var dia = app.repository.get(DIA);
  if (!dia) return JSON.stringify({error: 'not found'});
  var n = 0;
  (dia.ownedViews || []).forEach(function(v){
    if (v._type === 'UMLAssociationView') {
      try { v.showMultiplicity = VIS; n++; } catch (e) {}
    }
  });
  return JSON.stringify({changed: n});
})()
""".replace("DIA", json.dumps(diagram_id)) \
   .replace("VIS", "true" if visible else "false")
    result, _ = S.script(js, timeout=90)
    try:
        data = json.loads(result)
        if isinstance(data, str):
            data = json.loads(data)
    except Exception:
        return {"raw": result}
    return data


def find_by_name(name, type_hint=None):
    js = r"""
(function(){
  var NAME = NAME_JSON;
  var all = app.repository.getAll();
  var hits = all.filter(function(e){
    if (e.name !== NAME) return false;
    return true;
  });
  return JSON.stringify(hits.map(function(e){ return {id: e._id, type: e._type}; }));
})()
""".replace("NAME_JSON", json.dumps(name))
    result, _ = S.script(js, timeout=60)
    try:
        data = json.loads(result)
        if isinstance(data, str):
            data = json.loads(data)
    except Exception:
        return []
    return data
