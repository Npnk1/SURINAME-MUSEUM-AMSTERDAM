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
import bpy, bmesh, math, random, os, sys, importlib, time, json
import numpy as np
from mathutils import Vector, Matrix, noise as ruis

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
# rond.png: uitgerolde vaten, masten, boegspriet, touw en doek. details.png: koppen van de zakken en het boegbeeld.
# Zie make_textures.py voor de indeling.
BEELD = {}
for naam in ('snede', 'planken', 'rond', 'details'):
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
mat('Vat_Gelakt', 'rond', .25, glans=.72, relief=.70, glanskleur=(1., .72, .46))
mat('Mast_Gelakt', 'rond', .38, glans=.42, relief=.10, glanskleur=(1., .86, .68))
mat('Touw_Doek', 'rond', .85, glans=.05)
mat('Doek_Foto', 'details', .85, glans=.05)
mat('Goud_Foto', 'details', .30, glans=1., relief=.35, glanskleur=(1., .80, .42))
mat('Verf_Rood', 'details', .50, glans=.10, glanskleur=(1., .70, .64))
mat('Fig_Huid', None, .38, glans=.36, glanskleur=(1., .86, .76))
mat('Fig_Stof', 'details', .78, glans=.10)
mat('Fig_Lak', None, .25, glans=.62, glanskleur=(1., .90, .84))
mat('Fig_Haar', 'details', .44, glans=.42, relief=.80)
mat('Effen', None, .60)
mat('Effen_Lid', None, .60)
mat('Effen_Glans', None, .30, lak=.25, glans=.35)
mat('IJzer', None, .36, glans=.7)
mat('Goud', None, .32, glans=1., glanskleur=(1., .80, .42))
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
            hs.inputs['Saturation'].default_value, hs.inputs['Value'].default_value = .50, .42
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
# kops hout is in de textuur licht grenen: zo wordt het de kop van een andere houtsoort
KOPS = {'dek': (.58, .55, .56), 'ceder': (.44, .39, .38), 'noten': (.075, .085, .15)}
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
# kleuren.json: verloop van de houtkleur per onderdeel, gemeten door de render naast de foto te leggen.
# 'onderdeel|materiaal' -> [[z0, z1, as, [[plek, r, g, b], ...]], ...], alleen traag verloop, geen schaduwen
_kj = os.path.join(MODELS_DIR, 'kleuren.json')
KLEUREN = json.load(open(_kj, encoding='utf-8')) if os.path.exists(_kj) else {}


def kleurverloop(naam, mats, co):
    """Vermenigvuldiger (n x 3) voor punten co (n x 3) met materiaalnamen mats van een onderdeel."""
    f = np.ones((len(co), 3))
    for g in set(mats):
        for z0, z1, as_, punten in KLEUREN.get(naam + '|' + g, ()):
            m = (mats == g) & (co[:, 2] >= z0) & (co[:, 2] < z1)
            p = np.array(punten)
            t = co[m, 'xyz'.index(as_)]
            for c in range(3):
                f[m, c] = np.interp(t, p[:, 0], p[:, 1 + c])
    return f


FIJN = .5                                   # langste stuk langs X in één vlak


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
             koppen=(1, 1), gewicht=None, spits=1., kopkl=None):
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
            m_, k2 = mi, tuple(x * y for x, y in zip(kl, kopkl or KOPS.get(hout, (1, 1, 1))))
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
              zij_foto=0., gewicht=None, rug=None, fotokl=(1, 1, 1), recht=False, wijk=None):
        """Plank uit een veelhoek in fotopunten: afgeschuinde voorkant met foto, zijkanten en rug van hout."""
        # de rand zit iets achter het voorvlak: daar moet hij op de lijn van de foto liggen
        q = [Vector((F.X(u), F.Z(v))) if recht else Vector(F.plek(u, v, y0 + fase)[::2]) for u, v in poly]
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
        # rug(x, z): zoveel zakt de achterkant, voor een schuin aflopende bovenkant
        # wijk(x, z): zoveel wijkt de achterkant naar de achtersteven, zodat de zijkant vanaf de foto niet te zien is
        P = lambda p, y: Vector((p.x - (wijk(p.x, p.y) if wijk and y == y1 else 0), y, p.y - (rug(p.x, p.y) if rug and y == y1 else 0)))
        # voorvlak
        pts = [P(p, y0) for p in binnen]
        n_ = s.nerf(hout)
        if foto:
            uv, m_, k_ = [uv_snede(p) for p in pts], 'Hout_Snede', fotokl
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
             verspring=0, gewicht=None, rug=True, delen=1, staand=False, rand_kl=None):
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
        k_ = rand_kl or kl or tint(.045)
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

    def buis(s, pts, rad, seg=8, mi='Effen', kl=(1, 1, 1), uvf=None, plat=1., op=None, dicht=(1, 1), gewicht=None, draai=0.):
        """Buis langs punten met wisselende straal. plat < 1: ovale doorsnede, dun in de richting van op."""
        P = [Vector(p) for p in pts]
        n = len(P)
        rad = list(rad) if hasattr(rad, '__len__') else [rad] * n
        T = [(P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized() for i in range(n)]
        a = Vector(op) if op is not None else Vector((0, 0, 1))
        a = a - T[0] * a.dot(T[0])
        if a.length < .05:
            a = Vector((1, 0, 0)) - T[0] * T[0].x
        a.normalize()
        ln, ringen = [0.], []
        for i in range(n):
            if i:
                a = (a - T[i] * a.dot(T[i]))
                a = a.normalized() if a.length > 1e-5 else Vector((1, 0, 0))
                ln.append(ln[-1] + (P[i] - P[i - 1]).length)
            b = T[i].cross(a)
            dr = draai * i / max(n - 1, 1)
            ringen.append(s.punten([P[i] + a * (rad[i] * plat * math.sin(t)) + b * (rad[i] * math.cos(t))
                                    for t in (math.tau * k / seg + dr for k in range(seg))]))
        O = math.tau * max(rad)
        nk = s.kaart(ln[-1] + 4 * max(rad), O, gewicht)
        n_ = s.nerf('grenen') if uvf is None and mi in ('Hout_Planken', 'Hout_Dek') else None
        uvf = uvf or (lambda l, h: n_(l, abs(2 * h - 1)) if n_ else (l * PX, h))
        for i in range(n - 1):
            for k in range(seg):
                k2, h0, h1 = (k + 1) % seg, k / seg, (k + 1) / seg
                k_ = kl(i / (n - 1), h0) if callable(kl) else kl
                s.vlak([ringen[i][k], ringen[i][k2], ringen[i + 1][k2], ringen[i + 1][k]],
                       [uvf(ln[i], h0), uvf(ln[i], h1), uvf(ln[i + 1], h1), uvf(ln[i + 1], h0)], mi, k_,
                       (nk, [(ln[i], h0 * O), (ln[i], h1 * O), (ln[i + 1], h1 * O), (ln[i + 1], h0 * O)]), True)
        for wel, i, naar in ((dicht[0], 0, -T[0]), (dicht[1], n - 1, T[-1])):
            if wel and rad[i] > 1e-4:
                pts_ = [Vector(s.v[j]) for j in ringen[i]]
                k_ = kl(i / (n - 1), 0) if callable(kl) else kl
                x0 = ln[-1] + .002 + (1 + 2 * (i > 0)) * max(rad)
                s.los(pts_, [uvf(0, .5)] * seg, mi, k_, (nk, [(x0 + rad[i] * math.cos(t) * .9, O / 2 + rad[i] * math.sin(t) * .9)
                                                              for t in (math.tau * k / seg for k in range(seg))]), naar)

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
    def verdeel(s):
        """Knipt lange vierhoeken langs X in stukken van hooguit FIJN, voor het kleurverloop en voor het oog van de kijker."""
        v, rand = s.v, {}

        def knip(i, j, n):
            if i > j:
                return knip(j, i, n)[::-1]
            if (i, j, n) not in rand:
                a, b, nieuw = v[i], v[j], [i]
                for t in range(1, n):
                    nieuw.append(len(v))
                    v.append(tuple(p + (q - p) * t / n for p, q in zip(a, b)))
                rand[i, j, n] = nieuw + [j]
            return rand[i, j, n]

        def tussen(rij, i, j, t):
            return tuple(p + (q - p) * t for p, q in zip(rij[i], rij[j]))
        oud = list(zip(s.f, s.uv, s.kl, s.st, s.mi, s.sm))
        s.f, s.uv, s.kl, s.st, s.mi, s.sm = [], [], [], [], [], []
        for f, uv, kl, st, mi, sm in oud:
            n = 1
            if len(f) == 4:
                dx = [abs(v[f[(i + 1) % 4]][0] - v[f[i]][0]) for i in range(4)]
                a, b = max(dx[0], dx[2]), max(dx[1], dx[3])
                n = max(1, math.ceil(max(a, b) / FIJN - 1e-6))
            if n == 1:
                nieuw = [(f, uv, kl, st)]
            else:
                w = 0 if a >= b else 1
                i0, i1, i2, i3 = w, (w + 1) % 4, (w + 2) % 4, (w + 3) % 4
                lo, hi, nieuw = knip(f[i0], f[i1], n), knip(f[i3], f[i2], n), []
                for q in range(n):
                    t0, t1 = q / n, (q + 1) / n

                    def vier(rij):
                        return [tussen(rij, i0, i1, t0), tussen(rij, i0, i1, t1), tussen(rij, i3, i2, t1), tussen(rij, i3, i2, t0)]
                    nieuw.append(((lo[q], lo[q + 1], hi[q + 1], hi[q]), vier(uv), vier(kl) if isinstance(kl, list) else kl, (st[0], vier(st[1]))))
            for f2, uv2, kl2, st2 in nieuw:
                s.f.append(f2)
                s.uv.append(uv2)
                s.kl.append(kl2)
                s.st.append(st2)
                s.mi.append(mi)
                s.sm.append(sm)

    def build(s, name, coll, licht=True):
        s.verdeel()
        if name.startswith(('Vat', 'Zak', 'Dek', 'Staanders', 'Britsen')):
            s.v = binnenboord(s.v)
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
        # een tint per vlak, of een lijst met een tint per hoek
        kleur = np.array([c for f, k in zip(s.f, s.kl) for q in (k if isinstance(k, list) else (k,) * len(f)) for c in (*q, 1.)], np.float32).reshape(-1, 4)
        mats = np.array([MATS[m] for f, m in zip(s.f, s.mi) for _ in f])
        kleur[:, :3] *= kleurverloop(name, mats, np.array(s.v, np.float64)[np.array([i for f in s.f for i in f])])
        kl.data.foreach_set('color', kleur.ravel())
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
        # gedraaid werk is rond, maar houdt scherpe randen
        me.set_sharp_from_angle(angle=52 * D2R)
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
             # in het tussendek loopt de ruimte achter het voorste hout van de spiegel nog een stuk door
             + [(F.Z(v), F.X(u)) for u, v in ((890, 1872), (820, 1817), (775, 1740), (748, 1626), (733, 1540), (641, 1400),
                                              (531, 1100), (447, 896), (393, 795))] + [(.24, F.X(2330))])
x_fwd = lijn([(F.Z(v), F.X(u)) for u, v in ((6205, 2423), (6250, 2412), (6325, 2390), (6400, 2366), (6460, 2336), (6520, 2302),
              (6565, 2272), (6604, 2242), (6640, 2194), (6662, 2167), (6689, 2145), (6722, 2096), (6754, 2055), (6784, 2004),
              (6816, 1944), (6856, 1852), (6892, 1768), (6932, 1672), (6960, 1600), (6980, 1545), (7025, 1410), (7060, 1250),
              (7085, 1180), (7125, 1050), (7165, 920))] + [(.24, F.X(6150))])
BREED, Z_BREED = 3.68, 2.7


def spant(z):
    """Halve breedte van het grootspant: vlakke bodem, ronde kim, boven iets invallend."""
    if z < Z_BREED:
        t = 1 - max(z, 0) / Z_BREED
        return BREED * (1 - t ** 1.9) ** (1 / 1.9)
    return BREED * (1 - .05 * ((z - Z_BREED) / 3.2) ** 1.5)


def spiegel(z):
    """Halve breedte van de platte spiegel achteraan. Onder het tussendek blijft de romp achterin nog een halve eenheid diep:
    daar ligt op de foto een vat tegen de schuine achtersteven."""
    return max(1.85 * smooth01(2.1, 3.5, z), .62 * smooth01(.95, 1.4, z))


UA = .42                                    # breedste punt iets achter het midden
# Halve breedte van de boeg, gemeten vanaf de voorsteven naar achteren: op het tussendek, het opperdek en de bak.
# Teruggerekend uit de lijn waar dek en boord elkaar in de foto raken.
_boeg = [[(0, 0), (.04, .20), (.17, .40), (.5, .78), (1.2, 1.32), (2.3, 1.98), (4, 2.80), (6, 3.35), (8, 3.60), (9.5, 3.68)],
         [(0, 0), (.01, .10), (.1, .36), (.2, .68), (.35, .94), (.7, 1.22), (1.3, 1.52), (2.3, 2.06), (3.3, 2.62), (4.5, 3.17), (6, 3.48),
          (8, 3.63), (9.5, 3.68)],
         [(0, 0), (.11, .28), (.52, .54), (1.19, .95), (1.61, 1.30), (2.11, 1.68), (3.18, 2.42), (4.5, 3.05), (6, 3.42), (8, 3.61), (9.5, 3.68)]]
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


# De buitenhuid is voller dan de binnenkant: onderin liggen vaten en zakken tot vlak bij de stevens, en die horen binnenboord te blijven.
def x_aft_b(z):
    k = smooth01(1.5, 2.7, z)
    return (1 - k) * (x_aft(z + .35) - .12) + k * (x_aft(z) - .05)


# vooraan landen de gangen tegen de buitensteven, net binnen de buitenrand
_xfb = lijn([(.0, 7.60), (.1, 7.72), (.3, 7.95), (.6, 8.20), (.9, 8.38), (1.2, 8.50), (1.5, 8.62), (1.8, 8.70), (2.1, 8.74), (2.4, 8.75), (2.7, 8.78)])


def x_fwd_b(z):
    return max(_xfb(z), x_fwd(z) + .045)


def buiten_w(X, z):
    xa, xf = x_aft_b(z), x_fwd_b(z)
    u = min(max((X - xa) / (xf - xa), 0), 1)
    W = spant(z + .25 * (1 - smooth01(1.2, 2.7, z))) + .085
    T = max(1.93 * smooth01(2.1, 3.5, z), .88 * smooth01(.0, .85, z))
    if u < UA:
        s = (UA - u) / UA
        k = smooth01(.0, 1.1, z)
        w = T + (W - T) * ((1 - k) * (1 - s ** 1.9) + k * max(0., 1 - s ** 2.6) ** .47)
    else:
        s, d = (u - UA) / (1 - UA), xf - X
        if z < 1.9:
            k = smooth01(-.2, .8, z)
            w = W * ((1 - k) * (1 - s ** 1.9) + k * BOEG[0](d))
        elif z < 2.97:
            k = (z - 1.9) / 1.07
            w = W * ((1 - k) * BOEG[0](d) + k * BOEG[1](d))
        else:
            k = min((z - 2.97) / 1.6, 1.)
            w = W * ((1 - k) * BOEG[1](d) + k * BOEG[2](d))
    b = half_w(X, z)
    return max(w, b + .075 if b > .03 else 0.)


