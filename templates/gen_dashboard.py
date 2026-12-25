#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_dashboard.py — 从已对账的 combined.json 生成自包含单文件消费看板（基础版）。

职责边界：只做「账本 → 看板 HTML」呈现层。不解析原始账单、不做去重/守恒
（那些在 references/parsing-rules.md）。读入的 combined.json 必须已通过
守恒校验（主分析 + 单列/剔除 == 全量，偏差 0）。

本骨架实现 dashboard-spec 的五核心模块（KPI 三卡 / 历年趋势+平均线 /
分类构成 / 主分析↔单列双视图 / 明细筛选表），采用苹果风设计令牌。
进阶模块（热力图、快查抽屉、规划表、家人拆分）按 references/dashboard-spec.md
在此基础上增补；每加一个模块，同步在 validation 断言清单加一条。

用法：
    python3 gen_dashboard.py --combined combined.json --out 消费看板.html --title "我的消费看板"
生成后按 references/validation.md 跑 4 道闸门再交付。
"""
import argparse
import json
import html
import os
from collections import defaultdict


def is_main(e):
    """x 为空串 = 计入主分析（消费）；非空 = 单列/剔除池。"""
    return (e.get("x") or "") == ""


def build_model(data):
    exp = data.get("exp", [])
    main = [e for e in exp if is_main(e)]
    excl = [e for e in exp if not is_main(e)]

    def amt(rows):
        return round(sum(abs(r.get("a", 0)) for r in rows), 2)

    by_year = defaultdict(lambda: [0, 0.0])
    for e in main:
        y = str(e.get("y") or (e.get("d", "") or "")[:4])
        by_year[y][0] += 1
        by_year[y][1] += abs(e.get("a", 0))

    by_cat = defaultdict(lambda: [0, 0.0])
    for e in main:
        c = e.get("c") or "未分类"
        by_cat[c][0] += 1
        by_cat[c][1] += abs(e.get("a", 0))

    return {
        "kpi": {"main": amt(main), "excluded": amt(excl), "total": amt(exp)},
        "counts": {"main": len(main), "excluded": len(excl), "total": len(exp)},
        "by_year": {k: [v[0], round(v[1], 2)] for k, v in sorted(by_year.items())},
        "by_cat": {k: [v[0], round(v[1], 2)] for k, v in sorted(
            by_cat.items(), key=lambda kv: -kv[1][1])},
        "rows": [
            {"d": e.get("d"), "s": e.get("s"), "me": e.get("me"),
             "n": e.get("n"), "a": round(abs(e.get("a", 0)), 2),
             "c": e.get("c"), "sc": e.get("sc"), "x": e.get("x") or ""}
            for e in exp
        ],
    }


TEMPLATE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
:root{
 --acc:#0071e3;--acc-h:#0068d8;--navy:#1d1d1f;--label:#424245;--body:#6e6e73;
 --bg:#f2f2f7;--soft:#f5f5f7;--border:#e8e8ed;--card:#fff;
 --ring1:#ff2d55;--ring2:#ff9500;--ring3:#30d158;--success-text:#248a3d;--over:#e30000;
 --sh-sm:0 1px 4px rgba(0,0,0,.06);--sh-md:0 4px 18px rgba(0,0,0,.10);
 --r:10px;--mono:ui-monospace,'SF Mono',Menlo,monospace}
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
 background:var(--bg);color:var(--navy);padding:28px clamp(14px,4vw,48px)}
h1{font-size:26px;margin:0 0 4px}.sub{color:var(--body);font-size:14px;margin-bottom:20px}
.kpi{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-bottom:18px}
.card{background:var(--card);border:1px solid var(--border);border-radius:var(--r);
 padding:16px 20px;box-shadow:var(--sh-sm)}
.card .lbl{color:var(--body);font-size:13px}.card .num{font-size:26px;font-weight:700;margin-top:6px;font-family:var(--mono)}
.section{background:var(--card);border:1px solid var(--border);border-radius:var(--r);
 padding:16px 20px;margin-bottom:16px;box-shadow:var(--sh-sm)}
.section h2{font-size:15px;margin:0 0 12px;color:var(--label)}
.bar{display:flex;align-items:center;gap:8px;margin:5px 0}
.bar .name{width:130px;font-size:13px;color:var(--label)}
.bar .fill{height:14px;background:var(--acc);border-radius:4px;min-width:2px}
.bar .fill.over{background:var(--ring2)}
.bar .v{font-size:12px;color:var(--body);font-family:var(--mono)}
.seg button{border:1px solid var(--border);background:#fff;padding:6px 14px;border-radius:8px;cursor:pointer;font-size:13px}
.seg button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
.filters select,.filters input{border:1px solid var(--border);border-radius:8px;padding:5px 8px;font-size:13px;background:#fff}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--border)}
th{color:var(--body);font-weight:500}
td.a{text-align:right;font-family:var(--mono)}
tr.excluded td.a{color:var(--ring2)}
footer{color:var(--body);font-size:12px;margin-top:16px;font-family:var(--mono)}
@media(max-width:960px){.kpi{grid-template-columns:repeat(2,1fr)}.card .num{font-size:19px}}
@media(max-width:400px){.kpi{grid-template-columns:1fr}}
</style></head><body>
<h1>__TITLE__</h1>
<div class="sub">数据内联 · 离线双击可开 · 主分析 + 单列 = 全量</div>
<div class="kpi">
 <div class="card"><div class="lbl">净支出（主分析）</div><div class="num">¥__MAIN__</div></div>
 <div class="card"><div class="lbl">单列 / 剔除</div><div class="num">¥__EXCL__</div></div>
 <div class="card"><div class="lbl">全量合计</div><div class="num">¥__TOTAL__</div></div>
</div>
<div class="section"><h2>历年消费趋势（主分析）</h2><div id="years"></div></div>
<div class="section"><h2>分类构成（主分析）</h2><div id="cats"></div></div>
<div class="section"><h2>支出明细</h2>
 <div class="seg" id="viewSeg"><button id="btn-main" class="on">主分析</button> <button id="btn-excl">单列 / 剔除</button></div>
 <div class="filters">
  <select id="fyear"><option value="">全部年份</option></select>
  <select id="fsrc"><option value="">全部渠道</option></select>
  <input id="fq" placeholder="商户 / 项目关键词">
  <button id="freset">重置</button>
 </div>
 <table id="detail"><thead><tr><th>日期</th><th>渠道</th><th>商户·对手</th><th>项目</th><th>分类</th><th class="a">金额</th></tr></thead><tbody></tbody></table>
 <div class="v" id="cnt" style="font-size:12px;color:var(--body);margin-top:6px"></div>
</div>
<footer>守恒校验：__MAIN__ + __EXCL__ = __TOTAL__</footer>
<script>
const D=__DATA__;
const fmt=n=>'¥'+Number(n).toLocaleString('zh-CN',{minimumFractionDigits:2});
function bars(el,obj,avg){const m=Math.max(...Object.values(obj).map(v=>v[1]),1);
 document.getElementById(el).innerHTML=Object.entries(obj).map(([k,v])=>
  `<div class="bar"><div class="name">${k}</div><div class="fill${avg&&v[1]>avg?' over':''}" style="width:${v[1]/m*55}%"></div><div class="v">${fmt(v[1])} · ${v[0]}笔</div></div>`).join('');
 if(avg)document.getElementById(el).insertAdjacentHTML('beforeend',
  `<div class="bar"><div class="name">多年平均</div><div class="v">${fmt(avg)}</div></div>`);}
const yv=Object.values(D.by_year);
bars('years',D.by_year,yv.length?Math.round(yv.reduce((s,v)=>s+v[1],0)/yv.length):0);
bars('cats',D.by_cat,0);
let view='main';
const fy=document.getElementById('fyear'),fs=document.getElementById('fsrc');
[...new Set(D.rows.map(r=>(r.d||'').slice(0,4)))].sort().forEach(y=>fy.insertAdjacentHTML('beforeend',`<option>${y}</option>`));
[...new Set(D.rows.map(r=>r.s).filter(Boolean))].forEach(s=>fs.insertAdjacentHTML('beforeend',`<option value="${s}">${s}</option>`));
function render(){
 const q=document.getElementById('fq').value.trim(),y=fy.value,s=fs.value;
 const rows=D.rows.filter(r=>view==='excl'?(r.x!==''):(r.x===''))
  .filter(r=>!y||(r.d||'').startsWith(y)).filter(r=>!s||r.s===s)
  .filter(r=>!q||((r.me||'')+(r.n||'')).includes(q));
 document.querySelector('#detail tbody').innerHTML=rows.slice(0,2000).map(r=>
  `<tr class="${r.x?'excluded':''}"><td>${r.d||''}</td><td>${r.s||''}</td><td>${r.me||''}</td><td>${r.n||''}</td><td>${(r.c||'')+(r.sc?'›'+r.sc:'')}</td><td class="a">${fmt(r.a)}</td></tr>`).join('');
 document.getElementById('cnt').textContent=`共 ${rows.length} 条${rows.length>2000?'（显示前 2000）':''}`;
 document.getElementById('btn-main').classList.toggle('on',view==='main');
 document.getElementById('btn-excl').classList.toggle('on',view==='excl');}
document.getElementById('btn-main').onclick=()=>{view='main';render()};
document.getElementById('btn-excl').onclick=()=>{view='excl';render()};
[fy,fs].forEach(el=>el.onchange=render);
document.getElementById('fq').oninput=render;
document.getElementById('freset').onclick=()=>{fy.value='';fs.value='';document.getElementById('fq').value='';render()};
render();
</script></body></html>"""


