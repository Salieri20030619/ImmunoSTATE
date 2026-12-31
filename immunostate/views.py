from base64 import b64encode
import json
from .data import WEB, Pair


def asset(bundle, index):
    return "data:image/svg+xml;base64," + b64encode(bundle.figures[index - 1]).decode("ascii")


def json_script(key, data):
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    raw = raw.replace("&", r"\u0026").replace("<", r"\u003c").replace(">", r"\u003e")
    return f'<script type="application/json" id="{key}">{raw}</script>'


def assets(bundle):
    css = "\n".join(
        (WEB / f"{n}.css").read_text(encoding="utf8")
        for n in ("theme", "lab", "screen", "qa", "studio")
    )
    js = ";\n".join(
        (WEB / f"{n}.js").read_text(encoding="utf8")
        for n in ("nav", "lab", "screen", "qa", "studio")
    )
    if bundle.synthetic:
        js = js.replace("显示真实随访", "显示模拟随访").replace("真实随访", "模拟随访")
        js = js.replace("原评测", "模拟案例").replace("实测", "模拟观测")
    return css, js


def lab_page(offline, live):
    lab = (WEB / "lab.html").read_text(encoding="utf8")
    if not live:
        lab = lab.replace('<option value="live">实时推理</option>', "")
    return (
        lab.replace("MODE_LABEL", "离线回放" if offline else "实时推理" if live else "结果回放")
        .replace("LIVE_ONLY", "" if live else "hidden")
        .replace("RUN_LABEL", "运行预测" if live else "回放预测")
    )


def page(bundle, offline=False, live=False):
    if live and (offline or bundle.synthetic):
        raise ValueError("Real inference is available only on the private server")
    synth = bundle.synthetic
    label = "合成示例" if synth else "研究回放"
    mode = "离线回放" if offline else "Shiny for Python"
    info = (
        "图中的点、误差和队列比较都是软件测试用的模拟值。分数与图形分别生成，不能用于比较模型性能。"
        if synth
        else "回放展示已保存的结果，起点与随访来自两次采样。三张图使用相同的二维投影，误差取自原始评测。"
    )
    if live:
        info += "实时推理调用已配置的本地服务，核对输出后才能展示预测。"
    elif offline:
        info += "本文件包含完整回放数据，可以直接在浏览器中读取。"
    qa = (WEB / "qa.html").read_text(encoding="utf8")
    panel = f"""<div id="demo" data-sample="{int(synth)}">
    <header><div class="top">
    <div class="brand">ImmunoSTATE</div>
    <nav class="pages" aria-label="演示章节">
    <button data-page="lab" aria-current="page">预测演示</button>
    <button data-page="overview">模型架构</button><button data-page="dev">开发组</button>
    <button data-page="sl">独立留出</button><button data-page="wang">Wang</button></nav>
    <div class="qaControls"><button type="button" id="toggleQA" aria-expanded="false">本地问答</button>
    <button class="status" data-info>{label}说明</button></div>
    </div></header><main>
    {lab_page(offline,live)}
    {overview(bundle)}
    {evidence(bundle,'sl')}
    {holdout(bundle)}
    {evidence(bundle,'wang')}
    <footer><span>{mode}　/　{label}</span><span></span></footer></main>
    <dialog id="large"><button class="closeit" aria-label="关闭">×</button>
    <div class="scroll"><img alt="放大图件" id="full"/></div></dialog>
    <dialog id="info"><button class="closeit" aria-label="关闭">×</button>
    <div class="kicker">ImmunoSTATE</div><h2>{label}说明</h2><p>{info}</p>
    <h3>如何阅读分布</h3><p>色深表示每格的点数占比。预测点数描述分布采样，不能推断体内细胞总数。</p>
    <h3>种子与模型</h3><p>单个案例的分布展示种子 42。多模态任务还可查询三种子的误差。等权融合合并两组预测点。</p>
    </dialog></div>{qa}"""
    if synth:
        panel = panel.replace("显示真实随访", "显示模拟随访")
    return (
        panel
        + json_script("resultsLocal", bundle.evidence)
        + json_script("bank", bundle.initial(offline))
    )


def figure(bundle, i):
    title = ["模型架构", "Sound Life 开发组", "Wang 三种子", "Sound Life 独立留出"][i - 1]
    caption = (
        "结构示意"
        if i == 1
        else (
            "合成示例，仅供交互演示"
            if bundle.synthetic
            else "单种子留出，横线为供体差值范围" if i == 4 else "图中包含全部三个种子"
        )
    )
    return f"""<figure><button aria-label="放大{title}" class="zoom" data-zoom="{i}">
    <img src="{asset(bundle,i)}" alt="{title}" id="fig{i}"/></button>
    <figcaption><span>{caption}</span><button class="enlarge" data-zoom="{i}">放大图件 ↗</button></figcaption>
    </figure>"""


