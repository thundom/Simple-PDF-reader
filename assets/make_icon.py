"""Draw the orange-red "S" application icon: python assets/make_icon.py (writes app.ico and app.png)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
FONTS = [Path('C:/Windows/Fonts')/name for name in ('seguibl.ttf', 'ariblk.ttf', 'arialbd.ttf')]


def draw(size=1024):
    image = Image.new('RGBA', (size, size))
    # Vertical orange-red gradient inside a rounded square.
    gradient = Image.new('RGBA', (size, size))
    pixels = ImageDraw.Draw(gradient)
    top, bottom = (255, 110, 48), (226, 52, 22)
    for y in range(size):
        t = y / (size - 1)
        pixels.line((0, y, size, y), fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,))
    mask = Image.new('L', (size, size))
    ImageDraw.Draw(mask).rounded_rectangle((size * .04, size * .04, size * .96, size * .96), radius=size * .22, fill=255)
    image.paste(gradient, mask=mask)
    font = next((ImageFont.truetype(str(path), int(size * .78)) for path in FONTS if path.exists()), None) or ImageFont.load_default()
    canvas = ImageDraw.Draw(image)
    box = canvas.textbbox((0, 0), 'S', font=font)
    x = (size - (box[2] - box[0])) / 2 - box[0]
    y = (size - (box[3] - box[1])) / 2 - box[1]
    canvas.text((x + size * .012, y + size * .02), 'S', font=font, fill=(150, 30, 8, 110))  # soft shadow
    canvas.text((x, y), 'S', font=font, fill='white')
    return image


if __name__ == '__main__':
    icon = draw()
    icon.resize((256, 256), Image.Resampling.LANCZOS).save(HERE/'app.png')
    icon.save(HERE/'app.ico', sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)])
    print('wrote', HERE/'app.ico', HERE/'app.png')