def render_html(model, title):
    payload = json.dumps(model, ensure_ascii=False).replace("</", "<\\/")
    return (TEMPLATE
            .replace("__TITLE__", html.escape(title))
            .replace("__MAIN__", f"{model['kpi']['main']:,.2f}")
            .replace("__EXCL__", f"{model['kpi']['excluded']:,.2f}")
            .replace("__TOTAL__", f"{model['kpi']['total']:,.2f}")
            .replace("__DATA__", payload))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--combined", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="我的消费看板")
    args = ap.parse_args()

    with open(args.combined, encoding="utf-8") as f:
        data = json.load(f)
    model = build_model(data)
    k = model["kpi"]
    diff = round(k["main"] + k["excluded"] - k["total"], 2)
    print(f"主分析 ¥{k['main']:,.2f} ({model['counts']['main']}笔) | "
          f"单列 ¥{k['excluded']:,.2f} ({model['counts']['excluded']}笔) | "
          f"全量 ¥{k['total']:,.2f} | 守恒差 ¥{diff}")
    if abs(diff) > 0.01:
        print("⚠ 守恒偏差非 0——先回 parsing-rules.md 对账，再谈生成看板")

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(render_html(model, args.title))
    print(f"已生成 {args.out}")
    print("下一步：按 references/validation.md 跑 4 道闸门，再按 references/deploy.md 交付。")


if __name__ == "__main__":
    main()