def binnenboord(v):
    """Lading, dekken en balken die net door de buitenhuid zouden steken, blijven binnenboord. Van voren is dat niet te zien."""
    uit = []
    for x, y, z in v:
        if y > .12 and z < 3.1 and (x < -5.4 or x > 4.8):
            y = min(y, max(buiten_w(x, z) - .035, .12))
        uit.append((x, y, z))
    return uit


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
# bovenkant van de brits langs de verre wand van het tussendek, op 1,9 achter de snede
Z_PLATFORM = lijn([(F.plek(u, v, 1.915)[0], F.plek(u, v, 1.915)[2] + .03) for u, v in (
    (1200, 1716), (1560, 1701), (2230, 1672), (2490, 1659), (3374, 1652), (4000, 1648), (5000, 1650), (5540, 1655), (5796, 1664), (6053, 1676), (6400, 1690))])
X_BREUK = F.X(3177)                         # schot aan het eind van het achterdek
KIM = .05                                   # het achterdek loopt naar de boord toe af: op de foto kijk je er precies langs


def achter(x, y=0.):
    """Bovenkant van het achterdek op diepte y."""
    return Z_ACHTER(x) - KIM * y


def over_rand(x, y=3.):
    """Hoogte op diepte y die vanaf de foto net schuilgaat achter de voorrand van het achterdek."""
    cx, cz = F.oog(x)
    k = F.AFSTAND / (F.AFSTAND + y)
    return cz + (Z_ACHTER(cx + (x - cx) * k) - cz) / k - .012


X_BAK0 = F.X(5605)                          # begin van de bak

