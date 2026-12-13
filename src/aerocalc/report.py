"""Plot transformations and portable research outputs. No web server is involved."""
from __future__ import annotations

import csv
from functools import lru_cache
from html import escape
from pathlib import Path

from .config import MODULES, schema, visible
from .core import digest, encode, tr, write

PALETTE = ("#008982", "#DB7339", "#3B76CB", "#9264B9", "#C44667", "#409752", "#926027")
NIGHT = ("#54D5C7", "#FFAF72", "#75B5FF", "#CE9BFF", "#FF90A8", "#97DD8B", "#E7C979")

TABLES = dict(
    polar="极曲线|Polar", pressure="压力分布|Pressure", boundary_layer="边界层|Boundary layer",
    contour="输入翼型坐标|Input contour",
    sensitivity="面板敏感性|Panel sensitivity",
    wing="机翼系数|Wing coefficients", strips="条带载荷|Strip loads", derivatives="稳定性导数|Stability derivatives",
    cycle="循环性能|Cycle metrics", stations="站位参数|Stations", paths="过程路径|Paths",
    cycle_map="循环热图|Cycle map", flow="总静关系|Flow", flow_sweep="马赫数扫描|Mach sweep",
    nozzle="出口参数|Nozzle exit", nozzle_sweep="背压扫描|Back pressure sweep",
    performance="性能|Performance", nozzles="喷管|Nozzles", bypass_sweep="涵道比扫描|Bypass sweep",
    engine_map="发动机热图|Engine map", spools="轴功平衡|Spools", thrust="推力|Thrust",
    metrics="性能指标|Metrics", composition="平衡组分|Equilibrium species", combustion="燃烧|Combustion",
    finite_rate="有限速率|Finite rate", verification="校核|Verification", comparison="对比|Comparison",
    thermo_limits="热力学外推|Extrapolated properties",
)


def fmt(v, lang="en", n=6):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.{n}g}"
    if isinstance(v, bool):
        return tr("是|Yes" if v else "否|No", lang)
    if isinstance(v, (dict, list)):
        return encode(v)
    return str(tr(v, lang))


def table_names(result):
    tables = result["tables"]
    return sorted(tables, key=lambda s: list(TABLES).index(s) if s in TABLES else len(TABLES))


def columns(rows):
    return list(dict.fromkeys(k for r in rows for k in r))


def input_rows(result, lang, include_hidden=False):
    module, params = result["module"], result["inputs"]
    if "filename" in params:
        yield tr("导入文件|Imported file", lang), params["filename"], ""
    if "coordinates" in params:
        yield tr("翼型坐标点|Contour points",lang), str(len(params["coordinates"])), ""
        yield tr("坐标摘要|Contour fingerprint",lang), digest(params["coordinates"])[:16], "SHA-256"
    if "wing_data" in params:
        wing = params["wing_data"]
        ref = wing["reference"]
        yield tr("机翼配置|Wing model",lang), wing["name"], ""
        yield tr("模型摘要|Model fingerprint",lang), digest(wing)[:16], "SHA-256"
        yield "Mach", fmt(wing["mach"],lang), ""
        if not params["viscous"]:
            yield tr("给定型阻|Prescribed profile drag",lang), fmt(wing["profile_drag"],lang), "CD"
        for field,unit in [("area","m²"),("span","m"),("chord","m")]:
            yield "Reference · "+field if lang=="en" else {"area":"参考面积","span":"参考翼展",
                  "chord":"参考弦长"}[field], fmt(ref[field],lang), unit
        yield tr("力矩参考点|Moment reference",lang), fmt(ref["point"],lang), "m"
        for i, surface in enumerate(wing["surfaces"],1):
            yield f"#{i} "+surface["name"], str(len(surface["sections"])), tr("截面|sections",lang)
            yield f"#{i} "+tr("网格|Panels",lang), f"{surface['chord_panels']} × {surface['span_panels']}", ""
        for i, case in enumerate(wing["cases"],1):
            target = f"α {case['alpha']:g}°" if "alpha" in case else f"CL {case['cl']:g}"
            yield tr("工况|Case",lang)+f" {i}", target+f"   β {case['beta']:g}°", ""
    for f in schema(module):
        if not include_hidden and not visible(module, f.key, params):
            continue
        v = params[f.key]
        yield tr(f.label, lang), fmt(f.options[v] if f.options else v, lang, 13), f.unit


