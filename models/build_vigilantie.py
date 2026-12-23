# Bouwt een 3D-model van het slavenschip De Vigilantie (1778), naar het museummodel.
# Alle maten komen uit de eigen foto van 8400 beeldpunten: zie foto_maten.py. De open zijde ligt op y=0.
# Assen: X = lengte (achtersteven -X, boeg +X), Y = breedte (snede op y=0, romp naar +Y), Z = hoogte (kiel z=0).
#
# Gebruik: activeer MPFB 2.0.18 in Blender (5.3), ga naar Scripting en voer dit bestand uit, of in de Python-console:
#   exec(open(r'<pad>/models/build_vigilantie.py', encoding='utf-8').read(),
#        {'__name__': '__main__', '__file__': r'<pad>/models/build_vigilantie.py', 'DO_EXPORT': True})
# Het script maakt de scène eerst leeg en bouwt alles opnieuw op (romp, interieur, lading, figuren, licht, camera).
# De houttexturen in models/textures/ zijn uit de foto geknipt met make_textures.py.
# Met DO_EXPORT = True slaat het daarna vigilantie-wip.blend op, rendert de voorvertoning, bakt het licht
# en schrijft vigilantie.glb, allemaal naast dit bestand.
# foto_render(pad) rendert vanuit de oogpunten van de foto, voor de vergelijkingsrondes.
import bpy, bmesh, math, random, os, sys, importlib, time
import numpy as np
from mathutils import Vector, Matrix

T0 = time.time()
R = random.Random(1778)
D2R = math.pi / 180.0
DO_EXPORT = globals().get('DO_EXPORT', False)
DELEN = globals().get('DELEN')              # alleen voor proefopbouw: verzameling onderdelen, None = alles
_f = globals().get('__file__')
MODELS_DIR = os.path.dirname(os.path.abspath(_f)) if _f and os.path.exists(_f) else (
    os.path.dirname(bpy.data.filepath) if bpy.data.filepath else None)
if MODELS_DIR not in sys.path:
    sys.path.insert(0, MODELS_DIR)
import foto_maten as F
importlib.reload(F)


