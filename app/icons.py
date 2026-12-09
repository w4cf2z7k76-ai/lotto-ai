"""Erzeugt die App-Icons (gelbe Lottokugel auf violett-blauem Grund)."""
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
out = sys.argv[1]
def icon(size, maskable=False):
    s = size * 4
    im = Image.new('RGB', (s, s), (8, 10, 28))
    g = Image.new('RGB', (s, s), (0, 0, 0)); d = ImageDraw.Draw(g)
    d.ellipse((-s*.4, -s*.4, s*.8, s*.8), fill=(59, 42, 134)); d.ellipse((s*.4, s*.4, s*1.5, s*1.5), fill=(12, 74, 110))
    im = Image.blend(im, g.filter(ImageFilter.GaussianBlur(s/8)), .9)
    d = ImageDraw.Draw(im)
    r = s * (.30 if maskable else .36); cx = cy = s / 2
    d.ellipse((cx-r+s*.02, cy-r+s*.03, cx+r+s*.02, cy+r+s*.03), fill=(4, 4, 14))
    d.ellipse((cx-r, cy-r, cx+r, cy+r), fill=(255, 212, 0))
    d.ellipse((cx-r*.55, cy-r*.75, cx-r*.05, cy-r*.35), fill=(255, 236, 120))
    rr = r * .55; d.ellipse((cx-rr, cy-rr, cx+rr, cy+rr), fill=(255, 255, 255))
    try: f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', int(rr*1.05))
    except Exception: f = ImageFont.load_default()
    d.text((cx, cy+rr*.05), '49', font=f, fill=(20, 20, 30), anchor='mm')
    return im.resize((size, size), Image.LANCZOS)
icon(192).save(f'{out}/icon-192.png'); icon(512).save(f'{out}/icon-512.png'); icon(512, True).save(f'{out}/icon-maskable.png')