def compare(results, names, lang):
    """Align metrics by name and unit. Overlay only like-for-like axes."""
    if len(results) < 2 or len(names) != len(results) or len({r["module"] for r in results}) != 1:
        raise ValueError("请选择同一模块的至少两次计算。|Select at least two runs of one model.")
    lookup = [{(label, unit):value for label,value,unit in r["metrics"]} for r in results]
    rows = []
    for label, unit in dict.fromkeys(k for d in lookup for k in d):
        vs = [d.get((label, unit)) for d in lookup]
        row = {"quantity":tr(label,lang), "unit":unit, **dict(zip(names, vs))}
        if len(vs) == 2 and all(type(x) in (int,float) for x in vs):
            row["Δ B−A"] = vs[1]-vs[0]
            row["Δ %"] = None if vs[0] == 0 else 100*(vs[1]-vs[0])/abs(vs[0])
        rows.append(row)
    for f in schema(results[0]["module"]):
        values = [r["inputs"][f.key] if visible(r["module"],f.key,r["inputs"]) else None
                  for r in results]
        if len(set(values)) > 1:
            rows.append({"quantity":tr(f.label,lang), "unit":f.unit, **dict(zip(names, [
                tr(f.options[v],lang) if f.options and v is not None else v for v in values]))})
    for field,label in (("filename","导入文件|Imported file"),("coordinates","翼型坐标|Contour"),
                        ("wing_data","机翼配置|Wing model")):
        values = [r["inputs"].get(field) for r in results]
        if any(v!=values[0] for v in values[1:]):
            text = [v if field=="filename" or v is None else digest(v)[:16] for v in values]
            rows.append({"quantity":tr(label,lang),"unit":"" if field=="filename" else "SHA-256",
                         **dict(zip(names,text))})
    charts = []
    for template in results[0]["charts"]:
        if "series" not in template:
            continue
        series = []
        for name, r in zip(names, results):
            chart = next((c for c in r["charts"] if all(c.get(k) == template.get(k)
                          for k in ("name","x","y","bars","profiles"))), None)
            if not chart:
                break
            series += [[name+" · "+tr(k,lang), xs,ys] for k,xs,ys in plotted_series(chart)]
        else:
            combined={**template, "series":series}
            if combined.get("profiles"):
                # A comparison contains multiple run-specific lists.
                for k in ("points","splits","preferred"):
                    combined.pop(k,None)
            charts.append(combined)
    return rows, charts


def plotted_series(chart):
    """Break boundary-layer curves at the surface change in all-case plots."""
    series = chart["series"]
    if not chart.get("profiles") or chart.get("invert") or not chart.get("splits"):
        return series
    lines = []
    for (name, xs, ys), i in zip(series,chart["splits"],strict=True):
        if 0 < i < len(xs):
            xs, ys = xs[:i]+[None]+xs[i:], ys[:i]+[None]+ys[i:]
        lines.append([name,xs,ys])
    return lines


def selected_chart(chart, profile=-1):
    if profile >= 0 and chart.get("profiles"):
        title, x, y = chart["series"][profile]
        split = chart["splits"][profile] if "splits" in chart else 0
        if not 0 < split < len(x):
            return {**chart, "profiles":False, "series":[[title,x,y]]}
        stop=split+int(chart.get("invert",False))
        name="|".join(tr(chart["name"],lang)+" · "+title for lang in ("zh","en"))
        return {**chart, "name":name, "profiles":False, "series":[["上表面|Upper",x[:stop],y[:stop]],
                                                    ["下表面|Lower",x[split:],y[split:]]]}
    return chart


@lru_cache
def families():
    from matplotlib.font_manager import fontManager
    known = {font.name for font in fontManager.ttflist}
    return [s for s in ("Segoe UI", "Microsoft YaHei", "PingFang SC", "Heiti SC",
                        "Noto Sans CJK SC", "Arial Unicode MS", "DejaVu Sans") if s in known]


