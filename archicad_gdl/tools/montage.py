import sys
from PIL import Image
ims = [Image.open(p) for p in sys.argv[2:]]
# обрезаем пустые поля сверху/снизу, берём первые 4 вида
crops = [im.crop((0, 40, im.width * 4 // 5, im.height - 60)) for im in ims]
w = max(c.width for c in crops); h = sum(c.height for c in crops)
out = Image.new("RGB", (w, h), "white")
y = 0
for c in crops:
    out.paste(c, (0, y)); y += c.height
out.save(sys.argv[1])
