#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gera icone.ico / icone.png do Sistema de Pizzaria (pizza desenhada).
Requer Pillow:  pip install pillow   |   Rode:  python gerar_icone.py
Os arquivos gerados já vão prontos na pasta; só rode de novo se quiser
mudar o desenho."""
from PIL import Image, ImageDraw

S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
# fundo arredondado vermelho escuro
d.rounded_rectangle([8, 8, S - 8, S - 8], radius=96, fill=(150, 30, 25, 255))
# massa (borda) e queijo
d.ellipse([56, 56, S - 56, S - 56], fill=(222, 164, 92, 255))
d.ellipse([92, 92, S - 92, S - 92], fill=(247, 197, 66, 255))
# fatias (linhas)
import math
cx = cy = S // 2
for ang in (45, 135, 225, 315):
    x = cx + 178 * math.cos(math.radians(ang))
    y = cy + 178 * math.sin(math.radians(ang))
    d.line([cx, cy, x, y], fill=(222, 164, 92, 255), width=10)
# pepperoni
for (x, y) in [(cx, cy - 105), (cx - 105, cy + 40), (cx + 110, cy + 55),
               (cx - 55, cy - 45), (cx + 70, cy - 70), (cx + 5, cy + 115)]:
    d.ellipse([x - 34, y - 34, x + 34, y + 34], fill=(178, 44, 36, 255),
              outline=(140, 30, 24, 255), width=5)
# manjericão
for (x, y) in [(cx - 120, cy - 90), (cx + 130, cy - 20), (cx - 30, cy + 70)]:
    d.ellipse([x - 22, y - 13, x + 22, y + 13], fill=(52, 140, 60, 255))

img.save("icone.png")
img.save("icone.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                              (64, 64), (128, 128), (256, 256)])
print("icone.ico e icone.png gerados.")