# Bovenrand van de boord: (vanaf X, tot X, lijn X -> Z)
_kuil = [op_huid(u, v) for u, v in ((3195, 1084), (3800, 1080), (4400, 1074), (5034, 1067))]
_bak = [op_huid(u, v) for u, v in ((5036, 974), (5500, 962), (6075, 949), (6600, 934), (6940, 924))] + [F.plek(7110, 919, .02)]
X_STAP = (_kuil[-1][0] + _bak[0][0]) / 2
_achter = lijn([(-13, 5.45), (F.X(430), 5.33), (F.X(600), 5.20), (F.X(760), 5.12), (F.X(1500), 4.93), (X_BREUK, 4.70)])
BOORD = [(-20., X_BREUK, lijn([(x, min(_achter(x), over_rand(x))) for x in [-13 + (X_BREUK + 13) * i / 20 for i in range(21)]])),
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


BODEM = {}


def bouw_huid():
    BODEM.clear()
    laag = [.235 + 2.66 * (k / 17) ** 1.45 for k in range(18)]
    boven = [laag[-1] + .110 * k for k in range(1, 26)]
    binnen = laag + boven
    buiten = [.10] + [.235 + 2.66 * (k / 15) ** 1.4 for k in range(16)] + [2.895 + .19 * k for k in range(1, 15)]
    ns = 46
    for rijen, dik, hout, gew in ((binnen, .016, 'huid', 1.), (buiten, .085, 'ceder', .42)):
        mb = MB()
        cache = {}
        binnenkant = hout == 'huid'
        xa_, xf_ = (x_aft, x_fwd) if binnenkant else (x_aft_b, x_fwd_b)

        def pt(X, z):
            sl = (round(X, 4), round(z, 4))
            if sl not in cache:
                cache[sl] = len(mb.v)
                mb.v.append(tuple(huidpunt(X, z, dik)) if binnenkant else (X, buiten_w(X, z), z))
            return cache[sl]
        # afgewikkelde hoogte langs het grootspant, voor de lichtkaart
        gz = np.linspace(0, 6, 241)
        gy = np.array([spant(z) for z in gz])
        gl = np.concatenate([[0], np.cumsum(np.hypot(np.diff(gz), np.diff(gy)))])
        kid = mb.kaart(24., float(np.interp(5.7, gz, gl)), gew)
        st = lambda X, z: (X + 13., float(np.interp(z, gz, gl)))
        for r, (z0, z1) in enumerate(zip(rijen, rijen[1:])):
            zm = (z0 + z1) / 2
            xa, xf = xa_(zm), xf_(zm)
            naden = [xa]
            while naden[-1] < xf:
                naden.append(naden[-1] + R.uniform(2.2, 4.6) * (1 if len(naden) > 1 else R.uniform(.3, 1)))
            if not binnenkant:                # naden op vaste spanten, dan sluiten de gangen overal op elkaar aan
                naden = [xa] + sorted({xa + (xf - xa) * round((x - xa) / (xf - xa) * ns) / ns for x in naden[1:-1]}) + [xf + 1]
            merk = [('u', i / ns) for i in range(ns + 1)] + ([('x', x) for x in naden[1:-1]] if binnenkant else [])
            merk += [('x', x) for a, b, _ in BOORD[1:] for x in (a,) if z1 > 3.2]
            gaten = [p for p in POORTEN if p[2] < z1 and p[3] > z0]
            merk += [('x', x) for p in gaten for x in p[:2]]
            merk += [('d', d_) for d_ in (.045, .10, .18, .28)]        # vlak achter de voorsteven buigt de huid scherp om
            X = lambda m, z: (xa_(z) + m[1] * (xf_(z) - xa_(z))) if m[0] == 'u' else xf_(z) - m[1] if m[0] == 'd' else min(max(m[1], xa_(z)), xf_(z))
            merk.sort(key=lambda m: X(m, zm))
            plank = {}
            for m0, m1 in zip(merk, merk[1:]):
                a, b = X(m0, zm), X(m1, zm)
                if b - a < 1e-4:
                    continue
                mid = (a + b) / 2
                if hout == 'huid' and zm < 4.2 and mid > xf - .045:       # hier zit de voorsteven zelf
                    continue
                j = sum(mid > n for n in naden)
                if j not in plank:
                    # onder het opperdek is het hout in het museum donker: daar komt geen licht
                    d = 1 - .76 * (1 - smooth01(2.75, 3., zm)) * (1 - smooth01(6.2, 7.6, mid) * smooth01(1.55, 1.75, zm))
                    # onder de britsen achterin en in de punt van het ruim is het bijna zwart
                    d *= 1 - .55 * (1 - smooth01(2.75, 3., zm)) * smooth01(-7.6, -8.6, mid)
                    d *= 1 - .84 * (1 - smooth01(1.55, 1.75, zm)) * smooth01(5.7, 6.4, mid)
                    if mid > X_STAP:
                        d *= 1 - .42 * smooth01(4.4, 4.7, zm)
                    # in de kuil zijn de gangen lichter en geler
                    g = smooth01(2.9, 3.1, zm) * smooth01(-2.9, -1.5, mid) * smooth01(3.4, 1.6, mid)
                    basis = (d * (1 + .05 * g), d * (1 + .14 * g), d * (1 + .28 * g)) if hout == 'huid' else (1.02, .98, .92)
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
                    zacht = .115 if binnenkant and zm > 3.3 and mid < -9.2 and (r % 3 or zm > 4.4) else 0.
                    uv = [n_(x, zacht + (1 - 2 * zacht) * (1 - (z - z0) / (z1 - z0))) for x, z in hoek]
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
        if binnenkant:
            binnen_mb = mb
    # vlakke bodem en platte spiegel van de buitenhuid, gangen van boord naar boord
    zb = buiten[0]
    k = mb.kaart(17.5, 3.4, .3)
    for i in range(ns):
        x0, x1 = [x_aft_b(zb) + (x_fwd_b(zb) - x_aft_b(zb)) * j / ns for j in (i, i + 1)]
        n = 9
        for r in range(n):
            q = [(x, buiten_w(x, zb) * t, zb) for x, t in ((x0, r / n), (x0, (r + 1) / n), (x1, (r + 1) / n), (x1, r / n))]
            n_ = BODEM.setdefault(r, mb.nerf('ceder'))
            mb.los(q, [n_(p[0], .06 + .88 * t) for p, t in zip(q, (0, 1, 1, 0))], 'Hout_Planken', (.94, .88, .82), (k, [(p[0] + 9., p[1]) for p in q]), (0, 0, -1))
    k = mb.kaart(1.95, 3.0, .4)
    zs = buiten[:1] + [z for z in buiten[1:] if z < 2.9]
    for z0, z1 in zip(zs, zs[1:]):
        n_ = mb.nerf('ceder')
        kl_ = tint(.10, (1.0, .95, .90))
        q = [(x_aft_b(z0), 0., z0), (x_aft_b(z0), buiten_w(x_aft_b(z0), z0), z0), (x_aft_b(z1), buiten_w(x_aft_b(z1), z1), z1), (x_aft_b(z1), 0., z1)]
        mb.los(q, [n_(p[1] * 1.3, 1 - t) for p, t in zip(q, (0, 0, 1, 1))], 'Hout_Planken', kl_, (k, [(p[1], p[2]) for p in q]), (-1, 0, 0))
    mb.build('Romp_Buitenhuid', C_ROMP)
    mb = binnen_mb
    # de achterkant dicht: van de snede tot de huid, en de huid door tot tegen de teruggelegde spiegel
    zs = [.92 + .12 * i for i in range(40)]
    for z0, z1 in zip(zs, zs[1:]):
        zt = min(z1, 5.42)
        if zt <= z0:
            break
        k = mb.kaart(1.95, .13)
        n_ = mb.nerf('ceder')
        kl_ = tint(.05, (.30, .28, .26) if z0 > 1.9 else (.16, .14, .13))
        yv = .05 if 1.8 < z0 < 2.85 else .28
        q = [(x_aft(z0) + .02, yv, z0), (x_aft(z0) + .02, max(spiegel(z0), .3) + .08, z0), (x_aft(zt) + .02, max(spiegel(zt), .3) + .08, zt), (x_aft(zt) + .02, yv, zt)]
        if z0 < 3.45:
            mb.los(q, [n_(p[1], (p[2] - z0) / .12) for p in q], 'Hout_Planken', kl_, (k, [(p[1], p[2] - z0) for p in q]), (1, 0, 0))
        if 2.9 < z0 < 3.45:
            q = [(x_aft(z0) - .20, spiegel(z0) + .012, z0), (x_aft(z0) + .03, spiegel(z0) + .012, z0), (x_aft(zt) + .03, spiegel(zt) + .012, zt), (x_aft(zt) - .20, spiegel(zt) + .012, zt)]
            n_ = mb.nerf('huid')
            mb.los(q, [n_(p[0], 1 - (p[2] - z0) / .12) for p in q], 'Hout_Planken', (.16, .15, .17), (mb.kaart(.3, .13), [(p[0] - q[3][0] + .02, p[2] - z0) for p in q]), (0, -1, 0))
        if z0 >= 3.45:
            q = [(x_aft(z) + dx_, half_w(x_aft(z), z) + .017, z) for z, dx_ in ((z0, -.15), (z0, .004), (zt, .004), (zt, -.15))]
            n_ = mb.nerf('huid')
            mb.los(q, [n_(p[0], 1 - (p[2] - z0) / .12) for p in q], 'Hout_Planken', (.40, .36, .34), (mb.kaart(.2, .13), [(p[0] - q[3][0] + .02, p[2] - z0) for p in q]), (0, -1, 0))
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
        # klein verschil in licht tussen de foto en de lampen hier
        fk = {'voet': 1.27, 'zaathout': .78, 'buitensteven': 1.1, 'knie': 1.05}.get(naam, 1.)
        if naam in ('buitensteven', 'knie'):
            y0 = .006                         # één vlak: op de foto is de naad ertussen niet te zien
        mb.plaat(poly, y0, y1, hout, .006 if dun else .010 if naam in ('zaathout', 'kiel', 'voet') else .0012 if naam in ('buitensteven', 'knie') else .004, zij_foto=.17 if naam == 'binnensteven' else 0.,
                 rug=lambda x, z: .06 if x > F.X(7180) and z > F.Z(1262) else 0., fotokl=(fk, fk, fk))
    mb.build('Romp_Kiel_en_Stevens', C_ROMP)

    mb = MB()
    for naam in ('roer', 'spiegelplank', 'spiegellas', 'spiegelkop', 'roersteven', 'opvulhout_licht', 'opvulhout_donker'):
        y0, y1, hout, poly = F.PLATEN[naam]
        mb.plaat(poly, y0, y1, hout, .016 if naam == 'roer' else .010, fotokl=(1.15, 1.15, 1.12) if naam == 'roer' else (1, 1, 1),
                 kl={'spiegelplank': (.25, .22, .25)}.get(naam),
                 zij_foto={'spiegellas': .30}.get(naam, 0.), wijk=(lambda x, z: .17 if x > F.X(845) and 1.90 < z < 2.85 else 0.) if naam == 'roersteven' else None)
    # donkere vulling achter de naad tussen roer en achtersteven
    mb.plaat([(622, 1446), (650, 1450), (700, 1552), (716, 1570), (735, 1612), (760, 1618), (780, 1618), (806, 1720), (850, 1820), (905, 1915),
              (1010, 2030), (1070, 2270), (1060, 2380), (1078, 2522), (1050, 2510), (1000, 2360), (940, 2215), (860, 2010), (790, 1840), (735, 1700),
              (660, 1520)], .03, .28, 'noten', .004, foto=False, kl=(.35, .30, .28))
    # De gezaagde ronding op het opvulhout: licht kops hout naar voren.
    poly = F.LAT_BOVEN + F.LAT_ONDER[::-1]
    mb.plaat(poly, -.004, .30, 'ceder', .005, kl=(1.0, .86, .80))
    # De spiegel loopt achter het voorste raam door tot de verre hoek, iets teruggelegd.
    for naam, kl in (('spiegelplank', (.80, .70, .66)), ('spiegellas', (.72, .62, .58)), ('spiegelkop', (.80, .70, .66))):
        poly = F.PLATEN[naam][3]
        q = sorted(poly, key=lambda p: p[1])
        rug = [p for p in poly]
        # zet de binnenrand .12 naar achteren
        gem = lambda v: (F.U(x_aft(F.Z(v))))
        r = [((u - 38) if u > gem(v) - 60 else u, v) for u, v in rug]
        mb.plaat(r, .33, 1.86, 'ceder', .004, foto=False, kl=kl, recht=True)
    mb.build('Achtersteven_Snijwerk', C_ROMP)

    # Binnenkant van de spiegel, zoals je hem op de foto ziet: ceder tegen de snede, dan een grauwere plank en een lichte tegen de
    # boord. Bovenaan ligt over het midden een licht paneel. De randen zijn lijnen (u, v) uit de foto.
    mb = MB(1.2)
    def op_wand(u, v):
        a, b = 0., 2.3
        for _ in range(30):
            y = (a + b) / 2
            p = F.plek(u, v, y)
            if p[0] > x_aft(p[2]) - .085:
                a = y
            else:
                b = y
        return Vector(F.plek(u, v, a))
    lyn = lambda *p: lijn([(v, u) for u, v in p])
    L0 = lambda v: F.U(x_aft(F.Z(v))) + 6
    L1 = lyn((577, 880), (585, 920), (625, 1030), (655, 1105), (665, 1180), (725, 1330), (749, 1400))
    L2 = lyn((648, 880), (670, 940), (735, 1115), (790, 1250), (825, 1345), (845, 1400))
    L3 = lyn((694, 880), (718, 940), (818, 1180), (878, 1330), (908, 1400))     # iets voorbij de hoek: het laatste stuk zit achter de boord
    SL = lyn((440, 880), (540, 975), (655, 1103), (690, 1140), (745, 1200), (790, 1250), (842, 1305), (890, 1356), (940, 1400))   # rand van de schaduw
    k = mb.kaart(2.1, 2.2)
    for l_, r_, va, vb, kl, hout in ((L0, L1, 880, 1400, (.143, .115, .124), 'ceder'), (L1, L2, 880, 1115, (1.05, .80, .68), 'ceder'),
                                     (L2, L3, 880, 1115, (.66, .42, .27), 'ceder'),
                                     (lambda v: max(L1(v), SL(v)), L3, 1115, 1400, (.476, .38, .306), 'ceder'),
                                     (L1, lambda v: min(L2(v), SL(v)), 1115, 1400, (.165, .140, .205), 'ceder'),
                                     (L2, lambda v: min(L3(v), SL(v)), 1240, 1400, (.38, .37, .31), 'ceder')):
        n_ = mb.nerf(hout)
        m = max(1, round((vb - va) / 14))
        for i in range(m):
            v0, v1 = va + (vb - va) * i / m, va + (vb - va) * (i + 1) / m
            h = [(l_(v0), v0), (r_(v0), v0), (r_(v1), v1), (l_(v1), v1)]
            if h[1][0] - h[0][0] < .5 and h[2][0] - h[3][0] < .5:
                continue
            h[0], h[3] = (min(h[0][0], h[1][0] - .2), v0), (min(h[3][0], h[2][0] - .2), v1)
            q = [op_wand(*p) for p in h]
            mb.los(q, [n_(p.z, min(max(p.y / .72 % 1., .02), .98) if r_ is not L1 else p.y / 1.12) for p in q], 'Hout_Planken', kl,
                   (k, [(p.y, p.z - 3.3) for p in q]), (1, -.2, 0))
    mb.build('Kajuit_Spiegel', C_ROMP)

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
               [n_(xa, .9), n_(xb, .9), n_(xb, .1), n_(xa, .1)], 'Hout_Planken', (.66, .50, .42),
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


def dek(naam, zf, xa, xb, gaten=(), y0=.19, plank=.19, dik=.05, schuin=0., hel=0., kl=(1, 1, 1), hout='dek', onder=True, y_max=9.,
        coll=None, mi='Hout_Dek', rand=()):
    """Dek van losse delen langs X. xa schuift met schuin*y mee, naar achteren zakt het hel*y. rand: stukken voorrand uit de foto."""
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
                pts = [(x, y, zf(x) - hel * (y - y0)) for x, y in hoek]
                s_ = [(x - xa + .25, y) for x, y in hoek]
                d_ = lambda y: (y - ya) / plank
                mb.los(pts, [n_(x, d_(y)) for x, y in hoek], mi, k_, (kt, s_), (0, 0, 1))
                if onder:
                    mb.los([(x, y, z - dik) for x, y, z in pts], [n2(x, d_(y)) for x, y in hoek], 'Hout_Planken', k2, (ko, s_), (0, 0, -1))
    return mb.build(naam, coll or C_ROMP)


G_LADDER = (F.X(1968), F.X(2288), -.1, .70)
G_LUIK = (F.X(4072), F.X(4698), -.1, .87)
G_KLEIN = (F.X(5255), F.X(5577), -.1, .47)
G_ACHTER = (F.X(1962), F.X(2287), -.1, .70)
G_TUSSEN = (F.X(1959), F.X(2288), -.1, .55)
G_RUIM = (F.X(3962), F.X(4677), -.1, .56)


def bouw_dekken():
    dek('Dek_Ruim_Vloer', lambda x: Z_RUIM - .012, F.X(2300), F.X(6150), y0=.0, kl=(1.02, 1.0, .95), onder=False)
    dek('Dek_Tussendek', Z_TUSSEN, F.X(870), F.X(6815), (G_TUSSEN, G_RUIM), rand=F.DEKRANDEN['tussendek'], kl=(.70, .58, .60))
    dek('Dek_Opperdek', Z_OPPER, F.X(712), F.X(6975), (G_LADDER, G_LUIK, G_KLEIN), rand=F.DEKRANDEN['opperdek'], kl=(.88, .82, .82))
    dek('Dek_Achterdek', Z_ACHTER, F.X(434), F.X(3140), (G_ACHTER,), rand=F.DEKRANDEN['achterdek'],
        hel=KIM, kl=(.88, .80, .80))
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
                mb.balk((xm, .16, zm), (xm, w, zm - (KIM * (w - .16) if dekn == 'achterdek' else 0)), x1 - x0 - .004, z1 - z0 - .004, 'grenen', (0, 0, 1), .006, koppen=(0, 0),
                        gewicht=.45, kl=tint(.05, (.97, .93, .88)))
    # doorlopende ligger achter de koppen van het opperdek
    # Bij de matrozen (te lang voor dit dek) springt hij achter hun hoofd langs: gezien vanaf de foto blijft het een rechte band.
    for u0, u1, y in ((770, 1462, .24), (1452, 1574, 1.50), (1564, 1960, .24), (1956, 3176, .74), (3168, 4060, .70), (4706, 5590, .62),
                      (5580, 6900, .58)):
        n = max(1, round((u1 - u0) / 500))
        for i in range(n):
            ua, ub = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
            va, vb = [F.V(Z_OPPER(F.X(u)) - .135) for u in (ua, ub)]
            a, b = F.plek(ua, va, y + .03), F.plek(ub, vb, y + .03)
            mb.balk(a, b, .05, .165 * (1 + y / F.AFSTAND), 'ceder', (0, 0, 1), .004, koppen=(0, 0), kl=(.52, .44, .40))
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
    zo, za = Z_OPPER, lambda x, y=0.: achter(x, y) - .05
    # kajuit met het waarschuwingsbord: voorpaneel, schuin paneel en zijwand
    y0 = .56
    lb, rb, ro, lo = hoek(985, 940, y0), hoek(1457, 962, y0), hoek(1491, 1528.6, y0), hoek(1022, 1528.6, y0)
    lb.z, rb.z = za(lb.x, lb.y), za(rb.x, rb.y)
    lo.z, ro.z = zo(lo.x), zo(ro.x)
    mb.bord((lb, rb, ro, lo), .045, 'paneel', rijen=3, kl=(.60, .62, .66))
    s0, s1 = hoek(1589, 1020, 1.22), hoek(1617.6, 1509.6, 1.22)
    s0.z, s1.z = za(s0.x, s0.y), zo(s1.x)
    mb.bord((rb, s0, s1, ro), .045, 'paneel', rijen=1, kl=(1.16, 1.02, 1.04))
    e0, e1 = Vector((s0.x + .02, 2.32, za(s0.x, 2.32))), Vector((s1.x + .02, 2.32, zo(s1.x)))
    mb.bord((s0, e0, e1, s1), .045, 'paneel', naar=(1, -.2, 0), rijen=1, kl=(1.0, .98, .95))
    mb.build('Kajuit_Bord', C_INT)
    mb = MB()
    # wand met de paneeldeur
    y = F.diepte(-6.6, 1510, zo(-6.6))
    lb, rb, ro, lo = hoek(1762, 1005, y), hoek(2433, 1023, y), hoek(2409, 1511, y), hoek(1757, 1508, y)
    for p in (lb, rb):
        p.z = za(p.x, p.y)
    for p in (lo, ro):
        p.z = zo(p.x)
    mb.bord((lb, rb, ro, lo), .045, 'paneel', rijen=3, kl=(1.26, 1.24, 1.38))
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
        mb.bord((P(u0, 1240, .02), P(u1, 1240, .02), P(u1 - 2, 1301, .02), P(u0 - 2, 1301, .02)), .01, 'paneel', kl=(.34, .32, .38), rug=False, fase=.008)
    mb.bord((P(2018, 1326, .02), P(2139, 1326, .02), P(2132, 1490, .02), P(2011, 1490, .02)), .01, 'dek', kl=(.62, .54, .57), rug=False, fase=.008, rijen=4, staand=True)
    p = P(2023, 1492, .034)
    mb.draai(p, p + Vector((0, -.03, 0)), [(0, .008), (.4, .008), (.5, .016), (1, .012)], 10, 'IJzer', (.42, .38, .34))

    # bank bij de achtersteven: L-vormige kist met een open, donkere kop
    zt, zb = F.Z(1395), zo(F.X(777)) - .0
    xa, xb = F.X(777), F.X(645)
    dik = .05
    kl = (1.02, .99, .94)
    mb.bord((Vector((F.X(641), 0, zt + .025)), Vector((F.X(773), 0, zt + .025)), Vector((F.X(773), 1.64, zt + .025)), Vector((F.X(641) - .02, 1.64, zt + .025))),
            .025, 'dek', kl=(.50, .42, .44), naar=(0, 0, 1), rijen=2)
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
        mb.bord(q, d, hout, naar=(-1, 0, 0), rijen=rijen, kl=tuple(a * b for a, b in zip(kl, (.54, .56, .53))), rand_kl=kl, fase=.007)
    schot(x0, x1, x0b, x1b, z1, z0, w, 'paneel', (1.0, .97, .92), ztv=z1 - KIM * w, rijen=3)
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
        mb.bord((q[1], q[2], q[3], q[0]), .06, 'ceder' if i else 'dek', naar=(-1, 0, 0), kl=tint(.05, (1.50, 1.52, 1.46)), rand_kl=(.54, .58, .55), fase=.003)
    x0_, x1_ = F.X(3126), F.X(3184)
    mb.bord((Vector((x0_, .16, achter(x0_, .16) - .004)), Vector((x1_, .16, achter(x1_, .16) - .004)), Vector((x1_, w - .04, achter(x1_, w) - .004)),
             Vector((x0_, w - .04, achter(x0_, w) - .004))), .045, 'dek', naar=(0, 0, 1), rijen=1, kl=(.9, .88, .86))
    # deur met ruitjes in dat schot, gezien op de kant
    xd = lambda z: xb0 + (xt0 - xb0) * (z - zb) / (zt - zb) - .004
    def dlat(ya, yb, za_, zb_, dk, hout, kl):
        q = [Vector((xd(zb_) - dk, ya, zb_)), Vector((xd(zb_) - dk, yb, zb_)), Vector((xd(za_) - dk, yb, za_)), Vector((xd(za_) - dk, ya, za_))]
        mb.bord(q, dk, hout, naar=(-1, 0, 0), kl=kl, fase=.004, rug=False)
    ya, yb = 1.62, 2.32
    dlat(ya, yb, zb + .06, 4.62, .006, 'grenen', (.22, .20, .20))
    for a, b in ((ya, ya + .07), (yb - .07, yb), ((ya + yb) / 2 - .03, (ya + yb) / 2 + .03)):
        dlat(a, b, (zb + .06) if a != (ya + yb) / 2 - .03 else 3.95, 4.62, .014, 'grenen', (.28, .24, .24))
    for z in (zb + .06, 3.88, 4.23, 4.55):
        dlat(ya, yb, z, z + .07, .014, 'grenen', (.28, .24, .24))
    for a in (ya + .08, (ya + yb) / 2 + .035):
        for z in (3.97, 4.32):
            dlat(a, a + .23, z, z + .22, .009, 'paneel', (.40, .36, .36))
    dlat(ya + .09, yb - .09, zb + .15, 3.86, .009, 'paneel', (.40, .36, .36))
    # grijze koker achter het dwarsschot, zoals op het museummodel
    c = F.plek(2764, 1441, 2.12)
    mb.draai((c[0], 2.12, zo(c[0])), (c[0], 2.12, za(c[0], 2.12) + .02), [(0, .49), (1, .49)], 40, 'Effen', (.069, .058, .040))

    # schot onder de bak, schuin naar achteren, met zware bovenregel
    x0, x1 = F.X(5595), F.X(5618)
    zt, zb = F.Z(1190), zo(x0)
    w = 3.2
    dx = -.045 * w
    t0, t1 = F.X(5628), F.X(5642)
    q = [Vector((t0 - .03, 0, zt)), Vector((t0 - .03 + dx, w, zt)), Vector((x0 + dx, w, zb)), Vector((x0, 0, zb))]
    mb.bord(q, .075, 'paneel', naar=(-1, 0, 0), rijen=2, kl=(.93, .92, .90))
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
    diep = [.12, 1.5, .115, .85, .85, .85, .6, .115, .115]
    for (ulb, urb, ulo, uro, vb, vo, hout), dp in zip(F.STIJLEN, diep):
        d = lambda u, v: Vector((F.X(u), 0, F.Z(v)))
        m0 = (d(ulo, vo) + d(uro, vo)) / 2
        m1 = (d(ulb, vb) + d(urb, vb)) / 2
        br = (F.X(urb) - F.X(ulb) + F.X(uro) - F.X(ulo)) / 2
        a = Vector((0, dp / 2 + .003, 0))
        mb.balk(m0 + a, m1 + a, dp, br, hout, (1, 0, 0), .009, foto=True, koppen=(0, 0), kl=tint(.03, (1.03, 1.02, .99)) if hout != 'noten' else (1, 1, 1))
    # stijlen onder de brits achter in het tussendek
    for u in (1464, 1686, 1905, 2230, 2486, 3976, 4854, 5437, 5776):
        x, _, z = F.plek(u, 1700, 1.98)
        if half_w(x, 2.4) > 2.2:
            mb.blok(x - .04, x + .04, 1.93, 2.0, Z_TUSSEN(x), Z_OPPER(x) - .05, 'grenen', 'z', koppen=(0, 0), fase=.006)
    mb.build('Staanders', C_INT)

    # brits langs de verre wand van het tussendek en de korte britsen in de uiteinden
    zp = Z_PLATFORM
    dek('Tussendek_Platform_Boven', zp, F.X(1100), F.X(6500), y0=1.93, plank=.21, coll=C_INT, kl=(.98, .95, .9))
    mb = MB()
    for i in range(12):
        a, b = -9. + i * 1.33, -9. + (i + 1) * 1.33
        if half_w(b, 2.2) > 2.2 and half_w(a, 2.2) > 2.2:
            mb.balk((a, 1.915, zp(a) - .032), (b, 1.915, zp(b) - .032), .03, .06, 'dek', (0, 0, 1), .005, koppen=(0, 0))
    for (boven, onder), y1 in ((F.BRITS_ACHTER, .78), (F.BRITS_BOEG, .55)):
        mb.plaat(list(boven) + list(onder)[::-1], .0, y1, 'dek', .009, mi='Hout_Dek', kl=(.62, .58, .62))
    # achter het hout van de spiegel loopt de bovenste brits nog door
    mb.plaat([(780, 1754), (890, 1758.5), (890, 1777), (780, 1773)], .03, .78, 'dek', .004, foto=False, mi='Hout_Dek', kl=(.62, .58, .62))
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
        mb.balk(p + Vector((0, y0 + .012, 0)), p + Vector((0, y1 - .012, 0)), .098, .022, 'grenen', (0, 0, 1), .004, kl=tint(.03, kl))


def rooster(mb, x0, x1, y0, y1, zf, nx, ny, rand=.05, hoog=.045, kl=(1.02, .99, .94)):
    """Houten rooster: raamwerk met platte gekruiste latjes boven een donkere bodem. Het oogpunt ligt zo laag dat je
    door een echt gat alleen de binnenkant van de latjes zou zien; in het museum zijn de gaten bijna zwart.
    De bodem werpt geen schaduw: het licht valt er doorheen, zoals bij een open rooster."""
    z = lambda x: zf(x) + hoog / 2
    for y, w in ((y0 + rand / 2, rand), (y1 - rand / 2, rand)):
        mb.balk((x0, y, z(x0)), (x1, y, z(x1)), w, hoog, 'grenen' if y < .2 else 'dek', (0, 0, 1), .007, kl=tint(.02, kl))
    for x in (x0 + rand / 2, x1 - rand / 2):
        mb.balk((x, y0 + rand, z(x)), (x, y1 - rand, z(x)), rand, hoog, 'dek', (0, 0, 1), .005, koppen=(0, 0), kl=tint(.02, kl))
    a, b, c, d = x0 + rand, x1 - rand, y0 + rand, y1 - rand
    lx, ly = (b - a) / nx, (d - c) / ny
    top = lambda x: zf(x) + hoog - .006
    for i in range(nx + 1):
        x = a + lx * i
        mb.balk((x, c, top(x)), (x, d, top(x)), lx * .46, .007, 'dek', (0, 0, 1), .002, koppen=(0, 0), kl=tint(.03, kl), gewicht=.8)
    for i in range(ny + 1):
        y = c + ly * i
        mb.balk((a, y, top(a) + .0005), (b, y, top(b) + .0005), ly * .42, .007, 'dek', (0, 0, 1), .002, koppen=(0, 0), kl=tint(.03, kl), gewicht=.8)
    q = [(a, c, top(a) - .0065), (b, c, top(b) - .0065), (b, d, top(b) - .0065), (a, d, top(a) - .0065)]
    ROOSTER_BODEM.append(q)
    # De latten van het echte rooster zijn dikker dan je van boven ziet: daardoor laat het maar kleine vlekjes licht door.
    for x, w in [(a + lx * i, lx * .23) for i in range(nx + 1)]:
        for s in (-w, w):
            ROOSTER_SCHADUW.append([(x + s, c, top(x)), (x + s, d, top(x)), (x + s, d, top(x) - .040), (x + s, c, top(x) - .040)])
    for y, w in [(c + ly * i, ly * .21) for i in range(ny + 1)]:
        for s in (-w, w):
            ROOSTER_SCHADUW.append([(a, y + s, top(a)), (b, y + s, top(b)), (b, y + s, top(b) - .040), (a, y + s, top(a) - .040)])


ROOSTER_BODEM, ROOSTER_SCHADUW = [], []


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
    rooster(mb, X_(1958), X_(2289), .047, .70, lambda x: Z_ACHTER(x) - .006, 15, 7, .045, .045, (.42, .33, .30))
    mb.plaat([(1956, 964), (1957, 957), (1961, 953), (1968, 951), (1982, 951), (2120, 960), (2268, 969), (2280, 971), (2287, 975), (2291, 981),
              (2290, 981), (2200, 977), (2080, 970), (1975, 963)], .0, .047, 'grenen', .005, foto=False, kl=(1.0, .97, .92))
    for u0, u1, v0, v1 in ((1956, 1966, 963, 978), (2281, 2291, 980, 997)):
        mb.blok(X_(u0), X_(u1), .012, .70, Z_(v1), Z_(v0), 'ceder', 'y', kl=(.36, .30, .32), koppen=(1, 0))
    # het luik in het achterdek is van voren open: donkere onderkant van het rooster, achterrand en een regel ervoor
    a, b, zd = X_(1966), X_(2281), lambda x: Z_ACHTER(x) + .016
    k = mb.kaart(b - a, .70, .5)
    n_ = mb.nerf('ceder')
    mb.los([(a, .047, zd(a)), (b, .047, zd(b)), (b, .70, zd(b)), (a, .70, zd(a))], [n_(a, .1), n_(b, .1), n_(b, .9), n_(a, .9)], 'Hout_Planken', (.30, .20, .17),
           (k, [(0, 0), (b - a, 0), (b - a, .653), (0, .653)]), (0, 0, -1))
    for i in range(14):
        x = a + (b - a) * (i + .5) / 14
        mb.balk((x, .06, zd(x) - .012), (x, .69, zd(x) - .012), .026, .022, 'ceder', (0, 0, 1), .003, koppen=(1, 0), kl=(.44, .32, .28), gewicht=.6)
    p, q = F.plek(1966, 984, .68), F.plek(2281, 1002, .68)
    mb.balk(p, q, .03, .15, 'ceder', (0, 0, 1), .004, koppen=(0, 0), kl=(.25, .17, .15), gewicht=.6)
    p, q = F.plek(2003, 996, .60), F.plek(2272, 1011, .60)
    mb.balk(p, q, .03, .026, 'ceder', (0, 0, 1), .004, koppen=(0, 0), kl=(.62, .46, .40), gewicht=.8)
    mb.build('Luik_Rooster', C_INT)
    mb = MB(.3)
    for q in ROOSTER_BODEM:
        for op in (1, -1):
            r = q if op > 0 else [(x, y, z - .004) for x, y, z in q]
            mb.los(r, [(0, 0)] * 4, 'Effen', (.012, .007, .004), (mb.kaart(.3, .3), [(0, 0), (.3, 0), (.3, .3), (0, .3)]), (0, 0, op))
    mb.build('Luik_Rooster_Bodem', C_INT).visible_shadow = False
    # alleen voor de schaduw, gaat niet mee in het bestand
    me = bpy.data.meshes.new('Schaduw_Roosters')
    me.from_pydata([p for q in ROOSTER_SCHADUW for p in q], [], [tuple(range(4 * i, 4 * i + 4)) for i in range(len(ROOSTER_SCHADUW))])
    ob = bpy.data.objects.new('Schaduw_Roosters', me)
    C_LICHT.objects.link(ob)
    ob.visible_camera = ob.visible_glossy = ob.visible_diffuse = ob.visible_transmission = False


# ------------------------------------------------------------------ poorten in de boord
def bouw_poorten():
    """Geschutpoorten en kleine vensters. In een venster loopt de onderkant als een schuine plank naar buiten op."""
    mb = MB()
    for i, (x0, x1, z0, z1) in enumerate(POORTEN):
        groot = i < 3
        d = .024 if groot else .030
        diep = .17
        y0 = min(half_w(x, z) for x in (x0, x1) for z in (z0, z1)) - (.02 if groot else .016)
        kl = (.32, .235, .21) if groot else (.25, .18, .165)
        for xa, xb, za, zb, langs in ((x0 - d, x0, z0 - d, z1 + d, 'z'), (x1, x1 + d, z0 - d, z1 + d, 'z'),
                                      (x0, x1, z1, z1 + d, 'x'), (x0, x1, z0 - d, z0, 'x')):
            if langs == 'x':
                mb.balk((xa, y0 + diep / 2, (za + zb) / 2), (xb, y0 + diep / 2, (za + zb) / 2), diep, zb - za, 'ceder', (0, 0, 1), .004,
                        kl=tint(.08, kl), koppen=(0, 0))
            else:
                mb.balk(((xa + xb) / 2, y0 + diep / 2, za), ((xa + xb) / 2, y0 + diep / 2, zb), diep, xb - xa, 'ceder', (1, 0, 0), .004,
                        kl=tint(.08, kl), koppen=(0, 0))
        if not groot:
            # schuine onderkant, een donkere kier onder het glas en een dichte onderhelft
            y1, h, in_ = y0 + diep + .03, .34 * (z1 - z0), .24 * (x1 - x0)
            k = mb.kaart(x1 - x0, .25)
            st = lambda q: [(p[0] - x0, p[1] - y0) for p in q]
            n_ = mb.nerf('ceder')
            q = [(x0, y0 + .004, z0), (x1, y0 + .004, z0), (x1 - in_, y1, z0 + h), (x0, y1, z0 + h)]
            mb.los(q, [n_(p[0], (p[1] - y0) / .25) for p in q], 'Hout_Planken', (.40, .36, .40), (k, st(q)), (0, -1, 1))
            q = [(x1, y0 + .004, z0), (x1, y1, z0 + h), (x1 - in_, y1, z0 + h)]
            mb.los(q, [n_(p[0], (p[1] - y0) / .25) for p in q], 'Hout_Planken', (.12, .10, .10), (k, st(q)), (0, -1, 1))
            for ya, zt, kl_, naar in ((y1, z0 + h + .016, (.05, .04, .04), (0, -1, 0)), (y1 + .012, z0 + h + .016, (.8, .7, .62), (0, 1, 0))):
                q = [(x0 - d, ya, z0 - d), (x1 + d, ya, z0 - d), (x1 + d, ya, zt), (x0 - d, ya, zt)]
                mb.los(q, [n_(p[0], (p[2] - z0) / .2) for p in q], 'Hout_Planken', kl_, (mb.kaart(x1 - x0 + 2 * d, .2), [(p[0] - x0 + d, p[2] - z0 + d) for p in q]), naar)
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


def vat(mb, p0, p1, buik, kop, tegel, seg=28, kl=(1, 1, 1), fijn=True, gewicht=None, dop=False, diep=.022, wand=.024, kopkl=None):
    """Vat met gebogen duigen, gebroken randen en verdiepte koppen."""
    prof = []
    n = 11 if fijn else 5
    e = .012 / (Vector(p1) - Vector(p0)).length
    dp = diep / (Vector(p1) - Vector(p0)).length
    prof.append((dp, kop - wand - .002))
    prof.append((0, kop - wand))
    prof.append((0, kop - .008))
    for i in range(n + 1):
        t = e + (1 - 2 * e) * i / n
        prof.append((t, kop + (buik - kop) * (1 - abs(2 * t - 1) ** 2)))
    prof += [(1, kop - .008), (1, kop - wand), (1 - dp, kop - wand - .002)]
    if not fijn:
        prof = [(0, kop - .012)] + prof[3:-3] + [(1, kop - .012)]
    f = uv_vat(tegel)
    mb.draai(p0, p1, prof, seg, 'Vat_Gelakt', kl, oog=True, uvf= lambda l, h, t: f(l, h, min(max(t, .004), .996)),
             kop=('Vat_Gelakt', uv_kop, kopkl or tuple(1.15 * c for c in (kl(0, 0) if callable(kl) else kl))), gewicht=gewicht)
    if dop:
        d = (Vector(p1) - Vector(p0)).normalized()
        c = Vector(p0) + d * .012
        mb.draai(c, c - d * .010, [(0, .036), (1, .034)], 18, 'Effen', srgb((.74, .64, .47)), dicht=(0, 1))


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
            p0, p1 = Vector(F.plek(u0, v0, .12)), Vector(F.plek(u1, v1, .05))
        sp = (p1 - p0).normalized() * .004
        h = rng.uniform(.78, .88)
        vat(mb, p0 + sp, p1 - sp, rb * k, rk * k, tg, kl=onderkant((h * 1.06, h * rng.uniform(.80, .88), h * rng.uniform(.56, .68))),
            **(dict(diep=.014, wand=.016, kopkl=(.95, .52, .52)) if naam == 'S3' else {}))
        mb.build('Vat_%s' % naam, C_LAD)
    # liggend vat met de kop naar voren
    mb = MB(1.25)
    a, b = Vector(F.plek(1308, 2121, .06)), Vector(F.plek(1308, 2121, .06))
    b.y = .80
    vat(mb, a, b, .205, .188, 'S5', dop=True, diep=.012, wand=.020)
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
                    kl=tuple(rng.uniform(1.05, 1.25) * c for c in (1, .86, .76)))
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

    def mast(naam, as_, r, rij, kragen, kl=(1, 1, 1), top=0.):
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
            # de bovenkant is niet helemaal haaks afgezaagd
            mb.v[i] = (x + hart(z) - recht(z), y, z + (top * (x - recht(z)) if z > z1 - .06 else 0))
        for v, rr, dk, k_ in kragen:
            z = Z_(v)
            if isinstance(k_, str):           # gedraaid hout: een platte schijf of een ronde wrong
                n_ = mb.nerf('dek')
                R_ = rr / F.SCHAAL
                if k_ == 'schijf':
                    mb.draai((hart(z), 0, z - dk), (hart(z), 0, z + dk), [(0, r), (0, R_ - .012), (.16, R_), (.62, R_), (1, R_ - .026), (1, r)], 48,
                             'Hout_Planken', (.80, .72, .74), lambda l, h, t, n_=n_: n_(h * 2.1, .15 + .7 * min(l / .16, 1)), dicht=(0, 0))
                else:
                    mb.ring((hart(z), 0, z), (0, 0, 1), R_ - dk, dk, 48, 12, 'Hout_Planken', (.56, .46, .45), lambda l, h, n_=n_: n_(l, abs(2 * h - 1)))
            else:
                mb.ring((hart(z), 0, z), (0, 0, 1), rr / F.SCHAAL - dk, dk, 48, 10, kl=k_, uvf=lambda l, h: (l * PX * 3., 1 - (898 + 60 * h) / RH))
        mb.build(naam, C_TUIG)
    touw, plat, glad = (.96, .84, .98), 'wrong', 'schijf'
    mast('Mast_Grootmast', [(3438, 2447), (3438, 1500), (3436, 430)], 71 / 315, 512,
         [(1586, 107, .020, glad), (1953, 111, .040, plat), (1990, 110, .021, glad)],
         lambda t, h: meng((.52, .42, .30), (.75, .72, .86), smooth01(.36, .60, t)), top=.13)
    # De fokkemast staat ver opzij van de lens: daardoor lijkt hij in de foto een kwart dikker dan hij is.
    mast('Mast_Fokkemast', [(6126, 2456), (6128, 1550), (6150, 600), (6153, 440)], 53.5 / 315, 640,
         [(1097, 84, .038, touw), (1133, 88, .024, glad), (1560, 86, .042, touw), (1603, 88, .024, glad), (1953, 86, .042, touw),
          (1994, 88, .024, glad)], top=.17)
    mb = MB(1.1)
    pa, pb = Vector((X_(3270), 0, Z_(1977))), Vector((X_(3253), 0, Z_(705)))
    r = 27 / 315
    mb.draai(pa, pb, [(0, r - .008), (.004, r), (.3, r), (.6, r), (.996, r), (1, r - .008)], 24, 'Mast_Gelakt', (.76, .70, .80), uv_mast(640), oog=True)
    mb.build('Mast_Snauwmast', C_TUIG)
    # Boegspriet: loopt van de voet op het dek schuin langs de voorsteven omhoog.
    mb = MB(1.1)
    p0, p1 = Vector((X_(6494), 0, Z_(1518))), Vector((X_(8056), 0, Z_(246)))
    n = 24
    r0, r1 = 57 / 315, 51 / 315
    prof = [(0, r0 - .012), (.003, r0)] + [(i / n, r0 + (r1 - r0) * i / n) for i in range(1, n)]
    prof += [(.988, r1), (.995, r1 * .94), (.999, r1 * .80), (1., r1 * .62)]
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
    # het kopse eind is in twee vlakken gezaagd: een ribbe ertussen, anders vouwt de veelhoek naar binnen
    kop_ = next(i for i, f in enumerate(mb.f) if len(f) > 9)
    j0 = min(mb.f[kop_])
    for j in mb.f[kop_]:
        mb.v[j] = mb.v[j - j0]
    f, uv_, kl_, st_, mi_, sm_ = [getattr(mb, a)[kop_] for a in ('f', 'uv', 'kl', 'st', 'mi', 'sm')]
    plat_ = [abs(mb.v[i][2] - min(mb.v[j][2] for j in f)) < .012 for i in f]
    delen = {True: [], False: []}
    for a in range(len(f)):
        b = (a + 1) % len(f)
        delen[plat_[a]].append((f[a], uv_[a], st_[1][a]))
        if plat_[a] != plat_[b]:
            m = [(p + q) / 2 for p, q in zip(mb.v[f[a]], mb.v[f[b]])]
            mb.v.append(tuple(m))
            nieuw = (len(mb.v) - 1, tuple((p + q) / 2 for p, q in zip(uv_[a], uv_[b])), tuple((p + q) / 2 for p, q in zip(st_[1][a], st_[1][b])))
            delen[True].append(nieuw)
            delen[False].append(nieuw)
    for a in ('f', 'uv', 'kl', 'st', 'mi', 'sm'):
        getattr(mb, a).pop(kop_)
    for d_ in delen.values():
        if len(d_) > 2:
            mb.vlak([x[0] for x in d_], [x[1] for x in d_], 'Mast_Gelakt', kl_, (st_[0], [x[2] for x in d_]), False)
    # de spriet is met de hand geschaafd en loopt een klein beetje krom
    krom = lijn([(X_(u), dv / 315) for u, dv in ((6494, 0), (6620, 1), (6800, 7), (7000, 12), (7200, 16), (7450, 17), (7600, 14), (7700, 10),
                                                 (7800, 4), (7900, -2), (7980, -7), (8070, -10))])
    mb.v = [(x, y, z - krom(x)) for x, y, z in mb.v]
    mb.kl = [k_ if len(f) < 9 or mb.v[f[0]][0] > 9 else (1.0, .66, .55) for f, k_ in zip(mb.f, mb.kl)]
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


