#!/usr/bin/env python
"""
StarUML 模型/几何提取器。

通过 StarUML API Server 的 execute_script 端点，提取图元的完整布局信息
（节点矩形、文字、边的折线点、端点样式），供自渲染使用。

用途：绕开 StarUML 评估版导出图片的 "UNREGISTERED" 水印限制，
      同时可自由控制配色（单色）与输出分辨率。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import staruml_api as S

# ---------------------------------------------------------------------------
# 在 StarUML 内部执行的脚本：把整个图形树序列化为 JSON
# ---------------------------------------------------------------------------
EXTRACT_JS = r"""
(function(){
  function safe(fn, dflt){ try { var v = fn(); return (v === undefined || v === null) ? dflt : v; } catch(e){ return dflt; } }

  function collectViews(container, out){
    (container.ownedViews || []).forEach(function(v){
      out.push(v);
      collectViews(v, out);
    });
  }

  // 图源：当前打开的所有图（Mermaid 生成的图会挂在 UMLPackage / ERDDataModel 等容器下，
  // 未必是 UMLModel 的直接子元素，因此用 working diagrams 最为可靠）
  var working = app.diagrams.getWorkingDiagrams() || [];

  var diagrams = [];
  working.forEach(function(el){

    var views = [];
    collectViews(el, views);

    // 视图 id -> 所属模型元素 id
    var viewById = {};
    views.forEach(function(v){ viewById[v._id] = v; });

    var nodes = [];
    var edges = [];

    views.forEach(function(v){
      var t = safe(function(){ return v._type; }, '');
      var left = safe(function(){ return v.left; }, null);
      var top = safe(function(){ return v.top; }, null);
      var width = safe(function(){ return v.width; }, null);
      var height = safe(function(){ return v.height; }, null);
      var isEdge = /Edge|Relationship|Association|Dependency|Generalization|SeqMessage|FCFlow|Include|Extend/.test(t);
      // 边没有矩形几何，只有折线点；节点必须有矩形
      if (!isEdge && (left === null || top === null || width === null || height === null)) return;

      var rec = {
        id: v._id,
        type: t,
        left: left, top: top, width: width, height: height,
        visible: safe(function(){ return v.visible; }, true),
        lineStyle: safe(function(){ return v.lineStyle; }, null),
        headEndStyle: safe(function(){ return v.headEndStyle; }, null),
        tailEndStyle: safe(function(){ return v.tailEndStyle; }, null),
        lineMode: safe(function(){ return v.lineMode; }, null),
        name: safe(function(){ return v.nameLabel ? v.nameLabel.text : ''; }, ''),
        // 视图本身通常没有 name，文本在 model 上
        modelName: safe(function(){ return v.model ? v.model.name : ''; }, ''),
        text: safe(function(){ return v.text; }, ''),
        font: safe(function(){ return v.font; }, ''),
        fillColor: safe(function(){ return v.fillColor; }, null),
        lineColor: safe(function(){ return v.lineColor; }, null),
        fontColor: safe(function(){ return v.fontColor; }, null),
        showShadow: safe(function(){ return v.showShadow; }, false)
      };

      if (isEdge) {
        // 边：解析折线点与两端连接的视图
        var pts = safe(function(){ return v.points ? v.points.points : null; }, null);
        rec.points = [];
        if (pts && pts.length) {
          pts.forEach(function(p){
            var px = safe(function(){ return p.x; }, null);
            var py = safe(function(){ return p.y; }, null);
            if (px === null || py === null) return;
            if (isNaN(px) || isNaN(py)) return;
            rec.points.push({x: px, y: py});
          });
        }
        var headV = safe(function(){ return v.head; }, null);
        var tailV = safe(function(){ return v.tail; }, null);
        rec.headViewId = headV ? safe(function(){ return headV._id; }, null) : null;
        rec.tailViewId = tailV ? safe(function(){ return tailV._id; }, null) : null;
        // 边的模型元素
        var md = safe(function(){ return v.model; }, null);
        if (md) {
          rec.modelType = safe(function(){ return md._type; }, '');
          rec.modelName = safe(function(){ return md.name; }, '');
          var e1 = safe(function(){ return md.end1; }, null);
          var e2 = safe(function(){ return md.end2; }, null);
          rec.end1Id = e1 ? safe(function(){ return e1._id; }, null) : null;
          rec.end2Id = e2 ? safe(function(){ return e2._id; }, null) : null;
          rec.end1Name = e1 ? safe(function(){ return e1.name; }, '') : '';
          rec.end2Name = e2 ? safe(function(){ return e2.name; }, '') : '';
          rec.end1Card = e1 ? safe(function(){ return e1.cardinality; }, '') : '';
          rec.end2Card = e2 ? safe(function(){ return e2.cardinality; }, '') : '';
          rec.identifying = safe(function(){ return md.identifying; }, null);
          // 时序图专用信息
          rec.messageSort = safe(function(){ return md.messageSort; }, null);
          rec.sequenceNumber = safe(function(){ return md.sequenceNumber; }, null);
          rec.guard = safe(function(){ return md.guard; }, null);
          var src = safe(function(){ return md.source; }, null);
          var tgt = safe(function(){ return md.target; }, null);
          rec.sourceId = src ? safe(function(){ return src._id; }, null) : null;
          rec.targetId = tgt ? safe(function(){ return tgt._id; }, null) : null;
          // 生命线表示（时序图）
          rec.sourceLifeline = src ? safe(function(){ return src.represent ? src.represent._id : null; }, null) : null;
          rec.targetLifeline = tgt ? safe(function(){ return tgt.represent ? tgt.represent._id : null; }, null) : null;
        }
        // 边上的文字标签
        var labels = [];
        ['nameLabel','tailNameLabel','headNameLabel'].forEach(function(k){
          var lb = safe(function(){ return v[k]; }, null);
          if (lb) labels.push({
            kind: k,
            text: safe(function(){ return lb.text; }, ''),
            left: safe(function(){ return lb.left; }, 0),
            top: safe(function(){ return lb.top; }, 0),
            width: safe(function(){ return lb.width; }, 0),
            height: safe(function(){ return lb.height; }, 0),
            font: safe(function(){ return lb.font; }, null)
          });
        });
        // 子视图中的标签（如时序图 EdgeLabelView）
        (v.subViews || []).forEach(function(sv){
          var t = safe(function(){ return sv.text; }, '');
          if (!t) return;
          labels.push({
            kind: 'sub:' + safe(function(){ return sv._type; }, ''),
            text: t,
            left: safe(function(){ return sv.left; }, 0),
            top: safe(function(){ return sv.top; }, 0),
            width: safe(function(){ return sv.width; }, 0),
            height: safe(function(){ return sv.height; }, 0),
            font: safe(function(){ return sv.font; }, null)
          });
        });
        rec.labels = labels;

        // 边的子视图（时序图激活条等）
        var esubs = [];
        (v.subViews || []).forEach(function(sv){
          esubs.push({
            id: sv._id,
            type: safe(function(){ return sv._type; }, ''),
            left: safe(function(){ return sv.left; }, 0),
            top: safe(function(){ return sv.top; }, 0),
            width: safe(function(){ return sv.width; }, 0),
            height: safe(function(){ return sv.height; }, 0),
            name: safe(function(){ return sv.nameLabel ? sv.nameLabel.text : ''; }, ''),
            text: safe(function(){ return sv.text; }, ''),
            font: safe(function(){ return sv.font; }, null)
          });
        });
        rec.subViews = esubs;
        edges.push(rec);
      } else {
        // 节点：收集子视图（隔间 / 列 / 标签），并递归提取子视图的 model 信息
        function subInfo(sv){
          var o = {
            id: sv._id,
            type: safe(function(){ return sv._type; }, ''),
            left: safe(function(){ return sv.left; }, 0),
            top: safe(function(){ return sv.top; }, 0),
            width: safe(function(){ return sv.width; }, 0),
            height: safe(function(){ return sv.height; }, 0),
            name: safe(function(){ return sv.nameLabel ? sv.nameLabel.text : ''; }, ''),
            text: safe(function(){ return sv.text; }, ''),
            font: safe(function(){ return sv.font; }, '')
          };
          var sm = safe(function(){ return sv.model; }, null);
          if (sm) {
            o.modelType = safe(function(){ return sm._type; }, '');
            o.modelName = safe(function(){ return sm.name; }, '');
            o.dataType = safe(function(){ return sm.type || sm.datatype || ''; }, '');
            o.primaryKey = safe(function(){ return sm.primaryKey; }, false);
            o.foreignKey = safe(function(){ return sm.foreignKey; }, false);
            o.nullable = safe(function(){ return sm.nullable; }, null);
            o.underline = safe(function(){ return sv.underline; }, false);
            o.horizontalAlignment = safe(function(){ return sv.horizontalAlignment; }, null);
          }
          // 继续下钻
          var deeper = [];
          (sv.subViews || []).forEach(function(s2){ deeper.push(subInfo(s2)); });
          if (deeper.length) o.subViews = deeper;
          return o;
        }

        var subs = [];
        (v.subViews || []).forEach(function(sv){ subs.push(subInfo(sv)); });
        rec.subViews = subs;
        nodes.push(rec);
      }
    });

    diagrams.push({
      id: el._id,
      type: safe(function(){ return el._type; }, ''),
      name: el.name,
      nodes: nodes,
      edges: edges
    });
  });

  return JSON.stringify({diagrams: diagrams});
})()
"""


def _parse(result):
    """StarUML 返回的字符串是 JSON 的字符串字面量（外层带引号），需二次解码。"""
    if not isinstance(result, str):
        return result
    try:
        data = json.loads(result)
    except json.JSONDecodeError:
        return result
    # 若解出来还是字符串，说明被双重编码
    if isinstance(data, str):
        try:
            return json.loads(data)
        except json.JSONDecodeError:
            return data
    return data


def extract_all():
    """提取项目中所有图的布局数据。"""
    result, _ = S.script(EXTRACT_JS, timeout=180)
    return _parse(result)


def extract_model_elements():
    """提取所有模型元素（类/实体/接口/参与者等）及其属性。"""
    js = r"""
    (function(){
      var models = app.repository.select('@UMLModel');
      if (!models || !models.length) return {error: 'no model'};
      var model = models[0];
      function safe(fn, d){ try { var v = fn(); return (v===undefined||v===null)?d:v; } catch(e){ return d; } }
      function walk(el, depth, out){
        if (depth > 3) return;
        var t = safe(function(){ return el._type; }, '');
        if (t && t !== 'UMLModel' && t !== 'UMLProfile') {
          var rec = { type: t, name: el.name, id: el._id };
          var attrs = [];
          ['attributes','columns','ownedElements'].forEach(function(k){
            (el[k] || []).forEach(function(p){
              attrs.push({
                type: safe(function(){ return p._type; }, ''),
                name: p.name,
                dataType: safe(function(){ return p.type || p.datatype || ''; }, ''),
                visibility: safe(function(){ return p.visibility; }, ''),
                kind: k
              });
            });
          });
          rec.members = attrs;
          out.push(rec);
        }
        (el.ownedElements || []).forEach(function(c){ walk(c, depth+1, out); });
      }
      var out = [];
      (model.ownedElements || []).forEach(function(el){
        if (/Diagram$/.test(safe(function(){ return el._type; }, ''))) return;
        walk(el, 0, out);
      });
      return JSON.stringify({elements: out});
    })()
    """
    result, _ = S.script(js, timeout=120)
    return _parse(result)


if __name__ == "__main__":
    data = extract_all()
    if "error" in data:
        print("ERROR:", data["error"])
        sys.exit(1)
    for d in data["diagrams"]:
        print(f"[{d['type']}] {d['name']}: {len(d['nodes'])} nodes, {len(d['edges'])} edges")