def srgb(c):
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def smooth01(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def meng(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


# ------------------------------------------------------------------ scène leegmaken
def reset():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    # alles weg, ook blokken met een achtergebleven gebruiker (anders krijgen nieuwe meshes namen als 'Dek.001')
    for blocks in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for b in list(blocks):
            blocks.remove(b, do_unlink=True)
    for im in list(bpy.data.images):
        if im.source in ('FILE', 'GENERATED'):
            bpy.data.images.remove(im, do_unlink=True)


reset()

# ------------------------------------------------------------------ texturen en materialen
# snede.png: de voorvlakken op hun plek in de foto. planken.png: naadloze planken met de nerf langs U.
# rond.png: uitgerolde vaten, masten, boegspriet, touw en doek. Zie make_textures.py voor de indeling.
BEELD = {}
for naam in ('snede', 'planken', 'rond'):
    im = bpy.data.images.load(os.path.join(MODELS_DIR, 'textures', naam + '.png'), check_existing=False)
    im.name = 'Foto_' + naam.capitalize()
    BEELD[naam] = im
M = {}


def mat(name, beeld=None, rough=.5, metal=0., rgb=None, lak=0., glans=.15, relief=0., glanskleur=None):
    """Textuur x tint per hoek (vertexkleur 'Tint'). In glTF: baseColorTexture x COLOR_0."""
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Specular IOR Level'].default_value = .5 if metal else glans
    if glanskleur:
        b.inputs['Specular Tint'].default_value = (*glanskleur, 1.)
    if lak:
        b.inputs['Coat Weight'].default_value = lak
        b.inputs['Coat Roughness'].default_value = .20
    m.roughness = rough
    m.use_backface_culling = False
    tint = nt.nodes.new('ShaderNodeVertexColor')
    tint.layer_name = 'Tint'
    if beeld:
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = BEELD[beeld]
        mix = nt.nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        ins = {s.identifier: s for s in mix.inputs}
        outs = {s.identifier: s for s in mix.outputs}
        ins['Factor_Float'].default_value = 1.0
        nt.links.new(tex.outputs['Color'], ins['A_Color'])
        nt.links.new(tint.outputs['Color'], ins['B_Color'])
        nt.links.new(outs['Result_Color'], b.inputs['Base Color'])
        if relief:
            # de nerf ligt iets dieper dan de lak en breekt zo de glans
            bw = nt.nodes.new('ShaderNodeRGBToBW')
            bu = nt.nodes.new('ShaderNodeBump')
            bu.inputs['Strength'].default_value, bu.inputs['Distance'].default_value = relief, .02
            nt.links.new(tex.outputs['Color'], bw.inputs[0])
            nt.links.new(bw.outputs[0], bu.inputs['Height'])
            nt.links.new(bu.outputs[0], b.inputs['Normal'])
            if lak:
                nt.links.new(bu.outputs[0], b.inputs['Coat Normal'])
    else:
        nt.links.new(tint.outputs['Color'], b.inputs['Base Color'])
    m.diffuse_color = srgb(rgb or (.8, .6, .4)) + (1.,)
    M[name] = m
    return m


mat('Hout_Snede', 'snede', .55, glans=.06)
mat('Hout_Planken', 'planken', .55, glans=.10)
mat('Hout_Dek', 'planken', .42, glans=.20)
mat('Vat_Gelakt', 'rond', .36, glans=.62, relief=.6, glanskleur=(1., .66, .34))
mat('Mast_Gelakt', 'rond', .38, glans=.55, relief=.10, glanskleur=(1., .86, .68))
mat('Touw_Doek', 'rond', .85, glans=.05)
mat('Effen', None, .60)
mat('Effen_Glans', None, .30, lak=.25, glans=.35)
mat('IJzer', None, .42, .55)
mat('Goud', None, .34, .55)
mat('Standaard_Hout', 'planken', .42, glans=.3)


def kaats(aan):
    """Weerkaatst licht minder oranje: de telefoon maakt hout feller van kleur dan het is, en dat zou bij elke
    weerkaatsing opnieuw meetellen. Alleen voor renderen en bakken; voor de export gaan deze knopen er weer uit."""
    for m in M.values():
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        oud = [n for n in nt.nodes if n.name.startswith('Kaats')]
        if oud and not aan:
            bron = next(n for n in oud if n.name == 'Kaats_Mix')
            van = {s.identifier: s for s in bron.inputs}['A_Color'].links[0].from_socket
            nt.links.new(van, b.inputs['Base Color'])
            for n in oud:
                nt.nodes.remove(n)
        elif aan and not oud:
            van = b.inputs['Base Color'].links[0].from_socket
            lp = nt.nodes.new('ShaderNodeLightPath')
            hs = nt.nodes.new('ShaderNodeHueSaturation')
            mx = nt.nodes.new('ShaderNodeMix')
            lp.name, hs.name, mx.name = 'Kaats_Pad', 'Kaats_Kleur', 'Kaats_Mix'
            mx.data_type = 'RGBA'
            hs.inputs['Saturation'].default_value, hs.inputs['Value'].default_value = .62, .72
            i = {s.identifier: s for s in mx.inputs}
            nt.links.new(van, hs.inputs['Color'])
            nt.links.new(van, i['A_Color'])
            nt.links.new(hs.outputs[0], i['B_Color'])
            nt.links.new(lp.outputs['Is Diffuse Ray'], i['Factor_Float'])
            nt.links.new({s.identifier: s for s in mx.outputs}['Result_Color'], b.inputs['Base Color'])


kaats(True)
MATS = list(M)
MI = {n: i for i, n in enumerate(MATS)}

# stroken in planken.png: (rij van boven, hoogte in beeldpunten)
STROOK = {'huid': [(24 * i, 24) for i in range(21)], 'paneel': [(512 + 170 * i, 170) for i in range(3)],
          'dek': [(1024 + 64 * i, 64) for i in range(8)], 'ceder': [(1536 + 64 * i, 64) for i in range(4)],
          'grenen': [(1792, 64), (1856, 64)], 'noten': [(1920, 64)]}
PX = 315 / 2048                              # één eenheid nerf in textuurlengte
SN_U0, SN_V0, SN_U1, SN_V1 = 280, 740, 7600, 2620    # venster van snede.png in de foto


def uv_snede(p):
    u, v = F.beeld(*p)
    return (u - SN_U0) / (SN_U1 - SN_U0), 1 - (v - SN_V0) / (SN_V1 - SN_V0)


def tint(r=.06, basis=(1, 1, 1), warm=.02):
    """Klein kleurverschil per plank, zoals bij met de hand gezaagd hout."""
    h = 1 + R.uniform(-r, r)
    w = R.uniform(-warm, warm)
    return tuple(min(max(c, 0), 1.6) for c in (basis[0] * h * (1 + w), basis[1] * h, basis[2] * h * (1 - 1.6 * w)))


# ------------------------------------------------------------------ collecties
ROOT = bpy.data.collections.new('Vigilantie')
bpy.context.scene.collection.children.link(ROOT)


def sub(n, parent=ROOT):
    c = bpy.data.collections.new(n)
    parent.children.link(c)
    return c


C_ROMP = sub('Romp')
C_INT = sub('Interieur')
C_LAD = sub('Lading')
C_TUIG = sub('Tuigage')
C_UIT = sub('Uitrusting')
C_FIG = sub('Figuren')
C_STAND = sub('Standaard')
C_LICHT = bpy.data.collections.new('Licht_en_Camera')
bpy.context.scene.collection.children.link(C_LICHT)

# ------------------------------------------------------------------ mesh-bouwer
KAARTEN = []                                # (breedte, hoogte, gewicht) in modelmaat, voor de lichtkaart
LICHT_OBJ = []                              # objecten met een plek in de lichtkaart


class MB:
    """Verzamelt vlakken met textuurcoördinaten, tint en een plek in de lichtkaart."""

    def __init__(s, gewicht=1.):
        s.v, s.f, s.mi, s.sm, s.uv, s.kl, s.st = [], [], [], [], [], [], []
        s.gewicht = gewicht

    # -- basis
    def kaart(s, b, h, gewicht=None):
        KAARTEN.append((max(b, .004), max(h, .004), s.gewicht if gewicht is None else gewicht))
        return len(KAARTEN) - 1

    def vlak(s, idx, uvs, mi, kl, st, glad=False):
        """idx: punten, st: (kaart, [(s, t), ...])"""
        s.f.append(tuple(idx))
        s.uv.append(uvs)
        s.mi.append(MI[mi])
        s.kl.append(kl)
        s.st.append(st)
        s.sm.append(glad)

    def punten(s, pts):
        o = len(s.v)
        s.v.extend(tuple(p) for p in pts)
        return list(range(o, o + len(pts)))

    def los(s, pts, uvs, mi, kl, st, naar=None):
        """Los vlak met eigen punten. naar: richting waar de buitenkant heen wijst."""
        if naar is not None:
            n = Vector((0, 0, 0))
            q = [Vector(p) for p in pts]
            for a, b in zip(q, q[1:] + q[:1]):
                n += (a - q[0]).cross(b - q[0])
            if n.dot(Vector(naar)) < 0:
                pts, uvs = pts[::-1], uvs[::-1]
                st = (st[0], st[1][::-1])
        s.vlak(s.punten(pts), uvs, mi, kl, st)

    # -- hout
    def nerf(s, hout, breed=None, rand=1.5):
        """Willekeurige plank uit de textuur: geeft functie (lengte, dwars 0..1) -> uv."""
        y0, h = R.choice(STROOK[hout])
        n = h - 2 * rand
        if breed is not None and breed * 315 < n - 6:
            n2 = breed * 315
            a = R.uniform(rand + 2, h - rand - 4 - n2)
        else:
            a, n2 = rand, n
        u0, keer = R.random(), R.choice((-1, 1))
        return lambda l, d: (u0 + keer * l * PX, 1 - (y0 + a + n2 * d) / 2048)

    def balk(s, p0, p1, b, h, hout='grenen', op=(0, 0, 1), fase=.008, kl=None, mi='Hout_Planken', foto=False,
             koppen=(1, 1), gewicht=None, spits=1., kopkl=(1, 1, 1)):
        """Rechte balk met gebroken randen. b dwars op 'op', h langs 'op'. foto: voorkant krijgt de foto."""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        L = d.length
        if L < 1e-5:
            return
        d /= L
        c = Vector(op)
        c = c - d * c.dot(d)
        if c.length < 1e-5:
            c = Vector((1, 0, 0)) - d * d.x
        c.normalize()
        a = c.cross(d).normalized()
        fase = min(fase, .3 * b, .3 * h, .3 * L)
        kl = kl or tint()

        def ring(t, k, g=1.):
            x, z, f = (b / 2 - k) * g, (h / 2 - k) * g, fase * .9
            q = p0 + d * t
            return [q + a * u + c * w for u, w in ((-x + f, -z), (x - f, -z), (x, -z + f), (x, z - f),
                                                   (x - f, z), (-x + f, z), (-x, z - f), (-x, -z + f))]
        ringen = []
        if koppen[0]:
            ringen += [(ring(0, fase), 0.), (ring(fase, 0), fase)]
        else:
            ringen += [(ring(0, 0), 0.)]
        if koppen[1]:
            ringen += [(ring(L - fase, 0, spits), L - fase), (ring(L, fase, spits), L)]
        else:
            ringen += [(ring(L, 0, spits), L)]
        breedtes = (b, 1.3 * fase, h, 1.3 * fase, b, 1.3 * fase, h, 1.3 * fase)
        om = sum(breedtes)
        k_id = s.kaart(L + 2 * max(b, h) * (koppen[0] + koppen[1]) * .5 + .02, om, gewicht)
        nerven = [s.nerf(hout, b if i % 4 == 0 else h) for i in (0, 2, 4, 6)]
        t0 = 0.
        midden = (p0 + p1) / 2
        for i in range(8):
            n = nerven[i // 2]
            for (r0, l0), (r1, l1) in zip(ringen, ringen[1:]):
                j = (i + 1) % 8
                q = [r0[i], r0[j], r1[j], r1[i]]
                if i % 2 == 0:
                    uv = [n(l0, 0), n(l0, 1), n(l1, 1), n(l1, 0)]
                else:
                    uv = [n(l0, 1), n(l0, .97), n(l1, .97), n(l1, 1)]
                m_ = mi
                if foto and all(abs(p.y) < .09 for p in q):
                    uv = [uv_snede(p) for p in q]
                    m_ = 'Hout_Snede'
                st = (k_id, [(l0, t0), (l0, t0 + breedtes[i]), (l1, t0 + breedtes[i]), (l1, t0)])
                mid = sum(q, Vector()) / 4
                ax = p0 + d * (mid - p0).dot(d)
                naar = (mid - ax)
                s.los(q, uv, m_, (1, 1, 1) if m_ == 'Hout_Snede' else kl, st, naar if naar.length > 1e-6 else mid - midden)
            t0 += breedtes[i]
        # kopse kanten
        x0 = L + .01
        for wel, (r, l), naar in ((koppen[0], ringen[0], -d), (koppen[1], ringen[-1], d)):
            if not wel:
                continue
            tx = R.randrange(8)
            uv = [((tx + .06 + .88 * ((q - p0).dot(a) / b + .5)) * 256 / 2048,
                   1 - (1987 + 58 * (.5 - (q - p0).dot(c) / h)) / 2048) for q in r]
            m_, k2 = mi, tuple(x * y for x, y in zip(kl, kopkl))
            if foto and all(abs(p.y) < .09 for p in r):
                uv, m_, k2 = [uv_snede(p) for p in r], 'Hout_Snede', (1, 1, 1)
            st = (k_id, [(x0 + (q - p0).dot(a) + b / 2, (q - p0).dot(c) + h / 2) for q in r])
            s.los(r, uv, m_, k2, st, naar)
            x0 += max(b, h)

    def blok(s, x0, x1, y0, y1, z0, z1, hout='grenen', langs='x', **kw):
        """Rechthoekig blok met de nerf langs x, y of z."""
        c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        if langs == 'x':
            s.balk((x0, c[1], c[2]), (x1, c[1], c[2]), y1 - y0, z1 - z0, hout, (0, 0, 1), **kw)
        elif langs == 'y':
            s.balk((c[0], y0, c[2]), (c[0], y1, c[2]), x1 - x0, z1 - z0, hout, (0, 0, 1), **kw)
        else:
            s.balk((c[0], c[1], z0), (c[0], c[1], z1), y1 - y0, x1 - x0, hout, (1, 0, 0), **kw)

    def plaat(s, poly, y0, y1, hout='ceder', fase=.014, foto=True, kl=None, achter=True, mi='Hout_Planken',
              langs=None, zij_foto=0., gewicht=None):
        """Plank uit een veelhoek in fotopunten: afgeschuinde voorkant met foto, zijkanten en rug van hout."""
        q = [Vector((F.X(u), F.Z(v))) for u, v in poly]
        opp = sum(a.x * b.y - b.x * a.y for a, b in zip(q, q[1:] + q[:1])) / 2
        if opp < 0:
            q.reverse()
        n = len(q)
        binnen = []
        for i, p in enumerate(q):
            e0, e1 = (p - q[i - 1]).normalized(), (q[(i + 1) % n] - p).normalized()
            n0, n1 = Vector((-e0.y, e0.x)), Vector((-e1.y, e1.x))
            m = n0 + n1
            m = m / max(m.length_squared / 2, .45) if m.length > 1e-6 else n0
            binnen.append(p + m * fase)
        kl = kl or tint(.04)
        xs, zs = [p.x for p in q], [p.y for p in q]
        gx, gz = min(xs), min(zs)
        kv = s.kaart(max(xs) - gx + .02, max(zs) - gz + .02, gewicht)
        P = lambda p, y: Vector((p.x, y, p.y))
        # voorvlak
        pts = [P(p, y0) for p in binnen]
        n_ = s.nerf(hout)
        if foto:
            uv, m_, k_ = [uv_snede(p) for p in pts], 'Hout_Snede', (1, 1, 1)
        else:
            uv, m_, k_ = [n_(p.x, (p.z - gz) * 315 / 64) for p in pts], mi, kl
        s.los(pts, uv, m_, k_, (kv, [(p.x - gx + .01, p.y - gz + .01) for p in binnen]), (0, -1, 0))
        # schuine kant en zijkanten
        om = [0.]
        for a, b in zip(q, q[1:] + q[:1]):
            om.append(om[-1] + (b - a).length)
        kz = s.kaart(om[-1], y1 - y0 + fase, gewicht)
        for i in range(n):
            j = (i + 1) % n
            a, b, a2, b2 = q[i], q[j], binnen[i], binnen[j]
            e = (b - a)
            if e.length < 1e-6:
                continue
            uit = Vector((e.y, 0, -e.x)).normalized()
            r = [P(a2, y0), P(b2, y0), P(b, y0 + fase), P(a, y0 + fase)]
            uv = [uv_snede(p) for p in r] if foto else [n_(om[i], 0), n_(om[i + 1], 0), n_(om[i + 1], .05), n_(om[i], .05)]
            s.los(r, uv, m_, k_, (kz, [(om[i], 0), (om[i + 1], 0), (om[i + 1], fase), (om[i], fase)]),
                  uit + Vector((0, -1, 0)))
            ys = [y0 + fase] + ([y0 + fase + zij_foto] if zij_foto else []) + [y1]
            for ya, yb in zip(ys, ys[1:]):
                r = [P(a, ya), P(b, ya), P(b, yb), P(a, yb)]
                if zij_foto and ya < y0 + fase + 1e-6:
                    uv, m2, k2 = [uv_snede(p) for p in r], 'Hout_Snede', (1, 1, 1)
                else:
                    da, db = (ya - y0) / (y1 - y0), (yb - y0) / (y1 - y0)
                    uv, m2, k2 = [n_(om[i], da), n_(om[i + 1], da), n_(om[i + 1], db), n_(om[i], db)], mi, kl
                s.los(r, uv, m2, k2, (kz, [(om[i], ya - y0), (om[i + 1], ya - y0), (om[i + 1], yb - y0), (om[i], yb - y0)]), uit)
        if achter:
            kb = s.kaart(max(xs) - gx + .02, max(zs) - gz + .02, .35)
            pts = [P(p, y1) for p in q]
            s.los(pts, [n_(p.x, (p.z - gz) * 315 / 64 % 1) for p in pts], mi, kl,
                  (kb, [(p.x - gx + .01, p.y - gz + .01) for p in q]), (0, 1, 0))

    def bord(s, hoeken, dik, hout='paneel', kl=None, naar=(0, -1, 0), rijen=1, fase=.006, mi='Hout_Planken',
             verspring=0, gewicht=None, rug=True, delen=1, staand=False):
        """Vlak bord met vier hoeken (lb, rb, ro, lo) en dikte. rijen: aantal planken onder elkaar (naad waterpas)."""
        lb, rb, ro, lo = [Vector(p) for p in hoeken]
        if staand:                            # nerf van boven naar onder
            lb, rb, ro, lo = rb, ro, lo, lb
        nrm = (rb - lb).cross(lo - lb).normalized()
        if nrm.dot(Vector(naar)) < 0:
            nrm = -nrm
        W, H = ((rb - lb).length + (ro - lo).length) / 2, ((lo - lb).length + (ro - rb).length) / 2
        P = lambda a, t, k=0.: (lb.lerp(rb, a)).lerp(lo.lerp(ro, a), t) - nrm * k
        kv = s.kaart(W, H, gewicht)
        kr = s.kaart(W, H, .3) if rug else None
        kz = s.kaart(2 * (W + H), dik, gewicht)
        fw, fh = fase / W, fase / H
        for r in range(rijen):
            t0, t1 = r / rijen, (r + 1) / rijen
            n_ = s.nerf(hout, H / rijen if hout == 'paneel' and rijen == 1 and H < .45 else None)
            k_ = kl or tint(.045)
            for i in range(delen):
                a0, a1 = i / delen, (i + 1) / delen
                q = [(max(a0, fw), max(t0, fh)), (min(a1, 1 - fw), max(t0, fh)), (min(a1, 1 - fw), min(t1, 1 - fh)),
                     (max(a0, fw), min(t1, 1 - fh))]
                s.los([P(a, t) for a, t in q], [n_(a * W, (t - t0) / (t1 - t0)) for a, t in q], mi, k_,
                      (kv, [(a * W, t * H) for a, t in q]), nrm)
                if rug:
                    q = [(a0, t0), (a1, t0), (a1, t1), (a0, t1)]
                    s.los([P(a, t, dik) for a, t in q], [n_(a * W, (t - t0) / (t1 - t0)) for a, t in q], mi, k_,
                          (kr, [(a * W, t * H) for a, t in q]), -nrm)
        n_ = s.nerf(hout, dik)
        k_ = kl or tint(.045)
        rnd = [(0, 0), (1, 0), (1, 1), (0, 1)]
        inn = [(fw, fh), (1 - fw, fh), (1 - fw, 1 - fh), (fw, 1 - fh)]
        om = 0.
        c = P(.5, .5, dik / 2)
        for i in range(4):
            j = (i + 1) % 4
            L = W if i % 2 == 0 else H
            for (A, ka), (B_, kb), t0, t1 in (((inn, 0), (rnd, fase), 0, fase), ((rnd, fase), (rnd, dik), fase, dik)):
                r = [P(*A[i], ka), P(*A[j], ka), P(*B_[j], kb), P(*B_[i], kb)]
                m = sum(r, Vector()) / 4 - c
                s.los(r, [n_(om, t0 / dik), n_(om + L, t0 / dik), n_(om + L, t1 / dik), n_(om, t1 / dik)], mi, k_,
                      (kz, [(om, t0), (om + L, t0), (om + L, t1), (om, t1)]), m)
            om += L

    # -- ronde vormen
    def draai(s, p0, p1, profiel, seg=20, mi='Hout_Planken', kl=(1, 1, 1), uvf=None, st_kl=None, dicht=(1, 1), glad=True,
              kop=None, gewicht=None, boog=1., oog=False):
        """Omwentelingslichaam langs p0 -> p1. profiel: [(t langs de as 0..1, straal)]. uvf(l, hoek 0..1, t) -> uv."""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        L = d.length
        d /= L
        # hoek 0 wijst naar voren (-Y) of precies naar het oogpunt van de foto, hoek loopt over de onderkant
        v = Vector((0, -1, 0))
        if oog:
            m = (p0 + p1) / 2
            ox, oz = F.oog(m.x)
            v = Vector((ox - m.x, -F.AFSTAND - m.y, oz - m.z)).normalized()
        v = v - d * v.dot(d)
        if v.length < .05:
            v = Vector((1, 0, 0)) - d * d.x
        v.normalize()
        w = d.cross(v)
        if w.z > 0:
            w = -w
        rm = max(r for _, r in profiel)
        n = len(profiel)
        idx = []
        for t, r in profiel:
            q = p0 + d * (L * t)
            idx.append(s.punten([q + (v * math.cos(a) + w * math.sin(a)) * r
                                 for a in (math.tau * boog * (k / seg - .5 * (boog < 1)) for k in range(seg + (boog < 1)))]))
        ln = [0.]
        for (ta, ra), (tb, rb) in zip(profiel, profiel[1:]):
            ln.append(ln[-1] + math.hypot((tb - ta) * L, rb - ra))
        O = math.tau * rm * boog
        nk = s.kaart(ln[-1] + (2 * rm + .02) * (dicht[0] + dicht[1]) * (seg <= 64), O, gewicht)
        uvf = uvf or (lambda l, h, t, _n=s.nerf('grenen'): _n(l, abs((h * 4) % 2 - 1)))
        for i in range(n - 1):
            if ln[i + 1] - ln[i] < 1e-7:
                continue
            for k in range(seg):
                k2 = (k + 1) % seg if boog >= 1 else k + 1
                a0, a1 = k / seg, (k + 1) / seg
                f = [idx[i][k], idx[i][k2], idx[i + 1][k2], idx[i + 1][k]]
                uv = [uvf(ln[i], a0, profiel[i][0]), uvf(ln[i], a1, profiel[i][0]),
                      uvf(ln[i + 1], a1, profiel[i + 1][0]), uvf(ln[i + 1], a0, profiel[i + 1][0])]
                st = [(ln[i], a0 * O), (ln[i], a1 * O), (ln[i + 1], a1 * O), (ln[i + 1], a0 * O)]
                q = [Vector(s.v[x]) for x in f]
                nn = (q[1] - q[0]).cross(q[3] - q[0]) + (q[3] - q[2]).cross(q[1] - q[2])
                m = sum(q, Vector()) / 4
                ax = p0 + d * (m - p0).dot(d)
                uit = m - ax
                if profiel[i + 1][1] != profiel[i][1] and abs(profiel[i + 1][0] - profiel[i][0]) * L < .3 * abs(profiel[i + 1][1] - profiel[i][1]):
                    uit = d * (1 if profiel[i + 1][1] < profiel[i][1] else -1)
                if nn.dot(uit) < 0:
                    f, uv, st = f[::-1], uv[::-1], st[::-1]
                k_ = kl(profiel[i][0], a0) if callable(kl) else kl
                s.vlak(f, uv, mi, k_, (nk, st), glad)
        x0 = ln[-1] + .01 + rm
        for wel, i, naar in ((dicht[0], 0, -d), (dicht[1], n - 1, d)):
            if not wel:
                continue
            r = profiel[i][1]
            pts = [Vector(s.v[x]) for x in idx[i]]
            m = p0 + d * (L * profiel[i][0])
            loc = [((p - m).dot(v), (p - m).dot(w)) for p in pts]
            mk, uvk, kk = kop or (mi, lambda a, b, r_: uvf(a, .25 + .2 * b / max(r_, 1e-6), 0), kl if not callable(kl) else kl(0, 0))
            s.los(pts, [uvk(a, b, r) for a, b in loc], mk, kk, (nk, [(x0 + a, rm + .005 + b) for a, b in loc]), naar)
            x0 += 2 * rm + .01

    def ring(s, c, as_, R_, r, segR=36, segr=8, mi='Touw_Doek', kl=(1, 1, 1), uvf=None, van=0., tot=1., gewicht=None):
        """Ring (torus) om c met as as_."""
        c, a = Vector(c), Vector(as_).normalized()
        e1 = Vector((0, -1, 0))
        e1 = e1 - a * e1.dot(a)
        e1 = e1.normalized() if e1.length > .05 else (Vector((1, 0, 0)) - a * a.x).normalized()
        e2 = a.cross(e1)
        idx = []
        dicht = tot - van > .999
        for i in range(segR + (not dicht)):
            th = math.tau * (van + (tot - van) * i / segR)
            rad = e1 * math.cos(th) + e2 * math.sin(th)
            idx.append(s.punten([c + rad * (R_ + r * math.cos(p)) + a * (r * math.sin(p))
                                 for p in (math.tau * k / segr for k in range(segr))]))
        O, W = math.tau * R_ * (tot - van), math.tau * r
        nk = s.kaart(O, W, gewicht)
        uvf = uvf or (lambda l, h: (l * PX * 1.0, 1 - (898 + 60 * h) / 1152))
        for i in range(segR):
            i2 = (i + 1) % len(idx)
            for k in range(segr):
                k2 = (k + 1) % segr
                l0, l1, h0, h1 = O * i / segR, O * (i + 1) / segR, k / segr, (k + 1) / segr
                s.vlak([idx[i][k], idx[i2][k], idx[i2][k2], idx[i][k2]],
                       [uvf(l0, h0), uvf(l1, h0), uvf(l1, h1), uvf(l0, h1)], mi, kl,
                       (nk, [(l0, h0 * W), (l1, h0 * W), (l1, h1 * W), (l0, h1 * W)]), True)

    def rooster(s, P, uvf, nu, nv, W, H, mi, kl, naar=None, glad=True, gewicht=None, gat=None, st=None):
        """Gebogen vlak: P(i, j) -> punt, raster van nu x nv vakken met gedeelde punten."""
        idx = [[None] * (nv + 1) for _ in range(nu + 1)]
        nk = s.kaart(W, H, gewicht)
        st = st or (lambda i, j: (W * i / nu, H * j / nv))
        for i in range(nu + 1):
            for j in range(nv + 1):
                idx[i][j] = len(s.v)
                s.v.append(tuple(P(i, j)))
        for i in range(nu):
            for j in range(nv):
                if gat and gat(i, j):
                    continue
                k_ = kl(i, j) if callable(kl) else kl
                f = [idx[i][j], idx[i + 1][j], idx[i + 1][j + 1], idx[i][j + 1]]
                uv = uvf(i, j)
                t = [st(i, j), st(i + 1, j), st(i + 1, j + 1), st(i, j + 1)]
                if naar is not None:
                    q = [Vector(s.v[x]) for x in f]
                    n = (q[1] - q[0]).cross(q[3] - q[0]) + (q[3] - q[2]).cross(q[1] - q[2])
                    r = naar(sum(q, Vector()) / 4) if callable(naar) else Vector(naar)
                    if n.dot(r) < 0:
                        f, uv, t = f[::-1], uv[::-1], t[::-1]
                s.vlak(f, uv, mi, k_, (nk, t), glad)

    # -- afronden
    def build(s, name, coll, licht=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata(s.v, [], s.f)
        gebruikt = sorted(set(s.mi))
        om = {g: i for i, g in enumerate(gebruikt)}
        for g in gebruikt:
            me.materials.append(M[MATS[g]])
        me.polygons.foreach_set('material_index', [om[m] for m in s.mi])
        me.polygons.foreach_set('use_smooth', s.sm)
        n = len(me.loops)
        uv = me.uv_layers.new(name='UVMap')
        uv.data.foreach_set('uv', np.array([c for f in s.uv for p in f for c in p], np.float32))
        kl = me.color_attributes.new('Tint', 'FLOAT_COLOR', 'CORNER')
        kl.data.foreach_set('color', np.array([c for f, k in zip(s.f, s.kl) for _ in f for c in (*k, 1.)], np.float32))
        me.color_attributes.active_color = kl
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        if licht:
            l2 = me.uv_layers.new(name='Licht')
            krt = np.array([st[0] for f, st in zip(s.f, s.st) for _ in f], np.int32)
            pos = np.array([c for st in s.st for p in st[1] for c in p], np.float32).reshape(-1, 2)
            assert len(krt) == n
            LICHT_OBJ.append((ob, krt, pos))
        me.uv_layers.active = uv
        me.update()
        return ob


def pak_lichtkaart(maat=4096, marge=2.0):
    """Legt alle kaarten op planken in één vierkant en schrijft de tweede UV-laag 'Licht'."""
    k = np.array(KAARTEN, np.float64)
    b, h = k[:, 0] * k[:, 2], k[:, 1] * k[:, 2]
    draai = h > b
    b2, h2 = np.where(draai, h, b), np.where(draai, b, h)
    volg = np.argsort(-h2, kind='stable')

    def leg(schaal):
        pos = np.zeros((len(k), 2))
        x = y = rij = 0.
        for i in volg:
            w, d = b2[i] * schaal + 2 * marge, h2[i] * schaal + 2 * marge
            if w > maat:
                return None
            if x + w > maat:
                x, y, rij = 0., y + rij, 0.
            if y + d > maat:
                return None
            pos[i] = x + marge, y + marge
            x += w
            rij = max(rij, d)
        return pos
    lo, hi = 5., 600.
    for _ in range(22):
        m = (lo + hi) / 2
        if leg(m) is None:
            hi = m
        else:
            lo = m
    pos = leg(lo)
    for ob, krt, st in LICHT_OBJ:
        g = k[krt, 2:3]
        q = st * g * lo
        q = np.where(draai[krt][:, None], q[:, ::-1], q)
        uv = (pos[krt] + q) / maat
        ob.data.uv_layers['Licht'].data.foreach_set('uv', uv.astype(np.float32).ravel())
    print('lichtkaart: %d kaarten, %.0f beeldpunten per eenheid' % (len(k), lo))
    return lo


# ------------------------------------------------------------------ vorm van de romp
def lijn(punten):
    """Lineaire interpolatie door gesorteerde punten (a, b)."""
    p = sorted(punten)
    a, b = np.array([q[0] for q in p], float), np.array([q[1] for q in p], float)
    return lambda t: float(np.interp(t, a, b))


def glad(punten):
    """Vloeiende lijn (monotone derdegraads) door gesorteerde punten."""
    p = np.array(sorted(punten), float)
    x, y = p[:, 0], p[:, 1]
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.empty(len(x))
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(x) - 1):
        w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
        m[i] = 0. if d[i - 1] * d[i] <= 0 else (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    hx, hy, hm = x.tolist(), y.tolist(), m.tolist()

    def f(t):
        if t <= hx[0]:
            return hy[0]
        if t >= hx[-1]:
            return hy[-1]
        i = max(0, min(int(np.searchsorted(x, t)) - 1, len(hx) - 2))
        b = hx[i + 1] - hx[i]
        s = (t - hx[i]) / b
        return ((1 + 2 * s) * (1 - s) ** 2 * hy[i] + s * (1 - s) ** 2 * b * hm[i]
                + s * s * (3 - 2 * s) * hy[i + 1] + s * s * (s - 1) * b * hm[i + 1])
    return f


# Binnenlijn van achtersteven en voorsteven in het snijvlak, als X bij elke hoogte Z.
x_aft = lijn([(F.Z(v), F.X(u)) for u, v in F.LAT_BOVEN if u < 2300]
             + [(F.Z(v), F.X(u)) for u, v in ((936, 1858), (909, 1817), (873, 1740), (853, 1626), (733, 1540), (641, 1400),
                                              (531, 1100), (447, 896), (393, 795))] + [(.24, F.X(2330))])
x_fwd = lijn([(F.Z(v), F.X(u)) for u, v in ((6205, 2423), (6250, 2412), (6325, 2390), (6400, 2366), (6460, 2336), (6520, 2302),
              (6565, 2272), (6604, 2242), (6640, 2194), (6662, 2167), (6689, 2145), (6722, 2096), (6754, 2055), (6784, 2004),
              (6816, 1944), (6856, 1852), (6892, 1768), (6932, 1672), (6960, 1600), (6980, 1545), (7025, 1410), (7060, 1250),
              (7085, 1180), (7125, 1050), (7165, 920))] + [(.24, F.X(6150))])
BREED, Z_BREED = 3.42, 2.7


def spant(z):
    """Halve breedte van het grootspant: vlakke bodem, ronde kim, boven iets invallend."""
    if z < Z_BREED:
        t = 1 - max(z, 0) / Z_BREED
        return BREED * (1 - t ** 1.9) ** (1 / 1.9)
    return BREED * (1 - .05 * ((z - Z_BREED) / 3.2) ** 1.5)


def spiegel(z):
    """Halve breedte van de platte spiegel achteraan."""
    return 1.85 * smooth01(2.1, 3.5, z)


UA = .42                                    # breedste punt iets achter het midden
# Halve breedte van de boeg, gemeten vanaf de voorsteven naar achteren: op het tussendek, het opperdek en de bak.
# Teruggerekend uit de lijn waar dek en boord elkaar in de foto raken.
_boeg = [[(0, 0), (.04, .20), (.17, .40), (.5, .78), (1.2, 1.32), (2.3, 1.98), (4, 2.72), (6, 3.15), (8, 3.36), (9.5, 3.42)],
         [(0, 0), (.01, .10), (.1, .36), (.2, .68), (.35, .94), (.7, 1.22), (1.3, 1.52), (2.3, 2.02), (3.3, 2.5), (4.5, 2.95), (6, 3.22),
          (8, 3.38), (9.5, 3.42)],
         [(0, 0), (.11, .28), (.52, .54), (1.19, .95), (1.61, 1.30), (2.11, 1.68), (3.18, 2.40), (4.5, 2.95), (6, 3.2), (8, 3.36), (9.5, 3.42)]]
BOEG = [glad([(d, y / BREED) for d, y in t]) for t in _boeg]


def half_w(X, z):
    xa, xf = x_aft(z), x_fwd(z)
    if X <= xa - 1e-9 or X >= xf + 1e-9:
        return 0.
    u = min(max((X - xa) / (xf - xa), 0), 1)
    W, T = spant(z), spiegel(z)
    if u < UA:
        s = (UA - u) / UA
        k = smooth01(.3, 1.5, z)
        g = (1 - k) * (1 - s ** 1.9) + k * max(0., 1 - s ** 2.6) ** .47
        return T + (W - T) * g
    s, d = (u - UA) / (1 - UA), xf - X
    if z < 1.9:
        k = smooth01(.25, 1.9, z)
        return W * ((1 - k) * (1 - s ** 1.9) + k * BOEG[0](d))
    if z < 2.97:
        k = (z - 1.9) / 1.07
        return W * ((1 - k) * BOEG[0](d) + k * BOEG[1](d))
    k = min((z - 2.97) / 1.6, 1.)
    return W * ((1 - k) * BOEG[1](d) + k * BOEG[2](d))


def op_huid(u, v):
    """Punt op de binnenkant van de verre boord dat in de foto op (u, v) ligt."""
    f = lambda y: half_w(*F.plek(u, v, y)[::2]) - y
    y = 0.
    while y < 3.6 and f(y + .02) > 0:
        y += .02
    return F.plek(u, v, y)


def dek_z(naam):
    return lijn([(F.X(u), F.Z(v)) for boven, _ in F.DEKRANDEN[naam] for u, v in boven])


Z_RUIM = .245
Z_TUSSEN, Z_OPPER, Z_ACHTER, Z_BAK = [dek_z(n) for n in ('tussendek', 'opperdek', 'achterdek', 'bak')]
X_BREUK = F.X(3177)                         # schot aan het eind van het achterdek
X_BAK0 = F.X(5605)                          # begin van de bak

# Bovenrand van de boord: (vanaf X, tot X, lijn X -> Z)
_kuil = [op_huid(u, v) for u, v in ((3195, 1084), (3800, 1080), (4400, 1074), (5034, 1067))]
_bak = [op_huid(u, v) for u, v in ((5036, 974), (5500, 962), (6075, 949), (6600, 934), (6940, 924))] + [F.plek(7110, 919, .02)]
X_STAP = (_kuil[-1][0] + _bak[0][0]) / 2
BOORD = [(-20., X_BREUK, lijn([(-13, 5.45), (F.X(430), 5.33), (F.X(600), 5.20), (F.X(760), 5.12), (F.X(1500), 4.93), (X_BREUK, 4.70)])),
         (X_BREUK, X_STAP, lijn([(p[0], p[2]) for p in _kuil])),
         (X_STAP, 20., lijn([(p[0], p[2]) for p in _bak]))]


def boord(X):
    for a, b, f in BOORD:
        if X < b:
            return f(X)
    return BOORD[-1][2](X)


# Poorten in de boord: (u0, v0, u1, v1) van de opening in de foto. De eerste drie zijn geschutpoorten.
POORTEN = []
for u0, v0, u1, v1 in ((3568, 1254, 3645, 1318), (4203, 1241, 4276, 1312), (4834, 1226, 4904, 1297),
                       (3566, 1126, 3609, 1163), (3856, 1123, 3897, 1160), (4227, 1117, 4268, 1155), (4575, 1112, 4613, 1149),
                       (4705, 1117, 4745, 1152), (5064, 1111, 5102, 1150), (3318, 1133, 3358, 1168)):
    a, b = op_huid(u0, v0), op_huid(u1, v1)
    POORTEN.append((a[0], b[0], b[2], a[2]))


# ------------------------------------------------------------------ huid van losse gangen
def huidpunt(X, z, dik=0.):
    y = half_w(X, z)
    p = Vector((X, y, z))
    if dik:
        e = .02
        dx = Vector((2 * e, half_w(X + e, z) - half_w(X - e, z), 0))
        dz = Vector((0, half_w(X, z + e) - half_w(X, z - e), 2 * e))
        n = dz.cross(dx)
        n = n.normalized() if n.length > 1e-8 else Vector((0, 0, -1))
        if n.y < 0:
            n = -n
        p = p + n * dik
    return p


def bouw_huid():
    laag = [.235 + 2.66 * (k / 17) ** 1.45 for k in range(18)]
    boven = [laag[-1] + .110 * k for k in range(1, 26)]
    binnen = laag + boven
    buiten = [.10] + [.235 + 2.66 * (k / 15) ** 1.4 for k in range(16)] + [2.895 + .19 * k for k in range(1, 15)]
    ns = 46
    mb = MB()
    for rijen, dik, hout, gew in ((binnen, .016, 'huid', 1.), (buiten, .085, 'ceder', .42)):
        cache = {}

        def pt(X, z):
            sl = (round(X, 4), round(z, 4))
            if sl not in cache:
                cache[sl] = len(mb.v)
                mb.v.append(tuple(huidpunt(X, z, dik)))
            return cache[sl]
        # afgewikkelde hoogte langs het grootspant, voor de lichtkaart
        gz = np.linspace(0, 6, 241)
        gy = np.array([spant(z) for z in gz])
        gl = np.concatenate([[0], np.cumsum(np.hypot(np.diff(gz), np.diff(gy)))])
        kid = mb.kaart(24., float(np.interp(5.7, gz, gl)), gew)
        st = lambda X, z: (X + 13., float(np.interp(z, gz, gl)))
        for r, (z0, z1) in enumerate(zip(rijen, rijen[1:])):
            zm = (z0 + z1) / 2
            xa, xf = x_aft(zm), x_fwd(zm)
            naden = [xa]
            while naden[-1] < xf:
                naden.append(naden[-1] + R.uniform(2.2, 4.6) * (1 if len(naden) > 1 else R.uniform(.3, 1)))
            merk = [('u', i / ns) for i in range(ns + 1)] + [('x', x) for x in naden[1:-1]]
            merk += [('x', x) for a, b, _ in BOORD[1:] for x in (a,) if z1 > 3.2]
            gaten = [p for p in POORTEN if p[2] < z1 and p[3] > z0]
            merk += [('x', x) for p in gaten for x in p[:2]]
            X = lambda m, z: (x_aft(z) + m[1] * (x_fwd(z) - x_aft(z))) if m[0] == 'u' else min(max(m[1], x_aft(z)), x_fwd(z))
            merk.sort(key=lambda m: X(m, zm))
            plank = {}
            for m0, m1 in zip(merk, merk[1:]):
                a, b = X(m0, zm), X(m1, zm)
                if b - a < 1e-4:
                    continue
                mid = (a + b) / 2
                j = sum(mid > n for n in naden)
                if j not in plank:
                    # onder het opperdek is het hout in het museum donker: daar komt geen licht
                    d = 1 - .66 * (1 - smooth01(2.75, 3., zm)) * (1 - smooth01(6.2, 7.6, mid))
                    if mid > X_STAP:
                        d *= 1 - .22 * smooth01(4.4, 4.7, zm)
                    basis = (d, d, d) if hout == 'huid' else (1.02, .98, .92)
                    plank[j] = (mb.nerf(hout), tint(.05 if hout == 'huid' else .10, basis))
                n_, k_ = plank[j]
                stukken = [(z0, z1)]
                for p in gaten:
                    if p[0] - 1e-4 <= mid <= p[1] + 1e-4:
                        stukken = [(z0, min(z1, p[2])), (max(z0, p[3]), z1)]
                rand = next(f for x0, x1, f in BOORD if mid < x1)
                for s0, s1 in stukken:
                    if s1 - s0 < 1e-3:
                        continue
                    hoek = []
                    for m, z in ((m0, s0), (m1, s0), (m1, s1), (m0, s1)):
                        x = X(m, z)
                        hoek.append((x, min(z, rand(x))))
                    if max(hoek[2][1] - hoek[1][1], hoek[3][1] - hoek[0][1]) < 1e-3:
                        continue
                    idx = [pt(*h) for h in hoek]
                    if len(set(idx)) < 3:
                        continue
                    uv = [n_(x, 1 - (z - z0) / (z1 - z0)) for x, z in hoek]
                    s_ = [st(x, z) for x, z in hoek]
                    q = [Vector(mb.v[i]) for i in idx]
                    nn = (q[1] - q[0]).cross(q[2] - q[0]) + (q[2] - q[0]).cross(q[3] - q[0])
                    c = sum(q, Vector()) / 4
                    naar = Vector((min(max(c.x, -8.5), 6.5), 0, 3.)) - c
                    if dik:
                        naar = -naar
                    if nn.dot(naar) < 0:
                        idx, uv, s_ = idx[::-1], uv[::-1], s_[::-1]
                    mb.vlak(idx, uv, 'Hout_Planken', k_, (kid, s_), True)
    # de achterkant dicht: van de snede tot de huid, en de huid door tot tegen de teruggelegde spiegel
    zs = [2.0 + .12 * i for i in range(31)]
    for z0, z1 in zip(zs, zs[1:]):
        zt = min(z1, 5.42)
        if zt <= z0:
            break
        k = mb.kaart(1.95, .13)
        n_ = mb.nerf('ceder')
        kl_ = tint(.05, (.30, .28, .26))
        q = [(x_aft(z0) + .02, .28, z0), (x_aft(z0) + .02, max(spiegel(z0), .3) + .08, z0), (x_aft(zt) + .02, max(spiegel(zt), .3) + .08, zt), (x_aft(zt) + .02, .28, zt)]
        if z0 < 3.75:
            mb.los(q, [n_(p[1], (p[2] - z0) / .12) for p in q], 'Hout_Planken', kl_, (k, [(p[1], p[2] - z0) for p in q]), (1, 0, 0))
        if z0 > 2.9:
            q = [(x_aft(z0) - .20, spiegel(z0) + .012, z0), (x_aft(z0) + .03, spiegel(z0) + .012, z0), (x_aft(zt) + .03, spiegel(zt) + .012, zt), (x_aft(zt) - .20, spiegel(zt) + .012, zt)]
            n_ = mb.nerf('huid')
            mb.los(q, [n_(p[0], 1 - (p[2] - z0) / .12) for p in q], 'Hout_Planken', (.9, .9, .9), (mb.kaart(.3, .13), [(p[0] - q[3][0] + .02, p[2] - z0) for p in q]), (0, -1, 0))
    # potdeksel: donkere ceder strook op de rand van de boord
    for a, b, f in BOORD:
        xs = [max(a, x_aft(5.3) + .02), min(b, x_fwd(4.95) - .05)]
        n = max(3, int((xs[1] - xs[0]) / .7))
        pts = []
        for i in range(n + 1):
            x = xs[0] + (xs[1] - xs[0]) * i / n
            z = f(x)
            pts.append(Vector((x, half_w(x, z) + .02, z + .015)))
        if a > -15:
            for p, q in zip(pts, pts[1:]):
                mb.balk(p, q, .125, .034, 'ceder', (0, 0, 1), .006, (.86, .72, .66), koppen=(0, 0))
        else:
            for p, q in zip(pts, pts[1:]):
                mb.balk(p, q, .10, .03, 'ceder', (0, 0, 1), .006, (1, .95, .9), koppen=(0, 0))
    ob = mb.build('Romp_Huid', C_ROMP)
    return ob


# ------------------------------------------------------------------ platen in de snede
def bouw_snede():
    # binnenste en buitenste voorsteven, voet, kiel en de lichte lijst ertussen
    mb = MB()
    for naam in ('zaathout', 'kiel', 'kielplank', 'vloerrand_achter', 'vloerrand_midden', 'voet', 'binnensteven', 'latje',
                 'buitensteven', 'knie'):
        y0, y1, hout, poly = F.PLATEN[naam]
        dun = naam in ('kielplank', 'latje', 'vloerrand_achter', 'vloerrand_midden')
        mb.plaat(poly, y0, y1, hout, .006 if dun else .013, zij_foto=.17 if naam == 'binnensteven' else 0.)
    mb.build('Romp_Kiel_en_Stevens', C_ROMP)

    mb = MB()
    for naam in ('roer', 'spiegelplank', 'spiegellas', 'spiegelkop', 'roersteven', 'opvulhout_licht', 'opvulhout_donker'):
        y0, y1, hout, poly = F.PLATEN[naam]
        mb.plaat(poly, y0, y1, hout, .016 if naam == 'roer' else .010,
                 zij_foto={'spiegellas': .30, 'roersteven': .12}.get(naam, 0.))
    # De gezaagde ronding op het opvulhout: licht kops hout naar voren.
    for i in range(len(F.LAT_BOVEN) - 1):
        a, b = F.LAT_BOVEN[i], F.LAT_BOVEN[i + 1]
    poly = F.LAT_BOVEN + F.LAT_ONDER[::-1]
    mb.plaat(poly, -.004, .30, 'ceder', .005, kl=(1.0, .86, .80))
    # De spiegel loopt achter het voorste raam door tot de verre hoek, iets teruggelegd.
    for naam, kl in (('spiegelplank', (.92, .84, .80)), ('spiegellas', (1, 1, 1)), ('spiegelkop', (.85, .75, .70))):
        poly = F.PLATEN[naam][3]
        q = sorted(poly, key=lambda p: p[1])
        rug = [p for p in poly]
        # zet de binnenrand .12 naar achteren
        gem = lambda v: (F.U(x_aft(F.Z(v))))
        r = [((u - 38) if u > gem(v) - 60 else u, v) for u, v in rug]
        mb.plaat(r, .33, 1.86, F.PLATEN[naam][2], .004, foto=False, kl=kl, langs='y')
    mb.build('Achtersteven_Snijwerk', C_ROMP)

    # lichte blokjes met open vakken ertussen
    mb = MB()
    for u0, u1 in F.BLOKJES:
        um = (u0 + u1) / 2
        z1, z0 = F.Z(F.tussen(F.BLOK_BOVEN, um)), F.Z(F.tussen(F.BLOK_ONDER, um))
        w = R.uniform(-.002, .002)
        mb.balk(((F.X(u0) + F.X(u1)) / 2, w, (z0 + z1) / 2), ((F.X(u0) + F.X(u1)) / 2, .10, (z0 + z1) / 2), F.X(u1) - F.X(u0),
                z1 - z0, 'grenen', (0, 0, 1), .009, foto=True, koppen=(1, 0), gewicht=1.6)
    k = mb.kaart(13.2, .17)
    n_ = mb.nerf('ceder')
    n = 26
    a, b = F.X(1918), F.X(5965)
    for i in range(n):
        xa, xb = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
        z0, z1 = [F.Z(F.tussen(l, F.U((xa + xb) / 2))) for l in (F.BLOK_ONDER, F.BLOK_BOVEN)]
        mb.los([(xa, .095, z0 - .01), (xb, .095, z0 - .01), (xb, .095, z1 + .01), (xa, .095, z1 + .01)],
               [n_(xa, .9), n_(xb, .9), n_(xb, .1), n_(xa, .1)], 'Hout_Planken', (.92, .74, .64),
               (k, [(xa - a, 0), (xb - a, 0), (xb - a, .17), (xa - a, .17)]), (0, -1, 0))
    mb.build('Romp_Spanten', C_ROMP)


# ------------------------------------------------------------------ dekken
def min_gaten(cel, gaten):
    """Trekt rechthoeken (x0, x1, y0, y1) af van een cel."""
    uit = [cel]
    for g in gaten:
        nieuw = []
        for x0, x1, y0, y1 in uit:
            if g[0] >= x1 - 1e-6 or g[1] <= x0 + 1e-6 or g[2] >= y1 - 1e-6 or g[3] <= y0 + 1e-6:
                nieuw.append((x0, x1, y0, y1))
                continue
            if g[0] > x0 + 1e-6:
                nieuw.append((x0, g[0], y0, y1))
            if g[1] < x1 - 1e-6:
                nieuw.append((g[1], x1, y0, y1))
            a, b = max(x0, g[0]), min(x1, g[1])
            if g[2] > y0 + 1e-6:
                nieuw.append((a, b, y0, g[2]))
            if g[3] < y1 - 1e-6:
                nieuw.append((a, b, g[3], y1))
        uit = nieuw
    return uit


def dek(naam, zf, xa, xb, gaten=(), y0=.19, plank=.19, dik=.05, schuin=0., kl=(1, 1, 1), hout='dek', onder=True, y_max=9.,
        coll=None, mi='Hout_Dek', rand=()):
    """Dek van losse delen langs X. xa schuift met schuin*y mee. rand: stukken voorrand uit de foto."""
    mb = MB()
    for boven, onderk in rand:
        poly = boven + onderk[::-1]
        mb.plaat(poly, 0., y0 + .002, hout, .008, mi=mi, kl=tint(.05, kl), achter=False)
    # waar in de foto een mast of poot voor de voorrand staat: gewoon hout ertussen
    for (b0, o0), (b1, o1) in zip(rand, rand[1:]):
        u0, u1 = b0[-1][0], b1[0][0]
        if 2 < u1 - u0 < 400 and not any(g[0] < F.X((u0 + u1) / 2) < g[1] for g in gaten):
            mb.plaat([b0[-1], b1[0], o1[0], o0[-1]], .001, y0 + .002, hout, .004, foto=False, mi=mi, kl=tint(.03, tuple(1.08 * c for c in kl)), achter=False)
    x_dek, xa = xa, xa + min(0., schuin * y_max if y_max < 8 else schuin * 3.3)
    W = max(min(half_w(xa + (xb - xa) * i / 80, zf(xa + (xb - xa) * i / 80)), y_max) for i in range(81))
    n = int(math.ceil((W - y0) / plank))
    kt = mb.kaart(xb - xa + .5, W + .1)
    ko = mb.kaart(xb - xa + .5, W + .1, .4) if onder else None
    for r in range(n):
        ya, yb = y0 + r * plank, y0 + (r + 1) * plank
        naden = [xa - .5 - R.uniform(0, 2.5)]
        while naden[-1] < xb:
            naden.append(naden[-1] + R.uniform(2.4, 5.))
        ng = int(math.ceil((xb - xa) / .55))
        breuk = sorted(set([xa + (xb - xa) * i / ng for i in range(ng + 1)] + [x for x in naden if xa < x < xb]))
        delen = {}
        for a, b in zip(breuk, breuk[1:]):
            if b - a < 1e-4:
                continue
            j = sum((a + b) / 2 > x for x in naden)
            if j not in delen:
                delen[j] = (mb.nerf(hout), tint(.075, kl), mb.nerf('dek'), tint(.08, tuple(.86 * c for c in kl)))
            n_, k_, n2, k2 = delen[j]
            for x0, x1, p0, p1 in min_gaten((a, b, ya, yb), gaten):
                hoek = []
                for x, y in ((x0, p0), (x1, p0), (x1, p1), (x0, p1)):
                    w = min(half_w(x, zf(x)) + .015, y_max)
                    y = min(y, max(w, 0))
                    x = max(x, x_dek + schuin * y) if schuin else x
                    hoek.append((x, y))
                if (hoek[2][1] - hoek[1][1]) + (hoek[3][1] - hoek[0][1]) < 1e-3 or hoek[1][0] - hoek[0][0] < 1e-3:
                    continue
                pts = [(x, y, zf(x)) for x, y in hoek]
                s_ = [(x - xa + .25, y) for x, y in hoek]
                d_ = lambda y: (y - ya) / plank
                mb.los(pts, [n_(x, d_(y)) for x, y in hoek], mi, k_, (kt, s_), (0, 0, 1))
                if onder:
                    mb.los([(x, y, z - dik) for x, y, z in pts], [n2(x, d_(y)) for x, y in hoek], 'Hout_Planken', k2, (ko, s_), (0, 0, -1))
    return mb.build(naam, coll or C_ROMP)


G_LADDER = (F.X(1968), F.X(2288), -.1, .70)
G_LUIK = (F.X(4072), F.X(4698), -.1, .87)
G_KLEIN = (F.X(5255), F.X(5577), -.1, .47)
G_TUSSEN = (F.X(1959), F.X(2288), -.1, .55)
G_RUIM = (F.X(3962), F.X(4677), -.1, .56)


def bouw_dekken():
    dek('Dek_Ruim_Vloer', lambda x: Z_RUIM - .012, F.X(2300), F.X(6150), y0=.0, kl=(1.02, 1.0, .95), onder=False)
    dek('Dek_Tussendek', Z_TUSSEN, F.X(975), F.X(6815), (G_TUSSEN, G_RUIM), rand=F.DEKRANDEN['tussendek'], kl=(.70, .58, .60))
    dek('Dek_Opperdek', Z_OPPER, F.X(712), F.X(6975), (G_LADDER, G_LUIK, G_KLEIN), rand=F.DEKRANDEN['opperdek'], kl=(.88, .82, .82))
    dek('Dek_Achterdek', Z_ACHTER, F.X(434), F.X(3140), rand=F.DEKRANDEN['achterdek'],
        kl=(1.05, 1.04, 1.0))
    dek('Dek_Bak', Z_BAK, X_BAK0, F.X(7150), ((3., 4.42, 2.30, 4.),), rand=F.DEKRANDEN['bak'], schuin=-.175, kl=(.74, .68, .70))
    # kopse plank langs het schuine begin van de bak
    mb = MB()
    w = 2.30
    mb.balk((X_BAK0 + .02, 0, Z_BAK(X_BAK0) - .022), (X_BAK0 + .02 - .175 * w, w, Z_BAK(X_BAK0) - .022), .05, .052, 'ceder', (0, 0, 1), .004,
            koppen=(0, 0), kl=(1.0, .92, .84))
    # dekbalken: korte koppen in de snede, erachter lopen ze door tot de huid
    for dekn, lijst in F.BALKEN.items():
        for u0, u1, v0, v1 in lijst:
            x0, x1, z0, z1 = F.X(u0), F.X(u1), F.Z(v1), F.Z(v0)
            w = half_w((x0 + x1) / 2, z0) + .03
            xm, zm = (x0 + x1) / 2, (z0 + z1) / 2
            mb.balk((xm, .002, zm), (xm, .16, zm), x1 - x0, z1 - z0, 'grenen', (0, 0, 1), .011, foto=True, koppen=(1, 0))
            if w > .4:
                mb.balk((xm, .16, zm), (xm, w, zm), x1 - x0 - .004, z1 - z0 - .004, 'grenen', (0, 0, 1), .006, koppen=(0, 0),
                        gewicht=.45, kl=tint(.05, (.97, .93, .88)))
    # doorlopende ligger achter de koppen van het opperdek
    for u0, u1, y in ((770, 1960, .115), (1960, 2300, .72), (2300, 4060, .115), (4706, 5250, .115), (5250, 5580, .50), (5580, 6900, .115)):
        n = max(1, round((u1 - u0) / 500))
        for i in range(n):
            a, b = F.X(u0 + (u1 - u0) * i / n), F.X(u0 + (u1 - u0) * (i + 1) / n)
            z = lambda x: Z_OPPER(x) - .135
            mb.balk((a, y + .03, z(a)), (b, y + .03, z(b)), .05, .165, 'ceder', (0, 0, 1), .004, koppen=(0, 0), kl=(.95, .86, .78))
    # klampen langs de huid onder het tussendek en het opperdek
    mb.build('Dekbalken', C_ROMP)


# ------------------------------------------------------------------ schotten, kajuiten, staanders
def hoek(u, v, y):
    return Vector(F.plek(u, v, y))


def onder_dek(zf, x):
    return zf(x) - .05


def wand(mb, x0, y0, x1, y1, z0, z1, dik=.04, **kw):
    """Staand schot van (x0, y0) naar (x1, y1). z0 en z1 mogen functies van x zijn."""
    g = lambda z, x: z(x) if callable(z) else z
    a = [(x0, y0, g(z1, x0)), (x1, y1, g(z1, x1)), (x1, y1, g(z0, x1)), (x0, y0, g(z0, x0))]
    mb.bord(a, dik, **kw)


def bouw_kajuiten():
    mb = MB()
    zo, za = Z_OPPER, lambda x: Z_ACHTER(x) - .05
    # kajuit met het waarschuwingsbord: voorpaneel, schuin paneel en zijwand
    y0 = .56
    lb, rb, ro, lo = hoek(985, 940, y0), hoek(1457, 962, y0), hoek(1491, 1528.6, y0), hoek(1022, 1528.6, y0)
    lb.z, rb.z = za(lb.x), za(rb.x)
    lo.z, ro.z = zo(lo.x), zo(ro.x)
    mb.bord((lb, rb, ro, lo), .045, 'paneel', rijen=3)
    s0, s1 = hoek(1589, 1020, 1.22), hoek(1617.6, 1509.6, 1.22)
    s0.z, s1.z = za(s0.x), zo(s1.x)
    mb.bord((rb, s0, s1, ro), .045, 'paneel', rijen=1, kl=(1.05, 1.04, 1.0))
    e0, e1 = Vector((s0.x + .02, 2.32, za(s0.x))), Vector((s1.x + .02, 2.32, zo(s1.x)))
    mb.bord((s0, e0, e1, s1), .045, 'paneel', naar=(1, -.2, 0), rijen=1, kl=(1.0, .98, .95))
    # wand met de paneeldeur
    y = F.diepte(-6.6, 1510, zo(-6.6))
    lb, rb, ro, lo = hoek(1762, 1005, y), hoek(2433, 1023, y), hoek(2409, 1511, y), hoek(1757, 1508, y)
    for p in (lb, rb):
        p.z = za(p.x)
    for p in (lo, ro):
        p.z = zo(p.x)
    mb.bord((lb, rb, ro, lo), .045, 'paneel', rijen=3, kl=(1.03, 1.02, .99))
    for u, v in ((1767, 1040), (1767, 1215), (1767, 1474), (2423, 1057), (2406, 1275), (2400, 1482), (2392, 1410)):
        p = hoek(u, v, y - .002)
        mb.draai(p, p + Vector((0, -.004, 0)), [(0, .013), (1, .011)], 10, 'IJzer', (.05, .04, .035), dicht=(0, 1))
    # deur: roodbruin raamwerk, twee lichte bovenpanelen, een onderpaneel
    P = lambda u, v, d: hoek(u, v, y - d)
    rood = (.80, .56, .50)
    mb.bord((P(2004, 1137, .012), P(2168, 1137, .012), P(2150, 1511, .012), P(1988, 1511, .012)), .02, 'ceder', kl=(.86, .62, .52), rug=False)
    sch = lambda v: (2004 + (1988 - 2004) * (v - 1137) / 374, 2168 + (2150 - 2168) * (v - 1137) / 374)
    def lat(u0, v0, u1, v1, dk=.02, kl=rood, br=.0):
        mb.bord((P(u0, v0, .012 + dk), P(u1, v0, .012 + dk), P(u1, v1, .012 + dk), P(u0, v1, .012 + dk)), dk, 'ceder', kl=kl, rug=False, fase=.004)
    for v0, v1, t0, t1 in ((1137, 1511, 0, .125), (1137, 1511, .875, 1), (1214, 1310, .44, .56)):
        a0, b0 = sch(v0)
        a1, b1 = sch(v1)
        q = [P(a0 + (b0 - a0) * t0, v0, .034), P(a0 + (b0 - a0) * t1, v0, .034), P(a1 + (b1 - a1) * t1, v1, .034), P(a1 + (b1 - a1) * t0, v1, .034)]
        mb.bord(q, .022, 'ceder', kl=tint(.05, rood), rug=False, fase=.004, naar=(0, -1, 0))
    for v0, v1 in ((1137, 1152), (1212, 1236), (1303, 1322), (1493, 1511)):
        a0, b0 = sch(v0)
        a1, b1 = sch(v1)
        w = .12
        mb.bord((P(a0 + w * (b0 - a0), v0, .032), P(b0 - w * (b0 - a0), v0, .032), P(b1 - w * (b1 - a1), v1, .032), P(a1 + w * (b1 - a1), v1, .032)),
                .02, 'ceder', kl=tint(.05, rood), rug=False, fase=.004)
    for u0, u1 in ((2024, 2068), (2092, 2136)):
        mb.bord((P(u0, 1240, .02), P(u1, 1240, .02), P(u1 - 2, 1301, .02), P(u0 - 2, 1301, .02)), .01, 'paneel', kl=(.80, .68, .58), rug=False, fase=.008)
    mb.bord((P(2018, 1326, .02), P(2139, 1326, .02), P(2132, 1490, .02), P(2011, 1490, .02)), .01, 'dek', kl=(.80, .70, .66), rug=False, fase=.008, rijen=4, staand=True)
    p = P(2023, 1492, .034)
    mb.draai(p, p + Vector((0, -.03, 0)), [(0, .008), (.4, .008), (.5, .016), (1, .012)], 10, 'IJzer', (.42, .38, .34))

    # bank bij de achtersteven: L-vormige kist met een open, donkere kop
    zt, zb = F.Z(1395), zo(F.X(777)) - .0
    xa, xb = F.X(777), F.X(645)
    dik = .05
    kl = (1.02, .99, .94)
    mb.bord((Vector((F.X(641), 0, zt + .025)), Vector((F.X(773), 0, zt + .025)), Vector((F.X(773), 1.64, zt + .025)), Vector((F.X(641) - .02, 1.64, zt + .025))),
            .025, 'dek', kl=(1.0, .98, .94), naar=(0, 0, 1), rijen=2)
    mb.bord((Vector((xa, 0, zt)), Vector((xa, 1.66, zt)), Vector((xa, 1.66, zb)), Vector((xa, 0, zb))), dik, 'paneel', naar=(1, 0, 0), kl=kl)
    mb.bord((Vector((xa, 1.64, zt)), Vector((-9.4, 1.64, zt)), Vector((-9.4, 1.64, zb)), Vector((xa, 1.64, zb))), .04, 'paneel', kl=kl)
    mb.bord((Vector((F.X(641), 1.62, zt + .025)), Vector((-9.4, 1.62, zt + .025)), Vector((-9.4, 2.3, zt + .025)), Vector((F.X(641), 2.3, zt + .025))),
            .025, 'dek', kl=(1.0, .98, .94), naar=(0, 0, 1), rijen=3)

    # donkere afsluiting achter de open kop van de bank en onder het einde van het opperdek
    don = (.30, .24, .20)
    xs = lambda z: x_aft(max(z, 3.12)) - .10
    mb.bord((Vector((xs(3.50), .30, 3.50)), Vector((xs(3.50), 1.95, 3.50)), Vector((xs(2.96), 1.95, 2.96)), Vector((xs(2.96), .30, 2.96))),
            .03, 'ceder', naar=(1, 0, 0), kl=don, rijen=2, rug=False)
    mb.bord((Vector((F.X(715), .29, 2.96)), Vector((F.X(900), .29, 2.96)), Vector((F.X(900), .29, 2.66)), Vector((F.X(715), .29, 2.66))),
            .03, 'ceder', kl=don, rug=False)
    # dwarsschot met de lichte kop op de snede
    x0, x1 = F.X(2700), F.X(2733)
    x0b, x1b = F.X(2687), F.X(2722)
    z1, z0 = F.Z(1020), F.Z(1570)
    w = half_w(x0, 4.) + .05
    def schot(xt0, xt1, xb0, xb1, zt, zb, y1, hout, kl, ztv=None, rijen=1, kopfoto=False):
        """Schot met dikte langs X, van de snede tot y1. ztv: hoogte van de bovenrand bij y1."""
        ztv = zt if ztv is None else ztv
        q = [Vector((xt0, 0, zt)), Vector((xt0, y1, ztv)), Vector((xb0, y1, zb)), Vector((xb0, 0, zb))]
        d = (xt1 - xt0 + xb1 - xb0) / 2
        mb.bord(q, d, hout, naar=(-1, 0, 0), rijen=rijen, kl=kl, fase=.007)
    schot(x0, x1, x0b, x1b, z1, z0, w, 'paneel', (1.0, .97, .92), rijen=3)
    # schot aan het einde van het achterdek, van staande delen
    xt0, xt1, xb0, xb1 = F.X(3181), F.X(3199), F.X(3175), F.X(3195)
    zt, zb = F.Z(725), F.Z(1565)
    w = half_w(X_BREUK, 4.4) + .02
    n = 9
    for i in range(n):
        a, b = w * i / n, w * (i + 1) / n
        top = lambda y_: zt + (5.24 - zt) * y_ / w
        q = [Vector((xt0, b, top(b))), Vector((xt0, a, top(a))), Vector((xb0, a, zb)), Vector((xb0, b, zb))]
        # nerf loopt omhoog: hoeken een slag gedraaid
        mb.bord((q[1], q[2], q[3], q[0]), .06, 'ceder' if i else 'dek', naar=(-1, 0, 0), kl=tint(.03, (.56, .74, .74)), fase=.003)
    # deur met ruitjes in dat schot, gezien op de kant
    xd = lambda z: xb0 + (xt0 - xb0) * (z - zb) / (zt - zb) - .004
    def dlat(ya, yb, za_, zb_, dk, hout, kl):
        q = [Vector((xd(zb_) - dk, ya, zb_)), Vector((xd(zb_) - dk, yb, zb_)), Vector((xd(za_) - dk, yb, za_)), Vector((xd(za_) - dk, ya, za_))]
        mb.bord(q, dk, hout, naar=(-1, 0, 0), kl=kl, fase=.004, rug=False)
    ya, yb = 1.62, 2.32
    dlat(ya, yb, zb + .06, 4.62, .012, 'ceder', (.70, .56, .50))
    for a, b in ((ya, ya + .07), (yb - .07, yb), ((ya + yb) / 2 - .03, (ya + yb) / 2 + .03)):
        dlat(a, b, (zb + .06) if a != (ya + yb) / 2 - .03 else 3.95, 4.62, .035, 'ceder', (.85, .66, .58))
    for z in (zb + .06, 3.88, 4.23, 4.55):
        dlat(ya, yb, z, z + .07, .035, 'ceder', (.85, .66, .58))
    for a in (ya + .08, (ya + yb) / 2 + .035):
        for z in (3.97, 4.32):
            dlat(a, a + .23, z, z + .22, .018, 'paneel', (1, .97, .92))
    dlat(ya + .09, yb - .09, zb + .15, 3.86, .018, 'paneel', (.98, .93, .86))
    # grijze koker achter het dwarsschot, zoals op het museummodel
    c = F.plek(2764, 1441, 2.12)
    mb.draai((c[0], 2.12, zo(c[0])), (c[0], 2.12, za(c[0])), [(0, .49), (1, .49)], 40, 'Effen', (.040, .029, .020))

    # schot onder de bak, schuin naar achteren, met zware bovenregel
    x0, x1 = F.X(5592), F.X(5618)
    zt, zb = F.Z(1190), zo(x0)
    w = 3.2
    dx = -.095 * w
    t0, t1 = F.X(5628), F.X(5642)
    q = [Vector((t0 - .03, 0, zt)), Vector((t0 - .03 + dx, w, zt)), Vector((x0 + dx, w, zb)), Vector((x0, 0, zb))]
    mb.bord(q, .075, 'paneel', naar=(-1, 0, 0), rijen=2, kl=(1.05, 1.04, 1.0))
    zt2, zb2 = F.Z(1134), F.Z(1190)
    a, b = Vector((F.X(5630), -.004, (zt2 + zb2) / 2)), Vector((F.X(5630) + dx, w, (zt2 + zb2) / 2))
    mb.balk(a, b, .14, zt2 - zb2, 'grenen', (0, 0, 1), .010, kl=(1.05, 1.04, 1.0), koppen=(1, 0))
    # tussenschot onder de bak
    x0 = F.X(5922)
    w = half_w(x0, 3.4)
    q = [Vector((F.X(5945), 0, Z_BAK(x0) - .05)), Vector((F.X(5945), w, Z_BAK(x0) - .05)), Vector((x0, w, zo(x0))), Vector((x0, 0, zo(x0)))]
    mb.bord(q, .105, 'paneel', naar=(-1, 0, 0), rijen=1, kl=(1.03, 1.02, .98))
    # zware lichte stijl naast de boegspriet, met een schuine hoek
    mb.balk((F.X(6421), .095, zo(F.X(6421)) - .01), (F.X(6433), .095, Z_BAK(F.X(6433)) - .045), .19, 80 / 315, 'grenen', (1, 0, 0), .035,
            koppen=(0, 0), kl=(1.02, 1.02, 1.0))
    mb.build('Kajuit_en_Schotten', C_INT)

    # staanders in de snede. In het ruim zijn het smalle schotjes die naar binnen doorlopen.
    mb = MB()
    diep = [.12, 1.5, .12, .85, .85, .85, .6, .22, .22]
    for (ulb, urb, ulo, uro, vb, vo, hout), dp in zip(F.STIJLEN, diep):
        d = lambda u, v: Vector((F.X(u), 0, F.Z(v)))
        m0 = (d(ulo, vo) + d(uro, vo)) / 2
        m1 = (d(ulb, vb) + d(urb, vb)) / 2
        br = (F.X(urb) - F.X(ulb) + F.X(uro) - F.X(ulo)) / 2
        a = Vector((0, dp / 2 + .003, 0))
        mb.balk(m0 + a, m1 + a, dp, br, hout, (1, 0, 0), .009, foto=True, koppen=(0, 0), kl=tint(.03, (1.03, 1.02, .99)) if hout != 'noten' else (1, 1, 1))
    # stijlen onder de brits achter in het tussendek
    for u in (1464, 1686, 1905, 2230, 2486, 3560, 3905, 4854, 5437, 5776, 6200):
        x, _, z = F.plek(u, 1700, 1.98)
        if half_w(x, 2.4) > 2.2:
            mb.blok(x - .04, x + .04, 1.93, 2.0, Z_TUSSEN(x), Z_OPPER(x) - .05, 'grenen', 'z', koppen=(0, 0), fase=.006)
    mb.build('Staanders', C_INT)

    # brits langs de verre wand van het tussendek en de korte britsen in de uiteinden
    zp = lijn([(-9, 2.12), (-5.4, 2.18), (6.5, 2.2)])
    dek('Tussendek_Platform_Boven', zp, F.X(1100), F.X(6500), y0=1.93, plank=.21, coll=C_INT, kl=(.98, .95, .9))
    mb = MB()
    zp2 = lijn([(-9, 2.08), (-5.4, 2.14), (6.5, 2.16)])
    for i in range(12):
        a, b = -9. + i * 1.33, -9. + (i + 1) * 1.33
        if half_w(b, 2.2) > 2.2 and half_w(a, 2.2) > 2.2:
            mb.balk((a, 1.915, zp(a) - .03), (b, 1.915, zp(b) - .03), .03, .07, 'dek', (0, 0, 1), .005, koppen=(0, 0))
    for (boven, onder), y1, x0, x1 in ((F.BRITS_ACHTER, .82, None, None), (F.BRITS_BOEG, .80, None, None)):
        poly = list(boven) + list(onder)[::-1]
        mb.plaat(poly, .0, y1, 'dek', .009, mi='Hout_Dek', kl=(1.02, 1.0, .96))
    mb.build('Britsen_Uiteinden', C_INT)


# ------------------------------------------------------------------ tralies onder het grote luik
TX0, TX1, TY = F.plek(4062, 1900, .56)[0], F.X(4725), .56


def bouw_tralies():
    mb = MB()
    xe = F.plek(4600, 1900, TY)[0]
    zt0 = Z_TUSSEN(0) + .0
    zt1 = Z_OPPER(0) - .06
    licht = (1.12, 1.12, 1.05)
    # onderregel en bovenregel van de achterwand
    mb.balk((TX0 - .08, TY + .03, zt0 + .035), (xe + .03, TY + .03, zt0 + .035), .13, .07, 'dek', (0, 0, 1), .007, kl=(1.02, .98, .92))
    mb.balk((TX0 - .08, TY + .03, zt0 + .085), (xe + .03, TY + .03, zt0 + .085), .07, .035, 'ceder', (0, 0, 1), .004, kl=(.85, .7, .6))
    mb.balk((TX0 - .08, TY + .03, zt1 - .02), (xe + .03, TY + .03, zt1 - .02), .08, .05, 'dek', (0, 0, 1), .005, kl=(.95, .9, .85))
    for i in range(11):
        x = F.plek(4077 + 50.6 * i, 1750, TY)[0]
        mb.balk((x, TY + .03, zt0 + .10), (x, TY + .03, zt1 - .04), .055, .085, 'grenen', (1, 0, 0), .007, koppen=(0, 0), kl=tint(.04, licht))
    # dichte zijwand naar de snede toe, van staande latjes, met een regel onder en boven
    a, b = Vector((xe + .04, TY + .02, 0)), Vector((F.X(4712), .03, 0))
    for z, h, br, kl in ((zt0 + .03, .07, .10, (1.03, .99, .93)), (zt0 + .08, .03, .06, (.85, .7, .6)), (zt1 - .01, .05, .06, (.85, .7, .6))):
        mb.balk(a + Vector((0, 0, z)), b + Vector((0, 0, z)), br, h, 'dek', (0, 0, 1), .005, kl=kl)
    n = 9
    for i in range(n):
        p = a.lerp(b, (i + .5) / n)
        d = (b - a) / n
        mb.balk(p + Vector((0, 0, zt0 + .09)), p + Vector((0, 0, zt1 - .03)), .036, d.length - .004, 'grenen', d.normalized(), .005, koppen=(0, 0), kl=tint(.04, licht))
    mb.build('Tussendek_Tralies', C_INT)


# ------------------------------------------------------------------ trappen en roosters
def ladder(mb, a, b, y0, y1, n, br=.082, dik=.036, kl=(1.03, 1.03, 1.0)):
    """Ladder van a naar b (x, z) met twee wangen op y0 en y1 en n platte treden."""
    A, B = Vector((a[0], 0, a[1])), Vector((b[0], 0, b[1]))
    d = (B - A).normalized()
    for y in (y0, y1):
        o = Vector((0, y, 0))
        mb.balk(A + o, B + o, dik, br, 'grenen', (-d.z, 0, d.x), .006, kl=tint(.02, kl))
    for i in range(1, n + 1):
        p = A.lerp(B, i / (n + 1))
        mb.balk(p + Vector((0, y0, 0)), p + Vector((0, y1, 0)), .12, .022, 'grenen', (0, 0, 1), .004, koppen=(0, 0), kl=tint(.03, kl))


def rooster(mb, x0, x1, y0, y1, zf, nx, ny, rand=.05, hoog=.045, kl=(1.02, .99, .94), foto=False):
    """Houten rooster: raamwerk met gekruiste latjes, open tussen de latjes zodat er licht doorheen valt."""
    z = lambda x: zf(x) + hoog / 2
    for y, w in ((y0 + rand / 2, rand), (y1 - rand / 2, rand)):
        mb.balk((x0, y, z(x0)), (x1, y, z(x1)), w, hoog, 'grenen' if y < .2 else 'dek', (0, 0, 1), .007, kl=tint(.02, kl))
    for x in (x0 + rand / 2, x1 - rand / 2):
        mb.balk((x, y0 + rand, z(x)), (x, y1 - rand, z(x)), rand, hoog, 'dek', (0, 0, 1), .005, koppen=(0, 0), kl=tint(.02, kl))
    a, b, c, d = x0 + rand, x1 - rand, y0 + rand, y1 - rand
    lx, ly = (b - a) / nx, (d - c) / ny
    for i in range(1, nx):
        x = a + lx * i
        mb.balk((x, c, z(x) + .001), (x, d, z(x) + .001), lx * .56, hoog * .55, 'dek', (0, 0, 1), .002, koppen=(0, 0), kl=tint(.03, kl), gewicht=.8)
    for i in range(1, ny):
        y = c + ly * i
        mb.balk((a, y, z(a) + .002), (b, y, z(b) + .002), ly * .52, hoog * .55, 'dek', (0, 0, 1), .002, koppen=(0, 0), kl=tint(.03, kl), gewicht=.8)


def bouw_trappen():
    mb = MB()
    X_, Z_ = F.X, F.Z
    ladder(mb, (X_(2307), Z_(1562)), (X_(1981), Z_(972)), .035, .44, 11)
    ladder(mb, (X_(2292), Z_(1944)), (X_(1987), Z_(1572)), .035, .44, 7)
    a, b = F.plek(4985, 1415, 2.42), F.plek(5180, 1078, 2.42)
    ladder(mb, (a[0], Z_OPPER(a[0]) + .02), (b[0], b[2] + .06), 2.42, 2.90, 6)
    mb.build('Trappen', C_INT)

    mb = MB()
    rooster(mb, X_(4072), X_(4698), .0, .87, lambda x: Z_OPPER(x) - .018, 26, 8, .055, .05, (1.08, 1.04, .98))
    rooster(mb, X_(5257), X_(5578), .0, .47, lambda x: Z_OPPER(x) - .016, 17, 6, .04, .045, (1.0, .92, .84))
    rooster(mb, X_(1962), X_(2290), .0, .70, lambda x: Z_OPPER(x) - .012, 15, 7, .045, .045, (1.02, .94, .86))
    rooster(mb, X_(1950), X_(2275), .0, .55, lambda x: Z_TUSSEN(x) - .01, 15, 6, .045, .055, (1.08, 1.04, .98))
    rooster(mb, X_(1958), X_(2289), .0, .70, lambda x: Z_ACHTER(x) - .006, 15, 7, .045, .045, (1.06, 1.02, .96))
    mb.build('Luik_Rooster', C_INT)


# ------------------------------------------------------------------ poorten in de boord
def bouw_poorten():
    mb = MB()
    for i, (x0, x1, z0, z1) in enumerate(POORTEN):
        groot = i < 3
        d = .035 if groot else .03
        diep = .17
        y0 = min(half_w(x, z) for x in (x0, x1) for z in (z0, z1)) - (.03 if groot else .025)
        kl = (.62, .46, .38) if groot else (.80, .62, .52)
        for xa, xb, za, zb, langs in ((x0 - d, x0, z0 - d, z1 + d, 'z'), (x1, x1 + d, z0 - d, z1 + d, 'z'),
                                      (x0, x1, z1, z1 + d, 'x'), (x0, x1, z0 - d, z0, 'x')):
            if langs == 'x':
                mb.balk((xa, y0 + diep / 2, (za + zb) / 2), (xb, y0 + diep / 2, (za + zb) / 2), diep, zb - za, 'ceder', (0, 0, 1), .004,
                        kl=tint(.05, kl), koppen=(0, 0))
            else:
                mb.balk(((xa + xb) / 2, y0 + diep / 2, za), ((xa + xb) / 2, y0 + diep / 2, zb), diep, xb - xa, 'ceder', (1, 0, 0), .004,
                        kl=tint(.05, kl), koppen=(0, 0))
    mb.build('Geschutpoorten', C_ROMP)


# ------------------------------------------------------------------ lading: vaten
VAT_TEGEL = ['A1', 'A2', 'A3', 'A4', 'L1', 'L2', 'L3', 'L4', 'B2', 'C1', 'C2', 'C3', 'C4', 'D1', 'D2', 'D3', 'D4', 'D5',
             'F1', 'F3', 'G1', 'G2', 'G3', 'G4', 'H1', 'H2', 'H3', 'S3', 'S5', 'B1', 'F2', 'E1']
RH = 1152                                   # hoogte van rond.png


def uv_vat(tegel):
    i = VAT_TEGEL.index(tegel)
    x, y = (i % 8) * 256, (i // 8) * 128

    def f(l, h, t):
        q = (h * 4 + .5) % 2
        q = 2 - q if q > 1 else q
        return (x + 3 + 250 * t) / 2048, 1 - (y + 2 + 124 * q) / RH
    return f


def uv_kop(a, b, r):
    return .31 + a * .16, 1 - (1120 + 27 * b / max(r, 1e-6)) / RH


def vat(mb, p0, p1, buik, kop, tegel, seg=28, kl=(1, 1, 1), fijn=True, gewicht=None, dop=False):
    """Vat met gebogen duigen, gebroken randen en verdiepte koppen."""
    prof = []
    n = 11 if fijn else 5
    e = .012 / (Vector(p1) - Vector(p0)).length
    prof.append((e * 2.6, kop - .036))
    prof.append((0, kop - .034))
    prof.append((0, kop - .010))
    for i in range(n + 1):
        t = e + (1 - 2 * e) * i / n
        prof.append((t, kop + (buik - kop) * (1 - abs(2 * t - 1) ** 2)))
    prof += [(1, kop - .010), (1, kop - .034), (1 - e * 2.6, kop - .036)]
    if not fijn:
        prof = [(0, kop - .012)] + prof[3:-3] + [(1, kop - .012)]
    f = uv_vat(tegel)
    mb.draai(p0, p1, prof, seg, 'Vat_Gelakt', kl, oog=True, uvf= lambda l, h, t: f(l, h, min(max(t, .004), .996)),
             kop=('Vat_Gelakt', uv_kop, tuple(1.15 * c for c in (kl(0, 0) if callable(kl) else kl))), gewicht=gewicht)
    if dop:
        d = (Vector(p1) - Vector(p0)).normalized()
        c = Vector(p0) + d * .028
        mb.draai(c, c - d * .016, [(0, .036), (1, .034)], 18, 'Effen', srgb((.80, .69, .52)), dicht=(0, 1))


def onderkant(kl):
    """De onderkant van een gelakt vat is in het museum bijna zwartbruin: daar komt geen licht."""
    def f(t, h):
        d = 1 - .55 * smooth01(.0, .17, h) * (1 - smooth01(.38, .5, h))
        return kl[0] * d, kl[1] * d ** 1.12, kl[2] * d ** 1.2
    return f


def bouw_vaten():
    rng = random.Random(77)
    for naam, (u0, v0, u1, v1, rb, rk, y, tg) in F.VATEN.items():
        mb = MB(1.25)
        k = (1 + y / F.AFSTAND) / F.SCHAAL
        p0, p1 = Vector(F.plek(u0, v0, y)), Vector(F.plek(u1, v1, y))
        if naam == 'S3':                      # staat rechtop en leunt iets naar voren, over de rand van de snede
            p0, p1 = Vector(F.plek(u0, v0, .07)), Vector(F.plek(u1, v1, .34))
        sp = (p1 - p0).normalized() * .004
        h = rng.uniform(.94, 1.05)
        vat(mb, p0 + sp, p1 - sp, rb * k, rk * k, tg, kl=onderkant((h, h * rng.uniform(.84, .90), h * rng.uniform(.62, .72))))
        mb.build('Vat_%s' % naam, C_LAD)
    # liggend vat met de kop naar voren
    mb = MB(1.25)
    a, b = Vector(F.plek(1308, 2123, .20)), Vector(F.plek(1308, 2123, .20))
    b.y = .92
    vat(mb, a, b, .205, .187, 'S5' if 'S5' in VAT_TEGEL else 'L1', dop=True)
    mb.build('Vat_S2', C_LAD)
    # Rijen erachter, tot aan de kim. Ze liggen in het donker en zijn daarom eenvoudiger.
    mb = MB(.30)
    n = 0
    for y in (.92, 1.50, 2.08, 2.62):
        for laag in range(3):
            for i in range(-10, 8):
                x = i * .80 + (.0 if laag % 2 else .38) + .1
                if x - .4 < F.X(3300) + .05 < x + .4 and y < .9:
                    continue
                bod = None
                for z in np.arange(Z_RUIM, 1.6, .02):
                    if min(half_w(x - .38, z), half_w(x + .38, z)) > y + .20:
                        bod = z
                        break
                if bod is None:
                    continue
                z = max(Z_RUIM + .06, bod) + .285 + laag * .545
                if z + .29 > Z_TUSSEN(x) - .20:
                    continue
                if y < 1.4 and laag == 1 and abs(x - F.X(4380)) < .9:
                    pass
                n += 1
                vat(mb, (x - .395, y, z), (x + .395, y, z), .28, .215, rng.choice(VAT_TEGEL), seg=14, fijn=False,
                    kl=tuple(rng.uniform(.8, .92) * c for c in (1, .98, .95)))
    mb.build('Vaten_Achter', C_LAD)
    # latten waar de onderste rij op rust
    mb = MB()
    for u0, u1 in ((1890, 2990), (3050, 3290), (3540, 3965), (4055, 4835), (4880, 5010), (5095, 6060), (6200, 6440)):
        a, b = F.X(u0), F.X(u1)
        for y, h in ((.22, .055), (.52, .06)):
            mb.balk((a, y, Z_RUIM + h / 2), (b, y, Z_RUIM + h / 2), .07, h, 'grenen', (0, 0, 1), .008, kl=(1.08, 1.05, .98))
    mb.build('Vaten_Onderleggers', C_LAD)
    return n


# ------------------------------------------------------------------ masten en boegspriet
def uv_mast(rij):
    def f(l, h, t):
        q = (h * 4 + .5) % 2
        q = 2 - q if q > 1 else q
        return min(max(t, .001), .999), 1 - (rij + 3 + 122 * q) / RH
    return f


def bouw_masten():
    X_, Z_ = F.X, F.Z

    def mast(naam, as_, r, rij, kragen, kl=(1, 1, 1)):
        """as_: punten (u, v) van onder naar boven. kragen: (v, straal in beeldpunten, dikte, kleur)"""
        mb = MB(1.1)
        (ua, va), (ub, vb) = as_[0], as_[-1]
        z0, z1 = Z_(va), Z_(vb)
        n = 26
        prof = [(0, r - .014), (.0035, r)] + [(i / n, r) for i in range(1, n)] + [(.9965, r), (1, r - .014)]
        i0 = len(mb.v)
        mb.draai((X_(ua), 0, z0), (X_(ub), 0, z1), prof, 40, 'Mast_Gelakt', kl, uv_mast(rij), oog=True)
        hart = lijn([(Z_(v), X_(u)) for u, v in as_])
        recht = lijn([(z0, X_(ua)), (z1, X_(ub))])
        for i in range(i0, len(mb.v)):
            x, y, z = mb.v[i]
            mb.v[i] = (x + hart(z) - recht(z), y, z)
        for v, rr, dk, k_ in kragen:
            z = Z_(v)
            if k_ is None:                    # gladde houten hoepel
                n_ = mb.nerf('grenen')
                mb.ring((hart(z), 0, z), (0, 0, 1), rr / F.SCHAAL - dk, dk, 48, 8, 'Hout_Planken', (.95, .90, .82), lambda l, h, n_=n_: n_(l, abs(2 * h - 1)))
            else:
                mb.ring((hart(z), 0, z), (0, 0, 1), rr / F.SCHAAL - dk, dk, 48, 10, kl=k_)
        mb.build(naam, C_TUIG)
    touw, plat, glad = (1., 1., 1.), (.80, .66, .50), None
    mast('Mast_Grootmast', [(3438, 2447), (3438, 1500), (3436, 430)], 71 / 315, 512,
         [(1592, 104, .042, plat), (1967, 109, .042, plat), (2006, 106, .032, plat)],
         lambda t, h: meng((.60, .48, .38), (.86, .84, .98), smooth01(.42, .46, t)))
    # De fokkemast staat ver opzij van de lens: daardoor lijkt hij in de foto een kwart dikker dan hij is.
    mast('Mast_Fokkemast', [(6126, 2456), (6128, 1550), (6150, 600), (6153, 440)], 53.5 / 315, 640,
         [(1099, 86, .043, touw), (1138, 80, .030, glad), (1560, 86, .046, touw), (1606, 81, .030, glad), (1953, 86, .044, touw),
          (1996, 80, .030, glad)])
    mb = MB(1.1)
    pa, pb = Vector((X_(3270), 0, Z_(1977))), Vector((X_(3253), 0, Z_(705)))
    r = 27 / 315
    mb.draai(pa, pb, [(0, r - .008), (.004, r), (.3, r), (.6, r), (.996, r), (1, r - .008)], 24, 'Mast_Gelakt', (.76, .70, .80), uv_mast(640), oog=True)
    mb.build('Mast_Snauwmast', C_TUIG)
    # Boegspriet: loopt van de voet op het dek schuin langs de voorsteven omhoog.
    mb = MB(1.1)
    p0, p1 = Vector((X_(6494), 0, Z_(1518))), Vector((X_(8046), 0, Z_(254)))
    n = 24
    r0, r1 = 57 / 315, 51 / 315
    prof = [(0, r0 - .012), (.003, r0)] + [(i / n, r0 + (r1 - r0) * i / n) for i in range(1, n)]
    prof += [(.985, r1), (.993, r1 * .93), (.998, r1 * .75), (1., r1 * .5)]
    mb.draai(p0, p1, prof, 40, 'Mast_Gelakt', lambda t, h: meng((1.1, 1.08, .84), (.50, .52, .60), smooth01(.32, .66, t)), uv_mast(768), oog=True)
    # de voet is recht afgezaagd: plat op het dek en plat tegen de lichte stijl
    d = (p1 - p0).normalized()
    for i in range(80):
        q = Vector(mb.v[i])
        t = max((X_(6462) - q.x) / d.x, (Z_(1571) - q.z) / d.z)
        q += d * t
        if i < 40:
            q += (p0 + d * (q - p0).dot(d) - q) * .06
        mb.v[i] = tuple(q)
    mb.build('Boegspriet', C_TUIG)


# ------------------------------------------------------------------ vlaggenstok en vlag
def bouw_vlag():
    mb = MB()
    s0 = Vector((F.X(350), .10, F.Z(800)))
    s1 = s0 + Vector((-.29, 0, 2.02))
    mb.draai(s0, s1, [(0, .045), (1, .034)], 14, 'Mast_Gelakt', (1, 1, 1), uv_mast(640))
    mb.draai(s1, s1 + Vector((0, 0, .11)), [(0, .03), (.2, .058), (.5, .068), (.8, .052), (1, .012)], 14, 'Goud', srgb((.76, .60, .30)))
    mb.build('Vlaggenstok', C_TUIG)
    mb = MB()
    FW, FH, NX, NZ = 1.16, .773, 28, 12
    zt = s1.z - .09

    def P(i, j):
        d, h = FW * i / NX, FH * j / NZ
        z = zt - FH + h
        x = s0.x + (s1.x - s0.x) * (z - s0.z) / (s1.z - s0.z)
        g = (d / FW)
        y = s0.y + .085 * math.sin(2 * math.pi * d / .82 + .5 * h) * g ** .8 + .02 * math.sin(9 * d + 5 * h) * g
        return (x - d * .985, y, z - .07 * g ** 2 + .012 * math.sin(7 * d) * g)
    kleur = [srgb((.129, .275, .545)), srgb((.95, .95, .95)), srgb((.682, .110, .157))]
    mb.rooster(P, lambda i, j: [(0, 0)] * 4, NX, NZ, FW, FH, 'Effen', lambda i, j: kleur[j * 3 // NZ], naar=(0, -1, 0))
    mb.build('Vlag_Nederland', C_TUIG)
    return s0, s1, zt, FW, FH


# ------------------------------------------------------------------ standaard (donker hout)
def bouw_standaard():
    mb = MB(.6)
    kl = (.62, .52, .48)
    mb.balk((-9.6, .8, -.88), (9.6, .8, -.88), 3.6, .2, 'noten', (0, 0, 1), .02, kl)
    mb.balk((-9.45, .8, -.75), (9.45, .8, -.75), 3.36, .06, 'noten', (0, 0, 1), .015, kl)
    for xc in (-5.2, 5.0):
        ys = [-.55 + .12 * i for i in range(29)]
        def bodem(x, y):
            if y < .32:
                return F.Z(2601)
            for z in np.arange(.1, 3., .02):
                if half_w(x, z) >= y:
                    return z - .09
            return None
        top = []
        for y in ys:
            z = [bodem(x, y) for x in (xc - .1, xc + .1)]
            if None in z or min(z) > 2.0:
                break
            top.append((y, min(z)))
        n_ = mb.nerf('noten')
        k = mb.kaart(3.6, 3.2)
        for (ya, za), (yb, zb) in zip(top, top[1:]):
            for x, nx in ((xc - .09, -1), (xc + .09, 1)):
                mb.los([(x, ya, -.72), (x, yb, -.72), (x, yb, zb), (x, ya, za)],
                       [n_(ya, .1), n_(yb, .1), n_(yb, .5 + .2 * zb), n_(ya, .5 + .2 * za)], 'Hout_Planken', kl,
                       (k, [(ya + .6, 0), (yb + .6, 0), (yb + .6, zb + .8), (ya + .6, za + .8)]), (nx, 0, 0))
            mb.los([(xc - .09, ya, za), (xc + .09, ya, za), (xc + .09, yb, zb), (xc - .09, yb, zb)],
                   [n_(ya, .1), n_(ya, .9), n_(yb, .9), n_(yb, .1)], 'Hout_Planken', kl,
                   (k, [(ya + .6, 2.8), (ya + .6, 2.98), (yb + .6, 2.98), (yb + .6, 2.8)]), (0, 0, 1))
        for y, z in (top[0], top[-1]):
            mb.los([(xc - .09, y, -.72), (xc + .09, y, -.72), (xc + .09, y, z), (xc - .09, y, z)],
                   [n_(0, .1), n_(0, .9), n_(1, .9), n_(1, .1)], 'Hout_Planken', kl,
                   (k, [(0, 3), (.18, 3), (.18, 3.18), (0, 3.18)]), (0, -1 if y < 0 else 1, 0))
    mb.build('Standaard', C_STAND)


# ------------------------------------------------------------------ ankers voor de informatiepunten
def bouw_ankers():
    """Ankers in modelmaat, op de snede of op het voorste zichtbare oppervlak, gekoppeld aan hun onderdeel.
    De reis en het verzet zijn thema's, geen exacte plekken van gebeurtenissen."""
    punten = sub('Informatiepunten')

    def anker(naam, onderdeel, positie):
        punt = bpy.data.objects.new(naam, None)
        punten.objects.link(punt)
        punt.empty_display_size = .075
        punt.parent = bpy.data.objects[onderdeel]
        punt.location = positie                # alle onderdelen hebben hun oorsprong in (0, 0, 0)
    s0, s1, zt, FW, FH = VLAG
    anker('Vlag', 'Vlag_Nederland', (s1.x - FW / 2, -.10, zt - FH / 2))
    anker('Kajuit', 'Kajuit_en_Schotten', (-7.56, .32, 3.72))
    anker('Bovendek', 'Dek_Achterdek', (-3.49, .24, 4.93))
    anker('Reis', 'Mast_Grootmast', (-2.42, -.24, 5.86))
    anker('AanDek', 'Dek_Opperdek', (1.34, .25, 3.68))
    anker('Verzet', 'Tussendek_Platform_Boven', (5.15, .55, Z_TUSSEN(5.15) + .30))
    anker('Tussendek', 'Dek_Tussendek', (-7.47, .44, Z_TUSSEN(-7.47) + .28))
    anker('Scheiding', 'Tussendek_Tralies', ((TX0 + TX1) / 2, TY - .09, 2.33))
    anker('Ruim', 'Dek_Ruim_Vloer', (4.54, .10, 1.17))
    anker('Schip', 'Boegspriet', (10.49, -.21, 5.82))


# ------------------------------------------------------------------ licht, camera, render
sc = bpy.context.scene
EXPOSURE = 0.
WIT = (1., .985, .955)


def lamp(naam, plaats, doel, maat, energie, kleur=WIT, hoek=None):
    """Kleine felle lamp. hoek: (openingshoek, zachtheid) voor een spot met een bundel."""
    if hoek:
        ld = bpy.data.lights.new(naam, 'SPOT')
        ld.spot_size, ld.spot_blend, ld.shadow_soft_size = hoek[0] * D2R, hoek[1], maat / 2
    else:
        ld = bpy.data.lights.new(naam, 'AREA')
        ld.shape, ld.size = 'DISK', maat
    ld.energy, ld.color = energie, kleur
    ob = bpy.data.objects.new(naam, ld)
    C_LICHT.objects.link(ob)
    ob.location = plaats
    ob.rotation_euler = (Vector(doel) - Vector(plaats)).to_track_quat('-Z', 'Y').to_euler()
    return ob


# Twee museumspots kruisen elkaar, zoals op de foto: de schaduwen vallen links in het schip naar achteren en rechts naar
# voren, en in de kuil liggen er twee naast elkaar. Hun richting is uit die schaduwen teruggerekend. Verder is er bijna
# geen omgevingslicht: tussendek en ruim worden daardoor naar achteren vanzelf donker.


def bouw_licht():
    lamp('Licht_Rechts', (5.2, -16., 20.5), (-6.9, 0, 3.2), .34, 142000, hoek=(36, 1.))
    lamp('Licht_Links', (-3., -9., 16.5), (5.7, 0, 3.0), .22, 43000, hoek=(50, 1.))
    lamp('Licht_Boven', (-4., -5.5, 18.5), (-4.2, 0, 3.), .30, 13500, hoek=(32, 1.))
    w = sc.world or bpy.data.worlds.new('World')
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (1., .97, .92, 1.)
    bg.inputs[1].default_value = .23
    nt.links.new(bg.outputs[0], out.inputs[0])
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.exposure = EXPOSURE


FOTO_W = F.FOTO_B / F.SCHAAL


def zet_camera(cam, cx, cz):
    """Lens op (cx, cz), tien eenheden voor de snede, met verschuiving zodat het beeldvlak de foto blijft."""
    cam.location = (cx, -F.AFSTAND, cz)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    d = cam.data
    d.sensor_fit, d.sensor_width = 'HORIZONTAL', 36
    d.lens = 36 * F.AFSTAND / FOTO_W
    d.shift_x = -cx / FOTO_W
    d.shift_y = (F.Z(F.FOTO_H / 2) - cz) / FOTO_W
    d.clip_start, d.clip_end = .1, 200


def bouw_camera():
    for naam, oog in (('Camera_Foto_Achter', F.OOG_ACHTER), ('Camera_Foto_Links', F.OOG_LINKS), ('Camera_Foto', F.OOG_RECHTS)):
        cam = bpy.data.objects.new(naam, bpy.data.cameras.new(naam))
        C_LICHT.objects.link(cam)
        zet_camera(cam, *oog)
    sc.camera = bpy.data.objects['Camera_Foto']
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 2100, 700, 100
    sc.render.engine = 'CYCLES'
    try:
        pr = bpy.context.preferences.addons['cycles'].preferences
        for soort in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
            try:
                pr.compute_device_type = soort
                pr.get_devices()
                if any(d.type == soort for d in pr.devices):
                    for d in pr.devices:
                        d.use = d.type == soort
                    sc.cycles.device = 'GPU'
                    break
            except TypeError:
                continue
    except Exception as e:
        print('gpu', e)
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 1           # het echte schip staat in een donkere zaal: weinig weerkaatst licht
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    # Beeldkromme van de telefoon: beeld = 1 - exp(-licht). Zie make_textures.py. Ook voor wie in Blender rondkijkt.
    vs = sc.view_settings
    vs.use_curve_mapping = True
    cm = vs.curve_mapping
    cm.white_level = (4., 4., 4.)
    c = cm.curves[3]
    while len(c.points) > 2:
        c.points.remove(c.points[1])
    c.points[0].location, c.points[-1].location = (0, 0), (1, 1 - math.exp(-4))
    for x in (.03, .08, .16, .28, .45, .7):
        c.points.new(x, 1 - math.exp(-4 * x))
    cm.update()


def kromme(a):
    """Licht -> beeld (sRGB), dezelfde kromme als in de viewer."""
    a = 1 - np.exp(-np.maximum(a, 0))
    return np.where(a > .0031308, 1.055 * a ** (1 / 2.4) - .055, a * 12.92)


def _lees(path):
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)


def _bewaar(a, path, formaat='PNG', kwaliteit=90):
    h, w = a.shape[:2]
    im = bpy.data.images.new('tmp_px', w, h, alpha=False)
    if a.shape[2] == 3:
        a = np.concatenate([a, np.ones((h, w, 1), a.dtype)], 2)
    im.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel())
    im.filepath_raw = path
    im.file_format = formaat
    if formaat == 'PNG':
        im.save()
    else:
        im.save(quality=kwaliteit)
    bpy.data.images.remove(im)


def foto_render(path, breedte=4200, samples=48, van=0, tot=8400, wit=True):
    """Rendert vanuit de oogpunten van het panorama en naait de stroken aan elkaar.
    De naad tussen links en rechts ligt achter de grote mast, de overige stroken lopen in elkaar over."""
    hoogte = round(breedte / 3)
    k = breedte / F.FOTO_B
    n = 6
    grens = [0] + [1490 + (2436 - 1490) * i / n for i in range(n + 1)] + [3330, 8400]
    ogen = [F.OOG_ACHTER]
    for i in range(n):
        t = (i + .5) / n
        ogen.append((F.OOG_LINKS[0], F.OOG_ACHTER[1] + (F.OOG_LINKS[1] - F.OOG_ACHTER[1]) * t))
    ogen += [F.OOG_LINKS, F.OOG_RECHTS]
    r = sc.render
    oud = (sc.camera, r.resolution_x, r.resolution_y, r.filepath, sc.cycles.samples, r.use_border, r.use_crop_to_border)
    cam = bpy.data.objects.new('_foto', bpy.data.cameras.new('_foto'))
    sc.collection.objects.link(cam)
    uit = np.zeros((hoogte, breedte, 4), np.float32)
    som = np.zeros((1, breedte, 1), np.float32)
    tmp = os.path.join(bpy.app.tempdir, 'strook.exr')
    ist = r.image_settings
    ist_oud = ist.file_format, ist.color_mode
    # losse figuren vlak bij de naad staan in de browser iets anders dan voor de linkerlens: schuif ze tijdelijk
    schuif = [(o, o['foto_dx']) for o in bpy.data.objects if 'foto_dx' in o.keys()]
    for o, dx in schuif:
        o.location.x += dx
    try:
        sc.camera = cam
        r.resolution_x, r.resolution_y, r.resolution_percentage = breedte, hoogte, 100
        r.use_border = r.use_crop_to_border = True
        r.border_min_y, r.border_max_y = 0, 1
        r.use_persistent_data = True
        sc.cycles.samples = samples
        ist.file_format, ist.color_mode, ist.color_depth = 'OPEN_EXR', 'RGBA', '16'
        r.filepath = tmp
        for i, (oog, a, b) in enumerate(zip(ogen, grens, grens[1:])):
            if b <= van or a >= tot:
                continue
            m = 0 if i in (7, 8) else 36
            ma, mb_ = (0 if i in (0, 8) else 36), (0 if i in (7, 8) else 36)
            p0, p1 = max(0, round((a - ma) * k)), min(breedte, round((b + mb_) * k))
            r.border_min_x, r.border_max_x = p0 / breedte, p1 / breedte
            zet_camera(cam, *oog)
            bpy.ops.render.render(write_still=True)
            px = _lees(tmp)
            px[..., :3] = kromme(px[..., :3] / np.maximum(px[..., 3:4], 1e-4)) * px[..., 3:4]
            w = px.shape[1]
            p1 = min(p0 + w, breedte)
            x = (np.arange(p0, p1) + .5) / k
            g = np.ones(p1 - p0, np.float32)
            if ma:
                g = np.minimum(g, np.clip((x - (a - 36)) / 72, 0, 1))
            if mb_:
                g = np.minimum(g, np.clip(((b + 36) - x) / 72, 0, 1))
            g = np.maximum(g, 1e-4)[None, :, None]
            uit[:, p0:p1] += px[:hoogte, :p1 - p0] * g
            som[:, p0:p1] += g
    finally:
        sc.camera, r.resolution_x, r.resolution_y, r.filepath, sc.cycles.samples, r.use_border, r.use_crop_to_border = oud
        ist.file_format, ist.color_mode = ist_oud
        bpy.data.objects.remove(cam, do_unlink=True)
        for o, dx in schuif:
            o.location.x -= dx
    uit /= np.maximum(som, 1e-4)
    if wit:
        al = uit[..., 3:4]
        uit[..., :3] = uit[..., :3] + (1 - al)
        uit[..., 3] = 1
    _bewaar(uit, path)
    return path


# ------------------------------------------------------------------ opbouw
def doe(naam, f):
    if DELEN is None or naam in DELEN:
        t = time.time()
        r = f()
        print('%-10s %5.1f s' % (naam, time.time() - t))
        return r


doe('huid', bouw_huid)
doe('snede', bouw_snede)
doe('dekken', bouw_dekken)
doe('kajuiten', bouw_kajuiten)
doe('tralies', bouw_tralies)
doe('trappen', bouw_trappen)
doe('poorten', bouw_poorten)
doe('vaten', bouw_vaten)
doe('masten', bouw_masten)
VLAG = doe('vlag', bouw_vlag)
doe('standaard', bouw_standaard)
doe('ankers', bouw_ankers)
bouw_licht()
bouw_camera()
nf = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == 'MESH' for p in o.data.polygons)
print('objecten:', len(bpy.data.objects), 'driehoeken:', nf, 'kaarten:', len(KAARTEN), 'tijd: %.1f s' % (time.time() - T0))


# ------------------------------------------------------------------ opslaan
if DO_EXPORT and MODELS_DIR:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(MODELS_DIR, 'vigilantie-wip.blend'), compress=True, copy=True)