# ------------------------------------------------------------------ zakken: opgerold doek
_px = np.empty(F.DETAILS_B * F.DETAILS_H * 4, np.float32)
BEELD['details'].pixels.foreach_get(_px)
_px = _px.reshape(F.DETAILS_H, F.DETAILS_B, 4)


def detail_kleur(naam, u, v):
    """Kleur (lineair) van beeldpunt (u, v) in details.png."""
    s_, t_ = F.uv_detail(naam, u, v)
    c = _px[min(int(t_ * F.DETAILS_H), F.DETAILS_H - 1), min(int(s_ * F.DETAILS_B), F.DETAILS_B - 1)]
    return srgb([float(q) for q in c[:3]])


def helderheid(naam, u, v):
    r = .0
    for du, dv in ((0, 0), (1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5)):
        c = detail_kleur(naam, u + du, v + dv)
        r += (.2126 * c[0] + .7152 * c[1] + .0722 * c[2]) / 5
    return r


def zacht(naam, u, v, r=2.6):
    """Helderheid, uitgesmeerd over een paar draden stof: voor zachte plooien."""
    s = w = 0.
    for i in range(-2, 3):
        for j in range(-2, 3):
            g = math.exp(-(i * i + j * j) / 3.)
            c = detail_kleur(naam, u + i * r, v + j * r)
            s += g * (.2126 * c[0] + .7152 * c[1] + .0722 * c[2])
            w += g
    return s / w