def draw(fig, chart, lang="zh", dark=False, title=False):
    from matplotlib import rc_context
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.ticker import MaxNLocator
    import numpy as np
    colors = NIGHT if dark else PALETTE
    bg, ink, grid = ("#192C3D","#D4E2EE","#33485B") if dark else ("#FFFFFF","#344C62","#DFE8EE")
    with rc_context({"font.family":families() or ["sans-serif"], "font.size":9,
                     "text.color":ink, "xtick.color":ink, "ytick.color":ink,
                     "axes.labelcolor":ink, "axes.facecolor":bg, "figure.facecolor":bg,
                     "axes.edgecolor":grid, "axes.unicode_minus":False,
                     "text.parse_math":False}):
        fig.clear()
        fig.set_facecolor(bg)
        ax = fig.add_subplot(111)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=6)
        ax.spines[["top","right"]].set_visible(False)
        if title:
            ax.set_title(tr(chart["name"],lang), loc="left", pad=12, weight="bold")
        ax.set_xlabel(tr(chart["x"],lang), labelpad=6)
        ax.set_ylabel(tr(chart["y"],lang), labelpad=6)
        if "z" in chart:
            cmap = LinearSegmentedColormap.from_list("aero",["#1B366D","#146C8D","#1EAC97","#B2D875","#FFD563"])
            cmap = cmap.with_extremes(bad="#8798A4" if dark else "#E1E7EA")
            im = ax.pcolormesh(chart["xs"], chart["ys"], np.array(chart["z"], dtype=float),
                               shading="nearest", cmap=cmap, rasterized=False)
            fig.colorbar(im, ax=ax, shrink=.9, pad=.03, label=chart["unit"])
            ax.xaxis.set_major_locator(MaxNLocator(nbins=6))
        else:
            series = plotted_series(chart)
            ax.grid(axis="y" if chart.get("bars") else "both", color=grid, lw=.65)
            for i, (name, x, y) in enumerate(series):
                label = tr(name,lang)
                color = colors[i%len(colors)]
                if chart.get("bars"):
                    width = .68/len(series)
                    pos = np.arange(len(x))
                    ax.bar(pos+(i-(len(series)-1)/2)*width, np.array(y,dtype=float),
                           width=width*.94, color=color, label=label)
                    ax.set_xticks(pos, [fmt(v,lang) for v in x])
                else:
                    ax.plot(np.asarray(x,dtype=float), np.asarray(y,dtype=float), color=color,
                            linewidth=1.85 if len(series)<20 else 1.05, label=label,
                            marker="o" if len(x)<=35 else None, markersize=4.5,
                            markeredgewidth=.7, markeredgecolor=bg, solid_capstyle="round")
            if not chart.get("bars"):
                ax.xaxis.set_major_locator(MaxNLocator(nbins=7))
            if chart.get("invert"):
                ax.invert_yaxis()
            if 1 < len(series) <= 8:
                ax.legend(fontsize=8, frameon=False, loc="best", ncols=2 if len(series)>4 else 1)
            ax.margins(x=.055)
        return ax


def csv_value(v):
    if isinstance(v, (dict,list)):
        return encode(v)
    if isinstance(v,str) and v.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + v
    return v


def to_csv(path, rows, order=None):
    with Path(path).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=order or columns(rows))
        writer.writeheader()
        for r in rows:
            writer.writerow({k:csv_value(v) for k,v in r.items()})


def interactive_spec(chart, lang):
    """Produce inert JSON, with all user-controlled labels escaped as text."""
    def txt(v):
        return escape(fmt(v,lang))
    layout = {"xaxis":{"title":{"text":txt(chart["x"])}}, "yaxis":{"title":{"text":txt(chart["y"])}},
              "title":{"text":txt(chart["name"])}, "template":"none", "margin":dict(l=68,t=68,r=68,b=58),
              "paper_bgcolor":"white", "plot_bgcolor":"#f3f7fa","colorway":list(PALETTE),
              "font":dict(color="#1b344c",size=13), "legend":dict(orientation="h",y=-.24)}
    if chart.get("invert"):
        layout["yaxis"]["autorange"] = "reversed"
    if "z" in chart:
        traces = [dict(type="heatmap", x=chart["xs"],y=chart["ys"],z=chart["z"],colorscale="Viridis",
                       hoverongaps=False, colorbar=dict(title=dict(text=txt(chart["unit"]))))]
    else:
        traces = [dict(name=txt(n),x=[txt(v) if isinstance(v,str) else v for v in x],y=y,
                       type="bar" if chart.get("bars") else "scatter",
                       mode="lines+markers" if len(x)<35 else "lines",connectgaps=False)
                  for n,x,y in plotted_series(chart)]
    return traces, layout


