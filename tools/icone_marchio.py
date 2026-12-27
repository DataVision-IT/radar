#!/usr/bin/env python3
"""Fa le icone di un marchio dal logo scritto in marchio.json. Serve rsvg-convert. Uso: python tools/icone_marchio.py marchi/esempio"""
import os, subprocess, sys
import pubblica
c = sys.argv[1]; m = pubblica.leggi_marchio(c); d = os.path.join(pubblica.QUI, c); fondo = m["colori"].get("#0b0b0d", "#0b0b0d")
def svg(lato, scala, sfondo=True, logo=m["logo"]):
    k = lato * scala / 32; o = (lato - 32 * k) / 2
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {lato} {lato}">' + (f'<rect width="{lato}" height="{lato}" fill="{fondo}"/>' if sfondo else "") + f'<g transform="translate({o} {o}) scale({k})">{logo}</g></svg>'
def png(nome, testo, lato): subprocess.run(["rsvg-convert", "-w", str(lato), "-h", str(lato), "-o", os.path.join(d, nome)], input=testo.encode(), check=True)
open(os.path.join(d, "icon.svg"), "w").write(svg(512, .68))
for n, l in (("icon-180.png", 180), ("icon-192.png", 192), ("icon-512.png", 512)): png(n, svg(512, .68), l)
png("icon-maskable-512.png", svg(512, .52), 512)
import re
png("badge.png", svg(96, .9, False, re.sub(r"#[0-9a-f]{6}", "#ffffff", m["logo"])), 96)
print("icone pronte in", c)
