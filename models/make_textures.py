# Maakt de texturen van het model uit de eigen foto van het museummodel (img/Vigilantie-8400.png).
# De foto zelf hoort niet in de repository. De uitkomst in models/textures/ wel: daar staan alleen
# schoongemaakte stukken hout en doek in, zonder mensen, bordje of harde schaduwen.
#
# Gebruik (Python van Blender, met numpy en OpenImageIO):
#   "<Blender>/5.3/python/bin/python.exe" models/make_textures.py [pad naar de foto] [snede] [planken] [rond] [details]
#
#   snede.png   de voorvlakken van de snede op hun plek in de foto, opgevuld en gelijkmatig belicht
#   planken.png naadloze planken (nerf langs U): huid, panelen, dek, ceder, latten, noten en kops hout
#   rond.png    uitgerolde vaten, masten en boegspriet, touw en doek
#   details.png de koppen van de zakken en het boegbeeld, elk op hun eigen plek uit de foto
import math
import os
import sys

import numpy as np
import OpenImageIO as oiio
from OpenImageIO import ImageBuf, ImageBufAlgo, ROI

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import foto_maten as F  # noqa: E402

FOTO = next((a for a in sys.argv[1:] if '.' in a), os.path.join(os.path.dirname(HIER), 'img', 'Vigilantie-8400.png'))
ALLEEN = [a for a in sys.argv[1:] if '.' not in a] or ['snede', 'planken', 'rond', 'details']
UIT = os.path.join(HIER, 'textures')
rng = np.random.default_rng(1778)


# ------------------------------------------------------------------ hulpen
def lin(a):
    return np.where(a > .04045, ((np.maximum(a, 0) + .055) / 1.055) ** 2.4, a / 12.92)


def srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a > .0031308, 1.055 * a ** (1 / 2.4) - .055, a * 12.92)


def lees(pad):
    b = ImageBuf(pad)
    a = b.get_pixels(oiio.FLOAT)
    return np.ascontiguousarray(a, dtype=np.float32)