def report_html(result, lang):
    from plotly.offline import get_plotlyjs
    t = lambda s: escape(tr(s,lang))
    title = t(MODULES[result["module"]][0])
    html = ['<!doctype html><html lang="'+lang+'"><head><meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
            'script-src \'unsafe-inline\' \'unsafe-eval\' blob:; img-src data: blob:; '
            'style-src \'unsafe-inline\'; font-src data:; worker-src blob:; connect-src \'none\'">',
            '<title>AeroCalculator · '+title+'</title>',
            """<style>body{margin:auto;max-width:1050px;padding:4%;color:#19344b;background:#f1f5f8;
            font:16px/1.55 system-ui,sans-serif}h1{font-size:32px;margin:0 0 12px}
            header{color:#087a78;font-weight:700}section{background:white;border-radius:12px;
            margin:20px 0;padding:20px}table{border-collapse:collapse;width:100%}
            th,td{text-align:left;padding:7px;border-bottom:1px solid #e2ebf0}
            td{font-variant-numeric:tabular-nums}p{overflow-wrap:anywhere}
            .warn{color:#994716} .plot{height:460px;break-inside:avoid}
            summary{cursor:pointer;font-weight:600}
            @media print{body{background:white}.plot{height:360px}}</style>""",
            '<script>', get_plotlyjs(), '</script></head><body>',
            '<header>AeroCalculator '+escape(result["version"])+' · '+escape(result["created"])+'</header>',
            '<h1>'+title+'</h1>', '<section><table>']
    for label, v, unit in result["metrics"]:
        html.append("<tr><th>"+t(label)+"</th><td>"+escape(fmt(v,lang,10))+"</td><td>"+escape(unit)+"</td></tr>")
    html.append('</table>')
    for key, style in [("notices",""),("warnings","warn")]:
        html += ['<p class="'+style+'">'+t(s)+'</p>' for s in result[key]]
    html.append("</section><section><details open><summary>"+t("输入参数|Parameters")+"</summary><table>")
    for row in input_rows(result,lang):
        html.append("<tr>"+"".join(f"<td>{escape(c)}</td>" for c in row)+"</tr>")
    html.append("</table></details></section>")
    for index, chart in enumerate(result["charts"]):
        traces, layout = interactive_spec(chart,lang)
        def safe(v):
            return encode(v).replace("<",r"\u003c").replace(">",r"\u003e").replace("&",r"\u0026")
        html += [f'<section class="plot" id="p{index}"></section><script>',
                 f'Plotly.newPlot("p{index}",{safe(traces)},{safe(layout)},'
                 '{responsive:true,displaylogo:false,scrollZoom:true});</script>']
    html.append("</body></html>")
    return "\n".join(html)


def export(path: Path, result, lang, *, chart=None, table=None):
    suffix = path.suffix.lower()
    if suffix == ".json":
        write(path,result)
    elif suffix == ".dat" and result["module"]=="airfoil":
        from .aero import section_text
        from xfoil_mac.naca import xfoil_four_buffer
        # Use the actual pre-paneling contour, independent of the
        # selected polar point, pressure plot or boundary-layer table.
        if rows:=result["tables"].get("contour"):
            points=[(r["x"],r["y"]) for r in rows]
        elif "coordinates" in result["inputs"]:
            points=result["inputs"]["coordinates"]
        else:
            points=xfoil_four_buffer(result["inputs"]["naca"])
        path.write_text(section_text(points),encoding="ascii")
    elif suffix == ".csv":
        name = table or table_names(result)[0]
        to_csv(path,result["tables"][name],result.get("columns",{}).get(name))
    elif suffix == ".html":
        path.write_text(report_html(result,lang),encoding="utf-8")
    elif suffix in (".png", ".svg", ".pdf"):
        from matplotlib.figure import Figure
        from matplotlib import rc_context
        with rc_context({"pdf.fonttype":42,"svg.fonttype":"path","text.parse_math":False}):
            fig = Figure(figsize=(8.4,5.0),layout="constrained")
            draw(fig, chart or result["charts"][0], lang, title=True)
            fig.savefig(path,dpi=300,facecolor="white")
    else:
        raise ValueError("Unsupported export format")
