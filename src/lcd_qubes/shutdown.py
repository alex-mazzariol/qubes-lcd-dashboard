"""The final frame remains meaningful even when the USB display stays powered."""

from importlib.resources import as_file, files

from PIL import Image, ImageDraw, ImageFont


def offline_image() -> Image.Image:
    image = Image.new("RGB", (320, 480), (12, 16, 24))
    draw = ImageDraw.Draw(image)
    font_file = files("lcd_qubes.assets").joinpath("Roboto-Bold.ttf")
    with as_file(font_file) as path:
        title = ImageFont.truetype(str(path), 30)
        body = ImageFont.truetype(str(path), 18)
    draw.rectangle((24, 160, 296, 166), fill=(240, 170, 50))
    draw.text((160, 205), "DASHBOARD", font=title, fill="white", anchor="mm")
    draw.text((160, 247), "OFFLINE", font=title, fill=(240, 170, 50), anchor="mm")
    draw.text((160, 301), "Display is uncontrolled", font=body, fill="white", anchor="mm")
    draw.text((160, 328), "No live data", font=body, fill="white", anchor="mm")
    return image
