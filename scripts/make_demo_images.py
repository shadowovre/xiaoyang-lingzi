"""生成离线演示用药盒样例图片（虚构包装，仅用于课程演示，不涉及任何真实商品）。

运行：python scripts/make_demo_images.py
输出：app/static/img/demo_阿莫西林胶囊.png、demo_布洛芬缓释胶囊.png
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app" / "static" / "img"
OUT.mkdir(parents=True, exist_ok=True)


def font(size: int):
    for name in ("msyhbd.ttc", "msyh.ttc", "simhei.ttf"):
        p = Path("C:/Windows/Fonts") / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def make_box(filename: str, title: str, sub: str, spec: str, color: tuple, accent: tuple, usage: str) -> None:
    W = H = 900
    img = Image.new("RGB", (W, H), (245, 249, 253))
    d = ImageDraw.Draw(img)
    # 桌面阴影
    d.ellipse((110, 690, 790, 790), fill=(222, 232, 242))
    # 药盒主体
    d.rounded_rectangle((110, 170, 790, 700), radius=18, fill=(255, 254, 249), outline=(224, 213, 188), width=3)
    # 顶部色带
    d.rounded_rectangle((110, 170, 790, 330), radius=18, fill=color)
    d.rectangle((110, 290, 790, 330), fill=color)
    # 色带上的装饰圆
    d.ellipse((640, 200, 770, 330), fill=accent)
    # 药名
    d.text((150, 200), title, font=font(74), fill=(255, 255, 255))
    d.text((152, 290 - 6), sub, font=font(30), fill=(252, 246, 230))
    # 规格
    d.text((150, 380), "规格：" + spec, font=font(46), fill=(38, 55, 74))
    # 用法一行
    d.text((150, 470), "用法用量：", font=font(32), fill=(47, 95, 138))
    d.text((150, 520), usage, font=font(32), fill=(68, 82, 96))
    # 底部提示
    d.rounded_rectangle((150, 610, 470, 666), radius=12, fill=accent)
    d.text((172, 620), "请仔细阅读说明书", font=font(30), fill=(255, 252, 244))
    d.text((500, 622), "有效期至 2027-06", font=font(28), fill=(112, 124, 138))
    img.save(OUT / filename)


if __name__ == "__main__":
    make_box(
        "demo_阿莫西林胶囊.png", "阿莫西林胶囊", "暖阳制药 · 抗生素类", "0.25g × 24粒", (76, 132, 184), (226, 187, 107),
        "口服 一次2粒 每6～8小时一次",
    )
    make_box(
        "demo_布洛芬缓释胶囊.png", "布洛芬缓释胶囊", "暖阳制药 · 解热镇痛类", "0.3g × 20粒", (92, 140, 184), (213, 171, 91),
        "口服 一次1粒 一日2次",
    )
    print("demo images generated:", [p.name for p in OUT.glob("demo_*.png")])