def holdout(bundle):
    buttons = "".join(
        f'<button data-key="{key}" data-task="sl" aria-pressed="{str(i==0).lower()}">{label}</button>'
        for i, (key, label) in enumerate([("fusion", "等权融合"), ("architecture", "架构改造")])
    )
    panes = "".join(
        f'<div data-local="{key}" {"" if i==0 else "hidden"}>{metrics(bundle,i)}</div>'
        for i, key in enumerate(("fusion", "architecture"))
    )
    note = (
        "数值用于演示页面操作。"
        if bundle.synthetic
        else "一次性评测仅用原种子 42。未融合的架构比较是预设次比较。"
    )
    return f"""<section class="view" id="sl" hidden>
    <div class="heading"><div class="kicker">种子 42　/　D0 至 D90　/　同队列 12 人</div>
    <h1>Sound Life 独立留出</h1></div>
    <div class="grid">{figure(bundle,4)}<section class="side">
    <nav aria-label="留出评测对照" class="switch">{buttons}</nav>{panes}</section></div>
    <p class="limit"><b>单种子</b>{note}</p></section>"""


# Shared comparison views
keys = ["fusion", "architecture"]
labels = ["等权融合", "架构改造"]
refs = ["官方 ST", "官方 ST"]
methods = ["固定等权融合", "ImmunoSTATE"]
topics = ["固定融合能稳定获益吗？", "改造 ST 后，预测误差降低了多少？"]
levels = ["预设主比较", "预设次比较"]
notes = [
    "固定融合将 ImmunoSTATE 与强岭预测的两组细胞等权混合。请同时比较平均误差、改善人数和个体差值范围。",
    "此处比较未融合的适配版与官方 ST。编码和残差路径同时改变。",
]


def pct(p):
    return ("降低" if p.rel > 0 else "升高" if p.rel < 0 else "不变") + f" {abs(p.rel):.2f}%"


def metrics(bundle, i):
    r = Pair(**bundle.summary["pairs"][i])
    return f"""<section class="readout" data-result="{keys[i]}">
    <div class="kicker">{levels[i]}</div><h2>{topics[i]}</h2>
    <div class="numbers"><div><small>平均预测误差</small><strong class="{'up' if r.rel<0 else 'gain'}">{pct(r)}</strong></div>
    <div><small>改善供体</small><strong>{r.wins} <em>/ {r.n} 人</em></strong></div></div>
    <div class="values"><div><span>参照</span>{refs[i]}<b>{r.reference:.6f}</b></div>
    <div><span>比较</span>{methods[i]}<b>{r.model:.6f}</b></div></div>
    <p class="explain">{'演示数据由程序生成，请切换按钮比较示例。' if bundle.synthetic else notes[i]}</p>
    <details><summary>查看供体差值及计算口径</summary>
    <p>逐人计算参照 V 减去比较方法 V，正值表示改善。平均差为 {r.mean:+.6f}，最小至最大值为 {r.worst:+.6f} 至 {r.best:+.6f}。百分比按两组平均 V 的差除以参照平均 V 计算，显示值经过四舍五入。</p></details></section>"""


def overview(bundle):
    return f"""<section class="view" id="overview" hidden>
    <div class="heading"><div class="kicker">STATE &nbsp;/&nbsp; 纵向适配</div>
    <h1>从接种前的 B 细胞，预测随访时的状态分布</h1>
    <p>将同一供体的细胞作为一个集合，保留起点信息，由模型预测群体状态的变化。</p></div>
    <div class="grid">{figure(bundle,1)}
    <div class="routes">
    <button class="route" data-page="dev"><span class="day">D0 → D90</span><span class="arr">↗</span>
    <h2>Sound Life</h2><b>纵向架构改造</b>
    <p>开发组比较三种子，独立留出只评测了种子 42。</p>
    <small>53 人开发 · 12 人一次性留出</small></button>
    <button class="route violet" data-page="wang"><span class="day">D0 → D7</span><span class="arr">↗</span>
    <h2>Wang</h2><b>多模态融合</b>
    <p>拆分配对 BCR 是否测到、受体内容与同细胞对应关系的作用。</p>
    <small>6 人逐人留出 · 探索性评测</small></button>
    </div></div>
    <p class="limit"><b>模型边界</b>两项任务分别训练，没有进行跨队列迁移验证。预测对象是细胞状态分布，不能据此追踪单细胞命运或推断疫苗因果效应。</p></section>"""