def scherp(a, kracht=.8):
    """Haalt de fijne nerf terug die bij het omrekenen zacht wordt. Blijft bij de lichtste en donkerste buur, dus zonder randen."""
    buur = np.stack([np.roll(a, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    zacht = np.tensordot(np.array([1, 2, 1, 2, 4, 2, 1, 2, 1], np.float32) / 16, buur, 1)
    lo, hi = buur.min(0), buur.max(0)
    ruim = .2 * (hi - lo)
    return np.clip(a + kracht * (a - zacht), lo - ruim, hi + ruim)


def bewaar(a, naam, maat=None):
    a = np.ascontiguousarray(np.clip(a, 0, 1), dtype=np.float32)
    b = ImageBuf(oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], 'float'))
    b.set_pixels(ROI(), a)
    if maat:
        b = ImageBufAlgo.resize(b, filtername='lanczos3', roi=ROI(0, maat[0], 0, maat[1], 0, 1, 0, a.shape[2]))
    if naam.split('.')[0] not in ALLEEN:
        return
    q = np.ascontiguousarray(np.clip(scherp(np.asarray(b.get_pixels(oiio.FLOAT), np.float32)), 0, 1), dtype=np.float32)
    b = ImageBuf(oiio.ImageSpec(q.shape[1], q.shape[0], q.shape[2], 'float'))
    b.set_pixels(ROI(), q)
    b.write(os.path.join(UIT, naam), 'uint8')
    print(naam, maat or a.shape[1::-1])


def vervaag(a, r, as_=None):
    """Snelle doosvervaging (drie keer), randen herhaald. a is H x B of H x B x C."""
    a = a.astype(np.float64)
    for ax in ((0, 1) if as_ is None else (as_,)):
        n = int(r)
        if n < 1:
            continue
        n = min(n, a.shape[ax] - 1)
        for _ in range(3):
            p = [(0, 0)] * a.ndim
            p[ax] = (n + 1, n)
            c = np.cumsum(np.pad(a, p, mode='edge'), axis=ax)
            hi = np.take(c, range(2 * n + 1, c.shape[ax]), axis=ax)
            lo = np.take(c, range(0, c.shape[ax] - 2 * n - 1), axis=ax)
            a = (hi - lo) / (2 * n + 1)
    return a.astype(np.float32)


def vul(poly, x0, y0, w, h):
    """Veelhoek als masker (even-oneven) in het venster x0,y0,w,h."""
    m = np.zeros((h, w), bool)
    p = np.array(poly, float) - (x0, y0)
    q = np.roll(p, -1, axis=0)
    for r in range(h):
        y = r + .5
        k = (p[:, 1] <= y) != (q[:, 1] <= y)
        if not k.any():
            continue
        xs = np.sort(p[k, 0] + (y - p[k, 1]) * (q[k, 0] - p[k, 0]) / (q[k, 1] - p[k, 1]))
        for a, b in zip(xs[::2], xs[1::2]):
            a, b = max(int(np.ceil(a - .5)), 0), min(int(np.floor(b - .5)) + 1, w)
            if b > a:
                m[r, a:b] = True
    return m


def rek(m, n):
    for _ in range(n):
        g = m.copy()
        g[1:] |= m[:-1]
        g[:-1] |= m[1:]
        g[:, 1:] |= m[:, :-1]
        g[:, :-1] |= m[:, 1:]
        m = g
    return m


def krimp(m, n):
    return ~rek(~m, n)


def monster(a, u, v):
    """Bilineair monster van a op beeldpunten u, v."""
    h, w = a.shape[:2]
    u, v = np.clip(u - .5, 0, w - 1.001), np.clip(v - .5, 0, h - 1.001)
    i, j = u.astype(int), v.astype(int)
    fu, fv = (u - i)[..., None], (v - j)[..., None]
    return ((a[j, i] * (1 - fu) + a[j, i + 1] * fu) * (1 - fv) + (a[j + 1, i] * (1 - fu) + a[j + 1, i + 1] * fu) * fv)


def recht(a, vier, w, h):
    """Trekt een vierhoek (lb, rb, ro, lo) recht tot w x h."""
    s, t = np.meshgrid((np.arange(w) + .5) / w, (np.arange(h) + .5) / h)
    lb, rb, ro, lo = [np.array(p, float) for p in vier]
    p = ((1 - s)[..., None] * (1 - t)[..., None] * lb + s[..., None] * (1 - t)[..., None] * rb
         + s[..., None] * t[..., None] * ro + (1 - s)[..., None] * t[..., None] * lo)
    return monster(a, p[..., 0], p[..., 1]).astype(np.float32)


def rechthoek(u0, v0, u1, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def helder(a):
    return a[..., 0] * .2126 + a[..., 1] * .7152 + a[..., 2] * .0722


def egaliseer(a, r, sterk=1., as_=None):
    """Haalt trage verschillen in helderheid weg (de ingebakken lamp), de nerf blijft staan."""
    L = np.maximum(helder(a), 1e-4)
    zacht = vervaag(L, r, as_)
    return a * ((np.median(zacht) / zacht) ** sterk)[..., None]


def naadloos(delen, lengte=2048, over=56, draai=True):
    """Rijgt stroken (h x w x 3) met overvloeiing aaneen tot een lus van de gevraagde lengte."""
    h = delen[0].shape[0]
    uit = np.zeros((h, lengte, 3), np.float32)
    gewicht = np.zeros(lengte, np.float32)
    x, vorige = 0, -1
    while x < lengte:
        i = int(rng.integers(len(delen)))
        if len(delen) > 1 and i == vorige:
            i = (i + 1) % len(delen)
        vorige = i
        d = delen[i]
        if draai and rng.random() < .5:
            d = d[:, ::-1]
        w = d.shape[1]
        if lengte - x < w * 1.45:
            # het laatste stuk sluit aan op het begin
            w = min(w, lengte - x + over)
            d = d[:, :w]
            klaar = True
        else:
            klaar = False
        g = np.ones(w, np.float32)
        r = np.linspace(0, 1, over + 2)[1:-1]
        r = r * r * (3 - 2 * r)
        g[:over] = np.minimum(g[:over], r)
        g[-over:] = np.minimum(g[-over:], r[::-1])
        idx = (np.arange(x - over // 2, x - over // 2 + w)) % lengte
        uit[:, idx] += d * g[None, :, None]
        gewicht[idx] += g
        x += w - over
        if klaar and x >= lengte - over:
            break
    return uit / np.maximum(gewicht, 1e-3)[None, :, None]


def toon(a, houd):
    """Laat alleen verschil in helderheid staan, en een deel (houd) van het verschil in kleur."""
    g = a.mean(axis=(0, 1))
    grijs = helder(a)[..., None] * g / helder(g[None, None])[0, 0]
    return grijs * (1 - houd) + a * houd


def verf(a, doel, houd=.35):
    """Brengt de gemiddelde kleur naar het doel (sRGB), houdt een deel van het eigen verschil."""
    g = np.exp(np.log(np.maximum(a, 1e-4)).mean(axis=(0, 1)))
    d = lin(np.array(doel, np.float32))
    return a * (d / g) ** (1 - houd)


# ------------------------------------------------------------------ foto
P = lees(FOTO)
alfa = P[..., 3] if P.shape[2] > 3 else np.ones(P.shape[:2], np.float32)
P = lin(P[..., :3]).astype(np.float32)
os.makedirs(UIT, exist_ok=True)
# De telefoon drukt felle kleuren samen (lichtgeel hout in de spot, roodbruin in de schaduw). Volgens
# foto = 1 - exp(-licht) is dat goed terug te rekenen. E0 is het licht op de voorkant van het schip.
# Het model wordt met dezelfde kromme weergegeven, in Blender en in de browser.
E0 = 2.1
geen_hout = (P[..., 2] > .42 * P[..., 0]) & (P.max(-1) > .10)          # doek, achtergrond, grijs
P = -np.log1p(-.985 * np.minimum(P, 1)) / E0


def alb(c, licht=E0):
    """Houtkleur (sRGB) bij een kleur zoals die in de foto te zien is."""
    return srgb(-np.log1p(-.985 * lin(np.array(c, np.float64))) / licht)



# ------------------------------------------------------------------ 1. de snede
if 'snede' in ALLEEN:
    S_U0, S_V0, S_U1, S_V1 = 280, 740, 7600, 2620        # venster in de foto
    S_MAAT = (4096, 1052)


    def kloon(a, doel, du, dv, zacht=9):
        """Vervangt een vlek door hout van (du, dv) verderop, op helderheid aangesloten."""
        p = np.array(doel)
        x0, y0 = (p.min(axis=0) - 3 * zacht).astype(int)
        x1, y1 = (p.max(axis=0) + 3 * zacht).astype(int)
        m = vul(doel, x0, y0, x1 - x0, y1 - y0)
        g = vervaag(rek(m, zacht // 2).astype(np.float32), zacht // 2)[..., None]
        bron = a[y0 + dv:y1 + dv, x0 + du:x1 + du].copy()
        hier = a[y0:y1, x0:x1]
        ring = rek(m, 2 * zacht) & ~rek(m, zacht)
        if ring.any():
            f = np.median(hier[ring], axis=0) / np.maximum(np.median(bron[ring], axis=0), 1e-4)
            bron *= np.clip(f, .6, 1.7)
        a[y0:y1, x0:x1] = hier * (1 - g) + bron * g


    S = P.copy()
    # Vlekken in de voorvlakken: leeuw, mastvoet met slagschaduw, gekanteld vat en zijn schaduw.
    kloon(S, [(7262, 1195), (7300, 1175), (7420, 1180), (7570, 1100), (7560, 1200), (7500, 1262), (7470, 1300),
              (7440, 1345), (7420, 1400), (7380, 1428), (7335, 1474), (7320, 1502), (7270, 1500), (7235, 1480),
              (7222, 1440), (7240, 1415), (7285, 1380), (7290, 1340), (7270, 1300)], -170, 300, 14)
    kloon(S, [(7540, 1150), (7470, 1330), (7400, 1400), (7380, 1300), (7420, 1190)], -210, 380, 14)
    kloon(S, [(6040, 2400), (6225, 2400), (6225, 2480), (6212, 2520), (6190, 2536), (6150, 2520), (6090, 2475),
              (6045, 2440)], 215, -26, 10)
    # hier is het lichte latje mee gekopieerd: dek dat af met het hout erboven
    kloon(S, [(6106, 2500), (6158, 2482), (6192, 2468), (6238, 2448), (6243, 2466), (6192, 2490), (6158, 2503), (6110, 2519)], -5, -19, 4)
    kloon(S, [(1440, 2200), (1580, 2200), (1590, 2270), (1575, 2290), (1540, 2300), (1490, 2302), (1455, 2282),
              (1440, 2250)], 130, 45, 8)
    kloon(S, [(1380, 2205), (1425, 2205), (1425, 2234), (1380, 2234)], 60, 24, 5)
    kloon(S, [(1890, 2470), (1915, 2470), (1915, 2520), (1890, 2520)], -60, 0, 6)

    # Werk verder op de maat van de textuur. Dat is ruim genoeg en veel sneller.
    def klein(a):
        a = np.ascontiguousarray(a, dtype=np.float32)
        b = ImageBuf(oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], 'float'))
        b.set_pixels(ROI(), a)
        b = ImageBufAlgo.resize(b, filtername='lanczos3', roi=ROI(0, S_MAAT[0], 0, S_MAAT[1], 0, 1, 0, a.shape[2]))
        return np.maximum(b.get_pixels(oiio.FLOAT).copy(), 0)


    BB, HH = S_MAAT
    SU, SV = BB / (S_U1 - S_U0), HH / (S_V1 - S_V0)
    raam = S[S_V0:S_V1, S_U0:S_U1]
    vlak = klein(raam)
    wit = (raam[..., 2] > .30 * raam[..., 0]) & (raam.max(-1) > .05)        # doek, achtergrond en lijmresten
    deel = klein(((alfa[S_V0:S_V1, S_U0:S_U1] > .98) & ~wit).astype(np.float32)[..., None])[..., 0] > .97
    geldig = np.zeros((HH, BB), bool)


    def veelhoek(poly, rand=4):
        p = [((u - S_U0) * SU, (v - S_V0) * SV) for u, v in poly]
        q = np.array(p)
        x0, y0 = np.maximum(np.floor(q.min(axis=0)).astype(int) - 2, 0)
        x1, y1 = np.minimum(np.ceil(q.max(axis=0)).astype(int) + 2, (BB, HH))
        geldig[y0:y1, x0:x1] |= krimp(vul(p, x0, y0, x1 - x0, y1 - y0), max(1, round(rand * SU)))


    for naam_, (y0_, y1_, soort_, poly_) in F.PLATEN.items():
        if naam_ == 'latje':                  # krijgt eigen hout
            continue
        dun = min(np.ptp(np.array(poly_)[:, 0]), np.ptp(np.array(poly_)[:, 1]))
        # langs het lichte latje iets ruimer, anders loopt daar een rij lichte stipjes
        veelhoek(poly_, 9 if naam_ in ('voet', 'binnensteven', 'buitensteven') else 5 if dun > 60 else 1)
    veelhoek(F.LAT_BOVEN + F.LAT_ONDER[::-1], 7)
    for u0_, u1_ in F.BLOKJES:
        veelhoek(rechthoek(u0_, F.tussen(F.BLOK_BOVEN, u0_), u1_, F.tussen(F.BLOK_ONDER, u0_)), 4)
    for stukken in list(F.DEKRANDEN.values()) + [[F.BRITS_ACHTER, F.BRITS_BOEG]]:
        for boven, onder in stukken:
            veelhoek(boven + onder[::-1], 3)
    for stukken in F.BALKEN.values():
        for u0_, u1_, v0_, v1_ in stukken:
            veelhoek(rechthoek(u0_, v0_, u1_, v1_), 5)
    for ulb, urb, ulo, uro, vb, vo, _ in F.STIJLEN:
        veelhoek([(ulb, vb), (urb, vb), (uro, vo), (ulo, vo)], 4)
    for poly_ in F.ZIJKANTEN:
        veelhoek(poly_, 2)
    geldig &= krimp(deel, 3)

    # De lamp in de foto is links en midden feller dan rechts. Haal dat verloop weg.
    band = vlak[round((2530 - S_V0) * SV):round((2592 - S_V0) * SV)]
    L = vervaag(np.median(helder(band), axis=0), 130, 0)
    u_as = np.arange(BB) / SU + S_U0
    kiel = (u_as > 1100) & (u_as < 5950)
    stand = np.interp(u_as, u_as[kiel], L[kiel])
    stand = vervaag(stand / np.median(stand[kiel]), 160, 0)
    vlak /= np.clip(stand, .6, 1.5)[None, :, None] ** .75

    # Vul alles buiten de vlakken met de dichtstbijzijnde houtkleur, zodat randen nooit wit of zwart worden.
    gew = geldig.astype(np.float32)
    kleur = vlak * gew[..., None]
    gevuld = kleur.copy()
    klaar = geldig.copy()
    for r in (1, 2, 4, 8, 16, 40):
        g, k = vervaag(gew, r), vervaag(kleur, r)
        nieuw = (~klaar) & (g > .004)
        gevuld[nieuw] = (k / np.maximum(g, 1e-6)[..., None])[nieuw]
        klaar |= nieuw
    gevuld[~klaar] = np.median(vlak[geldig], axis=0)
    bewaar(srgb(gevuld), 'snede.png')


# ------------------------------------------------------------------ 2. planken
T = np.zeros((2048, 2048, 3), np.float32)
GRENEN, DEK, CEDER = alb((.945, .73, .44), 2.5), alb((.80, .54, .305)), alb((.735, .455, .245))
NOTEN = alb((.335, .205, .14))


def strook(vier, w, h, r=70, sterk=.85):
    return egaliseer(recht(P, vier, w, h), r, sterk)


def vlammen(h, kracht):
    """Brede vlammen van dosse gezaagd hout, zoals op de panelen van de kajuit: hoogtelijnen van een uitgerekte ruis."""
    eigen_ = np.random.default_rng(int(1000 * kracht) + int(rij_nr.pop()))      # eigen toeval, dan blijven de andere stroken gelijk

    def ruis(lx, ly):
        fy, fx = np.fft.fftfreq(2 * h)[:, None], np.fft.rfftfreq(2048)[None]
        a = np.fft.irfft2(np.fft.rfft2(eigen_.normal(size=(2 * h, 2048))) * np.exp(-((fx * lx) ** 2 + (fy * ly) ** 2) * 6), (2 * h, 2048))[:h]
        return a / a.std()
    y = np.arange(h)[:, None] / 13.
    fase = y + 2.6 * ruis(520, 120) + .55 * ruis(150, 42) + .10 * ruis(46, 9)
    p = fase % 1
    lijn = np.where(p < .8, (p / .8) ** 2.4, (1 - p) / .2)                       # loopt langzaam op naar het late hout en valt dan snel terug
    sterkte = np.clip(.55 + .45 * ruis(700, 60), .1, 1.4)                        # niet overal even duidelijk
    uit = -kracht * sterkte * (lijn - .35) + .55 * kracht * ruis(420, 34) + .10 * kracht * ruis(60, 2.2)
    return np.exp(vervaag(uit, 1, 1)).astype(np.float32)


rij_nr = [3, 2, 1]


def rij(y, h, delen, doel, houd=.45, naad=0., over=56, eigen=.12, draad=.028, vlam=0.):
    delen = [verf(d, doel, eigen) for d in delen]
    a = toon(verf(naadloos(delen, over=min(over, min(d.shape[1] for d in delen) // 3)), doel, houd), .35)
    if naad:
        # smalle donkere kier aan de onderkant, lichte kant bovenaan
        k = np.ones(h, np.float32)
        k[-2:] = 1 - naad
        k[-3] = 1 - .7 * naad
        k[0] = 1 - .3 * naad
        a = a * k[:, None, None]
    if vlam:
        a = np.exp(vervaag(np.log(np.maximum(a, 1e-4)), 6, 1)) * vlammen(h, vlam)[..., None] ** np.array((.9, 1., 1.25), np.float32)
    if draad:
        # fijne draad van het hout, die door het uitvergroten van de foto verloren ging
        g = rng.normal(size=(h, 2048)).astype(np.float32)
        g = np.concatenate([g, g, g], 1)
        g = (vervaag(g, 26, 1) * 6 + vervaag(g, 7, 1))[:, 2048:4096]
        a = a * np.exp(draad * g / g.std())[..., None]
    T[y:y + h] = a


# schone stroken tussen de figuren: verschansing van de kuil en van de bak, telkens tussen twee naden in
# (u0, u1, naad boven en helling, naad onder en helling)
huid = [(3642, 3795, 1103, -.015, 1129, -.015), (3642, 3790, 1129, -.015, 1155, -.0175), (4052, 4205, 1095, -.015, 1121, -.0175),
        (4052, 4205, 1121, -.0175, 1148, -.025), (4292, 4440, 1091, 0, 1118, 0), (4292, 4440, 1118, 0, 1144, 0),
        (4772, 4955, 1093.5, .0175, 1120.5, .01), (4812, 4955, 1120.5, .01, 1147.5, .015), (4592, 4690, 1170.5, -.02, 1197, -.0275),
        (6600, 6955, 938, -.0225, 969.5, -.0225), (6512, 6955, 969.5, -.0225, 1006, -.015), (6620, 6955, 1006, -.015, 1042.5, -.0075),
        (5872, 6045, 1017, -.0175, 1047, -.0125)]


def tussen_naden(u0, u1, va, ha, vb, hb, rand=5):
    w = (u1 - u0) / 2
    return [(u0, va - ha * w + rand), (u1, va + ha * w + rand), (u1, vb + hb * w - rand), (u0, vb - hb * w - rand)]


huid = [strook(tussen_naden(*q), int((q[1] - q[0]) * 1.25), 24, 40, .95) for q in huid]
for i in range(21):
    keus = [huid[int(j)] for j in rng.choice(len(huid), 2, replace=False)]
    rij(i * 24, 24, keus, np.array(GRENEN) * rng.uniform(.92, 1.05) * (1, rng.uniform(.97, 1.01), rng.uniform(.92, 1.04)),
        .16, .88, eigen=.05, draad=.045)
    # kwastjes en spijkers: korte donkere streepjes langs de nerf
    yy, xx = np.meshgrid(np.arange(24), np.arange(2048), indexing='ij')
    for _ in range(int(rng.integers(2, 6))):
        x_, y_, l_ = rng.uniform(20, 2028), rng.uniform(5, 18), rng.uniform(3, 7.5)
        vlek = np.exp(-((xx - x_) / l_) ** 2 - ((yy - y_ - .06 * (xx - x_)) / 1.25) ** 2) * rng.uniform(.35, .8)
        T[i * 24:i * 24 + 24] *= 1 - vlek[..., None] * (.85, 1., 1.05)
T[504:512] = T[496:504]

# brede panelen van kajuit en schotten
paneel = [rechthoek(2268, 1320, 2400, 1404), rechthoek(1784, 1330, 1866, 1494), rechthoek(1012, 1118, 1184, 1190),
          rechthoek(1252, 1118, 1400, 1194), rechthoek(1378, 1396, 1476, 1500)]
paneel = [strook(q, max(260, int(2.4 * (q[1][0] - q[0][0]))), 170, 60, .95) for q in paneel]
for i in range(3):
    rij(512 + i * 170, 170, [paneel[j] for j in ((0, 3, 2), (4, 2, 3), (3, 4, 2))[i]],
        np.array(GRENEN) * (1.02, .985, 1.0)[i], .1, .55, 110, eigen=.03, draad=.010, vlam=.11)
T[1022:1024] = T[1020:1022]

# dekdelen: ceder uit de kiel, warm oranjebruin zoals het gelakte dek
kielen = [strook(rechthoek(u, 2527, u + 620, 2594), 620, 64, 110) for u in (1960, 2540, 2680, 3900, 4340, 4950)]
zaat = [strook(rechthoek(1290, 2368, 1800, 2440), 510, 64, 110), strook(rechthoek(1110, 2440, 1870, 2512), 760, 64, 110)]
for i in range(8):
    keus = [kielen[int(j)] for j in rng.choice(6, 3, replace=False)] + ([zaat[i % 2]] if i % 3 == 0 else [])
    rij(1024 + i * 64, 64, keus, np.array(DEK) * rng.uniform(.90, 1.07), .1, .15, eigen=.10, draad=.055)

# ceder voor kiel, steven en buitenhuid
for i, keus in enumerate(([kielen[0], zaat[0], kielen[3]], [zaat[1], kielen[4]], [kielen[5], kielen[1], zaat[0]],
                          [zaat[0], zaat[1], kielen[2]])):
    rij(1536 + i * 64, 64, keus, np.array(CEDER) * (1.06, .93, 1.0, .84)[i], .1, .22, eigen=.2)
# latten en balken van grenen, langs de nerf
stijl = [strook(rechthoek(*q), int((q[2] - q[0]) * 1.6), 64, 60, .95)
         for q in ((2258, 1322, 2402, 1351), (1376, 1436, 1470, 1466), (2264, 1360, 2400, 1392))]
stijl += [np.transpose(strook([(a, v0), (b, v0), (d, v1), (c, v1)], 64, int((v1 - v0) * 1.3), 60, .95), (1, 0, 2))
          for a, b, c, d, v0, v1 in ((6354, 6388, 6349, 6383, 1210, 1525), (6414, 6468, 6404, 6452, 1135, 1545))]
rij(1792, 64, [stijl[0], stijl[3]], np.array(GRENEN) * 1.0, .1, eigen=.05, draad=.07)
rij(1856, 64, [stijl[4], stijl[1], stijl[2]], np.array(GRENEN) * 1.05, .1, eigen=.05, draad=.055)
noot = [np.transpose(strook([(a, v0), (b, v0), (d, v1), (c, v1)], 64, v1 - v0, 90), (1, 0, 2))
        for a, b, c, d, v0, v1 in ((3996, 4060, 3985, 4050, 1610, 1950), (3990, 4056, 3978, 4040, 2060, 2430),
                                   (5050, 5104, 5040, 5100, 1610, 1950), (5030, 5098, 5020, 5088, 2010, 2410))]
rij(1920, 64, noot, NOTEN, .35)
# kops hout: balkkoppen en blokjes, acht vakken van 256
kops = [(3614, 1593, 3657, 1628), (3830, 1597, 3871, 1635), (4707, 1599, 4744, 1636), (2672, 1595, 2713, 1631),
        (1022, 1582, 1057, 1617), (2658, 1988, 2700, 2025), (4230, 2463, 4278, 2506), (4336, 2463, 4386, 2506)]
for i, q in enumerate(kops):
    T[1984:2048, i * 256:(i + 1) * 256] = verf(egaliseer(recht(P, rechthoek(*q), 256, 64), 30, .6),
                                               np.array(GRENEN) * 1.03, .4)
bewaar(srgb(T), 'planken.png')


# ------------------------------------------------------------------ 3. ronde delen
if 'rond' in ALLEEN:
    RND = np.zeros((F.ROND_H, 2048, 3), np.float32)


    def rol(u0, v0, u1, v1, straal, kop, w, h, boog=45., macht=2.0):
        """Rolt het voorste kwart van een vat of mast uit: U langs de as, V over -45..45 graden."""
        s, t = np.meshgrid((np.arange(w) + .5) / w, (np.arange(h) + .5) / h)
        r = kop + (straal - kop) * (1 - np.abs(2 * s - 1) ** macht)
        a = np.radians((2 * t - 1) * boog)
        d = np.array((u1 - u0, v1 - v0), float)
        d /= np.linalg.norm(d)
        n = np.array((-d[1], d[0]))
        if n[1] < 0:
            n = -n
        x = u0 + (u1 - u0) * s + n[0] * r * np.sin(a)
        y = v0 + (v1 - v0) * s + n[1] * r * np.sin(a)
        return monster(P, x, y).astype(np.float32)


    def matteer(a, r_as, r_om, doel=None, kracht=1.):
        """Haalt lakglans en vormschaduw uit een uitgerold stuk: alleen nerf en houtkleur blijven over."""
        L = np.maximum(helder(a), 1e-4)
        zacht = np.exp(vervaag(vervaag(np.log(L), r_as, 1), r_om, 0))
        vlakL = L / zacht
        # kleur als functie van de helderheid, geleerd van de punten zonder glans
        verz = (a.max(-1) - a.min(-1)) / np.maximum(a.max(-1), 1e-4)
        mat = verz > np.quantile(verz, .45)
        logL = np.log(vlakL)
        uit = np.empty_like(a)
        for c in range(3):
            y = np.log(np.maximum(a[..., c], 1e-4) / zacht)
            A = np.stack([logL[mat], np.ones(mat.sum())], 1)
            k, b = np.linalg.lstsq(A, y[mat], rcond=None)[0]
            uit[..., c] = np.exp(kracht * np.clip(k, .7, 1.6) * np.where(logL > 0, .5 * np.tanh(logL / .5), np.maximum(logL, -1.7)) + b)
        # terug naar het niveau van het matte hout
        niveau = np.median(L[mat])
        uit *= niveau
        if doel is not None:
            uit = verf(uit, doel, .55)
        return uit.astype(np.float32)


    # ---- vaten: elk vat houdt zijn eigen tekening
    VB, VH = 256, 192
    # stukken met een zak, een stijl of een harde schaduw ervoor (beeldpunten in de tegel), en het vat dat daar invult
    WEG = {'A2': [[(90, 0), (154, 0), (154, 16), (90, 16)]], 'A3': [[(212, 0), (256, 0), (256, 20), (216, 16)]],
           'A4': [[(214, 0), (256, 0), (256, 24), (222, 18)]], 'L4': [[(98, 0), (256, 0), (256, 50), (232, 72), (150, 66), (102, 36)]],
           'C1': [[(0, 0), (256, 0), (256, 92), (238, 54), (128, 56), (112, 90), (40, 86), (30, 56), (0, 60)], [(0, 60), (14, 60), (26, 192), (0, 192)]],
           'C2': [[(0, 0), (112, 0), (106, 96), (112, 192), (0, 192)]],
           'C3': [[(0, 0), (168, 0), (152, 34), (116, 84), (64, 104), (0, 118)]], 'C4': [[(86, 0), (256, 0), (256, 192), (126, 192), (124, 60)]],
           'D2': [[(132, 0), (256, 0), (256, 108), (160, 106), (158, 80), (128, 70)]], 'D5': [[(92, 0), (256, 0), (256, 112), (170, 112), (98, 40)]],
           'F1': [[(0, 0), (146, 0), (142, 90), (96, 116), (46, 156), (0, 170)]],
           'F2': [[(104, 0), (256, 0), (256, 160), (204, 150), (146, 100), (112, 36)]], 'F3': [[(0, 0), (76, 0), (54, 60), (48, 114), (0, 140)], [(242, 0), (256, 0), (256, 120), (242, 120)]],
           'G1': [[(0, 0), (108, 0), (52, 54), (38, 110), (48, 192), (0, 192)]], 'G4': [[(0, 0), (176, 0), (170, 26), (100, 34), (0, 30)]],
           'H1': [[(0, 0), (256, 0), (256, 44), (212, 20), (104, 34), (94, 96), (40, 118), (34, 192), (0, 192)], [(186, 0), (256, 72), (256, 0)], [(256, 84), (256, 192), (224, 192), (238, 110)]],
           'H2': [[(0, 0), (76, 0), (46, 60), (34, 130), (60, 192), (0, 192)], [(170, 192), (256, 100), (256, 192)]],
           'H3': [[(0, 0), (92, 0), (84, 24), (0, 34)], [(126, 0), (256, 0), (256, 36), (190, 30)], [(0, 158), (256, 158), (256, 192), (0, 192)]],
           'S5': [[(222, 0), (256, 0), (256, 90)]],
           'S4': [[(0, 0), (256, 0), (256, 192), (224, 192), (192, 92), (134, 96), (130, 64), (0, 64)]]}
    HULP = {'A3': 'A4', 'L4': 'L1', 'C1': 'D1', 'C2': 'D4', 'C3': 'D3', 'C4': 'A4', 'D2': 'D1', 'D5': 'D1', 'F1': 'G2', 'F2': 'G3',
            'F3': 'G2', 'G1': 'G2', 'G4': 'G3', 'H1': 'G3', 'H2': 'G2', 'H3': 'G2', 'S4': 'S5'}
    # helemaal bedekt: gespiegelde tekening van een vrij vat, iets anders van kleur
    LEEN = {'B1': ('L2', (1.02, 1.0, .96)), 'E1': ('D2', (.95, .92, .95)), 'E2': ('G4', (.90, .84, .80)), 'F4': ('F3', (.90, .84, .80)),
            'G5': ('G2', (.92, .88, .84)), 'S0': ('S3', (1, 1, 1)), 'S1': ('S5', (1, 1, 1)), 'S2': ('S5', (.9, .8, .8))}
    # de hoepels van de rijen rechts staan in de foto iets scheef; in de tegel moeten ze recht staan
    SCHEEF = {'F1': 9, 'F2': 14, 'F3': 15, 'G1': 16, 'G2': 18, 'G3': 19, 'G4': 18, 'H1': 8, 'H2': 14, 'H3': 26}
    LAMP = np.array((1., .93, .80), np.float32)                     # kleur van de lamp in de lakglans


    def rol_vat(naam):
        """Rolt een vat uit met zijn echte plek in het model: U langs de as, V van -56 graden (boven) tot 56 (onder)."""
        p0, p1, R, Rk = F.vat_maat(naam)
        v, w, as_ = (np.array(c) for c in F.vat_assen(p0, p1))
        p0, p1 = np.array(p0), np.array(p1)
        s, t = np.meshgrid((np.arange(VB) + .5) / VB, (np.arange(VH) + .5) / VH)
        s = np.clip(.012 + .976 * s - SCHEEF.get(naam, 0) / VB * (t - .5), .004, .996)
        r = Rk + (R - Rk) * (1 - np.abs(2 * s - 1) ** 2)
        a = np.radians((2 * t - 1) * F.VAT_BOOG)
        q = p0 + (p1 - p0) * s[..., None] + (v * np.cos(a)[..., None] + w * np.sin(a)[..., None]) * r[..., None]
        cx, cz = F.oog((p0[0] + p1[0]) / 2)
        k = F.AFSTAND / (F.AFSTAND + q[..., 1])
        return monster(P, F.U(cx + (q[..., 0] - cx) * k), F.V(cz + (q[..., 2] - cz) * k)).astype(np.float32)


    def zacht_(m, r, rx=None):
        return vervaag(vervaag(m.astype(np.float64), r, 0), rx or r, 1)


    def schoon_vat(naam):
        """Haalt de lakglans, de vormschaduw en alles wat ervoor hangt van een uitgerold vat af."""
        a = rol_vat(naam)
        ok = np.ones((VH, VB), bool)
        for poly in WEG.get(naam, ()):
            ok &= ~vul(poly, 0, 0, VB, VH)
        # glans is wit licht bovenop het hout: het blauw boven de vaste verhouding in het hout is glans
        rat = a[..., 2] / np.maximum(a[..., 0], 1e-4)
        L = helder(a)
        m = ok & (L < np.quantile(L[ok], .8))
        kb = np.quantile(rat[m], .3)
        s = np.clip((a[..., 2] - kb * a[..., 0]) / (LAMP[2] - kb * LAMP[0]) - .004, 0, .92 * a[..., 0])
        d = np.maximum(a - s[..., None] * LAMP, .02 * a)
        wit = (a.min(-1) > 1.0) | ((d[..., 0] < .40 * np.median(d[..., 0][ok])) & (s > .3 * a[..., 0]))
        ok &= zacht_(wit, 2, 3) < .22
        # het licht verloopt om het vat heen en een beetje langs het vat
        Ld = np.log(np.maximum(helder(d), 1e-4))

        def verloop(q, ax, r):
            w_ = [np.median(q.take(i, ax)[ok.take(i, ax)]) if ok.take(i, ax).sum() > 16 else np.nan for i in range(q.shape[ax])]
            j, g = np.arange(len(w_)), ~np.isnan(w_)
            return vervaag(np.interp(j, j[g], np.array(w_)[g])[:, None], r, 0)[:, 0]
        rij_ = verloop(Ld, 0, 8)
        # rijen die helemaal in de schaduw van een balk vallen tellen niet mee
        ok &= (rij_ > np.quantile(rij_, .85) - 2.0)[:, None]
        Ld = Ld - rij_[:, None]
        kol_ = verloop(Ld, 1, 24)
        Ld = np.clip(Ld - .8 * kol_[None], -2.2, .60)
        ok &= ~rek(zacht_(Ld < -1.2, 3) > .62, 3)            # een brede zwarte vlek is schaduw, een hoepel is smal
        # kleur als functie van de helderheid, met een deel van het eigen kleurverschil
        m = ok & (s < .10 * a[..., 0])
        m = m if m.sum() > 2000 else ok
        uit = np.empty_like(d)
        for c in range(3):
            y = np.log(np.maximum(d[..., c], 1e-4)) - rij_[:, None] - .8 * kol_[None]
            A = np.stack([Ld[m], np.ones(m.sum())], 1)
            (k_, b_) = np.linalg.lstsq(A, y[m], rcond=None)[0]
            glad_ = np.clip(k_, .7, 1.5) * Ld + b_
            uit[..., c] = np.exp(glad_ + .35 * np.clip(y - glad_, -.35, .35) * (s < .15 * a[..., 0]))
        # de lichte nerven zijn op de foto feller dan wat na het schoonmaken overblijft
        uit *= np.exp(.30 * np.maximum(Ld - np.median(Ld[ok]), 0))[..., None]
        return uit.astype(np.float32), ok


    RIJ = np.arange(VH) - (VH - 1) / 2


    def banden(d, ok):
        """De donkere hoepels van een tegel: scheefstand, diepte per kolom, en van welke kolommen we dat weten."""
        L, w = np.log(np.maximum(helder(d), 1e-4)), ok.astype(np.float64)
        H = np.clip(L - vervaag(L * w, 9, 1) / np.maximum(vervaag(w, 9, 1), .05), -1.6, 0) * w
        best = (-1,)
        for b in np.arange(-16, 17, 2) / VH:
            i = np.clip(np.round(np.arange(VB)[None] + b * RIJ[:, None]).astype(int), 0, VB - 1)
            h, g = np.take_along_axis(H, i, 1).sum(0), np.take_along_axis(w, i, 1).sum(0)
            p = np.where(g > 12, h / np.maximum(g, 1), 0)
            p = np.minimum(p - np.median(p[g > 12]), 0) * (g > 12)
            if (p ** 2).sum() > best[0]:
                best = ((p ** 2).sum(), b, p, g > 12)
        _, b, p, weet = best
        return b, p * np.clip((-p - .06) / .08, 0, 1), weet


    def trek(b, p):
        return p[np.clip(np.round(np.arange(VB)[None] - b * RIJ[:, None]).astype(int), 0, VB - 1)]


    def vul_vat(naam, klaar):
        """Vult gaten met het eigen spiegelbeeld en anders met een ander vat, met zachte randen."""
        d, ok = klaar[naam]
        eigen = ((d[::-1], ok[::-1]),)
        ander = ((klaar[HULP[naam]][0][::-1, ::-1], np.ones_like(ok)),) if naam in HULP else ((d[:, ::-1], ok[:, ::-1]), (d, np.ones_like(ok)))
        for bron, okb in (ander if ok.mean() < .86 and naam in HULP else eigen + ander):
            if ok.all():
                break
            f = np.median(d[ok], 0) / np.median(bron[okb], 0)
            (b0, p0, w0), (b1, p1, _) = banden(d, ok), banden(bron, okb)          # hoepels van de bron eruit, die van dit vat erin
            k_ = np.clip(vervaag(trek(b1, p1 * w0), 1, 1) / -.10, 0, 1)
            open_ = (k_ < .15).astype(np.float64)
            naast = np.stack([vervaag(bron[..., c] * open_, 5, 1) for c in range(3)], -1) / np.maximum(vervaag(open_, 5, 1), .02)[..., None]
            bron = (bron * (1 - k_[..., None]) + naast * k_[..., None]) * np.exp(1.15 * trek(b0, p0))[..., None]
            w_ = np.clip(zacht_(krimp(ok, 3), 2) * 1.0, 0, 1)[..., None] * ok[..., None]
            nieuw_ = okb & ~ok
            meng_ = d * w_ + bron * f * (1 - w_)
            d = np.where((nieuw_ | (ok & (zacht_(nieuw_, 3) > .02)))[..., None], meng_, d).astype(np.float32)
            ok = ok | okb
        return np.maximum(d, .24 * np.median(d, axis=(0, 1)))


    klaar = {n: schoon_vat(n) for n in F.VATEN if n not in LEEN}
    for n in sorted(klaar, key=lambda n: n in HULP):
        klaar[n] = (vul_vat(n, klaar), np.ones((VH, VB), bool))
    for i, n in enumerate(F.VAT_TEGEL):
        if n in LEEN:
            # van E1 zie je het linker uiteinde: daar horen de banden te zitten, dus dat vat wordt alleen gekanteld
            tegel = klaar[LEEN[n][0]][0][::-1, ::1 if n == 'E1' else -1] * np.array(LEEN[n][1], np.float32)
        else:
            tegel = klaar[n][0]
        x, y = (i % 8) * VB, (i // 8) * VH
        RND[y:y + VH, x:x + VB] = verf(tegel, alb((.60, .335, .145)), .55) / F.VAT_FEL
    # grote mast, fokkemast en boegspriet, tussen de kragen door opgevuld
    for i, (u0_, v0_, u1_, v1_, ra, gaten) in enumerate((
            (3436, 2440, 3438, 440, 68, ((1550, 1690), (1925, 2075))),
            (6124, 2440, 6152, 470, 65, ((1062, 1190), (1508, 1665), (1890, 2030))),
            (6512, 1505, 8052, 250, 56, ()))):
        a = rol(u0_, v0_, u1_, v1_, ra, ra, 2048, 128, 45.)
        for g0, g1 in gaten:
            # x loopt van onder naar boven. Neem het stuk erboven gespiegeld over, met zachte randen.
            x0, x1 = int((v0_ - g1) / (v0_ - v1_) * 2048), int((v0_ - g0) / (v0_ - v1_) * 2048)
            n, z = x1 - x0, 24
            stuk = a[:, x1:x1 + n + 2 * z][:, ::-1]
            w = np.clip(np.minimum(np.arange(n + 2 * z), np.arange(n + 2 * z)[::-1]) / z, 0, 1)[None, :, None]
            doel_ = a[:, x0 - z:x1 + z]
            f = np.median(np.concatenate([a[:, x0 - 3 * z:x0 - z], a[:, x1 + z:x1 + 3 * z]], 1), axis=(0, 1)) / np.median(stuk, axis=(0, 1))
            a[:, x0 - z:x1 + z] = doel_ * (1 - w) + stuk * f * w
        if i == 2:
            # verder naar buiten vangt de boegspriet hard licht: neem daar de gave nerf van onderen gespiegeld
            w = np.clip((np.arange(2048) - 840) / 120, 0, 1)[None, :, None]
            spiegel = np.concatenate([a[:, :900], a[:, 899::-1], a[:, :900]], 1)[:, :2048]
            a = a * (1 - w) + spiegel * w
        RND[960 + 128 * i:1088 + 128 * i] = matteer(a, 60, 40, alb(((.68, .37, .19), (.73, .42, .22), (.62, .32, .165))[i]))
    # touwkraag (schuine strengen), gevlochten uit het lichte hout van de foto
    yy, xx = np.meshgrid(np.arange(64), np.arange(2048), indexing='ij')
    streng = .5 + .5 * np.sin(2 * np.pi * (xx / 34.13 + yy / 40.))
    hout = verf(np.repeat(T[1792:1856], 1, 0), alb((.86, .64, .38)), .2)
    RND[1344:1408] = hout * (1.04 - .40 * (1 - streng) ** 6)[..., None]
    # doek: rustige stukken van de zakken
    doek = [strook(rechthoek(2885, 2122, 2945, 2182), 260, 128, 22, .95), strook(rechthoek(1070, 1950, 1205, 1984), 380, 128, 26, .95),
            strook(rechthoek(3535, 2098, 3640, 2130), 320, 128, 24, .95)]
    doek = [verf(d, alb((.90, .875, .82)), 0) for d in doek]
    doek = naadloos(doek, over=100)
    gem = doek.mean(axis=(0, 1))
    RND[1408:1536] = verf(gem + (doek - gem) * .4, alb((.90, .875, .82)), 0)
    # koppen van vaten: donker hout, dwars op de as
    kop_ = strook(rechthoek(1330, 2078, 1352, 2150), 200, 64, 40, .9)
    RND[1536:1600] = verf(naadloos([np.concatenate([kop_[24:56], kop_[55:23:-1]], 0)], over=60), alb((.36, .19, .115)), .1)
    # mastkragen: uitgerold van de foto, van de buitenrand onderaan tot tegen de mast bovenop
    F.KANT = 'rechts'
    for i_ in range(len(F.KRAGEN)):
        xc, prof, r_, ac = F.kraag(i_)
        ln = np.concatenate([[0], np.cumsum([math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(prof, prof[1:])])])
        s, t = np.meshgrid((np.arange(256) + .5) / 128 - 1, (np.arange(64) + .5) / 64)
        a = ac + np.radians(F.KRAAG_BOOG) * s
        q = ln[1] + (ln[-1] - ln[1]) * (1 - t)
        ro, z_ = np.interp(q, ln, [p[0] for p in prof]), np.interp(q, ln, [p[1] for p in prof])
        k = F.AFSTAND / (F.AFSTAND - ro * np.cos(a))
        cx, cz = F.oog(xc)
        a_ = monster(P, F.U(cx + (xc + ro * np.sin(a) - cx) * k), F.V(cz + (z_ - cz) * k)).astype(np.float32)
        # licht en schaduw eraf, de nerf blijft
        L = np.log(np.maximum(helder(a_), 1e-3))
        Ls = vervaag(vervaag(np.pad(L, ((32, 32), (64, 64)), 'edge'), 26, 1), 9, 0)[32:-32, 64:-64]
        n_ = np.clip(L - Ls, -1.1, .45) + .22 * np.clip(Ls - np.median(Ls), -.8, .8)
        kl_ = np.median(a_.reshape(-1, 3) / np.maximum(helder(a_).reshape(-1, 1), 1e-3), axis=0)
        eigen_ = vervaag(vervaag(a_ / np.maximum(helder(a_), 1e-3)[..., None], 10, 1), 4, 0)
        a_ = np.exp(n_)[..., None] * (.6 * kl_ + .4 * eigen_)
        RND[1600:1664, i_ * 256:i_ * 256 + 256] = verf(a_, alb((.66, .44, .25)), .45) / F.VAT_FEL
    F.KANT = None
    bewaar(srgb(RND), 'rond.png')


# ------------------------------------------------------------------ 4. zakken en boegbeeld
def vul_aan(a, m):
    """Zet de kleur aan de rand van het masker naar buiten door, zodat er nooit achtergrond in de rand komt."""
    uit, bekend = a * m[..., None], m.astype(np.float32)
    for r in (1, 2, 3, 5, 8, 14, 24, 40):
        t, g = vervaag(uit, r), vervaag(bekend, r)
        nieuw = (bekend < .5) & (g > 1e-3)
        uit[nieuw] = (t / np.maximum(g, 1e-6)[..., None])[nieuw]
        bekend[nieuw] = 1.
    return uit


if 'details' in ALLEEN:
    DET = np.zeros((F.DETAILS_H, F.DETAILS_B, 3), np.float32) + lin(alb((.80, .76, .68)))
    for naam, (u0_, v0_, u1_, v1_, schaal) in F.DETAILS.items():
        x, y, w, h = F.DETAILS_PLEK[naam]
        W_, H_ = u1_ - u0_, v1_ - v0_
        stuk = P[v0_:v1_, u0_:u1_].astype(np.float32)
        if naam.startswith('zak_'):
            z = {**F.ZAKKEN, **F.DOEKEN}[naam[4:]]
            omtrek = z.get('omtrek') or z['boven'] + z['onder'][::-1]
        else:
            omtrek = {'manen': F.LEEUW_MANEN, 'lijf': F.LEEUW_LIJF}[naam]
        m = krimp(vul(omtrek, u0_, v0_, W_, H_), 3 if naam != 'manen' else 2)
        stuk = vul_aan(stuk, m)
        # zoals de foto het laat zien: wit doek is bijna uitgebeten, dus niet verder terugrekenen
        L = 1 - np.exp(-E0 * np.maximum(helder(stuk), 1e-3))
        if naam.startswith('zak_'):
            # linnen: alleen de plooien blijven over, niet de lamp van het museum
            zacht = vervaag(L ** 3, 17) ** (1 / 3)
            v_ = np.clip(L / zacht, .10, 1.5) ** 1.12
            wit, plooi = lin(alb((.945, .915, .82))), lin(alb((.94, .85, .69)))
            k = np.clip((v_ - .2) / .7, 0, 1)[..., None]
            t = (plooi * (1 - k) + wit * k) * v_[..., None] / F.ZAK_FEL
        elif naam == 'manen':
            zacht = np.maximum(vervaag(L, 30), .06)
            v_ = np.clip(L / zacht, .12, 2.) ** .9
            goud, bruin = lin(alb((.84, .69, .39))), lin(alb((.80, .56, .22)))
            k = np.clip((v_ - .4) / .9, 0, 1)[..., None]
            t = (bruin * (1 - k) + goud * k) * v_[..., None] * .5            # half zo licht opgeslagen, anders lopen de glimmende lokken vol
        else:
            # verf van het boegbeeld: plooien blijven staan, de glans van de lamp voor een deel
            zacht = np.maximum(vervaag(L, 60), .004)
            r_ = L / zacht
            v_ = np.clip(r_, .22, 1.7) ** .9
            t = np.array((.080, .0060, .0070)) * v_[..., None] + np.array((.075, .050, .050)) * np.clip((r_ - 1.35) / 2.2, 0, 1)[..., None]
        if schaal != 1:
            n = int(round(1 / schaal))
            t = t[:h * n, :w * n]
            t = np.pad(t, ((0, h * n - t.shape[0]), (0, w * n - t.shape[1]), (0, 0)), mode='edge').reshape(h, n, w, n, 3).mean((1, 3))
        DET[y:y + h, x:x + w] = t[:h, :w]
    # doek van de figuren: op het opperdek wit met oudroze vlekken, in het tussendek wit. Kleuren gemeten in de foto.
    def wolk(h, w, macht, zaad):
        """Vloeiende ruis die links en rechts aansluit, gemiddelde 0, spreiding 1."""
        r = np.random.default_rng(zaad)
        fy, fx = np.fft.fftfreq(h)[:, None] * h, np.fft.rfftfreq(w)[None] * w
        f = np.hypot(fx / w * 256, fy / h * 256)
        f[0, 0] = 1e9
        a_ = np.fft.irfft2(np.fft.rfft2(r.standard_normal((h, w))) * f ** -macht * (f > 2.2), (h, w))
        return ((a_ - a_.mean()) / a_.std()).astype(np.float32)
    x, y, w, h = F.DOEK_PLEK['roze']
    g, f_ = wolk(h, w, 1.3, 5), wolk(h, w, 1.0, 8)
    ader = 1 - np.clip(np.abs(wolk(h, w, 1.5, 21)) * 2.2, 0, 1)
    k = np.clip(.36 + .20 * g + .09 * f_ + .22 * ader * np.clip(g + 1, 0, 1), 0, 1)
    k = (k * k * (3 - 2 * k))[..., None]
    licht_, mid, diep_ = [lin(alb(np.array(c) / 255.)) for c in ((250, 219, 205), (236, 195, 180), (209, 153, 140))]
    t = np.where(k < .5, licht_ + (mid - licht_) * k * 2, mid + (diep_ - mid) * (k * 2 - 1))
    DET[y:y + h, x:x + w] = t * (1 + .035 * f_[..., None])
    x, y, w, h = F.DOEK_PLEK['wit']
    g = wolk(h, w, 1.5, 3)
    k = np.clip(.30 + .30 * g, 0, 1)[..., None]
    wit, plooi = lin(alb(np.array((252, 238, 216)) / 255.)), lin(alb(np.array((226, 200, 168)) / 255.))
    DET[y:y + h, x:x + w] = wit + (plooi - wit) * k * .7
    # kroeshaar: donker, met fijne knobbels die net iets licht vangen
    x, y, w, h = F.DOEK_PLEK['haar']
    r_ = np.random.default_rng(12).standard_normal((h, w))
    fy, fx = np.fft.fftfreq(h)[:, None] * h, np.fft.rfftfreq(w)[None] * w
    f = np.hypot(fx, fy)
    g = np.fft.irfft2(np.fft.rfft2(r_) * np.exp(-((f - 21) / 9.) ** 2), (h, w))
    g = np.clip(g / g.std() / 1.6, -1, 1)[..., None]
    DET[y:y + h, x:x + w] = np.where(g < 0, lin(alb(np.array((31, 29, 24)) / 255.)) * (1 + .25 * g), lin(alb(np.array((31, 29, 24)) / 255.)) * (1 - g) + lin(alb(np.array((38, 36, 30)) / 255.)) * g)
    x, y, w, h = F.DOEK_PLEK['effen']
    DET[y:y + h, x:x + w] = 1.
    bewaar(srgb(DET), 'details.png')