def gelijk(poly, n):
    """Verdeelt een gesloten veelhoek in n punten op gelijke afstand."""
    p = np.array(poly, float)
    p = np.concatenate([p, p[:1]])
    l = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    t = np.linspace(0, l[-1], n, endpoint=False)
    return np.stack([np.interp(t, l, p[:, 0]), np.interp(t, l, p[:, 1])], 1)


def binnen_veelhoek(poly, u, v):
    k = False
    for (a, b), (c, d) in zip(poly, poly[1:] + poly[:1]):
        if (b > v) != (d > v) and u < a + (v - b) * (c - a) / (d - b):
            k = not k
    return k


def uv_doek(l, d):
    return l * PX, 1 - (964 + 120 * (d % 1)) / RH


LINNEN = (.94, .92, .87)


def bouw_zak(naam, z):
    """Opgerold doek. De kop volgt de rand uit de foto; plooien liggen dieper naarmate ze in de foto donkerder zijn."""
    mb = MB(1.3)
    tegel, n = 'zak_' + naam, 72
    rand_ = gelijk(z['kop'], n)
    kop = [tuple(p) for p in rand_]
    m = rand_.mean(0)
    y0, wit = z['y'], .62
    k = (1 + y0 / F.AFSTAND) / F.SCHAAL
    b, h = np.ptp(rand_, axis=0) * k
    kt = mb.kaart(b + .02, h + .02)
    u0, v1 = rand_[:, 0].min(), rand_[:, 1].max()
    st = lambda p: ((p[0] - u0) * k + .01, (v1 - p[1]) * k + .01)
    ringen = []
    for f in (1., .965, .92, .865, .80, .735, .67, .60, .53, .46, .39, .32, .25, .18, .11):
        rij = []
        for p in rand_:
            q = m + (p - m) * f
            g = min(zacht(tegel, *q) / wit, 1.1)
            y = y0 + (.020 if f == 1 else .006 if f > .96 else .055 * (1 - g) * smooth01(1.02, .86, f) * smooth01(.02, .36, f) + .012 * (1 - f))
            rij.append((q, len(mb.v)))
            mb.v.append(F.plek(q[0], q[1], y))
        ringen.append(rij)
    mid = len(mb.v)
    mb.v.append(F.plek(m[0], m[1], y0 + .012))
    uvd = lambda p: F.uv_detail(tegel, p[0], p[1])
    for r0, r1 in zip(ringen, ringen[1:]):
        for i in range(n):
            j = (i + 1) % n
            q = [r0[i], r0[j], r1[j], r1[i]]
            f = [x[1] for x in q]
            mb.vlak(f, [uvd(x[0]) for x in q], 'Doek_Foto', (1, 1, 1), (kt, [st(x[0]) for x in q]), True)
    for i in range(n):
        q = [ringen[-1][i], ringen[-1][(i + 1) % n], (m, mid)]
        mb.vlak([x[1] for x in q], [uvd(x[0]) for x in q], 'Doek_Foto', (1, 1, 1), (kt, [st(x[0]) for x in q]), True)
    # de rol zelf loopt vanaf de kop het ruim in
    weg, lang, krimp = np.array(z['weg'], float), z['lang'], z['krimp']
    zd = sum(map(ord, naam)) * 1.7
    om = float(np.hypot(*(np.roll(rand_, -1, 0) - rand_).T).sum()) * k
    kr = mb.kaart(om, lang + .05)
    vorige, ts = [x[1] for x in ringen[0]], (0, .05, .16, .32, .52, .76, 1.)
    plekken = [[p for p in rand_]]
    alle = [vorige]
    for t in ts[1:]:
        rij, pl = [], []
        for i, p in enumerate(rand_):
            r = (p - m)
            e = r / max(np.hypot(*r), 1e-6)
            q = m + weg * t + r * (1 + (krimp - 1) * t)
            w = Vector((p[0] / 26 + zd, p[1] / 26, t * 3.2 * lang / .5))
            q = q + e * ((9 * ruis.noise(w) - 9 * abs(ruis.noise(w * 2.1))) * smooth01(0, .35, t))
            pl.append(q)
            rij.append(len(mb.v))
            mb.v.append(F.plek(q[0], q[1], y0 + .020 + lang * t))
        alle.append(rij)
        plekken.append(pl)
    for a in range(len(ts) - 1):
        for i in range(n):
            j = (i + 1) % n
            f = [alle[a][j], alle[a][i], alle[a + 1][i], alle[a + 1][j]]
            pl = [plekken[a][j], plekken[a][i], plekken[a + 1][i], plekken[a + 1][j]]
            c = sum(pl) / 4
            s_ = (kr, [(om * (i + 1) / n, ts[a] * lang), (om * i / n, ts[a] * lang), (om * i / n, ts[a + 1] * lang), (om * (i + 1) / n, ts[a + 1] * lang)])
            if not binnen_veelhoek(kop, c[0], c[1]):
                mb.vlak(f, [uvd(x) for x in pl], 'Doek_Foto', (1, 1, 1), s_, True)
            else:
                l = [(om * (i + 1) / n), om * i / n]
                mb.vlak(f, [uv_doek(ts[a] * lang, l[0]), uv_doek(ts[a] * lang, l[1]), uv_doek(ts[a + 1] * lang, l[1]), uv_doek(ts[a + 1] * lang, l[0])],
                        'Touw_Doek', LINNEN, s_, True)
    p = [Vector(mb.v[i]) for i in alle[-1]]
    mb.los(p, [uv_doek(q.x, q.z % 1) for q in p], 'Touw_Doek', (.6, .58, .54), (mb.kaart(b, h, .3), [(q.x - p[0].x + b / 2, q.z - p[0].z + h / 2) for q in p]), (0, 1, 0))
    mb.build('Zak_' + naam, C_LAD)