def outcome(bundle, cat, selection):
    sl = cat == "sl"
    ids = ["RO", "RC", "Rridge", "Rcopy"] if sl else ["STmask", "STcontent", "STtotal"]
    items = (
        ["相比官方 ST", "相比同宽官方 ST", "相比强岭", "相比收缩后 D0"]
        if sl
        else ["加入恢复标记", "再加受体内容", "完整输入对仅 RNA"]
    )
    e = bundle.evidence
    key = ids[0]
    stat = e["summary"][cat][key]
    r = e[cat][key]
    n = r[0]["n"]
    avg = selection == "avg"
    ix = 0 if avg else e["seeds"].index(selection)
    rel = stat["mean"] if avg else r[ix]["rel"]
    wins = stat["always"] if avg else r[ix]["wins"]

    def val(k, typ=cat):
        x = e["summary"][typ][k]["mean"] if avg else e[typ][k][ix]["rel"]
        return f"{x:+.2f}%".replace("-", "−")

    pairs = (
        (
            [("跨批次对官方 ST", val(key, "cross")), ("同批次对官方 ST", val(key, "same"))]
            + [(items[i], val(k)) for i, k in enumerate(ids) if i > 0]
        )
        if sl
        else [(items[i], val(k)) for i, k in enumerate(ids) if i > 0]
    )
    if not sl:
        u = e["summary"][cat]["STcontent"]["always"] if avg else e[cat]["STcontent"][ix]["wins"]
        pairs.append(("内容每次均改善" if avg else "内容改善人数", f"{u}/{n} 人"))
    vals = "".join(f"<div>{a}<b>{b}</b></div>" for a, b in pairs)
    name = "适配版相对官方 ST" if sl else "恢复标记相对仅 RNA"
    desc = (
        "跨批次仍优于官方 ST，但未超过强岭。直接沿用收缩起点的整体误差更低。"
        if sl
        else "加入受体内容的增益较小且方向不一。错配对照未能证实同细胞配对有稳定收益。"
    )
    if bundle.synthetic:
        desc = "合成示例，仅用于体验随机种子和模型切换，不代表实际评测结果。"
    return f"""<div class="readout" data-result="{selection}"><div class="kicker">{'三种子平均' if avg else '种子 '+selection}</div>
    <h2>{name}</h2><div class="numbers"><div><small>相对降幅</small><strong class="{'gain' if rel>=0 else 'up'}">{rel:.2f}%</strong></div><div><small>{'每次均改善'if avg else '本次改善'}</small><strong>{wins} <em>/ {n} 人</em></strong></div></div>
    <div class="values">{vals}</div><p class="explain">{desc}</p></div>"""


def evidence(bundle, cat):
    sl = cat == "sl"
    title = "Sound Life 开发组" if sl else "Wang 多模态验证"
    tag = "D0 至 D90，53 人，20 轮折外预测" if sl else "D0 至 D7，6 人逐人留出，探索性结果"
    a = ["avg"] + bundle.evidence["seeds"]
    btn = "".join(
        f'<button data-set="{k}" aria-pressed="{str(k=="avg").lower()}">{"均值" if k=="avg" else k}</button>'
        for k in a
    )
    text = "".join(
        f'<div data-pane="{k}" {"" if k=="avg" else "hidden"}>{outcome(bundle,cat,k)}</div>'
        for k in a
    )
    note = (
        "百分比为误差降幅，正值表示改善。均值取三个种子各自的降幅，统计单位仍为供体。"
        if sl
        else "恢复标记记录是否测到合格的配对受体。内容增量以已加入标记为参照，正值表示误差降低。"
    )
    if bundle.synthetic:
        tag = "D0 至 D90，53 个模拟案例" if sl else "D0 至 D7，6 个模拟案例"
    return f"""<section class="view {'' if sl else 'violet'}" id="{'dev' if sl else 'wang'}" hidden>
    <div class="heading"><div class="kicker">三种子　 /　 {tag}</div><h1>{title}</h1></div>
    <div class="grid">{figure(bundle,2 if sl else 3)}<section class="side"><nav class="switch seedtabs" aria-label="切换随机种子">{btn}</nav>{text}</section></div>
    <p class="limit"><b>如何解读</b>{note}</p></section>"""
