# -*- coding: utf-8 -*-
"""生成新版汇报 PPT：ppt/小阳灵子_汇报.pptx（13 页，全新版式 + 演讲者备注）。

设计：深蓝 + 米白 + 暖金的报告册风格；按「为什么做 -> 怎么做 -> 用了什么数据与技术 -> 重点问题 -> 现场演示」组织。
依赖：python-pptx、Pillow。运行：python scripts/build_ppt.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "screenshots"
OUT = ROOT / "ppt" / "小阳灵子_汇报.pptx"
LOGO = ROOT / "ppt" / "_logo.png"

# 色彩：深海军蓝 + 米白纸感 + 暖金 + 清透蓝
NAVY = RGBColor(0x1F, 0x3A, 0x4F)
NAVY_SOFT = RGBColor(0x2B, 0x4D, 0x66)
BLUE = RGBColor(0x4C, 0x84, 0xB8)
BLUE_DEEP = RGBColor(0x2F, 0x5F, 0x8A)
BLUE_PALE = RGBColor(0xE8, 0xF2, 0xFA)
GOLD = RGBColor(0xC5, 0x9A, 0x45)
GOLD_DEEP = RGBColor(0x8E, 0x66, 0x18)
GOLD_PALE = RGBColor(0xFA, 0xF1, 0xDB)
PAPER = RGBColor(0xF7, 0xF3, 0xE9)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x22, 0x33, 0x43)
MUTED = RGBColor(0x6A, 0x7A, 0x88)
LINE = RGBColor(0xDD, 0xE4, 0xE9)
LINE_WARM = RGBColor(0xE8, 0xDA, 0xBE)
DANGER = RGBColor(0xB5, 0x4A, 0x3E)
DANGER_PALE = RGBColor(0xFA, 0xEA, 0xE6)

FONT = "微软雅黑"
W, H = 13.333, 7.5
TOTAL = 13


def make_logo() -> Path:
    """生成 256px 透明底品牌图标（白底圆角 + 暖阳 + 药盒）。"""
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, 248, 248), radius=56, fill=(255, 255, 255, 255))
    d.ellipse((150, 34, 218, 102), fill=(244, 211, 132, 255))
    for x1, y1, x2, y2 in [(184, 16, 184, 32), (236, 68, 220, 68), (224, 28, 212, 40), (144, 28, 156, 40)]:
        d.line((x1, y1, x2, y2), fill=(214, 170, 78, 255), width=8)
    d.rounded_rectangle((44, 90, 186, 220), radius=24, fill=(76, 132, 184, 255))
    d.rounded_rectangle((44, 90, 186, 132), radius=24, fill=(197, 154, 69, 255))
    d.rounded_rectangle((56, 103, 174, 118), radius=7, fill=(250, 232, 180, 255))
    pill = Image.new("RGBA", (150, 70), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pill)
    pd.rounded_rectangle((8, 18, 142, 52), radius=17, fill=(255, 255, 255, 255))
    pd.rounded_rectangle((8, 18, 75, 52), radius=17, fill=(232, 243, 252, 255))
    pill = pill.rotate(-28, resample=Image.BICUBIC, expand=False)
    img.alpha_composite(pill, (38, 102))
    LOGO.parent.mkdir(parents=True, exist_ok=True)
    img.save(LOGO)
    return LOGO


def set_font(run, size=15, color=INK, bold=False, font=FONT):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = False
    run.font.color.rgb = color
    run.font.name = font
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", font)


def no_shadow(shape):
    try:
        shape.shadow.inherit = False
    except Exception:
        pass


def rect(slide, x, y, w, h, fill=None, line=None, lw=1.0, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    no_shadow(s)
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE and radius is not None:
        try:
            s.adjustments[0] = radius
        except Exception:
            pass
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(lw)
    s.text_frame.word_wrap = True
    return s


def txt(slide, x, y, w, h, items, size=15, color=INK, bold=False, align=PP_ALIGN.LEFT,
        spacing=1.15, space_after=3, anchor=MSO_ANCHOR.TOP, margins=(0.02, 0.02, 0.02, 0.02)):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left, tf.margin_right, tf.margin_top, tf.margin_bottom = [Inches(m) for m in margins]
    if isinstance(items, str):
        items = [items]
    first = True
    for it in items:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        opts = {}
        if isinstance(it, dict):
            opts = it
            runs = it.get("runs", [""])
        elif isinstance(it, tuple):
            runs = [it]
        elif isinstance(it, list):
            runs = it
        else:
            runs = [it]
        if isinstance(runs, (str, tuple)):
            runs = [runs]
        p.alignment = opts.get("align", align)
        p.line_spacing = opts.get("spacing", spacing)
        p.space_after = Pt(opts.get("space_after", space_after))
        p.space_before = Pt(0)
        for r in runs:
            if isinstance(r, tuple):
                t, ro = r
            else:
                t, ro = r, {}
            run = p.add_run()
            run.text = t
            set_font(run, ro.get("size", opts.get("size", size)), ro.get("color", opts.get("color", color)),
                     ro.get("bold", opts.get("bold", bold)))
    return box


def shape_text(shape, items, size=14, color=INK, bold=False, align=PP_ALIGN.CENTER, spacing=1.08,
               anchor=MSO_ANCHOR.MIDDLE, margins=(0.08, 0.05, 0.04, 0.04)):
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left, tf.margin_right, tf.margin_top, tf.margin_bottom = [Inches(m) for m in margins]
    if isinstance(items, str):
        items = [items]
    first = True
    for it in items:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = align
        p.line_spacing = spacing
        p.space_after = Pt(0)
        runs = it if isinstance(it, list) else [it]
        for r in runs:
            if isinstance(r, tuple):
                t, ro = r
            else:
                t, ro = r, {}
            run = p.add_run()
            run.text = t
            set_font(run, ro.get("size", size), ro.get("color", color), ro.get("bold", bold))
    return shape


def arrow(slide, x1, y1, x2, y2, color=GOLD, lw=1.75, dash=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(lw)
    ln = c.line._get_or_add_ln()
    if dash:
        d = etree.SubElement(ln, qn("a:prstDash"))
        d.set("val", "dash")
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    return c


def line(slide, x1, y1, x2, y2, color=LINE, lw=1.0, dash=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(lw)
    if dash:
        ln = c.line._get_or_add_ln()
        d = etree.SubElement(ln, qn("a:prstDash"))
        d.set("val", "dash")
    return c


def add_logo(slide, x=12.24, y=0.34, w=0.48):
    slide.shapes.add_picture(str(LOGO), Inches(x), Inches(y), width=Inches(w))


def page_frame(slide, idx, kicker, title):
    """新版页面框架：米白底 + 左侧深蓝书脊 + 金色章节标签 + 右上角 Logo。"""
    rect(slide, 0, 0, W, H, fill=PAPER, line=None, shape=MSO_SHAPE.RECTANGLE)
    rect(slide, 0, 0, 0.34, H, fill=NAVY, line=None, shape=MSO_SHAPE.RECTANGLE)
    rect(slide, 0, 0.52, 0.34, 0.1, fill=GOLD, line=None, shape=MSO_SHAPE.RECTANGLE)
    txt(slide, 0.76, 0.28, 8.0, 0.26, [[(kicker, {"size": 10, "bold": True, "color": GOLD_DEEP})]], spacing=1.0)
    txt(slide, 0.76, 0.52, 10.9, 0.62, [[(title, {"size": 25, "bold": True, "color": NAVY})]], spacing=1.0)
    rect(slide, 0.78, 1.2, 0.9, 0.05, fill=GOLD, line=None, shape=MSO_SHAPE.RECTANGLE)
    add_logo(slide)
    txt(slide, 0.78, 7.08, 6.0, 0.22, [[("小阳灵子 · 智能体开发技术期末汇报", {"size": 8.5, "color": MUTED})]], spacing=1.0)
    txt(slide, 11.9, 7.06, 0.86, 0.24, [[(f"{idx:02d} / {TOTAL}", {"size": 9, "color": MUTED})]], align=PP_ALIGN.RIGHT, spacing=1.0)


def pic_card(slide, filename, x, y, w, rot=0, line_color=LINE_WARM):
    path = SHOTS / filename
    iw, ih = Image.open(path).size
    h = w * ih / iw
    fr = rect(slide, x - 0.05, y - 0.05, w + 0.10, h + 0.10, fill=WHITE, line=line_color, lw=1.0, radius=0.04)
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    pic.line.color.rgb = line_color
    pic.line.width = Pt(0.6)
    if rot:
        fr.rotation = rot
        pic.rotation = rot
    return h


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def build():
    make_logo()
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)
    blank = prs.slide_layouts[6]

    # ================= 01 封面 =================
    s = prs.slides.add_slide(blank)
    rect(s, 0, 0, W, H, fill=NAVY, line=None, shape=MSO_SHAPE.RECTANGLE)
    # 抽象暖阳：用大小两个圆形压出层次
    rect(s, 10.15, -1.25, 4.6, 4.6, fill=NAVY_SOFT, line=None, shape=MSO_SHAPE.OVAL)
    rect(s, 11.15, -0.55, 2.7, 2.7, fill=RGBColor(0xF0, 0xCB, 0x82), line=None, shape=MSO_SHAPE.OVAL)
    rect(s, 0, 5.96, W, 0.04, fill=GOLD, line=None, shape=MSO_SHAPE.RECTANGLE)

    txt(s, 0.82, 0.83, 8.5, 0.3, [[("智能体开发技术（Python + FastAPI）· 期末项目汇报", {"size": 11, "bold": True, "color": RGBColor(0xE7, 0xC9, 0x83)})]])
    txt(s, 0.8, 1.34, 7.2, 0.95, [[("小阳灵子", {"size": 52, "bold": True, "color": WHITE})]], spacing=0.95)
    txt(s, 0.84, 2.36, 6.8, 0.62, [[("老人用药提醒与药盒识别智能体", {"size": 23, "bold": True, "color": RGBColor(0xEB, 0xF3, 0xF8)})]])
    txt(s, 0.86, 3.08, 6.6, 0.34, [[("向阳守护 · 拍药盒问用法 · 到点暖心提醒", {"size": 13, "color": RGBColor(0xB9, 0xCE, 0xDD)})]])

    chips = [("老人端 × 家属端", 0.86, 1.68), ("FastAPI + 智能体", 2.72, 1.68), ("离线可演示", 4.6, 1.2)]
    for label, cx, cw in chips:
        b = rect(s, cx, 3.78, cw, 0.44, fill=None, line=RGBColor(0x6F, 0x8D, 0xA4), lw=1.0, radius=0.5)
        shape_text(b, label, size=11, color=RGBColor(0xF0, 0xE4, 0xC8), bold=True)

    txt(s, 0.86, 5.6, 5.8, 0.3, [[("汇报人：杨成、王天哲　｜　2026 年 12 月", {"size": 11, "color": RGBColor(0xB8, 0xCB, 0xD9)})]])

    # 封面右侧：两张真实运行截图叠放
    pic_card(s, "09_family_dashboard.png", 8.25, 2.25, 4.35, rot=3, line_color=RGBColor(0xE8, 0xCF, 0x97))
    h1 = pic_card(s, "02_elder_home.png", 6.78, 1.18, 5.5, rot=-1, line_color=RGBColor(0xE8, 0xCF, 0x97))
    txt(s, 6.82, 1.0 + h1 + 0.2, 5.2, 0.3, [[("新版界面：老人端三栏照护台 / 家属端关怀工作台", {"size": 9.5, "color": RGBColor(0xD5, 0xE1, 0xEA)})]])
    add_notes(s, "各位老师好，我们汇报的项目叫「小阳灵子」，是一个面向居家养老场景的用药提醒与药盒识别智能体。老人可以拍药盒问用法、说一句话设提醒、到点收到提醒并打卡；子女在另一端打开家属关怀台，就能看到老人今天的服药情况和近七天依从率。这一页右边两张图就是我们最后做出来的老人端和家属端真实运行截图。")

    # ================= 02 选题背景 =================
    s = prs.slides.add_slide(blank)
    page_frame(s, 2, "01 / 选题背景", "为什么做：老人用药，难在“记得住、看得懂、有人管”")
    rows = [
        ("01", "记不住", "多种药、一天多次、饭前饭后要求不同，老人靠脑子记很容易漏服或重复服。"),
        ("02", "看不懂", "药盒字小、说明书术语多；子女不在身边，老人遇到“这个药能不能一起吃”常常没人可问。"),
        ("03", "管不到", "老人说“吃过了”，子女也无法确认；等到发现漏服，往往已经过去很久。"),
    ]
    y = 1.62
    for num, head, body in rows:
        txt(s, 0.82, y, 0.72, 0.7, [[(num, {"size": 28, "bold": True, "color": GOLD})]], spacing=1.0)
        txt(s, 1.62, y - 0.02, 1.35, 0.4, [[(head, {"size": 20, "bold": True, "color": NAVY})]])
        txt(s, 3.02, y - 0.01, 4.5, 1.0, [[(body, {"size": 13.2, "color": INK})]], spacing=1.38)
        line(s, 1.62, y + 1.0, 7.55, y + 1.0, color=LINE, lw=0.8)
        y += 1.48

    # 右侧：我们的切入点
    rect(s, 8.28, 1.52, 4.35, 5.08, fill=NAVY, line=None, radius=0.06)
    txt(s, 8.62, 1.84, 3.7, 0.28, [[("OUR FOCUS", {"size": 10, "bold": True, "color": RGBColor(0xE6, 0xC4, 0x7D)})]])
    txt(s, 8.62, 2.18, 3.7, 1.0, [[("不买硬件，", {"size": 21, "bold": True, "color": WHITE})], [("用手机把用药闭环跑通", {"size": 21, "bold": True, "color": WHITE})]], spacing=1.22)
    focus = [("0", "额外硬件"), ("2", "类使用角色"), ("1", "条完整闭环")]
    fy = 3.72
    for big, label in focus:
        txt(s, 8.64, fy, 0.8, 0.52, [[(big, {"size": 28, "bold": True, "color": RGBColor(0xE7, 0xC7, 0x81)})]], spacing=1.0)
        txt(s, 9.52, fy + 0.1, 2.7, 0.34, [[(label, {"size": 14, "color": RGBColor(0xE6, 0xEE, 0xF4)})]])
        fy += 0.82
    txt(s, 8.64, 6.04, 3.55, 0.3, [[("切入点：拍照 + 语音，降低老人使用门槛", {"size": 9.5, "color": RGBColor(0xB9, 0xCE, 0xDD)})]])
    add_notes(s, "我们选题没有从“做个聊天机器人”出发，而是从三个真实困难出发：记不住、看不懂、管不到。智能药盒要额外买硬件，普通用药 App 又要老人手动输入、字还很小。所以我们的切入点是零硬件：用老人手边的手机拍照和说话，把用药提醒、知识问答、打卡和家属查看连成一条闭环。")

    # ================= 03 用户与场景 =================
    s = prs.slides.add_slide(blank)
    page_frame(s, 3, "02 / 用户与场景", "两个角色，一条用药闭环")
    # 老人人物卡
    rect(s, 0.78, 1.55, 5.72, 3.55, fill=WHITE, line=LINE, radius=0.06)
    rect(s, 0.78, 1.55, 0.07, 3.55, fill=GOLD, line=None, shape=MSO_SHAPE.RECTANGLE)
    rect(s, 1.14, 1.86, 0.78, 0.78, fill=GOLD_PALE, line=LINE_WARM, shape=MSO_SHAPE.OVAL)
    txt(s, 1.14, 1.86, 0.78, 0.78, [[("陈", {"size": 24, "bold": True, "color": GOLD_DEEP})]], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    txt(s, 2.12, 1.84, 3.8, 0.4, [[("老人端 · 陈玉兰", {"size": 21, "bold": True, "color": NAVY})]])
    txt(s, 2.12, 2.28, 3.8, 0.3, [[("78 岁 · 独居或与老伴同住 · 不会打字", {"size": 11.5, "color": MUTED})]])
    txt(s, 1.16, 2.94, 4.9, 0.5, [[("她的问题不是“不想吃”，而是“太容易忘、又不好意思总问孩子”。", {"size": 12.5, "color": INK})]], spacing=1.3)
    elder_need = ["拍药盒就能看懂用法和禁忌", "说一句话就能设置每天提醒", "到点有大字弹窗和语音提醒，点一下就能打卡"]
    yy = 3.55
    for t in elder_need:
        rect(s, 1.18, yy + 0.08, 0.12, 0.12, fill=GOLD, line=None, shape=MSO_SHAPE.OVAL)
        txt(s, 1.44, yy - 0.02, 4.7, 0.32, [[(t, {"size": 12.2, "color": INK})]])
        yy += 0.44

    # 家属人物卡
    rect(s, 6.82, 1.55, 5.72, 3.55, fill=WHITE, line=LINE, radius=0.06)
    rect(s, 6.82, 1.55, 0.07, 3.55, fill=BLUE, line=None, shape=MSO_SHAPE.RECTANGLE)
    rect(s, 7.18, 1.86, 0.78, 0.78, fill=BLUE_PALE, line=RGBColor(0xCF, 0xE2, 0xF2), shape=MSO_SHAPE.OVAL)
    txt(s, 7.18, 1.86, 0.78, 0.78, [[("陈", {"size": 24, "bold": True, "color": BLUE_DEEP})]], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    txt(s, 8.16, 1.84, 3.9, 0.4, [[("家属端 · 陈晓梅", {"size": 21, "bold": True, "color": NAVY})]])
    txt(s, 8.16, 2.28, 4.0, 0.3, [[("46 岁 · 陈玉兰的女儿 · 工作日不在老人身边", {"size": 11.5, "color": MUTED})]])
    txt(s, 7.2, 2.94, 4.9, 0.5, [[("她不需要“24 小时盯着”，只需要“有异常时第一时间知道”。", {"size": 12.5, "color": INK})]], spacing=1.3)
    fam_need = ["打开就能看到今天吃了没有、还差几次", "近 7 天依从率和每天柱状图，一眼看懂", "漏服、超时未打卡自动亮起风险提醒"]
    yy = 3.55
    for t in fam_need:
        rect(s, 7.22, yy + 0.08, 0.12, 0.12, fill=BLUE, line=None, shape=MSO_SHAPE.OVAL)
        txt(s, 7.48, yy - 0.02, 4.7, 0.32, [[(t, {"size": 12.2, "color": INK})]])
        yy += 0.44

    # 底部闭环
    flow = ["拍药盒", "问用法", "设提醒", "到点打卡", "家属看见"]
    fx = 0.8
    fw = 2.18
    for i, label in enumerate(flow):
        b = rect(s, fx, 5.6, fw, 0.62, fill=NAVY if i == 0 or i == 4 else BLUE_PALE,
                 line=None if i == 0 or i == 4 else RGBColor(0xCF, 0xE2, 0xF2), radius=0.35)
        shape_text(b, label, size=12.5, color=WHITE if i == 0 or i == 4 else BLUE_DEEP, bold=True)
        if i < len(flow) - 1:
            arrow(s, fx + fw + 0.06, 5.91, fx + fw + 0.26, 5.91, color=GOLD, lw=1.4)
        fx += fw + 0.31
    txt(s, 0.8, 6.42, 11.8, 0.3, [[("设计原则：老人端每一步不超过 1 个动作；家属端只看结论和异常，不堆表格。", {"size": 10.5, "color": MUTED})]], align=PP_ALIGN.CENTER)
    add_notes(s, "我们的用户有两类：一类是 78 岁的陈玉兰奶奶，她不会打字，眼神也不太好；另一类是 46 岁的女儿陈晓梅，她最想知道母亲今天有没有按时吃药、有没有异常。所以产品做成两端：老人端尽量少步骤，拍照、说话、点一下打卡；家属端只看关键指标和风险提醒。两端合起来才是一条完整闭环。")

    # ================= 04 我是怎么做出来的 =================
    s = prs.slides.add_slide(blank)
    page_frame(s, 4, "03 / 开发过程", "我是怎么做出来的：从需求到可演示的 5 步")
    steps = [
        ("1", "选题与调研", "访谈身边老人与家属，确定“居家用药”场景，梳理 3 个核心痛点。", "输出：选题与需求分析"),
        ("2", "SDD 规格", "把需求写成 14 条功能需求、9 个用户故事、26 条 Given-When-Then 验收标准。", "输出：规格说明书"),
        ("3", "架构与数据", "先画架构图、ER 图、接口表，再定 8 张表与 8 个 Agent 工具。", "输出：技术设计 + 任务清单"),
        ("4", "分模块开发", "按分支推进：后端骨架、智能体、语音视觉、前端双端、文档测试，PR 合并。", "输出：6 分支 / 24 次提交"),
        ("5", "测试与演示", "21 个 pytest 用例 + 端到端冒烟脚本，准备离线演示和汇报材料。", "输出：12 张截图 + 本 PPT"),
    ]
    x = 0.78
    w = 2.18
    gap = 0.28
    line(s, 1.0, 2.18, 12.35, 2.18, color=LINE_WARM, lw=2.0)
    for i, (num, head, body, out) in enumerate(steps):
        cx = x + w / 2
        rect(s, cx - 0.32, 1.86, 0.64, 0.64, fill=NAVY if i == 0 else WHITE, line=GOLD, lw=1.6, shape=MSO_SHAPE.OVAL)
        txt(s, cx - 0.32, 1.86, 0.64, 0.64, [[(num, {"size": 19, "bold": True, "color": WHITE if i == 0 else GOLD_DEEP})]], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, spacing=1.0)
        txt(s, x, 2.72, w, 0.36, [[(head, {"size": 16.5, "bold": True, "color": NAVY})]], align=PP_ALIGN.CENTER)
        txt(s, x, 3.16, w, 1.42, [[(body, {"size": 11.2, "color": INK})]], spacing=1.42, align=PP_ALIGN.LEFT)
        ob = rect(s, x, 4.68, w, 0.62, fill=GOLD_PALE, line=LINE_WARM, radius=0.18)
        shape_text(ob, out, size=10.3, color=GOLD_DEEP, bold=True)
        if i < len(steps) - 1:
            arrow(s, x + w + 0.06, 2.18, x + w + gap - 0.06, 2.18, color=GOLD, lw=1.6)
        x += w + gap

    rect(s, 0.78, 5.68, 11.78, 0.96, fill=WHITE, line=LINE, radius=0.14)
    txt(s, 1.04, 5.84, 1.3, 0.3, [[("交付物", {"size": 12, "bold": True, "color": GOLD_DEEP})]])
    deliver = [("3 份", "SDD 文档"), ("6 / 24", "分支 / 提交"), ("21", "自动化测试"), ("12", "运行截图"), ("13", "汇报页面")]
    dx = 2.18
    for big, label in deliver:
        txt(s, dx, 5.79, 1.2, 0.38, [[(big, {"size": 18, "bold": True, "color": NAVY})]])
        txt(s, dx, 6.17, 1.5, 0.26, [[(label, {"size": 9.5, "color": MUTED})]])
        dx += 1.95
    add_notes(s, "这一页讲我是怎么把项目做出来的。第一步先做调研，不急着写代码；第二步按 SDD 把需求写成规格说明书和验收标准；第三步先画架构、数据表和接口，再写代码；第四步按分支开发，每个模块单独提交，最后合并；第五步用 21 个自动化测试和真实页面截图验证。整个项目最后形成 3 份 SDD 文档、6 个分支 24 次提交、21 个测试和 12 张运行截图。")

    # ================= 05 产品全景 =================
    s = prs.slides.add_slide(blank)
    page_frame(s, 5, "04 / 产品全景", "两端一屏：老人用得顺手，家属看得明白")
    txt(s, 0.8, 1.45, 5.6, 0.32, [[("老人端 · 三栏照护工作台", {"size": 15, "bold": True, "color": NAVY})]])
    pic_card(s, "02_elder_home.png", 0.8, 1.86, 5.72)
    txt(s, 6.78, 1.45, 5.6, 0.32, [[("家属端 · 关怀工作台", {"size": 15, "bold": True, "color": NAVY})]])
    pic_card(s, "09_family_dashboard.png", 6.78, 1.86, 5.72)

    left_items = [("左栏", "今日服药时间轴：到点打卡"), ("中栏", "和小阳灵子对话：语音 / 文字 / 药盒图"), ("右栏", "药盒识别入口 + 我的药箱")]
    right_items = [("左栏", "老人档案 + 风险关注"), ("中栏", "7 天节律 + 今日时间轴 + 用药计划"), ("右栏", "最近打卡动态，15 秒自动刷新")]
    y = 5.32
    for label, text in left_items:
        b = rect(s, 0.82, y, 0.72, 0.32, fill=GOLD_PALE, line=LINE_WARM, radius=0.4)
        shape_text(b, label, size=9.5, color=GOLD_DEEP, bold=True)
        txt(s, 1.68, y + 0.01, 4.85, 0.3, [[(text, {"size": 11.5, "color": INK})]])
        y += 0.46
    y = 5.32
    for label, text in right_items:
        b = rect(s, 6.8, y, 0.72, 0.32, fill=BLUE_PALE, line=RGBColor(0xCF, 0xE2, 0xF2), radius=0.4)
        shape_text(b, label, size=9.5, color=BLUE_DEEP, bold=True)
        txt(s, 7.66, y + 0.01, 4.85, 0.3, [[(text, {"size": 11.5, "color": INK})]])
        y += 0.46
    add_notes(s, "这是改版后的两端界面。老人端不再是传统的侧边栏加聊天框，而是三栏照护台：左边是今天的时间轴，中间是对话区，右边直接拍药盒、看我的药箱；家属端也不再是堆表格，而是左边老人档案和风险提醒，中间看 7 天节律、今天的安排和计划，右边是打卡动态。这样老人一眼知道下一步做什么，家属一眼看到有没有异常。")

    # ================= 06 数据设计 =================
    s = prs.slides.add_slide(blank)
    page_frame(s, 6, "05 / 数据设计", "数据设计：8 张表，把一次服药变成可追踪的记录")
    flow = [
        ("药盒图片", "拍照 / 样例"),
        ("药品 Medicine", "药名 · 用法 · 禁忌"),
        ("计划 MedicationPlan", "剂量 · 时间 · 开始日期"),
        ("提醒 ReminderLog", "到点推送 · 状态"),
        ("打卡 MedicationLog", "已服 / 跳过 / 漏服"),
        ("依从率", "7 天统计 · 家属看板"),
    ]
    fx = 0.8
    fw = 1.74
    fgap = 0.23
    for i, (head, sub) in enumerate(flow):
        fill = NAVY if i in (0, 5) else (GOLD_PALE if i in (2, 3) else WHITE)
        linec = None if i in (0, 5) else (LINE_WARM if i in (2, 3) else LINE)
        b = rect(s, fx, 1.68, fw, 1.12, fill=fill, line=linec, radius=0.12)
        shape_text(b, [[(head, {"size": 12.2, "bold": True, "color": WHITE if i in (0, 5) else NAVY})],
                       [(sub, {"size": 9.3, "color": RGBColor(0xDD, 0xE8, 0xEF) if i in (0, 5) else MUTED})]], spacing=1.22)
        if i < len(flow) - 1:
            arrow(s, fx + fw + 0.04, 2.24, fx + fw + fgap - 0.03, 2.24, color=GOLD, lw=1.6)
        fx += fw + fgap

    txt(s, 0.82, 3.28, 4.0, 0.32, [[("支撑表：让每个动作都有归属", {"size": 13, "bold": True, "color": NAVY})]])
    support = [
        ("User", "老人 / 家属 · 角色 · 绑定关系 · 年龄"),
        ("ChatMessage", "对话历史 · 每次会话可追溯"),
        ("KnowledgeChunk", "知识库分块 · 向量 · 来源文档"),
        ("AgentTrace", "工具名 · 参数 · 结果 · 耗时"),
    ]
    sx = 0.8
    for name, desc in support:
        rect(s, sx, 3.72, 2.76, 1.04, fill=WHITE, line=LINE, radius=0.12)
        txt(s, sx + 0.18, 3.86, 2.4, 0.32, [[(name, {"size": 14, "bold": True, "color": BLUE_DEEP})]])
        txt(s, sx + 0.18, 4.22, 2.42, 0.38, [[(desc, {"size": 9.5, "color": MUTED})]], spacing=1.2)
        sx += 2.98

    rect(s, 0.8, 5.25, 11.76, 1.28, fill=NAVY, line=None, radius=0.06)
    txt(s, 1.08, 5.45, 2.4, 0.32, [[("技术选型", {"size": 11, "bold": True, "color": RGBColor(0xE6, 0xC4, 0x7D)})]])
    txt(s, 2.48, 5.4, 9.75, 0.9, [[("SQLModel + SQLite：开箱即用，改连接串即可切 MySQL；种子数据预置 3 种药、4 个时段、过去 7 天记录，老师打开就能看到完整看板。", {"size": 12.4, "color": WHITE})]], spacing=1.35)
    add_notes(s, "数据层我们用了 8 张表，核心是一条用药闭环：拍药盒得到药品，药品生成计划，计划到点产生提醒，老人打卡写入服药记录，最后统计成依从率给家属看。另外四张是用户、对话、知识库分块和工具轨迹。数据库用 SQLModel 加 SQLite，不需要额外装数据库；我们还在种子数据里预置了过去 7 天的记录，所以演示时打开家属端就有柱状图，不是空页面。")

    # ================= 07 技术架构 =================
    s = prs.slides.add_slide(blank)
    page_frame(s, 7, "06 / 技术架构", "技术架构：FastAPI 分层，智能体在中间做决策")
    layers = [
        ("前端交互层", "老人端三栏工作台　｜　家属端关怀工作台", "HTML + CSS + 原生 JS · SSE 流式 · WebSocket 提醒", BLUE_PALE, BLUE_DEEP),
        ("接口层", "REST API　｜　SSE 对话流　｜　WebSocket　｜　JWT 鉴权", "FastAPI + Pydantic v2 校验 · Swagger 文档", WHITE, NAVY),
        ("智能体核心", "Agent 推理循环 → 8 个工具（看 / 查 / 记 / 算）→ 回答", "真实大模型 OpenAI 兼容协议 · 无 Key 自动 MockLLM", GOLD_PALE, GOLD_DEEP),
        ("领域服务层", "视觉识别　｜　RAG 知识库　｜　语音 ASR / TTS　｜　定时调度", "APScheduler 每 20 秒扫描 · 超 60 分钟未打卡标漏服", WHITE, NAVY),
        ("数据层", "SQLite 8 张表　｜　knowledge 6 篇文档　｜　uploads / audio", "SQLModel · 本地哈希向量 · 可切 MySQL", BLUE_PALE, BLUE_DEEP),
    ]
    y = 1.42
    lh = 0.82
    for i, (name, main, sub, fill, color) in enumerate(layers):
        rect(s, 0.8, y, 1.7, lh, fill=NAVY, line=None, radius=0.1)
        txt(s, 0.8, y, 1.7, lh, [[(name, {"size": 12, "bold": True, "color": WHITE})]], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        rect(s, 2.58, y, 6.72, lh, fill=fill, line=LINE_WARM if fill == GOLD_PALE else LINE, radius=0.1)
        txt(s, 2.8, y + 0.08, 6.3, 0.3, [[(main, {"size": 11.8, "bold": True, "color": color})]])
        txt(s, 2.8, y + 0.42, 6.3, 0.26, [[(sub, {"size": 9.2, "color": MUTED})]])
        if i < len(layers) - 1:
            arrow(s, 4.0, y + lh + 0.01, 4.0, y + lh + 0.16, color=GOLD, lw=1.3)
        y += lh + 0.17

    rect(s, 9.56, 1.42, 3.0, 4.62, fill=WHITE, line=LINE, radius=0.06)
    txt(s, 9.84, 1.68, 2.5, 0.3, [[("三层降级策略", {"size": 14, "bold": True, "color": NAVY})]])
    fall = [
        ("没配 Key", "自动切 MockLLM，演示流程不中断"),
        ("TTS 失败", "降级浏览器语音朗读"),
        ("联网失败", "回退本地 RAG 知识库"),
        ("现场断网", "图片样例 + 离线规则覆盖 8 个工具"),
    ]
    fy = 2.18
    for head, body in fall:
        rect(s, 9.86, fy + 0.07, 0.1, 0.1, fill=GOLD, line=None, shape=MSO_SHAPE.OVAL)
        txt(s, 10.08, fy - 0.02, 2.25, 0.28, [[(head, {"size": 11.4, "bold": True, "color": BLUE_DEEP})]])
        txt(s, 10.08, fy + 0.26, 2.22, 0.45, [[(body, {"size": 9.3, "color": MUTED})]], spacing=1.25)
        fy += 0.84
    txt(s, 9.84, 5.55, 2.45, 0.3, [[("原则：真实模式优先，失败必有兜底。", {"size": 9.4, "color": GOLD_DEEP, "bold": True})]], spacing=1.2)
    add_notes(s, "技术架构分五层：前端是老人端和家属端两个原生页面；接口层提供 REST、SSE 和 WebSocket；中间是智能体推理循环，下面挂 8 个工具；再往下是视觉、RAG、语音、定时调度等六个领域服务；最底下是 SQLite 和知识库文档。右侧我特意写了降级策略：没配 Key 会自动切离线 MockLLM，TTS 失败会退到浏览器朗读，联网失败会回退本地知识库，保证课堂现场断网也能演示。")

    # ================= 08 智能体核心 =================
    s = prs.slides.add_slide(blank)
    page_frame(s, 8, "07 / 智能体核心", "智能体核心：不是只聊天，而是会调用 8 个工具")
    rect(s, 0.8, 1.48, 5.55, 4.95, fill=WHITE, line=LINE, radius=0.06)
    txt(s, 1.06, 1.7, 4.8, 0.32, [[("一次 Function Calling 的完整链路", {"size": 14, "bold": True, "color": NAVY})]])
    loop = [
        ("用户问题", "“这个药怎么吃？”", 0.98, 2.22, 2.0, GOLD_PALE, GOLD_DEEP),
        ("模型思考", "判断需要先看药盒 / 查知识库", 3.55, 2.22, 2.25, BLUE_PALE, BLUE_DEEP),
        ("选择工具", "recognize_medicine_box", 3.55, 3.58, 2.25, WHITE, NAVY),
        ("执行观察", "工具返回药名、用法、禁忌", 0.98, 3.58, 2.0, WHITE, NAVY),
        ("生成回答", "短句 + 语音播报 + 写入轨迹", 2.02, 4.96, 2.55, NAVY, WHITE),
    ]
    for label, desc, lx, ly, lw, fill, color in loop:
        b = rect(s, lx, ly, lw, 0.92, fill=fill, line=LINE_WARM if fill == GOLD_PALE else LINE, radius=0.12)
        shape_text(b, [[(label, {"size": 12.2, "bold": True, "color": color})],
                       [(desc, {"size": 8.8, "color": RGBColor(0xDD, 0xE8, 0xEF) if fill == NAVY else MUTED})]], spacing=1.16)
    arrow(s, 2.99, 2.68, 3.5, 2.68, color=GOLD, lw=1.5)
    arrow(s, 4.67, 3.16, 4.67, 3.54, color=GOLD, lw=1.5)
    arrow(s, 3.5, 4.04, 3.02, 4.04, color=GOLD, lw=1.5)
    arrow(s, 1.98, 3.54, 1.98, 3.16, color=GOLD, lw=1.5)
    arrow(s, 3.6, 4.52, 3.3, 4.92, color=GOLD, lw=1.5)
    txt(s, 1.06, 5.92, 5.05, 0.3, [[("每次工具调用写入 AgentTrace，前端用气泡显示“已调用工具”。", {"size": 9.6, "color": MUTED})]], align=PP_ALIGN.CENTER)

    txt(s, 6.78, 1.48, 5.6, 0.32, [[("8 个工具，按“看 / 查 / 记 / 算”分组", {"size": 14, "bold": True, "color": NAVY})]])
    groups = [
        ("看", "recognize_medicine_box", "识别药盒图片，读取药名、用法、禁忌、有效期", GOLD_PALE, GOLD_DEEP),
        ("查", "search_drug_knowledge\nsearch_web_info", "本地 RAG 知识库 Top3 检索；知识库没有时联网搜索", BLUE_PALE, BLUE_DEEP),
        ("记", "create_medication_plan\nlist_medication_plans\nrecord_medication", "创建 / 查计划，服药打卡，结果写入数据库", WHITE, NAVY),
        ("算", "get_today_schedule\nget_medication_adherence", "今日日程、近 N 天依从率与每日明细", GOLD_PALE, GOLD_DEEP),
    ]
    gy = 1.92
    for tag, tools, desc, fill, color in groups:
        rect(s, 6.8, gy, 5.68, 1.02, fill=fill, line=LINE_WARM if fill == GOLD_PALE else LINE, radius=0.12)
        b = rect(s, 7.0, gy + 0.18, 0.62, 0.62, fill=color, line=None, shape=MSO_SHAPE.OVAL)
        shape_text(b, tag, size=16, color=WHITE, bold=True)
        txt(s, 7.82, gy + 0.12, 4.45, 0.52, [[(line_, {"size": 10.2, "bold": True, "color": color})] for line_ in tools.split("\n")], spacing=1.05, space_after=0)
        txt(s, 7.82, gy + 0.66, 4.42, 0.28, [[(desc, {"size": 9.1, "color": MUTED})]])
        gy += 1.17
    add_notes(s, "这一页讲智能体到底智能在哪里。它不是把所有问题直接丢给大模型自由发挥，而是走 Function Calling：模型先判断要不要调用工具，工具去查数据库、知识库或视觉识别，拿到结果后再组织回答，而且每次调用都写入 AgentTrace。8 个工具分成四类：看是识别药盒，查是本地知识库和联网搜索，记是计划和打卡，算是今日日程和依从率。")

    # ================= 09 药盒识别 =================
    s = prs.slides.add_slide(blank)
    page_frame(s, 9, "08 / 重点问题 ①", "重点问题①：药盒识别如何真正用起来")
    steps = [
        ("01", "拍一张", "老人点击“拍药盒 / 传照片”，支持相机上传与样例图片。"),
        ("02", "看懂它", "多模态模型识别药名、规格、用法用量、禁忌、注意事项、有效期。"),
        ("03", "提醒风险", "有效期临期、过期或特殊注意事项自动生成 warning。"),
        ("04", "接上业务", "识别结果入库为药品，自动带入后续问答，并可一键创建提醒计划。"),
    ]
    y = 1.62
    for num, head, body in steps:
        txt(s, 0.82, y, 0.72, 0.5, [[(num, {"size": 23, "bold": True, "color": GOLD})]], spacing=1.0)
        txt(s, 1.62, y - 0.02, 1.05, 0.36, [[(head, {"size": 15.5, "bold": True, "color": NAVY})]])
        txt(s, 2.74, y, 3.55, 0.82, [[(body, {"size": 11.6, "color": INK})]], spacing=1.36)
        y += 1.14
    rect(s, 0.82, 6.2, 5.45, 0.52, fill=BLUE_PALE, line=RGBColor(0xCF, 0xE2, 0xF2), radius=0.2)
    txt(s, 0.82, 6.2, 5.45, 0.52, [[("live 模式用 qwen-vl-plus；离线模式按样例图片返回内置药品，保证断网可演示。", {"size": 9.4, "color": BLUE_DEEP})]], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    pic_card(s, "04_vision_card.png", 6.62, 1.58, 6.05)
    txt(s, 6.62, 5.64, 6.0, 0.3, [[("真实运行截图：拍照识别结果卡片 + 自动追问“这个药怎么吃”", {"size": 9.8, "color": MUTED})]], align=PP_ALIGN.CENTER)
    add_notes(s, "第一个重点问题是药盒识别。很多项目只做到“识别出药名”就结束了，但我们要求它真正进入业务：先拍照，模型输出结构化的药名、规格、用法、禁忌和有效期；然后做临期和过期预警；最后把结果写入药品表，自动带入后续问答，还可以继续创建提醒计划。右边是真实运行截图，识别出阿莫西林之后，页面马上自动追问“这个药怎么吃、有什么要注意的”，并调用知识库工具给出回答。")

    # ================= 10 RAG 与语音 =================
    s = prs.slides.add_slide(blank)
    page_frame(s, 10, "09 / 重点问题 ②", "重点问题②：知识问答与语音，老人也要会用")
    txt(s, 0.82, 1.46, 5.3, 0.3, [[("RAG 知识库：不让模型凭空回答", {"size": 14, "bold": True, "color": NAVY})]])
    rag = [("6 篇", "老年人用药科普文档"), ("9 个", "知识分块 chunk"), ("哈希向量", "无需外部 Embedding Key"), ("Top 3", "余弦相似度检索")]
    rx = 0.82
    for i, (big, sub) in enumerate(rag):
        b = rect(s, rx, 1.88, 1.15, 1.02, fill=GOLD_PALE if i % 2 == 0 else WHITE, line=LINE_WARM if i % 2 == 0 else LINE, radius=0.12)
        shape_text(b, [[(big, {"size": 14, "bold": True, "color": GOLD_DEEP if i % 2 == 0 else BLUE_DEEP})],
                       [(sub, {"size": 8.2, "color": MUTED})]], spacing=1.18)
        if i < len(rag) - 1:
            arrow(s, rx + 1.19, 2.39, rx + 1.39, 2.39, color=GOLD, lw=1.3)
        rx += 1.42

    txt(s, 0.82, 3.22, 5.3, 0.3, [[("语音链路：从“说一句话”到“听到回答”", {"size": 14, "bold": True, "color": NAVY})]])
    voice = [
        ("语音输入", "Web Speech API 优先\n后端 ASR 兜底"),
        ("智能体", "Function Calling\n处理业务请求"),
        ("语音播报", "edge-tts 合成\n失败切浏览器朗读"),
    ]
    vx = 0.82
    for i, (head, sub) in enumerate(voice):
        b = rect(s, vx, 3.66, 1.58, 1.05, fill=BLUE_PALE if i != 1 else NAVY, line=LINE if i != 1 else None, radius=0.12)
        shape_text(b, [[(head, {"size": 12.2, "bold": True, "color": WHITE if i == 1 else BLUE_DEEP})],
                       [(sub, {"size": 8.8, "color": RGBColor(0xD8, 0xE5, 0xEF) if i == 1 else MUTED})]], spacing=1.2)
        if i < 2:
            arrow(s, vx + 1.62, 4.18, vx + 1.92, 4.18, color=GOLD, lw=1.4)
        vx += 1.98

    rect(s, 0.82, 5.12, 5.35, 1.22, fill=WHITE, line=LINE, radius=0.12)
    txt(s, 1.04, 5.26, 4.9, 0.28, [[("为什么用本地哈希向量？", {"size": 11.5, "bold": True, "color": NAVY})]])
    txt(s, 1.04, 5.58, 4.9, 0.62, [[("不依赖外部 Embedding Key，断网也能检索；知识块保留文档标题与原文，回答时能告诉老人“根据知识库”。", {"size": 10.4, "color": INK})]], spacing=1.32)

    pic_card(s, "05_chat_qa.png", 6.6, 1.58, 6.05)
    txt(s, 6.6, 5.64, 6.0, 0.3, [[("真实运行截图：布洛芬禁忌问答，先调用知识库工具再回答", {"size": 9.8, "color": MUTED})]], align=PP_ALIGN.CENTER)
    add_notes(s, "第二个重点是知识问答和语音。老人问“布洛芬有什么禁忌”，我们不让模型凭记忆回答，而是先检索本地知识库：6 篇科普文档切成 9 个块，用本地哈希向量做余弦检索，取最相关的 Top3 交给模型组织回答。这样不配外部 Embedding Key 也能跑，断网也能检索。语音这条链路是浏览器语音识别优先、后端 ASR 兜底；回答用 edge-tts 朗读，失败就自动降级到浏览器朗读。")

    # ================= 11 四个重点问题 =================
    s = prs.slides.add_slide(blank)
    page_frame(s, 11, "10 / 重点问题 ③", "重点问题③：四个最容易翻车的地方，我都留了后手")
    quad = [
        ("老人不会用", "界面做得再漂亮，老人找不到按钮也白搭。", "三栏照护台 + 大字号大按钮 + 语音输入 / 朗读；每一步只让老人做一个动作。"),
        ("模型会胡说", "药品剂量、禁忌不能靠大模型猜，错一次就是安全问题。", "药品事实必须调用工具与 RAG；不确定就明确说“拿不准”，建议咨询医生药师。"),
        ("现场断网 / 没 Key", "课堂演示最怕网络抖动或 Key 失效，流程走不下去。", "MockLLM 确定性决策覆盖 8 个工具；TTS、联网、视觉都有离线兜底。"),
        ("漏服没人知道", "老人没打卡，如果没人提醒，闭环就断在最后一步。", "APScheduler 定时扫描 + WebSocket 推送 + 超 60 分钟标漏服 + 家属看板告警。"),
    ]
    positions = [(0.8, 1.5), (6.78, 1.5), (0.8, 4.0), (6.78, 4.0)]
    for (head, prob, sol), (qx, qy) in zip(quad, positions):
        rect(s, qx, qy, 5.74, 2.26, fill=WHITE, line=LINE, radius=0.06)
        rect(s, qx, qy, 0.07, 2.26, fill=GOLD if qy < 3 else BLUE, line=None, shape=MSO_SHAPE.RECTANGLE)
        b = rect(s, qx + 0.28, qy + 0.24, 1.0, 0.34, fill=DANGER_PALE, line=None, radius=0.4)
        shape_text(b, "问题", size=9.5, color=DANGER, bold=True)
        txt(s, qx + 1.42, qy + 0.2, 4.0, 0.36, [[(head, {"size": 16, "bold": True, "color": NAVY})]])
        txt(s, qx + 0.3, qy + 0.72, 5.12, 0.48, [[(prob, {"size": 10.8, "color": MUTED})]], spacing=1.28)
        rect(s, qx + 0.28, qy + 1.28, 5.18, 0.78, fill=BLUE_PALE if qy < 3 else GOLD_PALE, line=None, radius=0.12)
        txt(s, qx + 0.44, qy + 1.36, 4.88, 0.62, [[("做法：", {"size": 10.4, "bold": True, "color": BLUE_DEEP if qy < 3 else GOLD_DEEP}),
                                                       (sol, {"size": 10.4, "color": INK})]], spacing=1.25)

    txt(s, 0.8, 6.55, 11.75, 0.3, [[("总原则：事实必须查、操作必须落库、失败必须降级。", {"size": 12, "bold": True, "color": NAVY})]], align=PP_ALIGN.CENTER)
    add_notes(s, "这一页是我觉得答辩最值得讲的四个重点问题。第一，老人不会用，所以我们改成三栏照护台，每一步只让老人做一个动作；第二，模型会胡说，所以药品事实必须查工具和知识库；第三，现场断网或者没配 Key，我们做了离线 MockLLM 和三层降级；第四，漏服没人知道，我们用定时任务扫描，超过 60 分钟自动标漏服，并通过 WebSocket 通知家属看板。总结成一句话：事实必须查、操作必须落库、失败必须降级。")

    # ================= 12 演示动线与验证 =================
    s = prs.slides.add_slide(blank)
    page_frame(s, 12, "11 / 现场演示", "现场怎么讲：2 分钟走完一条用药闭环")
    demo = [
        ("1", "登录老人端", "一键体验陈奶奶，看今日 4 个服药时段", "02_elder_home.png"),
        ("2", "拍药盒问用法", "样例阿莫西林识别 + 自动知识问答", "04_vision_card.png"),
        ("3", "到点提醒打卡", "弹窗 + 语音提醒，点“我已经吃了”", "07_reminder_push.png"),
        ("4", "家属端看结果", "7 天依从率、时间轴、风险提醒", "09_family_dashboard.png"),
    ]
    x = 0.8
    w = 2.84
    for i, (num, head, desc, img) in enumerate(demo):
        rect(s, x, 1.46, w, 3.9, fill=WHITE, line=LINE, radius=0.08)
        b = rect(s, x + 0.18, 1.64, 0.48, 0.48, fill=GOLD if i % 2 == 0 else BLUE, line=None, shape=MSO_SHAPE.OVAL)
        shape_text(b, num, size=16, color=WHITE, bold=True)
        txt(s, x + 0.78, 1.64, w - 0.92, 0.32, [[(head, {"size": 13.2, "bold": True, "color": NAVY})]])
        txt(s, x + 0.2, 2.2, w - 0.4, 0.28, [[(desc, {"size": 9.4, "color": MUTED})]])
        pw = w - 0.36
        pic_card(s, img, x + 0.18, 2.58, pw)
        x += w + 0.18

    rect(s, 0.8, 5.7, 11.76, 0.96, fill=NAVY, line=None, radius=0.08)
    metrics = [("21", "pytest 全部通过"), ("8", "Agent 工具"), ("8", "数据表"), ("6 / 24", "分支 / 提交"), ("6 / 9", "知识文档 / 分块")]
    mx = 1.18
    for big, label in metrics:
        txt(s, mx, 5.84, 1.2, 0.4, [[(big, {"size": 19, "bold": True, "color": RGBColor(0xEB, 0xCE, 0x8C)})]])
        txt(s, mx, 6.25, 1.6, 0.24, [[(label, {"size": 9.3, "color": RGBColor(0xD5, 0xE2, 0xEC)})]])
        mx += 2.3
    add_notes(s, "现场演示我建议按这四步走：第一步登录老人端，让老师看到今天的时间轴和我的药箱；第二步点阿莫西林样例，展示药盒识别卡片和自动追问；第三步点“模拟到点提醒”，展示弹窗和语音，再点“我已经吃了”完成打卡；第四步进入家属端，展示 7 天依从率、今日时间轴和风险提醒。整个流程 2 分钟左右，不需要网络，也不需要额外硬件。")

    # ================= 13 总结 =================
    s = prs.slides.add_slide(blank)
    rect(s, 0, 0, W, H, fill=NAVY, line=None, shape=MSO_SHAPE.RECTANGLE)
    rect(s, 0, 0, 0.34, H, fill=GOLD, line=None, shape=MSO_SHAPE.RECTANGLE)
    rect(s, 0, 0.52, 0.34, 0.1, fill=RGBColor(0xE7, 0xC7, 0x81), line=None, shape=MSO_SHAPE.RECTANGLE)
    txt(s, 0.86, 0.84, 8.0, 0.3, [[("13 / 总结与展望", {"size": 10, "bold": True, "color": RGBColor(0xE6, 0xC4, 0x7D)})]])
    txt(s, 0.84, 1.35, 10.6, 0.8, [[("向阳守护，让每一次用药都被看见", {"size": 34, "bold": True, "color": WHITE})]])
    txt(s, 0.86, 2.3, 10.0, 0.35, [[("从“提醒一下”到“识别、理解、提醒、打卡、家属看见”的完整闭环", {"size": 13.5, "color": RGBColor(0xC7, 0xD9, 0xE6)})]])

    takeaways = [
        ("01", "做产品", "先找到真实痛点，再决定用什么技术；适老化不是把字放大，而是减少每一步的操作负担。"),
        ("02", "做智能体", "让模型负责理解和组织语言，让工具负责查事实、写数据库；可追溯、可降级比“看起来聪明”更重要。"),
        ("03", "做工程", "SDD、分支提交、自动化测试、真实截图，让一个课堂项目也能被复现、被检查、被继续迭代。"),
    ]
    y = 3.0
    for num, head, body in takeaways:
        txt(s, 0.86, y, 0.64, 0.4, [[(num, {"size": 16, "bold": True, "color": RGBColor(0xE7, 0xC7, 0x81)})]])
        txt(s, 1.62, y - 0.02, 1.28, 0.36, [[(head, {"size": 15.5, "bold": True, "color": WHITE})]])
        txt(s, 3.02, y - 0.01, 8.7, 0.62, [[(body, {"size": 11.3, "color": RGBColor(0xD2, 0xE0, 0xEA)})]], spacing=1.34)
        y += 0.9
    line(s, 0.86, 5.92, 12.3, 5.92, color=RGBColor(0x4D, 0x6C, 0x84), lw=0.9)
    txt(s, 0.86, 6.1, 8.4, 0.3, [[("下一步：接入更多真实药品说明书 · 增加社区医生复核 · 支持多老人家庭", {"size": 10.3, "color": RGBColor(0xB6, 0xCC, 0xDA)})]])
    txt(s, 0.86, 6.62, 8.4, 0.3, [[("具体用药请以药品说明书和医生、药师意见为准。", {"size": 9.4, "color": RGBColor(0x8F, 0xAA, 0xBB)})]])
    txt(s, 9.2, 6.36, 3.1, 0.5, [[("谢谢聆听", {"size": 22, "bold": True, "color": RGBColor(0xE7, 0xC7, 0x81)})]], align=PP_ALIGN.RIGHT)
    add_notes(s, "最后做个总结。这个项目对我们最大的收获有三点：做产品要先找真实痛点，适老化不是把字放大，而是减少每一步的负担；做智能体要让模型负责理解和表达，让工具负责查事实和写数据库，可追溯、可降级比看起来聪明更重要；做工程要把 SDD、分支提交、测试和截图留下来，别人才能复现。下一步可以接入更多真实药品说明书、增加社区医生复核，并支持一个家属绑定多位老人。我们的汇报到这里，谢谢各位老师。")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    try:
        LOGO.unlink()
    except OSError:
        pass
    print("saved:", OUT, "slides:", len(prs.slides), "bytes:", OUT.stat().st_size)


if __name__ == "__main__":
    build()