def bouw_lap(naam, z):
    """Lang stuk doek dat over de vaten ligt: voorkant uit de foto, bol naar voren, bovenkant naar achteren."""
    mb = MB(1.3)
    tegel, nu, nv = 'zak_' + naam, 60 if naam == '14' else 34, 12
    bo, on = z['boven'], z['onder']

    def punt(i, j):
        a, s = i / nu, j / nv
        ub, ut = on[0][0] + (on[-1][0] - on[0][0]) * a, bo[0][0] + (bo[-1][0] - bo[0][0]) * a
        vb, vt = F.tussen(on, ub), F.tussen(bo, ut)
        return ub + (ut - ub) * s, vb + (vt - vb) * s

    def P(i, j, extra=0.):
        u, v = punt(i, j)
        s = j / nv
        y = z['y'] + (.08 * (1 - s / .25) ** 2 if s < .25 else z['diep'] * ((s - .25) / .75) ** 1.7)
        g = min(zacht(tegel, u, v) / .62, 1.1)
        rnd = min(i, nu - i) / nu
        return F.plek(u, v, y + .055 * (1 - g) + .10 * smooth01(.05, 0, rnd))
    W, H = (bo[-1][0] - bo[0][0]) / 315, .45
    uvf = lambda i, j: [F.uv_detail(tegel, *punt(*q)) for q in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
    mb.rooster(P, uvf, nu, nv, W, H, 'Doek_Foto', (1, 1, 1), naar=(0, -1, .3))

    def A(i, j):
        u, v = punt(i, j)
        s = j / nv
        y = z['y'] + z['diep'] + .10 * math.sin(math.pi * s) + (.10 if 0 < i < nu else .0)
        if j in (0, nv):
            y = P(i, j)[1] + .004
        return F.plek(u, v + 3 * math.sin(math.pi * s), y)
    mb.rooster(A, lambda i, j: [uv_doek(a / nu * W, b / nv * .5) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], nu, nv, W, H, 'Touw_Doek', LINNEN,
               naar=(0, 1, .1), gewicht=.4)
    mb.build('Zak_' + naam, C_LAD)


def bouw_zakken():
    for naam, z in F.ZAKKEN.items():
        bouw_zak(naam, z)
    for naam, z in F.DOEKEN.items():
        bouw_lap(naam, z)


# ------------------------------------------------------------------ gebeeldhouwde vormen
def opgeblazen(bm, poly, yc, dik, m=None, macht=2.2, n=44):
    """Bol lichaam waarvan de omtrek in de foto precies op poly ligt. yc: diepte van het midden, dik: halve dikte."""
    r_ = gelijk(poly, n)
    m = np.array(m or r_.mean(0), float)
    fs = (1., .96, .88, .77, .64, .49, .33, .17)
    rand_ = [bm.verts.new(F.plek(p[0], p[1], yc)) for p in r_]
    for kant in (-1, 1):
        vorig = rand_
        for f in fs[1:]:
            rij = []
            for p in r_:
                w = m + (p - m) * f
                h = dik * math.sqrt(1 - f ** macht)
                x, _, z = F.plek(w[0], w[1], yc + min(kant * h, 0))
                rij.append(bm.verts.new((x, yc + kant * h, z)))
            for i in range(n):
                q = [vorig[i], vorig[(i + 1) % n], rij[(i + 1) % n], rij[i]]
                bm.faces.new(q if kant < 0 else q[::-1])
            vorig = rij
        bm.faces.new(vorig if kant < 0 else vorig[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def klont(naam, coll, delen, kleur, mi, voxel=.016, glad=5, doel=3000, uvf=None):
    """Smelt bollen en kegels samen tot één gebeeldhouwd lichaam. delen: (p0, p1, r0, r1) of ('e', midden, stralen, draaiing)."""
    bm = bmesh.new()
    for d in delen:
        tmp = bmesh.new()
        spiegel_y = None
        if d[0] == 's':                       # hetzelfde deel aan de andere kant van het vlak y = d[1]
            spiegel_y, d = d[1], d[2]
        if d[0] == 'e':
            bmesh.ops.create_icosphere(tmp, subdivisions=3, radius=1)
            m = Matrix.Translation(Vector(d[1])) @ (d[3] if len(d) > 3 else Matrix()) @ Matrix.Diagonal((*d[2], 1))
            bmesh.ops.transform(tmp, matrix=m, verts=tmp.verts)
        elif d[0] == 'v':
            opgeblazen(tmp, *d[1:])
        else:
            p0, p1, r0, r1 = d
            for p, r in ((p0, r0), (p1, r1)):
                v = bmesh.ops.create_icosphere(tmp, subdivisions=3, radius=r)['verts']
                bmesh.ops.translate(tmp, verts=v, vec=Vector(p))
            h = bmesh.ops.convex_hull(tmp, input=tmp.verts)
            weg = [g for g in set(h['geom_interior']) | set(h['geom_unused']) if isinstance(g, bmesh.types.BMVert)]
            bmesh.ops.delete(tmp, geom=weg, context='VERTS')
        if spiegel_y is not None:
            for w in tmp.verts:
                w.co.y = 2 * spiegel_y - w.co.y
            bmesh.ops.reverse_faces(tmp, faces=tmp.faces)
        me = bpy.data.meshes.new('_t')
        tmp.to_mesh(me)
        tmp.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new('_klont')
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new('_klont', me)
    sc_ = bpy.context.scene.collection
    sc_.objects.link(ob)
    r = ob.modifiers.new('r', 'REMESH')
    r.mode, r.voxel_size, r.use_smooth_shade = 'VOXEL', voxel, True
    s = ob.modifiers.new('s', 'SMOOTH')
    s.factor, s.iterations = .5, glad
    bpy.context.view_layer.update()
    n = sum(len(p.vertices) - 2 for p in ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)
    q = ob.modifiers.new('d', 'DECIMATE')
    q.ratio = min(1., doel / max(n, 1))
    bpy.context.view_layer.update()
    uit = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    uit.name = naam
    uit.materials.clear()
    uit.materials.append(M[mi])
    uit.polygons.foreach_set('use_smooth', [True] * len(uit.polygons))
    kl = uit.color_attributes.new('Tint', 'FLOAT_COLOR', 'POINT')
    vf = kleurverloop(naam, np.array([mi] * len(uit.vertices)), np.array([v.co[:] for v in uit.vertices]))
    for i, v in enumerate(uit.vertices):
        kl.data[i].color = (*(a * b for a, b in zip(kleur(v.co, v.normal) if callable(kleur) else kleur, vf[i])), 1.)
    uit.color_attributes.active_color = kl
    if uvf:
        uv = uit.uv_layers.new(name='UVMap')
        plek_ = [uvf(v.co) for v in uit.vertices]
        uv.data.foreach_set('uv', np.array([c for l in uit.loops for c in plek_[l.vertex_index]], np.float32))
    ob = bpy.data.objects.new(naam, uit)
    coll.objects.link(ob)
    return ob


def bouw_leeuw():
    """Boegbeeld: rode leeuw met vergulde manen, klimmend tegen de voorsteven. Plaatsen en verf uit de foto."""
    yc = .15
    q = lambda u, v, y=yc: Vector(F.plek(u, v, y))
    px = 1 / 315
    vorm = lambda poly, y, dik, m=None, macht=2.2: ('v', poly, y, dik, m, macht)
    romp = [(7375, 985), (7402, 990), (7435, 980), (7462, 985), (7492, 990), (7525, 990), (7553, 1020), (7557, 1055), (7556, 1090), (7545, 1130),
            (7520, 1168), (7500, 1198), (7470, 1216), (7440, 1240), (7400, 1240), (7368, 1200), (7332, 1186), (7288, 1196), (7299, 1146),
            (7313, 1117), (7297, 1086), (7311, 1050), (7324, 1020), (7345, 1000)]
    voorpoot = [(7470, 1070), (7520, 1062), (7555, 1070), (7585, 1081), (7609, 1097), (7611, 1115), (7609, 1134), (7588, 1154), (7552, 1150), (7500, 1140)]
    dij = [(7372, 1200), (7410, 1184), (7440, 1205), (7455, 1245), (7452, 1270), (7432, 1310), (7418, 1322), (7410, 1345), (7395, 1375), (7350, 1392),
           (7312, 1384), (7296, 1368), (7282, 1330), (7282, 1300), (7300, 1265), (7332, 1230)]
    scheen = [(7300, 1372), (7340, 1352), (7385, 1340), (7398, 1372), (7360, 1400), (7325, 1415), (7304, 1428), (7285, 1446), (7258, 1448), (7240, 1430), (7272, 1400)]
    voet = [(7242, 1428), (7285, 1424), (7306, 1436), (7328, 1462), (7313, 1483), (7285, 1474), (7258, 1460), (7243, 1450)]
    nek = [(7378, 1015), (7338, 1020), (7321, 1005), (7316, 970), (7336, 930), (7365, 892), (7410, 852), (7450, 838), (7475, 880), (7440, 950)]
    d = [vorm(romp, yc, .235, (7435, 1080), 2.0), vorm(nek, yc, .20, (7385, 950)),
         # onder de buik een plooi, daarna de heup
         vorm(voorpoot, -.02, .13), ('s', yc, vorm(voorpoot, -.02, .13)), vorm(dij, .035, .145, (7362, 1290)), ('s', yc, vorm(dij, .035, .145, (7362, 1290))),
         vorm(scheen, .0, .075, (7330, 1398)), ('s', yc, vorm(scheen, .0, .075, (7330, 1398))), vorm(voet, -.02, .058), ('s', yc, vorm(voet, -.02, .058)),
         # kuit achter de dij, en de spieren van schouder en heup
         ('e', q(7301, 1316, .0), (.058, .10, .15)), ('e', q(7350, 1284, -.01), (.13, .115, .17)),
         ('e', q(7506, 1052, .0), (.12, .11, .13)), ('e', q(7415, 1190, .09), (.13, .14, .13)),
         ('e', q(7334, 1134, .15), (.09, .12, .15)),
         ('s', yc, ('e', q(7506, 1052, .0), (.12, .11, .13)))]
    # Kop: kijkt van de fotograaf af, vooruit over zee. Op de foto gaat hij achter de manen schuil.
    m0 = q(7476, 908)
    voor = Vector((m0.x - F.oog(m0.x)[0], m0.y + F.AFSTAND, 0)).normalized()
    zij, op = Vector((0, 0, 1)).cross(voor), Vector((0, 0, 1))
    stand_ = Matrix((voor, zij, op)).transposed().to_4x4()
    kop = lambda a, b, c: m0 + voor * (a - .015) + zij * b * .93 + op * (c * .96 + .01)
    bol = lambda p, r: d.append(('e', kop(*p), tuple(.95 * x for x in r), stand_))
    bol((.10, 0, .02), (.24, .165, .185))
    d.append((kop(.24, 0, .055), kop(.42, 0, .005), .070, .052))         # neusrug
    bol((.445, 0, .0), (.034, .052, .030))
    bol((.33, 0, -.112), (.085, .062, .038))                              # onderkaak
    for z_ in (-1, 1):
        bol((.375, .046 * z_, -.042), (.080, .058, .044))                 # snuit
        bol((.265, .070 * z_, .088), (.062, .056, .032))                  # wenkbrauw
        bol((.23, .105 * z_, -.020), (.085, .055, .080))                  # wang
        bol((.300, .068 * z_, .044), (.024, .024, .020))                  # oog
    oog_ = [kop(.318, .072 * z_, .046) for z_ in (-1, 1)]
    neus_ = kop(.470, 0, .004)
    bek_ = [kop(.44, b, -.078) for b in (-.05, -.025, 0, .025, .05)] + [kop(.38, b, -.080) for b in (-.09, .09)]

    def kleur(c, n):
        # de verf zelf staat in details.png, hier alleen licht en donker
        u, v = F.beeld(c.x, c.y if c.y < yc else 2 * yc - c.y, c.z)
        f = 1. + .55 * smooth01(1170, 1240, v)
        s = float(np.interp(v, [850, 1000, 1110, 1125], [7462, 7376, 7306, 7270]))      # links van deze lijn ligt de nek in de schaduw van de spriet
        dof = .95 * smooth01(s + 8, s - 22, u) * smooth01(1135, 1105, v)
        if (c - m0).dot(voor) > .16 and c.z > m0.z - .2:                  # gezicht: ogen, neus en bek donkerder, zoals geschilderd
            a = min((c - o).length for o in oog_)
            b = min((c - neus_).length * .8, min((c - o).length for o in bek_) * 1.35)
            return meng(meng((.95, 1., 1.), (.13, .7, .6), 1 - smooth01(.022, .038, min(a, b))), (.10, .62, .34), dof)
        # rug onder de boegspriet: daar is de verf bijna zwart
        return meng((f, f, f), (.10, .62, .34), dof)
    klont('Boegbeeld_Leeuw', C_ROMP, d, kleur, 'Verf_Rood', .0105, 7, 11000,
          lambda c: F.uv_detail('lijf', *F.beeld(c.x, c.y if c.y < yc else 2 * yc - c.y, c.z)))
    # manen: het reliëf van de lokken komt uit de foto, aan beide kanten gelijk
    mb = MB(.9)
    n = 128
    rand_ = gelijk(F.LEEUW_MANEN, n)
    m = np.array((7480., 912.))
    fs = [1., .975, .94, .90, .855, .81, .76, .71, .655, .60, .54, .48, .41, .34, .26, .17, .08]
    basis = {-1: lambda f: .26 * math.sqrt(max(0., 1 - f ** 5)),
             1: lambda f: .15 * math.sin(math.pi * min(1., (1 - f) / .52))}       # aan de andere kant een kraag rond het gezicht
    F0, R_ = .90, .33                                                             # tot hier ligt de verf recht uit de foto

    def beeld_f(kant, f):
        """Waar op de foto de verf voor deze ring vandaan komt: over de zijkant heen en terug, zodat de lokken niet uitrekken."""
        if kant < 0 and f <= F0:
            return f
        s, a, b = 0., -1, F0
        pad = [(-1, F0 + (1 - F0) * k / 12) for k in range(13)] + ([(1, 1 - (1 - f) * k / 24) for k in range(25)] if kant > 0 else [])
        for (k0, g0), (k1, g1) in zip(pad, pad[1:]):
            if k0 == k1 and kant < 0 and g1 > f + 1e-6:
                break
            s += math.hypot((g1 - g0) * R_, basis[k1](g1) - basis[k0](g0)) / R_
        s %= 2 * (F0 - .42)
        return F0 - s if s < F0 - .42 else .42 + (s - (F0 - .42))
    eerste = None
    for kant in (-1, 1):
        kt = mb.kaart(.72, .85)
        ringen = []
        for f in fs:
            if kant > 0 and f == 1.:          # beide helften delen de buitenste ring
                ringen.append(eerste)
                continue
            rij = []
            for i, p in enumerate(rand_):
                b_ = m + (p - m) * beeld_f(kant, f)
                g = sum(helderheid('manen', b_[0] + a, b_[1] + b) for a in (-3, 0, 3) for b in (-3, 0, 3)) / 9 / .22
                zijde = smooth01(.88, .95, f)
                w = m + (p - m) * (f - .045 * zijde * (1.7 - min(g, 1.7)))
                bol = basis[kant](f) + .036 * (min(g, 1.7) - .6) * (1 - zijde)
                rij.append((w, len(mb.v), b_))
                P_ = Vector(F.plek(w[0], w[1], yc - bol))
                if kant > 0:                  # aan de andere kant even dik, langs de blik van de fotograaf: zo steekt er in beeld niets uit
                    P_ = Vector(F.plek(w[0], w[1], yc + max(bol, .002)))
                mb.v.append(tuple(P_))
            ringen.append(rij)
            eerste = eerste or rij
        st = lambda w: ((w[0] - 7360) * px, (1050 - w[1]) * px)
        for r0, r1, f0, f1 in zip(ringen, ringen[1:], fs, fs[1:]):
            for i in range(n):
                j = (i + 1) % n
                h = 1 + (.9 + 1.6 * smooth01(7530, 7556, rand_[i][0])) * smooth01(.86, .97, (f0 + f1) / 2)     # de omgekrulde rand vangt anders te weinig licht
                w = [r0[i], r0[j], r1[j], r1[i]]
                w = w if kant < 0 else w[::-1]
                mb.vlak([x[1] for x in w], [F.uv_detail('manen', *x[2]) for x in w], 'Goud_Foto', (1.45 * h, 1.42 * h, 1.35 * h), (kt, [st(x[0]) for x in w]), True)
        w = [x for x in ringen[-1]]
        w = w if kant < 0 else w[::-1]
        mb.vlak([x[1] for x in w], [F.uv_detail('manen', *x[2]) for x in w], 'Goud_Foto', (1.45, 1.42, 1.35), (kt, [st(x[0]) for x in w]), True)
    ob = mb.build('Boegbeeld_Manen', C_ROMP)
    ob.data.set_sharp_from_angle(angle=math.pi)


def gladde_lijn(p, n):
    """Vloeiende kromme (Catmull-Rom) door punten."""
    p = [Vector(x) for x in p]
    uit = []
    m = len(p) - 1
    for i in range(n + 1):
        t = i / n * m
        k = min(int(t), m - 1)
        f = t - k
        a, b, c, d = p[max(k - 1, 0)], p[k], p[k + 1], p[min(k + 2, m)]
        uit.append(.5 * ((2 * b) + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3))
    return uit


# ------------------------------------------------------------------ relingen
def bouw_relingen():
    mb = MB()
    rood = (.80, .60, .58)

    def reling(punten, posten, dik, y_van, voet, kl, hel=0., br=None):
        """punten: (u, v) van de leuning. posten: u onderaan. voet(u) -> v van de onderkant. hel: overhellen in beeldpunten."""
        pp = [Vector(F.plek(u, v, y_van(u))) for u, v in punten]
        for a, b in zip(pp, pp[1:]):
            mb.balk(a, b, br or dik * 1.25, dik, 'ceder', (0, 0, 1), .008, kl=tint(.03, kl), koppen=(a is pp[0], b is pp[-1]))
        for u in posten:
            y = y_van(u)
            a = Vector(F.plek(u, voet(u), y))
            b = Vector(F.plek(u + hel, F.tussen(punten, u + hel), y))
            b.z -= dik * .4
            mb.draai(a, b, [(0, dik * .40), (1, dik * .36)], 10, 'Hout_Planken', tint(.03, tuple(.72 * c for c in kl)), dicht=(0, 0),
                     uvf=lambda l, h, t, n_=mb.nerf('ceder'): n_(l, abs(2 * h - 1)))
    # achterdek, verre kant
    ya = lambda u: half_w(F.plek(u, 900, 2.6)[0], 4.9) - .10
    reling([(600, 853), (950, 866.5), (1225, 877), (1485, 888.5), (1930, 903), (2330, 913), (2834, 920)], (1143, 1703, 2255, 2815), .046, ya,
           lambda u: F.tussen([(1100, 908), (1700, 950), (2255, 985), (2820, 1008)], u), (1.42, 1.20, 1.50))
    # kuil
    yk = lambda u: op_huid(min(max(u, 3200), 5030), 1080)[1] + .055
    reling([(3199, 962), (3600, 957), (4000, 955), (4400, 959), (4740, 962), (5130, 947)], (3345, 3823, 4233, 4640, 5005), .066, yk,
           lambda u: F.tussen([(3195, 1076), (4000, 1070), (4740, 1062), (5030, 1060)], u), (.92, .90, 1.10), 18)
    # bak, langs de verre boord
    yb = lambda u: op_huid(min(max(u, 5040), 6900), 962)[1] + .03 if u < 6800 else lijn([(6800, op_huid(6800, 928)[1] + .03), (7153, .42)])(u)
    reling([(5034, 908), (5500, 889), (6075, 865), (6600, 845), (7153, 825)], (5060, 5475, 5930, 6460, 7065), .052, yb,
           lambda u: F.tussen([(5036, 972), (5500, 958), (6075, 946), (6600, 930), (7080, 918)], u), (1.22, 1.20, 1.45))
    # voorkant van de bak
    a, b = Vector((4.594, .03, 4.705)), Vector((4.27, 2.28, 4.70))
    mb.balk(a, b, .062, .046, 'ceder', (0, 0, 1), .008, kl=rood)
    for t in (.06, .52, .93):
        p = a.lerp(b, t)
        mb.draai((p.x, p.y, Z_BAK(p.x) - .01), (p.x, p.y, p.z - .015), [(0, .021), (1, .019)], 10, 'Hout_Planken', rood, dicht=(0, 0),
                 uvf=lambda l, h, t, n_=mb.nerf('ceder'): n_(l, abs(2 * h - 1)))
    mb.build('Relingen', C_UIT)


# ------------------------------------------------------------------ gangspil, windas en stuurwiel
BEUK = (.80, .66, .66)


def bouw_spil():
    """Gangspil: voet van twee schijven, uitlopende kegel, achtkantige naaf met acht bomen en een platte kop met een lage bol erin."""
    mb = MB(1.2)
    x, y = F.plek(4912, 1500, .06)[0], .06
    z0 = Z_OPPER(x) - .025
    n_ = mb.nerf('grenen')
    uvf = lambda l, h, t: n_(l * .6, abs((h * 4) % 2 - 1))

    def stuk(prof, seg=40, kl=BEUK, dicht=(0, 0)):
        a, b = prof[0][0], prof[-1][0]
        mb.draai((x, y, a), (x, y, b), [((z - a) / (b - a), r) for z, r in prof], seg, 'Hout_Planken', kl, uvf, dicht=dicht)
    stuk([(z0, .193), (z0 + .006, .199), (3.009, .199), (3.015, .193), (3.0151, .1802), (3.092, .1802), (3.098, .1745), (3.0981, .155), (3.118, .1545),
          (3.137, .152), (3.185, .1405), (3.249, .1246), (3.312, .112), (3.376, .104), (3.44, .098), (3.480, .0955), (3.506, .087), (3.5061, .060)])
    stuk([(3.50, .066), (3.545, .066)], 24, (.42, .28, .22))
    # achtkantige naaf waar de bomen in steken
    hoek_ = lambda k: (22.5 - 11.75 + 45 * k) * D2R
    punt = lambda k, r, z: Vector((x + r * math.sin(hoek_(k)), y - r * math.cos(hoek_(k)), z))
    for k in range(8):
        for z_, r_, z1, r1 in ((3.530, .098, 3.536, .106), (3.536, .106, 3.616, .084), (3.616, .084, 3.735, .084)):
            q = [punt(k, r_, z_), punt(k + 1, r_, z_), punt(k + 1, r1, z1), punt(k, r1, z1)]
            mb.los(q, [n_(p.x + p.y, (p.z - 3.5) * 3) for p in q], 'Hout_Planken', BEUK, (mb.kaart(.08, .1), [(0, 0), (.08, 0), (.08, .1), (0, .1)]),
                   punt(k + .5, 1, 0) - Vector((x, y, 0)))
    q = [punt(k, .098, 3.530) for k in range(8)]
    mb.los(q, [n_(p.x, .5) for p in q], 'Hout_Planken', (.5, .36, .3), (mb.kaart(.2, .2), [(p.x - x + .1, p.y - y + .1) for p in q]), (0, 0, -1))
    # kop: platte rand, groef en een lage bol
    stuk([(3.7255, .05), (3.7256, .172), (3.733, .184), (3.796, .184), (3.803, .177), (3.8031, .152), (3.797, .149), (3.7971, .146), (3.815, .138), (3.836, .114),
          (3.852, .082), (3.861, .046), (3.864, .010)], 44, tuple(1.04 * c for c in BEUK), dicht=(0, 1))
    for i in range(8):
        a = (-11.75 + 45 * i) * D2R
        r = Vector((math.sin(a), -math.cos(a), 0))
        c = Vector((x, y, 3.662))
        mb.balk(c + r * .075, c + r * .655, .080, .080, 'grenen', (0, 0, 1), .019, kl=tint(.03, BEUK), spits=.84)
    # de as loopt door tot op het tussendek
    zt = Z_TUSSEN(x)
    mb.draai((x, .13, zt), (x, .13, z0 + .02), [(0, .050), (1, .050)], 16, 'Hout_Planken', (.62, .48, .40), uvf, dicht=(0, 0))
    mb.build('Kaapstander', C_UIT)


def bouw_stuurwerk():
    mb = MB(1.1)
    y = .78
    P = lambda u, v, y_=y: Vector(F.plek(u, v, y_))
    kl = (.46, .47, .74)
    n_ = mb.nerf('grenen')
    uvf = lambda l, h, t: n_(l, abs((h * 4) % 2 - 1))
    # windas: rol met twee geschuinde flenzen
    a, b = P(1548, 755), P(1800, 762)
    L = (b - a).length
    k = (1 + y / 10) / 315
    prof = [(0, .012), (.004, 18 * k), (.070, 18 * k), (.072, 14 * k), (.116, 14 * k), (.118, 57 * k), (.122, 61 * k), (.236, 62 * k), (.250, 60 * k), (.262, 51 * k),
            (.270, 44 * k), (.812, 43.5 * k), (.820, 54 * k), (.838, 62 * k), (.900, 62 * k), (.925, 60 * k), (.948, 54 * k), (.950, 16 * k), (1., 16 * k)]
    mb.draai(a, b, prof, 32, 'Hout_Planken', kl, uvf)
    # schragen
    for u_o, u_b, sch in ((1554, 1573, 1), (1773, 1788, 1)):
        for y0, y1 in ((.42, .74), (1.16, .82)):
            o = P(u_o, 938, y0)
            o.z = achter(o.x, o.y) + .03
            t = P(u_b, 712, y1)
            mb.balk(o, t, .062, .058, 'grenen', (0, 1, 0), .006, kl=tint(.04, (.60, .54, .80) if y0 < 1 else (.16, .12, .14)))
        o0, o1 = P(u_o, 938, .36), P(u_o, 938, 1.22)
        mb.balk((o0.x, .34, achter(o0.x, .34) + .022), (o0.x, 1.24, achter(o0.x, 1.24) + .022), .085, .048, 'ceder', (0, 0, 1), .006, kl=(.55, .40, .38))
        m = P((u_o + u_b) / 2 + 2, 842, .5)
        mb.balk((m.x, .54, m.z), (m.x, 1.04, m.z), .034, .046, 'grenen', (0, 0, 1), .005, kl=(.40, .32, .40))
    # stuurwiel, bijna op zijn kant gezien: donkere hoep, licht hout aan de binnenkant, acht handvatten
    c = P(1812, 760)
    R_ = 119 * k
    ax = Vector((1, -.030, 0)).normalized()
    e1 = Vector((0, 0, 1))
    e2 = ax.cross(e1).normalized()
    nd, nl = mb.nerf('ceder'), mb.nerf('grenen')
    mb.ring(c - ax * .006, ax, R_, .017, 48, 8, 'Hout_Planken', (.10, .07, .075), lambda l, h: nd(l, abs(2 * h - 1)))
    mb.ring(c + ax * .010, ax, R_ - .020, .013, 48, 8, 'Hout_Planken', (.52, .44, .62), lambda l, h: nl(l, abs(2 * h - 1)))
    mb.ring(c + ax * .006, ax, R_ * .50, .010, 36, 6, 'Hout_Planken', (.40, .33, .44), lambda l, h: nl(l, abs(2 * h - 1)))
    for i in range(8):
        w = math.tau * i / 8
        r = e1 * math.cos(w) + e2 * math.sin(w)
        mb.draai(c + r * .03, c + r * (R_ + .118), [(0, .014), (.35, .012), (.60, .015), (.785, .013), (.80, .011), (.86, .018), (.95, .017), (1, .009)], 10,
                 'Hout_Planken', lambda t, h: (.56, .47, .62) if t < .78 else (.045, .035, .035), uvf, dicht=(0, 1))
    mb.draai(c - ax * .10, c + ax * .050, [(0, .034), (.45, .036), (.5, .062), (.85, .062), (1, .046)], 20, 'Hout_Planken', (.78, .66, .72), uvf)
    mb.build('Stuurrad', C_UIT)


# ------------------------------------------------------------------ geschut, luikdeksel en ketting
def kanon(mb, x, x1, zx=.0):
    """Kort scheepskanon op rolpaard. x: plek van de broek, x1: plek van de mond in de poort."""
    zd = Z_OPPER(x)
    zwart, brons = srgb((.070, .055, .042)), srgb((.225, .190, .148))
    bruin, donker = (.095, .062, .064), (.120, .062, .060)
    yw = half_w(x, 3.2)
    A, B = Vector((x, yw - .50, zd + .222)), Vector((x1, yw + .08, zd + .470))
    d = (B - A).normalized()
    # voetplank
    mb.balk((x, yw - .60, zd + .037), (x + (x1 - x) * .5, yw - .06, zd + .037), .47, .074, 'noten', (0, 0, 1), .010, kl=(1.0, 1.0, 1.25), kopkl=(.075, .085, .125))
    # wangen met treden
    for s in (-1, 1):
        xs = x + s * .118
        for i in range(4):
            y0 = yw - .52 + .11 * i
            h = .115 + .066 * i
            mb.blok(xs - .021, xs + .021, y0, y0 + .114, zd + .10, zd + .10 + h, 'ceder', 'y', kl=tint(.05, bruin), fase=.006)
        for y_, r in ((yw - .46, .064), (yw - .16, .074)):
            c = Vector((xs + s * .050, y_, zd + .074 + r))
            mb.draai(c - Vector((s * .026, 0, 0)), c + Vector((s * .026, 0, 0)), [(0, r * .92), (.12, r), (.88, r), (1, r * .92)], 20, 'Hout_Planken', donker,
                     lambda l, h, t, n_=mb.nerf('ceder'): n_(l, h % 1))
            mb.draai(c + Vector((s * .02, 0, 0)), c + Vector((s * .036, 0, 0)), [(0, r * .32), (1, r * .28)], 10, 'IJzer', zwart)
    for y_ in (yw - .46, yw - .16):
        mb.balk((x - .13, y_, zd + .137), (x + .13, y_, zd + .137), .05, .05, 'ceder', (0, 0, 1), .005, kl=donker)
    # loop: glanzende bol en broek, daarna mat brons met banden, en een donkere mond
    L = (B - A).length
    f = 1.02
    achter_ = [(-.165, .008), (-.158, .030), (-.135, .047), (-.105, .052), (-.075, .045), (-.052, .028), (-.036, .030), (-.016, .064), (0, .090), (.012, .097),
               (.040, .097), (.052, .089), (.10, .088)]
    voor_ = [(.10, .088), (.20, .086), (.21, .091), (.235, .091), (.245, .084), (.40, .079), (.41, .084), (.435, .084), (.445, .076), (.66, .067), (.80, .060)]
    mond = [(.80, .060), (.86, .058), (.875, .064), (.89, .064), (.955, .078), (.985, .080), (1.0, .068), (1.0, .040), (.93, .036)]
    for prof, mi, kl_, dc in ((achter_, 'IJzer', zwart, (1, 0)), (voor_, 'Effen', brons, (0, 0)), (mond, 'Effen', srgb((.15, .13, .115)), (0, 1))):
        a_, b_ = prof[0][0], max(p[0] for p in prof)
        mb.draai(A + d * (L * a_), A + d * (L * b_), [((t - a_) / (b_ - a_), r * f) for t, r in prof], 28, mi, kl_, dicht=dc)
    m = A + d * (L * .43)
    mb.draai(m + Vector((-.15, 0, -.01)), m + Vector((.15, 0, -.01)), [(0, .024), (1, .024)], 12, 'IJzer', zwart)
    for s in (-1, 1):                       # beugels over de tappen
        mb.buis([m + Vector((s * .118, -.03, -.03)), m + Vector((s * .118, -.02, .022)), m + Vector((s * .118, .02, .022)), m + Vector((s * .118, .03, -.03))], .008, 6, 'IJzer', srgb((.55, .52, .48)))


def bouw_geschut():
    for i, ((x0, x1, z0, z1), u) in enumerate(zip(POORTEN[:3], (3600, 4250, 4893))):
        mb = MB(.9)
        xm = (x0 + x1) / 2
        x = F.plek(u, 1355, half_w(xm, 3.2) - .5)[0]
        kanon(mb, x, xm + (.02 if i else 0))
        mb.build('Kanon_%d' % (i + 1), C_UIT)
    # poortluiken: hangen open aan de buitenkant, van binnen zie je er in het donker tegenaan
    mb = MB(.5)
    for x0, x1, z0, z1 in POORTEN[:3]:
        a, b = huidpunt(x0 - .02, (z0 + z1) / 2, .10), huidpunt(x1 + .02, (z0 + z1) / 2, .10)
        y = max(a.y, b.y) + .16
        mb.bord((Vector((x0 - .06, y, z1 + .05)), Vector((x1 + .06, y, z1 + .05)), Vector((x1 + .06, y, z0 - .05)), Vector((x0 - .06, y, z0 - .05))),
                .003, 'noten', kl=(1, 1, 1), rijen=3, mi='Effen_Lid', rug=False, fase=.001)
        y += .0035
        mb.bord((Vector((x0 - .065, y, z1 + .055)), Vector((x1 + .065, y, z1 + .055)), Vector((x1 + .065, y, z0 - .055)), Vector((x0 - .065, y, z0 - .055))),
                .040, 'ceder', kl=(.86, .78, .72), rijen=3)
        y -= .0035
        for x in (x0 - .045, x1 + .045):
            mb.balk((x, y - .14, z1 + .06), (x, y + .02, z1 + .06), .03, .03, 'noten', (0, 0, 1), .003, kl=(.5, .5, .5))
    mb.build('Poortluiken', C_UIT)


def bouw_dekspullen():
    # Rond luikdeksel, schuin tegen een blok gelegd.
    mb = MB(1.1)
    c = Vector((-1.706, 1.0, 3.105))
    kt = 13.4 * D2R
    e1, e2 = Vector((1, 0, .03)).normalized(), Vector((0, math.cos(kt), math.sin(kt)))
    nr = e1.cross(e2).normalized()
    R_, dik = .478, .045
    hk = [math.tau * i / 56 for i in range(56)]
    rand_ = []
    for a in hk:
        x, y = R_ * math.cos(a), R_ * math.sin(a)
        s = x * .72 - y * .70                      # rechte kant rechtsvoor
        if s > .385:
            x, y = x - (s - .385) * .72, y + (s - .385) * .70
        rand_.append((x, y))
    nerf = Vector((.80, .60))                      # nerf loopt schuin
    dw = Vector((-.60, .80))
    stroken = [-.5, -.17, .15, .5]
    kt_ = mb.kaart(1.2, 1.2)
    for z_, naar, kl in ((0, nr, (.52, .43, .47)), (-dik, -nr, (.5, .42, .42))):
        for s0, s1 in zip(stroken, stroken[1:]):
            n_ = mb.nerf('dek')
            poly = [Vector(p) for p in rand_]
            for lim, tk in ((s0, 1), (s1, -1)):
                uit = []
                for p, q in zip(poly, poly[1:] + poly[:1]):
                    a, b = (p.dot(dw) - lim) * tk, (q.dot(dw) - lim) * tk
                    if a >= 0:
                        uit.append(p)
                    if a * b < 0:
                        uit.append(p.lerp(q, a / (a - b)))
                poly = uit
            pts = [c + e1 * p.x + e2 * p.y + nr * z_ for p in poly]
            mb.los(pts, [n_(p.dot(nerf), (p.dot(dw) - s0) / (s1 - s0)) for p in poly], 'Hout_Planken', tint(.05, kl),
                   (kt_, [(p.x + .6, p.y + .6) for p in poly]), naar)
    k2 = mb.kaart(3.5, .06)
    n_ = mb.nerf('dek')
    om = 0.
    for p, q in zip(rand_, rand_[1:] + rand_[:1]):
        P = [c + e1 * p[0] + e2 * p[1], c + e1 * q[0] + e2 * q[1]]
        l = (P[1] - P[0]).length
        mb.los([P[0], P[1], P[1] - nr * dik, P[0] - nr * dik], [n_(om, .1), n_(om + l, .1), n_(om + l, .4), n_(om, .4)], 'Hout_Planken', (.46, .36, .34),
               (k2, [(om, 0), (om + l, 0), (om + l, .05), (om, .05)]), e1 * p[0] + e2 * p[1])
        om += l
    zd = Z_OPPER(c.x)
    mb.blok(c.x - .30, c.x + .25, c.y + .30, c.y + .42, zd, zd + .155, 'grenen', 'x', kl=(.95, .84, .74))
    # klosje op de voorrand, met de nerf dwars
    p = c + e1 * (R_ * math.cos(-1.62)) + e2 * (R_ * math.sin(-1.62)) + nr * .012
    r = (e1 * .80 + e2 * .60)
    mb.balk(p - r * .075, p + r * .085, .15, .05, 'dek', nr, .008, kl=(.52, .43, .46))
    # koperen pennen langs de rand, waarmee het deksel in het luik past
    for i in range(12):
        a = (171 + 7.6 * i) * D2R
        r = e1 * math.cos(a) + e2 * math.sin(a)
        p = c + r * (R_ - .012) - nr * .022
        d = (r + Vector((-.25, 0, -.16))).normalized()
        mb.draai(p, p + d * .095, [(0, .0075), (.9, .0075), (1, .005)], 8, 'IJzer', srgb((.82, .74, .58)), dicht=(0, 1))
    mb.build('Luikdeksel', C_UIT)

    mb = MB(.8)
    licht = srgb((.62, .57, .47))

    def ketting(pts, n, R_=.024, r=.0065):
        lp = gladde_lijn(pts, n)
        for i, p in enumerate(lp):
            d = (lp[min(i + 1, n)] - lp[max(i - 1, 0)]).normalized()
            zij = d.cross(Vector((0, 0, 1))).normalized()
            as_ = (zij * .35 + Vector((0, 0, 1))) if i % 2 else (zij + Vector((0, 0, .35)))
            mb.ring(p, as_, R_, r, 10, 5, 'IJzer', licht)
    op_dek = lambda u, v: Vector(F.plek(u, v, F.diepte(F.plek(u, v, 1.)[0], v, Z_OPPER(-1.8) + .015)))
    ketting([op_dek(3196, 1462), op_dek(3240, 1476), op_dek(3300, 1468), op_dek(3352, 1486)], 18)
    mb.build('Kettingen', C_UIT)


# ------------------------------------------------------------------ mensen
def bouw_figuren():
    """De tot slaaf gemaakte mensen op het opperdek en in het tussendek, en de bemanning. Houdingen: personen.py, lichamen: figuren.py.
    Eén object per groep. De foto is een panorama: links en rechts van de grote mast stond de lens op een andere plek, en wie diep in
    het schip staat zou daardoor vanuit beide plekken te zien zijn. Daarom onthoudt elke groep bij welk oogpunt hij hoort."""
    import figuren as FG, personen as PS
    for m in (FG, PS):
        importlib.reload(m)

    def rand(punten):
        X, Z = [F.X(u) for u, v in punten], [F.Z(v) for u, v in punten]
        return lambda x: float(np.interp(x, X, Z))
    FG.BOORD = half_w
    FG.DEK.update(opper=Z_OPPER, tussen=Z_TUSSEN, achter=achter, bak=Z_BAK, platform=Z_PLATFORM,
                  brits_achter=rand(F.BRITS_ACHTER[0]), brits_boeg=rand(F.BRITS_BOEG[0]))
    for naam, lijst in (('Mensen_Opperdek', PS.OPPERDEK), ('Mensen_Tussendek', PS.TUSSENDEK), ('Bemanning', PS.BEMANNING)):
        for kant in ('links', 'rechts'):
            groep = [FG.figuur(p) for p in lijst if FG.kant(p) == kant]
            ob = FG.bouw(naam + ('_Achter' if kant == 'links' else '_Voor'), groep, C_FIG, [M['Fig_Huid'], M['Fig_Stof'], M['Fig_Lak'], M['Fig_Haar']])
            ob['oog'] = kant
            # kleine bijstelling van huid, haar en doek op de foto
            me = ob.data
            namen_ = np.array([m.name for m in me.materials])
            mi_, tel_, hoek_ = [np.zeros(k, np.int32) for k in (len(me.polygons), len(me.polygons), len(me.loops))]
            me.polygons.foreach_get('material_index', mi_)
            me.polygons.foreach_get('loop_total', tel_)
            me.loops.foreach_get('vertex_index', hoek_)
            per_punt = np.empty(len(me.vertices), object)
            per_punt[hoek_] = np.repeat(namen_[mi_], tel_)
            co_, kl_ = np.zeros(len(me.vertices) * 3, np.float32), np.zeros(len(me.vertices) * 4, np.float32)
            me.vertices.foreach_get('co', co_)
            laag_ = me.color_attributes['Tint']
            laag_.data.foreach_get('color', kl_)
            kl_ = kl_.reshape(-1, 4)
            kl_[:, :3] *= kleurverloop(ob.name, per_punt.astype(str), co_.reshape(-1, 3))
            laag_.data.foreach_set('color', kl_.ravel())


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


def lamp(naam, plaats, sterkte, maat, op=None, af=None, boven=None, onder=None, mik=None, kleur=WIT, tot=None):
    """Kleine felle museumspot met kleppen. sterkte: licht op tien eenheden afstand van de lamp, voor elke lamp gelijk
    te vergelijken. op, af: waar de bundel begint en ophoudt, als twee X-waarden op de plek zelf. boven, onder:
    alleen boven of onder die hoogte in het snijvlak (y = 0). mik: X waar de sterkte voor geldt."""
    P = Vector(plaats)
    doel = Vector((sum((op or af) + (af or op)) / 4 if mik is None else mik, 0, 3.2))
    ld = bpy.data.lights.new(naam, 'POINT')
    ld.shadow_soft_size, ld.color = maat / 2, kleur
    ld.energy = sterkte * (doel - P).length_squared
    ob = bpy.data.objects.new(naam, ld)
    C_LICHT.objects.link(ob)
    ob.location = P
    try:
        ld.use_nodes = True
    except Exception:
        pass
    nt = ld.node_tree
    em = next(n for n in nt.nodes if n.type == 'EMISSION')
    geo, xyz = nt.nodes.new('ShaderNodeNewGeometry'), nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geo.outputs['Incoming'], xyz.inputs[0])

    def reken(soort, a, b):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = soort
        for k, w in enumerate((a, b)):
            if isinstance(w, (int, float)):
                n.inputs[k].default_value = w
            else:
                nt.links.new(w, n.inputs[k])
        return n.outputs[0]
    # X van het belichte punt: vanaf de lamp zo ver als de straal lang is
    lp = nt.nodes.new('ShaderNodeLightPath')
    ver = reken('MULTIPLY', lp.outputs['Ray Length'], reken('SIGN', xyz.outputs['Y'], 0.))
    x = reken('ADD', reken('MULTIPLY', xyz.outputs['X'], ver), P.x)
    z = reken('ADD', reken('MULTIPLY', reken('DIVIDE', xyz.outputs['Z'], xyz.outputs['Y']), -P.y), P.z)
    m = 1.
    for grens, van, naar, plek in ((op, 0., 1., x), (af, 1., 0., x), (tot, 1., 0., x), (boven, 0., 1., z), (onder, 1., 0., z)):
        if grens:
            r = nt.nodes.new('ShaderNodeMapRange')
            r.interpolation_type = 'SMOOTHSTEP'
            r.inputs['From Min'].default_value, r.inputs['From Max'].default_value = grens
            r.inputs['To Min'].default_value, r.inputs['To Max'].default_value = van, naar
            nt.links.new(plek, r.inputs['Value'])
            m = reken('MULTIPLY', r.outputs[0], m)
    nt.links.new(m, em.inputs['Strength'])
    return ob


def vul(naam, namen, richting, sterkte, kleur):
    """Zacht vullicht zonder schaduw, alleen voor de genoemde onderdelen: het licht dat in een klein hok heen en weer kaatst."""
    ld = bpy.data.lights.new(naam, 'SUN')
    ld.energy, ld.color, ld.angle = sterkte, kleur, 1.
    ld.use_shadow = False
    ob = bpy.data.objects.new(naam, ld)
    C_LICHT.objects.link(ob)
    ob.rotation_euler = (-Vector(richting)).to_track_quat('Z', 'Y').to_euler()
    oud = bpy.data.collections.get('Ontvangt_' + naam)
    if oud:
        bpy.data.collections.remove(oud)
    c = bpy.data.collections.new('Ontvangt_' + naam)
    for n in namen:
        if n in bpy.data.objects:
            c.objects.link(bpy.data.objects[n])
    ob.light_linking.receiver_collection = c
    return ob


# De plaats van de lampen is teruggerekend uit de schaduwen op de foto: de schaduw van een paal op de vloer wijst precies
# van de lamp af. Achter en in het midden komt het licht van rechts, voor van links; bij het grote luik liggen er twee
# schaduwen naast elkaar. Een steile lamp maakt de voorste strook van de vloeren lichter. Verder is er bijna geen
# omgevingslicht: tussendek en ruim worden daardoor naar achteren vanzelf donker.


def bouw_licht():
    dek = (2.88, 3.0)
    # De voorvlakken dragen de kleuren van de foto zelf: daar moet het licht overal optellen tot wat er op de foto was.
    # Dat is het felst bij de grote mast en loopt af naar de boeg.
    lamp('Licht_Spiegel', (2.9, -16., 15.3), 174, .32, af=(-8.35, -7.9), boven=dek)
    lamp('Licht_Achter_Onder', (2.9, -16., 18.3), 187, .32, af=(-8.6, -7.9), onder=dek)
    lamp('Licht_Achter', (2.9, -16., 18.3), 141, .32, op=(-8.35, -7.9), af=(-5.6, -4.4))
    lamp('Licht_Midden', (3.7, -10.6, 13.3), 190, .20, op=(-5.6, -4.4), af=(-2.4, 3.4), mik=-1.65)
    lamp('Licht_Voor', (-17.9, -20., 28.8), 169, .50, op=(-2.4, 3.4), af=(4., 20.), mik=-.3, tot=(6.5, 6.9))
    # voorbij de fokkemast: boven de bak valt het licht iets steiler in dan eronder
    lamp('Licht_Boeg', (-17.9, -20., 28.8), 169, .50, op=(6.5, 6.9), af=(4., 20.), mik=-.3, onder=(4.50, 4.62))
    lamp('Licht_Bak', (-18.1, -20., 35.5), 185, .50, op=(6.5, 6.9), af=(4., 20.), mik=-.3, boven=(4.50, 4.62))
    lamp('Licht_Boven', (-3.6, -5.5, 18.2), 60, .30, op=(-6.2, -4.4), af=(-2.2, .4))
    vul('Vul_Bord', ('Kajuit_Bord',), (.2, 1., -.2), .18, (1., 1., 1.))
    vul('Vul_Kajuit', ('Kajuit_en_Schotten',), (0., 1., -.2), .125, (0., .25, 1.))
    vul('Vul_Spiegel', ('Kajuit_Spiegel',), (-.8, .5, -.3), .30, (.55, 1., 1.))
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
    bg.inputs[0].default_value = (.96, 1.10, 1.32, 1.)
    # in gelakt en geverfd hout spiegelt de donkere zaal, niet een witte lucht
    lp, mr = nt.nodes.new('ShaderNodeLightPath'), nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = .23, .05
    nt.links.new(lp.outputs['Is Glossy Ray'], mr.inputs['Value'])
    nt.links.new(mr.outputs[0], bg.inputs[1])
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


# Op de foto wordt niets helemaal zwart: glas en lens strooien wat warm licht over het donker. Ook in de viewer.
SLUIER = (.0045, .0019, .0004)


def kromme(a):
    """Licht -> beeld (sRGB), dezelfde kromme als in de viewer."""
    a = 1 - np.exp(-np.maximum(a, 0) - np.array(SLUIER, np.float32))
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


def toon_oog(kant):
    """Figuren horen bij één oogpunt van het panorama: verberg de andere groep voor de lens (hun schaduw blijft).
    kant: 'links', 'rechts' of None voor alles."""
    for o in bpy.data.objects:
        if 'oog' in o.keys():
            o.visible_camera = kant is None or o['oog'] == kant


def foto_render(path, breedte=4200, samples=48, van=0, tot=8400, wit=True):
    """Rendert vanuit de oogpunten van het panorama en naait de stroken aan elkaar.
    De naad tussen links en rechts ligt achter de grote mast, de overige stroken lopen in elkaar over."""
    hoogte = round(breedte / 3)
    k = breedte / F.FOTO_B
    n = 6
    grens = [0] + [1490 + (2436 - 1490) * i / n for i in range(n + 1)] + [F.NAAD, F.FOTO_B]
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
            toon_oog('links' if i < len(ogen) - 1 else 'rechts')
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
        toon_oog(None)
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
doe('zakken', bouw_zakken)
doe('leeuw', bouw_leeuw)
doe('relingen', bouw_relingen)
doe('spil', bouw_spil)
doe('stuurwerk', bouw_stuurwerk)
doe('geschut', bouw_geschut)
doe('dekspullen', bouw_dekspullen)
doe('figuren', bouw_figuren)
doe('ankers', bouw_ankers)
bouw_licht()
bouw_camera()
nf = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == 'MESH' for p in o.data.polygons)
print('objecten:', len(bpy.data.objects), 'driehoeken:', nf, 'kaarten:', len(KAARTEN), 'tijd: %.1f s' % (time.time() - T0))


# ------------------------------------------------------------------ opslaan
if DO_EXPORT and MODELS_DIR:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(MODELS_DIR, 'vigilantie-wip.blend'), compress=True, copy=True)
