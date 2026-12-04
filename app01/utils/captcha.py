"""图片验证码（Pillow 生成，答案写入 session）。"""
import io
import random
import string

from PIL import Image, ImageDraw, ImageFilter, ImageFont

_CODE_SOURCE = string.digits + 'ABCDEFGHJKLMNPQRSTUVWXYZ'


def gen_code_text(length=4):
    return ''.join(random.choices(_CODE_SOURCE, k=length))


def _load_font(size):
    for path in ('C:/Windows/Fonts/arialbd.ttf',
                 'C:/Windows/Fonts/msyhbd.ttc',
                 '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _rand_color(dark=False):
    if dark:
        return (random.randint(20, 110), random.randint(20, 110), random.randint(20, 110))
    return (random.randint(140, 210), random.randint(140, 210), random.randint(140, 210))


def build_captcha_image(text):
    """绘制验证码，返回 PNG 字节流。"""
    width, height = 132, 44
    image = Image.new('RGB', (width, height), (247, 249, 250))
    draw = ImageDraw.Draw(image)
    font = _load_font(30)

    for _ in range(5):
        draw.line((random.randint(0, width), random.randint(0, height),
                   random.randint(0, width), random.randint(0, height)),
                  fill=_rand_color(), width=1)
    for _ in range(160):
        draw.point((random.randint(0, width - 1), random.randint(0, height - 1)),
                   fill=_rand_color())

    char_w = width // (len(text) + 1)
    for i, ch in enumerate(text):
        x = char_w // 2 + i * char_w + random.randint(-3, 3)
        y = random.randint(5, 11)
        draw.text((x, y), ch, font=font, fill=_rand_color(dark=True))

    image = image.filter(ImageFilter.SMOOTH)
    buf = io.BytesIO()
    image.save(buf, format='PNG')
    return buf.getvalue()
