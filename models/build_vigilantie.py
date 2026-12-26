# Bouwt een 3D-model van het slavenschip De Vigilantie (1778), naar het museummodel.
# Alle maten komen uit de eigen foto van 8400 beeldpunten: zie foto_maten.py. De open zijde ligt op y=0.
# Assen: X = lengte (achtersteven -X, boeg +X), Y = breedte (snede op y=0, romp naar +Y), Z = hoogte (kiel z=0).
#
# Gebruik: activeer MPFB 2.0.18 in Blender (5.3), ga naar Scripting en voer dit bestand uit, of in de Python-console:
#   exec(open(r'<pad>/models/build_vigilantie.py', encoding='utf-8').read(),
#        {'__name__': '__main__', '__file__': r'<pad>/models/build_vigilantie.py', 'DO_EXPORT': 'alles'})
# Het script maakt de scène eerst leeg en bouwt alles opnieuw op (romp, interieur, lading, figuren, licht, camera).
# De houttexturen in models/textures/ zijn uit de foto geknipt met make_textures.py.
# DO_EXPORT weglaten: alleen bouwen. True: ook vigilantie-wip.blend opslaan. 'alles': daarna het licht bakken en
# vigilantie.glb schrijven, naast dit bestand (enkele minuten; Blender reageert dan niet). Zie STATUS.md.
# foto_render(pad) rendert vanuit de oogpunten van de foto, voor de vergelijkingsrondes.
import bpy, bmesh, math, random, os, sys, importlib, time, json, contextlib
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
mat('Vat_Gelakt', 'rond', .25, glans=.72, relief=.08, glanskleur=(1., .72, .46))
mat('Mast_Gelakt', 'rond', .38, glans=.42, relief=.10, glanskleur=(1., .86, .68))
mat('Spriet_Gelakt', 'rond', .32, glans=.45, relief=.10, glanskleur=(1., .55, .33))
mat('Touw_Doek', 'rond', .85, glans=.05)
mat('Doek_Foto', 'details', .85, glans=.05)
mat('Goud_Foto', 'details', .30, glans=1., relief=.35, glanskleur=(1., .80, .42))
mat('Verf_Rood', 'details', .50, glans=.10, glanskleur=(1., .70, .64))
mat('Fig_Huid', None, .36, glans=.42, glanskleur=(1., .60, .44))
mat('Fig_Stof', 'details', .78, glans=.10)
mat('Fig_Lak', None, .25, glans=.62, glanskleur=(1., .90, .84))
mat('Licht_Stip', None, .9, glans=0.)
_b = next(n for n in M['Licht_Stip'].node_tree.nodes if n.type == 'BSDF_PRINCIPLED')        # lichtvlekje: geeft zelf zijn kleur af
_t = next(n for n in M['Licht_Stip'].node_tree.nodes if n.type in ('VERTEX_COLOR', 'VERTEXCOLOR') or n.bl_idname == 'ShaderNodeVertexColor')
_b.inputs['Emission Strength'].default_value = 1.
M['Licht_Stip'].node_tree.links.new(_t.outputs['Color'], _b.inputs['Emission Color'])
mat('Fig_Broek', None, .50, glans=.20, glanskleur=(.94, 1., .90))
mat('Fig_Haar', 'details', .42, glans=.30, glanskleur=(1., .93, .82), relief=.80)
mat('Effen', None, .60)
mat('Effen_Lid', None, .60)
mat('Effen_Glans', None, .30, lak=.25, glans=.35)
mat('IJzer', None, .30, glans=.45)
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
for _l in [l for l in M['Licht_Stip'].node_tree.links if l.to_socket == _b.inputs['Base Color']]:       # een lichtvlekje kaatst zelf niets terug
    M['Licht_Stip'].node_tree.links.remove(_l)
_b.inputs['Base Color'].default_value = (0, 0, 0, 1)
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


@contextlib.contextmanager
def eigen_toeval(zaad, overslaan):
    """Geeft een onderdeel zijn eigen reeks toevalsgetallen. Daarna slaat de gewone reeks er zoveel over als dit onderdeel eerst
    gebruikte: zo houden alle andere planken hun nerf wanneer dit onderdeel verandert."""
    stand = R.getstate()
    R.seed(zaad)
    yield
    R.setstate(stand)
    R.getrandbits(32 * overslaan)


def tint(r=.06, basis=(1, 1, 1), warm=.02):
    """Klein kleurverschil per plank, zoals bij met de hand gezaagd hout."""
    h = 1 + R.uniform(-r, r)
    w = R.uniform(-warm, warm)
    return tuple(min(max(c, 0), 5.8) for c in (basis[0] * h * (1 + w), basis[1] * h, basis[2] * h * (1 - 1.6 * w)))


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


def fotokleur(c):
    """Tint voor 'Licht_Stip' die in beeld precies de kleur (r, g, b) van de foto geeft."""
    s = [x / 255 for x in c]
    return tuple(-math.log(1 - .985 * (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4)) for x in s)


def kleurverloop(naam, mats, co):
    """Vermenigvuldiger (n x 3) voor punten co (n x 3) met materiaalnamen mats van een onderdeel. Een regel in kleuren.json:
    onder- en bovengrens in z, de as, de kleur op punten langs die as, en soms nog een onder- en bovengrens in x."""
    f = np.ones((len(co), 3))
    for g in set(mats):
        for z0, z1, as_, punten, *grens in KLEUREN.get(naam + '|' + g, ()):
            m = (mats == g) & (co[:, 2] >= z0) & (co[:, 2] < z1)
            if grens:
                m &= (co[:, 0] >= grens[0]) & (co[:, 0] < grens[1])
            p = np.array(punten)
            t = co[m, 'xyz'.index(as_)]
            for c in range(3):
                f[m, c] *= np.interp(t, p[:, 0], p[:, 1 + c])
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

    def keer(s):
        """Draait alle vlakken om: het gebakken licht hoort bij de kant waar de normaal heen wijst."""
        s.f = [f[::-1] for f in s.f]
        s.uv = [u[::-1] for u in s.uv]
        s.kl = [k[::-1] if isinstance(k, list) else k for k in s.kl]
        s.st = [(k, p[::-1]) for k, p in s.st]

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
            for nr, ((r0, l0), (r1, l1)) in enumerate(zip(ringen, ringen[1:])):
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
                # het schuine randje rond een kop krijgt het licht van die kop: anders staat er een donker lijntje omheen
                kx = L + .01 if koppen[0] and nr == 0 else L + .01 + max(b, h) * koppen[0] if koppen[1] and nr == len(ringen) - 2 else None
                if kx is not None:
                    st = (k_id, [(kx + (p - p0).dot(a) + b / 2, (p - p0).dot(c) + h / 2) for p in q])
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
              zij_foto=0., gewicht=None, rug=None, fotokl=(1, 1, 1), recht=False, wijk=None, scherp=None):
        """Plank uit een veelhoek in fotopunten: afgeschuinde voorkant met foto, zijkanten en rug van hout.
        scherp(u, v): waar de rand niet afgeschuind is, omdat daar een ander stuk hout tegenaan ligt."""
        ws = [0. if scherp and scherp(u, v) else 1. for u, v in poly]
        # de rand zit iets achter het voorvlak: daar moet hij op de lijn van de foto liggen
        q = [Vector((F.X(u), F.Z(v))) if recht else Vector(F.plek(u, v, y0 + fase * w)[::2]) for (u, v), w in zip(poly, ws)]
        opp = sum(a.x * b.y - b.x * a.y for a, b in zip(q, q[1:] + q[:1])) / 2
        if opp < 0:
            q.reverse()
            ws.reverse()
        n = len(q)
        binnen = []
        for i, p in enumerate(q):
            e0, e1 = (p - q[i - 1]).normalized(), (q[(i + 1) % n] - p).normalized()
            n0, n1 = Vector((-e0.y, e0.x)), Vector((-e1.y, e1.x))
            m = n0 + n1
            m = m / max(m.length_squared / 2, .45) if m.length > 1e-6 else n0
            binnen.append(p + m * fase * ws[i])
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
            s.los(r, uv, m_, k_, (kv, [(p.x - gx + .01, p.y - gz + .01) for p in (a2, b2, b, a)]), uit + Vector((0, -1, 0)))
            # Het voorste randje van de zijkant krijgt het licht van het voorvlak: anders is elke naad een zwarte streep.
            ys = [y0 + fase] + ([y0 + fase + zij_foto] if zij_foto else [y0 + fase + .02] if y1 - y0 > .06 else []) + [y1]
            for ya, yb in zip(ys, ys[1:]):
                if not zij_foto and len(ys) > 2 and ya == ys[0]:
                    r = [P(a, ya), P(b, ya), P(b, yb), P(a, yb)]
                    uv = [uv_snede(p) for p in (P(a, y0 + fase), P(b, y0 + fase))]
                    uv = [*uv, uv[1], uv[0]] if foto else [n_(om[i], .05), n_(om[i + 1], .05), n_(om[i + 1], .1), n_(om[i], .1)]
                    s.los(r, uv, m_, k_, (kv, [(p.x - gx + .01, p.y - gz + .01) for p in (a, b, b, a)]), uit)
                    continue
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
             verspring=0, gewicht=None, rug=True, delen=1, staand=False, rand_kl=None, naden=None):
        """Vlak bord met vier hoeken (lb, rb, ro, lo) en dikte. rijen: aantal planken onder elkaar (naad waterpas), naden: waar die naden zitten (0..1)."""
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
        ts = [0., *naden, 1.] if naden else [r / rijen for r in range(rijen + 1)]
        for r in range(rijen):
            t0, t1 = ts[r], ts[r + 1]
            n_ = s.nerf(hout, H / rijen if hout == 'paneel' and rijen == 1 and H < .45 else None)
            k_ = (kl[r] if isinstance(kl, list) else kl) or tint(.045)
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
        k_ = rand_kl or (kl[0] if isinstance(kl, list) else kl) or tint(.045)
        rnd = [(0, 0), (1, 0), (1, 1), (0, 1)]
        inn = [(fw, fh), (1 - fw, fh), (1 - fw, 1 - fh), (fw, 1 - fh)]
        om = 0.
        c = P(.5, .5, dik / 2)
        for i in range(4):
            j = (i + 1) % 4
            L = W if i % 2 == 0 else H
            zacht_ = min(fase + .02, dik)
            for (A, ka), (B_, kb), t0, t1 in (((inn, 0), (rnd, fase), 0, 0), ((rnd, fase), (rnd, zacht_), fase, 0), ((rnd, zacht_), (rnd, dik), zacht_, dik)):
                if kb - ka < 1e-5:
                    continue
                r = [P(*A[i], ka), P(*A[j], ka), P(*B_[j], kb), P(*B_[i], kb)]
                m = sum(r, Vector()) / 4 - c
                st = (kz, [(om, t0), (om + L, t0), (om + L, t1), (om, t1)]) if t1 else (kv, [(p * W, q_ * H) for p, q_ in (A[i], A[j], B_[j], B_[i])])
                s.los(r, [n_(om, ka / dik), n_(om + L, ka / dik), n_(om + L, kb / dik), n_(om, kb / dik)], mi, k_, st, m)
            om += L

    def lijst(s, secties, hout='ceder', kl=(1, 1, 1), koppen=(1, 1), kopkl=None, mi='Hout_Planken', gewicht=None):
        """Doorlopende lijst langs een kromme. secties: per plek de hoekpunten van de doorsnede, rondom. kl: kleur of functie van de lengte 0..1."""
        sec = [[Vector(p) for p in r] for r in secties]
        m = len(sec[0])
        mid = [sum(r, Vector()) / m for r in sec]
        om = [0.]
        for a, b in zip(mid, mid[1:]):
            om.append(om[-1] + (b - a).length)
        br = [max((r[(i + 1) % m] - r[i]).length for r in sec) for i in range(m)]
        dia = max((p - q).length for p in sec[0] for q in sec[0])
        k = s.kaart(om[-1] + 2 * dia + .06, max(sum(br), dia), gewicht)
        t0 = 0.
        nv = [s.nerf(hout, max(b, .02)) for b in br]
        for i in range(m):
            j = (i + 1) % m
            for a in range(len(sec) - 1):
                q = [sec[a][i], sec[a][j], sec[a + 1][j], sec[a + 1][i]]
                uit = sum(q, Vector()) / 4 - (mid[a] + mid[a + 1]) / 2
                k_ = [kl(om[a] / om[-1]), kl(om[a] / om[-1]), kl(om[a + 1] / om[-1]), kl(om[a + 1] / om[-1])] if callable(kl) else kl
                st = [(om[a], t0), (om[a], t0 + br[i]), (om[a + 1], t0 + br[i]), (om[a + 1], t0)]
                uv = [nv[i](om[a], 0), nv[i](om[a], 1), nv[i](om[a + 1], 1), nv[i](om[a + 1], 0)]
                nn = (q[1] - q[0]).cross(q[2] - q[0]) + (q[2] - q[0]).cross(q[3] - q[0])
                if nn.dot(uit) < 0:
                    q, uv, st, k_ = q[::-1], uv[::-1], st[::-1], k_[::-1] if isinstance(k_, list) else k_
                s.vlak(s.punten(q), uv, mi, k_, (k, st))
            t0 += br[i]
        for wel, r, buur, x0 in ((koppen[0], sec[0], mid[1], om[-1] + .02), (koppen[1], sec[-1], mid[-2], om[-1] + .04 + dia)):
            if not wel:
                continue
            c = sum(r, Vector()) / m
            d = (c - buur).normalized()
            e1 = (r[1] - r[0]).normalized()
            e2 = d.cross(e1)
            tx = R.randrange(8)
            uv = [((tx + .5 + .8 * (p - c).dot(e1) / dia) * 256 / 2048, 1 - (2016 + 50 * (p - c).dot(e2) / dia) / 2048) for p in r]
            k0 = kl(0. if r is sec[0] else 1.) if callable(kl) else kl
            s.los(r, uv, mi, tuple(a * b for a, b in zip(k0, kopkl or KOPS.get(hout, (1, 1, 1)))),
                  (k, [(x0 + dia / 2 + (p - c).dot(e1), dia / 2 + (p - c).dot(e2)) for p in r]), d)

    # -- ronde vormen
    def draai(s, p0, p1, profiel, seg=20, mi='Hout_Planken', kl=(1, 1, 1), uvf=None, st_kl=None, dicht=(1, 1), glad=True,
              kop=None, gewicht=None, boog=1., oog=False, vloei=False):
        """Omwentelingslichaam langs p0 -> p1. profiel: [(t langs de as 0..1, straal)]. uvf(l, hoek 0..1, t) -> uv.
        vloei: de kleurfunctie kl(t, hoek) geldt per hoekpunt, zodat een verloop geen trapjes krijgt."""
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
                k_ = kl(profiel[i][0], a0) if callable(kl) else kl
                if callable(kl) and vloei:
                    k_ = [kl(profiel[i][0], a0), kl(profiel[i][0], a1), kl(profiel[i + 1][0], a1), kl(profiel[i + 1][0], a0)]
                if nn.dot(uit) < 0:
                    f, uv, st = f[::-1], uv[::-1], st[::-1]
                    k_ = k_[::-1] if isinstance(k_, list) else k_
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
        uvf = uvf or (lambda l, h: (l * PX * 1.0, 1 - (1346 + 60 * h) / F.ROND_H))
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
                k_ = kl(i, j) if callable(kl) else kl          # een kleur, of een lijst met een kleur per hoek
                f = [idx[i][j], idx[i + 1][j], idx[i + 1][j + 1], idx[i][j + 1]]
                uv = uvf(i, j)
                t = [st(i, j), st(i + 1, j), st(i + 1, j + 1), st(i, j + 1)]
                if naar is not None:
                    q = [Vector(s.v[x]) for x in f]
                    n = (q[1] - q[0]).cross(q[3] - q[0]) + (q[3] - q[2]).cross(q[1] - q[2])
                    r = naar(sum(q, Vector()) / 4) if callable(naar) else Vector(naar)
                    if n.dot(r) < 0:
                        f, uv, t, k_ = f[::-1], uv[::-1], t[::-1], k_[::-1] if isinstance(k_, list) else k_
                s.vlak(f, uv, mi, k_, (nk, t), glad)

    def deel(s, kies):
        """Haalt de vlakken waarvan het midden aan kies(punt) voldoet eruit en geeft ze terug als eigen MB."""
        n, delen = MB(s.gewicht), {True: ([], {}), False: ([], {})}
        for k, f in enumerate(s.f):
            delen[bool(kies(sum((Vector(s.v[i]) for i in f), Vector()) / len(f)))][0].append(k)
        oud = {a: getattr(s, a) for a in ('v', 'f', 'mi', 'sm', 'uv', 'kl', 'st')}
        for mb, w in ((n, True), (s, False)):
            nr, om = delen[w]
            mb.v, mb.f = [], []
            for k in nr:
                for i in oud['f'][k]:
                    if i not in om:
                        om[i] = len(mb.v)
                        mb.v.append(oud['v'][i])
                mb.f.append(tuple(om[i] for i in oud['f'][k]))
            for a in ('mi', 'sm', 'uv', 'kl', 'st'):
                setattr(mb, a, [oud[a][k] for k in nr])
        return n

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
    # de echte maat van elke kaart, zodat er nooit iets over de rand van de buurkaart valt
    laag, top = np.full((len(k), 2), np.inf), np.full((len(k), 2), -np.inf)
    for _, krt, st in LICHT_OBJ:
        np.minimum.at(laag, krt, st)
        np.maximum.at(top, krt, st)
    leeg = ~np.isfinite(laag[:, 0])
    laag[leeg], top[leeg] = 0, 0
    k[:, :2] = np.maximum(top - laag, .004)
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
        q = (st - laag[krt]) * g * lo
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
            k = smooth01(-.40, .48, z)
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


OOG_FOTO = Vector((F.OOG_RECHTS[0], -F.AFSTAND, F.OOG_RECHTS[1]))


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
# Zoveel zakt het bakdek per eenheid naar achteren, gemeten langs de lijn waar het op de foto tegen de boord komt. Alleen bij het begin hangt
# de verre hoek duidelijk door, voorin loopt het juist een fractie op.
HEL_BAK = lijn([(4.39, .0283), (4.47, .0283), (4.62, .0143), (4.76, .0103), (5.06, .0067), (5.5, .0049), (5.9, .0055), (6.18, .0024), (6.45, 0.), (7.03, .005), (7.48, .008), (7.8, .004),
                (8.18, -.012), (8.62, -.02), (9.1, -.03)])
HEL_SCHOT = .0215                           # de zware regel boven het schot onder de bak


def bak(x, y=0.):
    """Bovenkant van het bakdek op diepte y."""
    return Z_BAK(x) - HEL_BAK(x) * max(0., y - .19)


# Bovenrand van de boord: (vanaf X, tot X, lijn X -> Z)
# bovenkant van de potdeksel in de foto: in de kuil een roodbruine plank met een lichte lat eronder, op de bak alleen de lat
DEKSEL_KUIL = [(3195, 1072), (3300, 1071), (3640, 1070), (4060, 1066), (4400, 1061.5), (4640, 1057.5), (4980, 1058), (5034, 1058)]
DEKSEL_BAK = [(5036, 971), (5380, 963.5), (5640, 957.5), (5900, 950.2), (6210, 941), (6380, 937), (6600, 931.6), (6780, 926), (6940, 920.6), (7040, 918.8)]
_kuil = [op_huid(u, v + 11.5) for u, v in DEKSEL_KUIL]
_bak = [op_huid(u, v + 4) for u, v in DEKSEL_BAK] + [F.plek(7110, 919, .02)]
X_STAP = (_kuil[-1][0] + _bak[0][0]) / 2
_achter = lijn([(-13, 5.45), (F.X(430), 5.33), (F.X(600), 5.20), (F.X(760), 5.12), (F.X(1500), 4.93), (X_BREUK, 4.70)])
def op_lijn(punten, dv, x0, x1, n=70):
    """Lijn X -> Z langs de verre boord die in de foto op de lijn (u, v + dv) ligt, ook waar de boord naar de steven toe buigt."""
    uit = []
    for i in range(n + 1):
        x, z = x0 + (x1 - x0) * i / n, 4.6
        for _ in range(9):
            y = half_w(x, z)
            u = F.beeld(x, y, z)[0]
            z = F.plek(u, F.tussen(punten, u) + dv, y)[2]
        uit.append((x, z))
    return uit


BOORD = [(-20., X_BREUK, lijn([(x, min(_achter(x), over_rand(x, max(half_w(x, 5.1), 1.7)) - .036)) for x in [-13 + (X_BREUK + 13) * i / 40 for i in range(41)]])),
         (X_BREUK, X_STAP, lijn([(p[0], p[2]) for p in _kuil])),
         (X_STAP, 20., lijn(op_lijn(DEKSEL_BAK + [(7110, 917.4), (7500, 911)], 4, X_STAP - .1, 9.7)))]


def boord(X):
    for a, b, f in BOORD:
        if X < b:
            return f(X)
    return BOORD[-1][2](X)


# Poorten in de boord: (u0, v0, u1, v1) van de opening in de foto. De eerste drie zijn geschutpoorten.
POORTEN = []
for u0, v0, u1, v1 in ((3566, 1254, 3647, 1318), (4199, 1241, 4276, 1311), (4831, 1226, 4906, 1297),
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
# Naden in de boord boven het bakdek, (u, v) op de foto. De planken lopen daar met het dek mee.
NAAD_BAK = [lijn([op_huid(u, v)[::2] for u, v in p]) for p in (
    [(5040, 1030.7), (5253, 1027.7), (5453, 1025), (5693, 1023.5), (5793, 1021.3), (6020, 1017.8), (6213, 1013.2), (6360, 1011.5), (6540, 1008.3), (6740, 1005.6),
     (6940, 1002), (7033, 1000.7)],
    [(5040, 1001.7), (5207, 999.3), (5400, 996), (5693, 992), (5793, 989.8), (6020, 983.9), (6213, 980), (6357, 977), (6540, 973.3), (6740, 969.6), (6940, 964.3),
     (7057, 962.7)])]


# Kleur van die drie planken langs hun lengte, van onder naar boven: (x, rood, groen, blauw), naast de foto gemeten.
KL_BOORD_BAK = (
    ((4.45, .70, .63, .64), (4.8, .77, .65, .65), (5.2, .87, .71, .74), (5.55, .96, .76, .77), (6.6, 1.36, .94, .91), (6.9, 1.39, 1.02, .99), (7.15, 1.29, 1.05, 1.04),
     (8.3, 1.39, 1.24, 1.44), (8.6, 1.32, 1.21, 1.44), (8.9, 1.18, 1.13, 1.35), (9.25, 1.28, 1.29, 1.54)),
    ((4.45, .57, .48, .54), (4.8, .58, .50, .56), (5.2, .62, .53, .58), (5.55, .72, .61, .65), (6.6, .80, .64, .69), (6.9, .83, .64, .72), (7.15, .88, .73, .85),
     (8.3, .99, .87, 1.12), (8.6, 1.12, .99, 1.31), (8.9, 1.20, 1.08, 1.47), (9.25, .98, .88, 1.05)),
    ((4.45, .59, .51, .62), (4.8, .72, .65, .82), (5.2, 1.00, .87, 1.04), (5.55, .90, .83, .92), (6.6, 1.03, .80, .89), (6.9, 1.14, .91, 1.00), (7.15, 1.00, .88, .95),
     (8.3, 1.35, 1.18, 1.58), (8.6, 1.51, 1.30, 1.78), (8.9, 1.50, 1.35, 1.80), (9.25, 1.11, 1.07, 1.33)))
RAND_BAK = []                               # bovenrand van de bovenste plank, daar ligt de lat op


def bakrand(x):
    """Hoogte op de huid net onder het bakdek, en voor het begin van de bak de naad die daar te zien is."""
    return 4.367 if x < 4.42 else bak(x, half_w(x, Z_BAK(x))) - .020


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
        # In het ruim loopt de binnenhuid vlak langs de vollere buitenhuid: daar liggen de vaten tot in de punt.
        ruim = lambda z: 1 - smooth01(1.45, 1.76, z)
        ruim_a = lambda z: 1 - smooth01(2.25, 2.6, z)      # achterin ook in het tussendek: op de foto wijkt de huid daar achter de snede weg
        if binnenkant:
            xa_ = lambda z: x_aft(z) + (x_aft_b(z) + .06 - x_aft(z)) * ruim_a(z)
            xf_ = lambda z: x_fwd(z) + (x_fwd_b(z) - .06 - x_fwd(z)) * ruim(z)

        def binnen_y(X, z, y):
            k = max(ruim(z), ruim_a(z) * (1 - smooth01(-10.1, -9.5, X)))
            if k <= 0:
                return min(y, ruimte(X, z)) if X < -10.4 else y
            w = max(y, buiten_w(X, z) - .028)
            if X > x_fwd(z) or X < x_aft(z):      # achter de stevens langs
                w = max(w, .215)
            return min(y + (w - y) * k, ruimte(X, z))

        def ruimte(X, z, e=.04):               # zo ver mag de binnenhuid naar buiten zonder door de buitenhuid te steken
            return min(buiten_w(X - e, z - e), buiten_w(X + e, z - e)) - .012

        def pt(X, z):
            sl = (round(X, 4), round(z, 4))
            if sl not in cache:
                cache[sl] = len(mb.v)
                p = huidpunt(X, z, dik)
                # vooraan loopt hij tot tegen de achterkant van de steven, die daar .19 dik is
                onder_ = .195 + (.034 - .195) * smooth01(4.2, 4.3, z) if X > 0 else .034
                mb.v.append((p.x, max(binnen_y(X, z, p.y), onder_), p.z) if binnenkant else (X, max(buiten_w(X, z), .303), z))      # de stevens zijn .30 dik: de huid sluit erachter aan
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
            gaten = [p if binnenkant else (p[0] - .035, p[1] + .035, p[2] - .035, p[3] + .035) for p in POORTEN]
            gaten = [p for p in gaten if p[2] < z1 and p[3] > z0]
            merk += [('x', x) for p in gaten for x in p[:2]] + ([('x', 8.0)] if binnenkant and z1 > 2.9 else [])
            merk += [('d', d_) for d_ in (.045, .10, .18, .28)]        # vlak achter de voorsteven buigt de huid scherp om
            merk += [('h', d_) for d_ in (.03, .08, .16, .27)]         # en bij de spiegel ook
            X = lambda m, z: (xa_(z) + m[1] * (xf_(z) - xa_(z))) if m[0] == 'u' else xf_(z) - m[1] if m[0] == 'd' else xa_(z) + m[1] if m[0] == 'h' else min(max(m[1], xa_(z)), xf_(z))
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
                rand = bakrand if binnenkant and mid > X_STAP else next(f for x0, x1, f in BOORD if mid < x1)
                for s0, s1 in stukken:
                    if s1 - s0 < 1e-3:
                        continue
                    hoek = []
                    for m, z in ((m0, s0), (m1, s0), (m1, s1), (m0, s1)):
                        h_ = z                  # de spiegel staat schuin: op een lagere hoogte begint de huid iets verder naar voren
                        for _ in range(6):
                            h_ = min(z, rand(X(m, h_)) + (.022 if not binnenkant and mid < X_BREUK else 0.))      # tot achter de potdeksel
                        hoek.append((X(m, h_), h_))
                    if max(hoek[2][1] - hoek[1][1], hoek[3][1] - hoek[0][1]) < 1e-3:
                        continue
                    idx = [pt(*h) for h in hoek]
                    if len(set(idx)) < 3:
                        continue
                    zacht = (.115 if zm > 4.3 else .045 if r % 3 else 0.) if binnenkant and zm > 3.3 and mid < -9.2 else (.115 if zm > 3.82 else .045) if binnenkant and 3.2 < zm < 4.66 and mid > 8. else 0.
                    uv = [n_(x, zacht + (1 - 2 * zacht) * (1 - (z - z0) / (z1 - z0))) for x, z in hoek]
                    s_ = [st(x, z) for x, z in hoek]
                    q = [Vector(mb.v[i]) for i in idx]
                    nn = (q[1] - q[0]).cross(q[2] - q[0]) + (q[2] - q[0]).cross(q[3] - q[0])
                    c = sum(q, Vector()) / 4
                    naar = Vector((min(max(c.x, -8.5), 6.5), 0, 3.)) - c
                    if not binnenkant:
                        naar = -naar
                    if nn.dot(naar) < 0:
                        idx, uv, s_ = idx[::-1], uv[::-1], s_[::-1]
                    mb.vlak(idx, uv, 'Hout_Planken', k_, (kid, s_), True)
        if binnenkant:
            binnen_mb = mb
            # boord boven het bakdek
            boven_ = [bakrand, *NAAD_BAK, BOORD[2][2]]
            xs = [X_STAP + (7.6 - X_STAP) * i / 9 for i in range(9)] + [7.6 + 1.35 * i / 11 for i in range(12)]
            m_ = len(xs)
            with eigen_toeval(17, 0):
                for k in range(3):
                    def P(i, j):
                        z = boven_[k + j](xs[min(i, m_ - 1)])
                        x = xs[i] if i < m_ else x_fwd(z) - (.28, .18, .10, .045, 0.)[i - m_]
                        z = boven_[k + j](x) - (.012 if k + j == 0 else 0.)
                        return Vector((x, max(binnen_y(x, z, huidpunt(x, z, dik).y), .034) - .002, z))
                    n_, langs = mb.nerf('huid'), [lijn([(q[0], q[c]) for q in KL_BOORD_BAK[k]]) for c in (1, 2, 3)]

                    def kleur(i, j):
                        # de kleur hierboven is al de hele kleur: het verloop van de rest van de huid gaat eraf
                        p = [P(a, b) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                        return [tuple(f(q.x) / v for f, v in zip(langs, w)) for q, w in zip(p, kleurverloop('Romp_Huid', np.array(['Hout_Planken'] * 4), np.array(p)))]
                    mb.rooster(P, lambda i, j: [n_(P(a, b).x, 1 - b) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], m_ + 4, 1, 5.75, .16, 'Hout_Planken',
                               kleur, naar=(0, -1, 0), gewicht=1., st=lambda i, j: (P(i, j).x - X_STAP, .15 * j + .005))
                RAND_BAK[:] = [P(i, 1) for i in range(m_ + 5)]
    # vlakke bodem en platte spiegel van de buitenhuid, gangen van boord naar boord
    zb = buiten[0]
    k = mb.kaart(17.5, 3.4, .3)
    for i in range(ns):
        x0, x1 = [x_aft_b(zb) + (x_fwd_b(zb) - x_aft_b(zb)) * j / ns for j in (i, i + 1)]
        n = 9
        for r in range(n):
            q = [(x, .27 + (max(buiten_w(x, zb), .303) - .27) * t, zb) for x, t in ((x0, r / n), (x0, (r + 1) / n), (x1, (r + 1) / n), (x1, r / n))]
            n_ = BODEM.setdefault(r, mb.nerf('ceder'))
            mb.los(q, [n_(p[0], .06 + .88 * t) for p, t in zip(q, (0, 1, 1, 0))], 'Hout_Planken', (.94, .88, .82), (k, [(p[0] + 9., p[1]) for p in q]), (0, 0, -1))
    # de naad tussen de kiel en de bodem dicht: anders kijk je van achteren door de open vakken heen
    k = mb.kaart(17.5, .16, .4)
    for i in range(24):
        x0, x1 = [-9.3 + 16.6 * j / 24 for j in (i, i + 1)]
        q = [(x0, .285, -.05), (x1, .285, -.05), (x1, .285, zb + .002), (x0, .285, zb + .002)]
        mb.los(q, [BODEM[0](p[0], .95 if p[2] < 0 else .5) for p in q], 'Hout_Planken', (.94, .88, .82), (k, [(p[0] + 9.31, p[2] + .055) for p in q]), (0, 1, 0))
    # dezelfde bodem van boven, achter de vakken boven de kiel
    k = mb.kaart(15., .5)
    for i in range(30):
        x0, x1 = [F.X(1900) + (F.X(6560) - F.X(1900)) * j / 30 for j in (i, i + 1)]
        q = [(x0, .10, zb + .003), (x1, .10, zb + .003), (x1, .48, zb + .003), (x0, .48, zb + .003)]
        mb.los(q, [BODEM[0](p[0], .06 + 1.8 * p[1]) for p in q], 'Hout_Planken', (.94, .88, .82), (k, [(p[0] - F.X(1900) + .01, p[1] + .01) for p in q]), (0, 0, 1))
    k = mb.kaart(1.95, 3.0, .4)
    zs = buiten[:1] + [z for z in buiten[1:] if z < 2.9]
    for z0, z1 in zip(zs, zs[1:]):
        n_ = mb.nerf('ceder')
        kl_ = tint(.10, (1.0, .95, .90))
        # begint binnen in de stevens, anders loopt er een streep over de snede
        q = [(x_aft_b(z0), .26, z0), (x_aft_b(z0), max(buiten_w(x_aft_b(z0), z0), .303), z0), (x_aft_b(z1), max(buiten_w(x_aft_b(z1), z1), .303), z1), (x_aft_b(z1), .26, z1)]
        mb.los(q, [n_(p[1] * 1.3, 1 - t) for p, t in zip(q, (0, 0, 1, 1))], 'Hout_Planken', kl_, (k, [(p[1], p[2]) for p in q]), (-1, 0, 0))
    k, kz = mb.kaart(1.98, 2.62, .4), mb.kaart(2.62, .1, .4)
    zs = [zs[-1], 3.0] + [3.0 + .19 * i for i in range(1, 13)] + [5.33]
    wijk_ = lambda z: x_aft(z) - (.05 if z < 2.95 else .10)
    breed_ = lambda z: max(buiten_w(x_aft_b(z), z), .303)
    for z0, z1 in zip(zs, zs[1:]):
        n_, kl_ = mb.nerf('ceder'), tint(.08, (.80, .72, .68))
        q = [(wijk_(z0), .26, z0), (wijk_(z0), breed_(z0), z0), (wijk_(z1), breed_(z1), z1), (wijk_(z1), .26, z1)]
        mb.los(q, [n_(p[1] * 1.3, 1 - t) for p, t in zip(q, (0, 0, 1, 1))], 'Hout_Planken', kl_, (k, [(p[1], p[2] - zs[0]) for p in q]), (-1, 0, 0))
        q = [(wijk_(z0), breed_(z0), z0), (x_aft_b(z0) + .012, breed_(z0), z0), (x_aft_b(z1) + .012, breed_(z1), z1), (wijk_(z1), breed_(z1), z1)]
        mb.los(q, [n_(p[0], .5) for p in q], 'Hout_Planken', kl_, (kz, [(p[2] - zs[0], p[0] - wijk_(p[2])) for p in q]), (0, 1, 0))
    # het achterdek sluit aan op de spiegel
    n_, k = mb.nerf('dek'), mb.kaart(1.7, .22, .5)
    q = [(x_aft(5.2) + d_, y, achter(x_aft(5.2), y) - .012) for d_, y in ((.05, .28), (-.14, .28), (-.14, 1.9), (.05, 1.9))]
    mb.los(q, [n_(p[1], .5 + (p[0] - x_aft(5.2)) * 2) for p in q], 'Hout_Dek', (.88, .80, .80), (k, [(p[1] - .28, p[0] - x_aft(5.2) + .15) for p in q]), (0, 0, 1))
    # tussen het eind van de gangen en de voorsteven zat een open kier
    tot = lijn([(2.2, 8.80), (2.4, 8.90), (2.6, 9.00), (2.8, 9.12), (3.0, 9.20), (3.2, 9.18), (3.4, 9.22), (3.6, 9.27), (3.8, 9.31), (4.0, 9.35), (4.2, 9.40), (4.45, 9.47)])
    hs, k = [2.2 + .15 * i for i in range(16)], mb.kaart(.85, 2.3)
    for z0, z1 in zip(hs, hs[1:]):
        n_ = mb.nerf('ceder')
        q = [(x_fwd_b(z0) - .02, .302, z0), (tot(z0), .298, z0), (tot(z1), .298, z1), (x_fwd_b(z1) - .02, .302, z1)]
        mb.los(q, [n_(p[0], 1 - (p[2] - z0) / (z1 - z0)) for p in q], 'Hout_Planken', tint(.08, (1.02, .98, .92)), (k, [(p[0] - 8.68, p[2] - 2.2) for p in q]), (0, 1, 0))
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
            q = [(x_aft(z0) - .095, spiegel(z0) + .012, z0), (x_aft(z0) + .03, spiegel(z0) + .012, z0), (x_aft(zt) + .03, spiegel(zt) + .012, zt), (x_aft(zt) - .095, spiegel(zt) + .012, zt)]
            n_ = mb.nerf('huid')
            mb.los(q, [n_(p[0], 1 - (p[2] - z0) / .12) for p in q], 'Hout_Planken', (.16, .15, .17), (mb.kaart(.3, .13), [(p[0] - q[3][0] + .02, p[2] - z0) for p in q]), (0, -1, 0))
        zt = min(zt, boord(x_aft(zt)) - .02)
        if z0 >= 3.45 and zt > z0 + .01:
            q = [(x_aft(z) + dx_, half_w(x_aft(z) + max(dx_, 0), z) + .017, z) for z, dx_ in ((z0, -.098), (z0, .030), (zt, .030), (zt, -.098))]
            n_ = mb.nerf('huid')
            mb.los(q, [n_(p[0], 1 - (p[2] - z0) / .12) for p in q], 'Hout_Planken', (.30, .18, .13) if z0 > 3.95 else (.060, .042, .034), (mb.kaart(.2, .13), [(p[0] - q[3][0] + .02, p[2] - z0) for p in q]), (0, -1, 0))
    # potdeksel op de rand van de boord, met een lichte lat langs de binnenkant
    def rand_langs(xs, f, z0, z1, d0, d1, hout, kl):
        """Lijst langs de boord: van z0 tot z1 boven f(x), van d0 binnen tot d1 buiten de binnenhuid. xs: plaatsen langs X, of de punten zelf."""
        sec = []
        for i, x in enumerate(xs):
            if f is None:
                p, a, b = x, xs[max(i - 1, 0)], xs[min(i + 1, len(xs) - 1)]
                t = Vector((b.x - a.x, b.y - a.y, 0)).normalized()
            else:
                z, e = f(x), .03
                t = Vector((2 * e, half_w(x + e, z) - half_w(x - e, z), 0)).normalized()
                p = Vector((x, half_w(x, z), z))
            nr = Vector((-t.y, t.x, 0))
            sec.append([p + nr * d + Vector((0, 0, h)) for d, h in ((d0, z0), (d0, z1), (d1, z1), (d1, z0))])
        mb.lijst(sec, hout, kl, koppen=(1, 1))
    fijn = lambda a, b, stap: [a + (b - a) * i / max(2, int(math.ceil((b - a) / stap))) for i in range(max(2, int(math.ceil((b - a) / stap))) + 1)]
    licht_ = (1.12, 1.10, 1.14)
    f = BOORD[0][2]
    rand_langs(fijn(x_aft(5.3) + .02, X_BREUK, .4), f, .0, .030, -.008, .105, 'ceder', (1, .95, .9))
    f, px = BOORD[1][2], lambda x: (1 + half_w(x, 4.5) / F.AFSTAND) / 315          # maat van een fotopunt op de boord
    xs = fijn(X_BREUK, X_STAP, .4)
    rand_langs(xs, f, 3.0 * px(0), 11.6 * px(0), -.001, .105, 'ceder', (.80, .78, .92))
    rand_langs(xs, f, -4.6 * px(0), 3.0 * px(0), -.005, .018, 'grenen', licht_)
    # op de bak volgt de lat de bovenste plank, dan is zijn schaduw overal even breed
    in_foto = lambda p: F.beeld(*p)[0]
    i_ = next(i for i, p in enumerate(RAND_BAK) if in_foto(p) > 7093)
    a, b = RAND_BAK[i_ - 1:i_ + 1]
    knik = a.lerp(b, (7093 - in_foto(a)) / (in_foto(b) - in_foto(a)))
    voor_, na_ = RAND_BAK[:i_] + [knik], [knik] + RAND_BAK[i_:]
    om = [0.]
    for a, b in zip(voor_, voor_[1:]):
        om.append(om[-1] + (b - a).length)
    bij = lijn([(l / om[-1], p.x) for l, p in zip(om, voor_)])                              # deel van de lengte -> x
    langs = [lijn([(4.0, 1.18), (5.2, 1.18), (6.9, 1.38), (8.7, .74), (9.3, .74)]), lijn([(4.0, 1.54), (5.2, 1.50), (6.9, 1.21), (8.7, .68), (9.3, .68)]),
             lijn([(4.0, 2.28), (5.2, 2.20), (6.9, 1.48), (8.7, .92), (9.3, .92)])]
    rand_langs(voor_, None, -4.2 * px(6.), 4.0 * px(6.), -.017, .008, 'grenen', lambda l: tuple(f(bij(l)) for f in langs))
    rand_langs(voor_, None, .0, 4.0 * px(6.) - .001, .006, .093, 'ceder', (.86, .74, .68))
    # waar de boegspriet door de boord gaat eindigen de planken schuin tegen donker hout
    with eigen_toeval(22, 0):
        rand_langs(na_, None, -4.2 * px(6.), 4.0 * px(6.), -.019, .093, 'noten', (.72, .76, .62))
        eind = [(7094, 924), (7088, 930.5), (7078, 941), (7069, 951), (7063, 960), (7057, 977), (7050, 994)]
        naar_oog = lambda p, s: Vector(p) + (OOG_FOTO - Vector(p)).normalized() * s
        n_, k = mb.nerf('noten'), mb.kaart(.35, .32)
        P = [[naar_oog(op_huid(u, v), s) for u, s in ((u0, .0), (u0, .035), (min(u0 + 34, 7120), .035), (min(u0 + 68, 7150), .035))] for u0, v in eind]
        for j, (r, q) in enumerate(zip(P, P[1:])):
            for i in range(3):
                f = [r[i], r[i + 1], q[i + 1], q[i]]
                st = [(.02 + .1 * a, .02 + .045 * b) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                mb.los(f, [n_(b * .05, .15 + .25 * a) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], 'Hout_Planken',
                       ((.16, .11, .07), (.22, .17, .11), (.36, .32, .20), (.50, .48, .30), (.55, .52, .30), (.55, .52, .30))[j], (k, st), (-.5, -1, 0))
    # staande lat en donkere kopse kant op de trede tussen kuil en bak
    y_ = half_w(X_STAP, 4.7)
    a, b = F.plek(5037.5, 976, y_ - .006), F.plek(5030, 1063, y_ - .006)
    mb.lijst([[(p[0] + dx_, y_ + dy_, p[2]) for dx_, dy_ in ((-.013, -.012), (.013, -.012), (.013, .02), (-.013, .02))] for p in (a, b)], 'grenen', licht_)
    a, b = F.plek(5028, 968, y_ + .05), F.plek(5021, 1062, y_ + .05)
    mb.lijst([[(p[0] + dx_, y_ + dy_, p[2]) for dx_, dy_ in ((-.014, .0), (.014, .0), (.014, .05), (-.014, .05))] for p in (a, b)], 'ceder', (.27, .36, .60))
    # Onder de bak is de wand op de foto donkerder in de schaduw en feller in de zon dan de rest: een eigen onderdeel met een eigen lamp.
    boeg = mb.deel(lambda c: c.x > 8.0 and 1.74 < c.z < bakrand(c.x))
    with eigen_toeval(19, 404):
        for i, f in enumerate(boeg.f):
            z = sum(boeg.v[j][2] for j in f) / len(f)
            x = sum(boeg.v[j][0] for j in f) / len(f)
            g = float(np.interp(z, (3.7, 4.2), (1., .60)) * np.interp(x, (8.2, 8.7), (.78, 1.)))
            boeg.kl[i] = tuple(a * b * g for a, b in zip(tint(.04) if z > 2.97 else (1, 1, 1), (1.06, 1.02, .78)))
    boeg.build('Romp_Huid_Boeg', C_ROMP)
    ob = mb.build('Romp_Huid', C_ROMP)
    return ob


# ------------------------------------------------------------------ platen in de snede
# hart van de binnensteven als (v, u): rechts daarvan ligt de buitensteven ertegenaan
MIDDEN_STEVEN = [(1100, 7110), (1180, 7117), (1410, 7060), (1600, 6996), (1768, 6932), (1944, 6855), (2096, 6766), (2194, 6695), (2302, 6583), (2366, 6482), (2412, 6370), (2440, 6300)]


def bouw_snede():
    # binnenste en buitenste voorsteven, voet, kiel en de lichte lijst ertussen
    mb = MB()
    for naam in ('zaathout', 'kiel', 'kielplank', 'vloerrand_achter', 'vloerrand_midden', 'voet', 'binnensteven', 'latje',
                 'buitensteven', 'knie'):
        y0, y1, hout, poly = F.PLATEN[naam]
        dun = naam in ('kielplank', 'latje', 'vloerrand_achter', 'vloerrand_midden')
        # klein verschil in licht tussen de foto en de lampen hier
        fk = {'voet': 1.27, 'zaathout': .78, 'buitensteven': 1.1, 'knie': 1.05}.get(naam, 1.)
        if naam == 'latje':                   # dun licht latje dat in de steven is ingelegd
            n_, m_ = mb.nerf('grenen'), len(poly) // 2
            boven = [Vector(F.plek(u, v, -.0012)) for u, v in poly[:m_]]
            onder = [Vector(F.plek(u, v, -.0012)) for u, v in poly[m_:][::-1]]
            onder = [b.lerp(o, 1 - .42 * smooth01(10, m_ - 1, i)) for i, (b, o) in enumerate(zip(boven, onder))]      # wordt naar boven toe smaller
            om = [0.]
            for a, b in zip(boven, boven[1:]):
                om.append(om[-1] + (b - a).length)
            k, diep_ = mb.kaart(om[-1] + .01, .22), Vector((0, .016, 0))
            for i in range(m_ - 1):
                j = i + 1
                u4 = [om[i], om[j], om[j], om[i]]
                for r_, (q, naar) in enumerate((([onder[i], onder[j], boven[j], boven[i]], (0, -1, 0)), ([boven[i], boven[j], boven[j] + diep_, boven[i] + diep_], (0, 0, 1)),
                                                ([onder[i], onder[j], onder[j] + diep_, onder[i] + diep_], (0, 0, -1)))):
                    s4 = [.08 * r_ + d_ for d_ in (0, 0, .06, .06)]
                    mb.los(q, [n_(x, .35 + 4 * (t - .08 * r_)) for x, t in zip(u4, s4)], 'Hout_Planken', (.44, .46, .50), (k, list(zip(u4, s4))), naar)
            continue
        if naam == 'kiel':
            y0 = -.003
        if naam in ('buitensteven', 'knie'):
            y0 = .0015                        # één vlak: op de foto is de naad ertussen niet te zien
        poly = F.rond(poly) if naam in ('binnensteven', 'buitensteven', 'knie') else poly
        mb.plaat(poly, y0, y1, hout, .006 if dun else .010 if naam == 'zaathout' else .005 if naam in ('kiel', 'voet') else .0012 if naam in ('buitensteven', 'knie') else .004, zij_foto=.17 if naam == 'binnensteven' else 0.,
                 rug=lambda x, z: .06 if x > F.X(7180) and z > F.Z(1262) else 0., fotokl=(fk, fk, fk),
                 scherp={'binnensteven': lambda u, v: u < 5968 or v < 2424 and u > F.tussen(MIDDEN_STEVEN, v), 'zaathout': lambda u, v: v < 2433}.get(naam))
    mb.build('Romp_Kiel_en_Stevens', C_ROMP)

    mb = MB()
    for naam in ('roer', 'spiegelplank', 'spiegellas', 'spiegelkop', 'roersteven', 'opvulhout_licht', 'opvulhout_donker'):
        y0, y1, hout, poly = F.PLATEN[naam]
        mb.plaat(poly, y0, y1, hout, .016 if naam == 'roer' else .003 if naam.startswith('opvulhout') else .010, fotokl=(1.15, 1.15, 1.12) if naam == 'roer' else (1, 1, 1),
                 kl={'spiegelplank': (.25, .22, .25)}.get(naam),
                 zij_foto={'spiegellas': .30}.get(naam, 0.), wijk=(lambda x, z: .17 if x > F.X(845) and 1.90 < z < 2.85 else 0.) if naam == 'roersteven' else None)
    # hoekje van het opvulhout tot tegen de kop van het tussendek
    mb.plaat([(965, 1900.4), (981, 1889.9), (990.5, 1899), (991.6, 1911), (986.7, 1914.7), (986.4, 1922), (978, 1916)], .0004, .010, 'grenen', .0015)
    # donkere vulling achter de naad tussen roer en achtersteven
    mb.plaat([(622, 1446), (650, 1450), (700, 1552), (716, 1570), (735, 1612), (760, 1618), (780, 1618), (806, 1720), (850, 1820), (905, 1915),
              (1010, 2030), (1070, 2270), (1060, 2380), (1078, 2522), (1050, 2510), (1000, 2360), (940, 2215), (860, 2010), (790, 1840), (735, 1700),
              (660, 1520)], .03, .28, 'noten', .004, foto=False, kl=(.35, .30, .28))
    # De gezaagde ronding op het opvulhout: licht kops hout naar voren.
    poly = F.LAT_BOVEN + F.LAT_ONDER[::-1]
    # de achterkant wijkt: vanaf de foto zie je de bovenkant van deze lat niet, het vat begint er meteen achter
    mb.plaat(poly, -.004, .30, 'ceder', .0025, kl=(.42, .34, .30), wijk=lambda x, z: .085, rug=lambda x, z: .10 + .075 * smooth01(F.X(2040), F.X(2110), x))
    # De spiegel loopt achter het voorste raam door tot de verre hoek, iets teruggelegd.
    for naam, kl in (('spiegelplank', (.62, .56, .60)), ('spiegellas', (.62, .56, .60)), ('spiegelkop', (.62, .56, .60))):
        poly = F.PLATEN[naam][3]
        q = sorted(poly, key=lambda p: p[1])
        rug = [p for p in poly]
        # zet de binnenrand .12 naar achteren
        gem = lambda v: (F.U(x_aft(F.Z(v))))
        r = [((u - 38) if u > gem(v) - 60 else u, v) for u, v in rug]
        i0 = len(mb.v)
        mb.plaat(r, .33, 1.86, 'ceder', .004, foto=False, kl=kl, recht=True)
        mb.v[i0:] = [(x, min(y, buiten_w(x_aft_b(z) + .001, z) - .02) if y > 1 else y, z) for x, y, z in mb.v[i0:]]
        mb.v[i0:] = [(x, y, z + smooth01(5.05, 5.35, z) * (.033 - .093 * (y - .33) / 1.53)) for x, y, z in mb.v[i0:]]      # de bovenkant loopt af naar de verre boord
    # lichte bovenrand van de hekbalk
    b_, o_ = [(430, 788), (463, 799), (504, 810), (562, 830), (610, 847), (644, 865)], [(430, 797), (490, 814), (530, 827), (590, 846), (634, 866)]
    yk_ = lambda u: 10 * (-5.30 / ((u - 4200) / 315 + 6.83) - 1)
    k, n_ = mb.kaart(1.7, .05), mb.nerf('ceder')
    us = [430 + 19.4 * i for i in range(12)]
    for u0, u1 in zip(us, us[1:]):
        q = [F.plek(u, F.tussen(l_, u) + d_, yk_(u)) for u, l_, d_ in ((u0, o_, 0), (u1, o_, 0), (u1, b_, 0), (u0, b_, 0))]
        mb.los(q, [n_(p[1], t) for p, t in zip(q, (.3, .3, .7, .7))], 'Hout_Planken', (1.15, 2.2, 5.0), (k, [(p[1] - .33, t) for p, t in zip(q, (0, 0, .035, .035))]), (1, -.2, .2))
    mb.build('Achtersteven_Snijwerk', C_ROMP)

    # Binnenkant van de spiegel, zoals je hem op de foto ziet: ceder tegen de snede, dan een grauwere plank en een lichte tegen de
    # boord. Bovenaan ligt over het midden een licht paneel. De randen zijn lijnen (u, v) uit de foto.
    mb = MB(1.2)
    def op_wand(u, v, d=0.):
        a, b = 0., 1.915
        for _ in range(30):
            y = (a + b) / 2
            p = F.plek(u, v, y)
            if p[0] > x_aft(p[2]) - .085 + d:
                a = y
            else:
                b = y
        return Vector(F.plek(u, v, a))
    lyn = lambda *p: lijn([(v, u) for u, v in p])
    L0 = lambda v: F.U(x_aft(F.Z(v))) + 6
    L1 = lyn((577, 880), (585, 920), (625, 1030), (655, 1105), (665, 1180), (725, 1330), (749, 1400))
    L2 = lyn((648, 880), (670, 940), (735, 1115), (790, 1250), (825, 1345), (845, 1400))
    L3 = lyn((694, 880), (718, 940), (818, 1180), (878, 1330), (908, 1400))     # iets voorbij de hoek: het laatste stuk zit achter de boord
    SL = lyn((440, 880), (540, 975), (669, 1103), (706, 1140), (761, 1200), (787, 1233), (795, 1250), (842, 1305), (890, 1356), (940, 1400))   # rand van de schaduw
    SG = lyn((785, 1236), (834, 1250), (838, 1265), (843, 1305))                # tot hier valt in het model nog licht
    k = mb.kaart(2.1, 2.2)
    for l_, r_, va, vb, kl, hout in ((L0, L1, 880, 1400, lambda v: tuple(float(np.interp(v, (1040, 1110, 1160), k)) for k in ((.25, .20, .165), (.22, .17, .145), (.26, .19, .150))), 'ceder'), (L1, L2, 880, 1080, (.91, .55, .50), 'ceder'),
                                     (lambda v: max(L1(v), SL(v)), L2, 1080, 1115, (.91, .55, .50), 'ceder'),
                                     (L1, lambda v: min(L2(v), SL(v)), 1080, 1115, (.21, .183, .263), 'ceder'),
                                     (L2, L3, 880, 1115, (.70, .43, .31), 'ceder'),
                                     (lambda v: max(L1(v), SL(v)), lambda v: max(L2(v), SL(v)), 1115, 1250, (.25, .186, .104), 'ceder'),
                                     (lambda v: max(L2(v), SL(v)), L3, 1115, 1236, (.66, .385, .31), 'ceder'),
                                     (SL, SG, 1236, 1305, (.022, .016, .014), 'ceder'),
                                     (lambda v: max(SL(v), SG(v)), L3, 1236, 1400, (.022, .016, .014), 'ceder'),
                                     (L1, lambda v: min(L2(v), SL(v)), 1115, 1400, lambda v: tuple(float(np.interp(v, (1160, 1250), k)) for k in ((.078, .15), (.075, .142), (.108, .228))), 'ceder'),
                                     (L2, lambda v: min(L3(v), SL(v)), 1240, 1400, (.57, .585, .50), 'ceder')):
        n_ = mb.nerf(hout)
        m = max(1, round((vb - va) / 14))
        for i in range(m):
            v0, v1 = va + (vb - va) * i / m, va + (vb - va) * (i + 1) / m
            h = [(l_(v0), v0), (r_(v0), v0), (r_(v1), v1), (l_(v1), v1)]
            if h[1][0] - h[0][0] < .5 and h[2][0] - h[3][0] < .5:
                continue
            h[0], h[3] = (min(h[0][0], h[1][0] - .2), v0), (min(h[3][0], h[2][0] - .2), v1)
            q = [op_wand(*p) for p in h]
            mb.los(q, [n_(p.z, min(max(p.y / .72 % 1., .02), .98) if r_ is not L1 else .3 + .36 * p.y) for p in q], 'Hout_Planken',
                   [kl(v0), kl(v0), kl(v1), kl(v1)] if callable(kl) else kl,
                   (k, [(p.y, p.z - 3.3) for p in q]), (1, -.2, 0))
    # donkere hoekstijl tussen de spiegel en de boord
    k, n_ = mb.kaart(1.8, .3), mb.nerf('ceder')
    zs = [4.37 + .16 * i for i in range(6)]
    for z0, z1 in zip(zs, zs[1:]):
        if z0 < 4.36:                         # hieronder ligt de schaduwhoek met de kleuren van de foto
            continue
        kl = (.30, .18, .13)
        for (d0, y0), (d1, y1), o in (((-.015, 1.80), (.034, 1.80), 0.),):
            q = [(x_aft(z0) + d0, y0, z0), (x_aft(z0) + d1, y1, z0), (x_aft(z1) + d1, y1, z1), (x_aft(z1) + d0, y0, z1)]
            L = math.hypot(d1 - d0, y1 - y0)
            mb.los(q, [n_(z0, .2), n_(z0, .4), n_(z1, .4), n_(z1, .2)], 'Hout_Planken', kl,
                   (k, [(z0 - 3.45, o), (z0 - 3.45, o + L), (z1 - 3.45, o + L), (z1 - 3.45, o)]), (.5, -1, 0))
    # de kopse kanten van de gangen liggen in deze hoek in de schaduw
    k, vs_, u_ = mb.kaart(1., .06), [848, 905, 960, 1015, 1070, 1124, 1166, 1208], lambda v: float(np.interp(v, (848, 1124, 1206), (694.5, 810, 838)))
    for v0, v1 in zip(vs_, vs_[1:]):
        q = [F.plek(u_(v) + du, v, 2.027) for v, du in ((v1, -4), (v1, 9), (v0, 9), (v0, -4))]
        mb.los(q, [n_(p[2], .3 + .08 * t) for p, t in zip(q, (0, 1, 1, 0))], 'Hout_Planken', (.62, .40, .33), (k, [(p[2] - 4.3, .045 * t) for p, t in zip(q, (0, 1, 1, 0))]), (.5, -1, 0))
    mb.build('Kajuit_Spiegel', C_ROMP)
    # In de hoek met de boord ligt op de foto een donkere schaduw over de spiegel en over het begin van de gangen. De lampen hier geven
    # daar net een andere rand, daarom heeft dit stuk de kleuren van de foto zelf.
    md = MB(.1)
    LI = lyn((652, 1114), (664, 1136), (680, 1152), (696, 1155), (726, 1184), (772, 1236), (788, 1256), (840, 1306), (842, 1320), (850, 1334), (860, 1340))
    RE = lyn((772, 1114), (792, 1152), (820, 1208), (844, 1244), (864, 1292), (880, 1328), (884, 1340))
    vs = [1340, 1334, 1327, 1320, 1313, 1306, 1296, 1282, 1269, 1256, 1246, 1236, 1220, 1202, 1184, 1170, 1155, 1152, 1144, 1136, 1124, 1114]
    tabel = np.array([[(36, 14, 4), (36, 14, 4), (45, 19, 7), (48, 21, 8), (50, 24, 12)], [(36, 15, 4), (40, 17, 4), (44, 20, 8), (42, 20, 9), (45, 23, 12)],
                      [(42, 18, 6), (41, 18, 5), (34, 14, 3), (36, 16, 5), (42, 20, 9)], [(40, 15, 3), (40, 17, 4), (40, 18, 7), (39, 17, 5), (48, 24, 12)],
                      [(55, 27, 10), (53, 24, 8), (48, 24, 11), (68, 36, 20), (66, 36, 18)], [(59, 28, 10), (58, 27, 9), (69, 36, 16), (75, 40, 18), (80, 46, 24)],
                      [(69, 37, 17), (71, 36, 15), (84, 47, 25), (89, 51, 28), (82, 47, 24)]], float)

    def op_hoek(i, j):
        v = vs[j]
        a, b = LI(v), RE(v)
        u = (a, a + .33 * (b - a), a + .60 * (b - a), max(b - 10, a + .64 * (b - a)), b, b + 10, b + 22)[i]
        y = 1.9
        for _ in range(14):
            p = F.plek(u, v, y)
            y = 1.835 + 1.2 * max(p[0] - x_aft(p[2]), 0.)
        return F.plek(u, v, min(y - .01, op_wand(u, v, .022).y))
    kl_ = lambda i, j: fotokleur([float(np.interp(vs[j], (1120, 1200, 1250, 1290, 1330), tabel[i, :, c])) for c in range(3)])
    md.rooster(op_hoek, lambda i, j: [(0, 0)] * 4, 6, len(vs) - 1, .004, .004, 'Licht_Stip', lambda i, j: [kl_(i, j), kl_(i + 1, j), kl_(i + 1, j + 1), kl_(i, j + 1)])
    ob = md.build('Spiegel_Schaduw', C_ROMP, licht=False)
    ob.visible_diffuse = ob.visible_glossy = ob.visible_shadow = False

    # lichte blokjes met open vakken ertussen
    mb = MB()
    for u0, u1 in F.BLOKJES:
        um = (u0 + u1) / 2
        z1, z0 = F.Z(F.tussen(F.BLOK_BOVEN, um)), F.Z(F.tussen(F.BLOK_ONDER, um))
        w = R.uniform(-.002, .002)
        mb.balk(((F.X(u0) + F.X(u1)) / 2, w, (z0 + z1) / 2), ((F.X(u0) + F.X(u1)) / 2, .10, (z0 + z1) / 2), F.X(u1) - F.X(u0),
                z1 - z0, 'grenen', (0, 0, 1), .009, foto=True, koppen=(1, 0), gewicht=1.6)
    k, k2 = mb.kaart(13.2, .17), mb.kaart(13.2, .09)
    n_, n2_ = mb.nerf('ceder'), mb.nerf('ceder')
    n = 26
    a, b = F.X(1918), F.X(5965)
    for i in range(n):
        xa, xb = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
        z0, z1 = [F.Z(F.tussen(l, F.U((xa + xb) / 2))) for l in (F.BLOK_ONDER, F.BLOK_BOVEN)]
        mb.los([(xa, .088, z0 - .01), (xb, .088, z0 - .01), (xb, .088, z1 + .01), (xa, .088, z1 + .01)],
               [n_(xa, .9), n_(xb, .9), n_(xb, .1), n_(xa, .1)], 'Hout_Planken', (1.27, 1.05, .87),
               (k, [(xa - a, 0), (xb - a, 0), (xb - a, .17), (xa - a, .17)]), (0, -1, 0))
        mb.los([(xa, .006, z0 + .003), (xb, .006, z0 + .003), (xb, .09, z0 + .003), (xa, .09, z0 + .003)],
               [n2_(xa, .7), n2_(xb, .7), n2_(xb, .2), n2_(xa, .2)], 'Hout_Planken', (1.5, 1.45, 1.35),
               (k2, [(xa - a, 0), (xb - a, 0), (xb - a, .084), (xa - a, .084)]), (0, 0, 1))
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
        coll=None, mi='Hout_Dek', rand=(), nis=False):
    """Dek van losse delen langs X. xa schuift met schuin*y mee, naar achteren zakt het hel*y (getal of functie van x). rand: stukken voorrand uit de foto."""
    mb = MB()
    hel_ = hel if callable(hel) else lambda x: hel
    for boven, onderk in rand:
        poly = boven + onderk[::-1]
        mb.plaat(poly, 0., y0 + .002, hout, .008, mi=mi, kl=tint(.05, kl), achter=False)
    # waar in de foto een mast of poot voor de voorrand staat: gewoon hout ertussen
    for (b0, o0), (b1, o1) in zip(rand, rand[1:]):
        u0, u1 = b0[-1][0], b1[0][0]
        if 2 < u1 - u0 < 400 and not any(g[0] < F.X((u0 + u1) / 2) < g[1] for g in gaten):
            if nis:                           # de rand is daar ingezaagd
                mb.plaat([b0[-1], b1[0], o1[0], o0[-1]], .13, y0 + .002, hout, .003, foto=False, kl=(.10, .075, .07), achter=False)
            else:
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
        if naam == 'Dek_Tussendek' and r == 0:
            q = [(-10.33, .012), (-10.14, .012), (-10.14, y0 + .004), (-10.33, y0 + .004)]
            n_ = mb.nerf(hout)
            mb.los([(x, y, zf(x) - .0008) for x, y in q], [n_(x, y / plank) for x, y in q], mi, tint(.05, kl), (kt, [(x - xa + .25, y) for x, y in q]), (0, 0, 1))
        punt_ = [xb - .06 * i for i in range(1, 24)] if xb > 7 else []                 # in de punt fijn verdeeld, dan volgt de rand de huid
        if naam == 'Dek_Opperdek':
            punt_ += [F.X(777) - .02, F.X(1000), 6.40, 6.50, 7.24, 7.34]
        if naam == 'Dek_Bak':                 # daar hangt de hoek door
            punt_ += [4.54, 4.62, 4.76]
        achterin = naam == 'Dek_Tussendek'
        if achterin:
            punt_ += [xa + .05 * i for i in range(1, 18)]
        breuk = sorted(set([xa + (xb - xa) * i / ng for i in range(ng + 1)] + punt_ + [x for x in naden if xa < x < xb]))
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
                    w = max(w, buiten_w(x, zf(x)) - .05) if achterin and x < -9.6 else w
                    w = max(w, .30) if xb > 7 and x > 8 else w          # in de punt tot achter de steven
                    w = max(w, 1.56) if naam == 'Dek_Opperdek' and -.021 < x - F.X(777) < 1.4 else w      # bij de bank tot onder de achterwand
                    y = min(y, max(w, 0))
                    if r == 0 and y == ya and naam == 'Dek_Opperdek' and x > F.X(6235):
                        y = y0 - .002 - .0306 * (x - F.X(6235))          # de voorrand smalt daar toe naar de steven
                    x = max(x, x_dek + schuin * y) if schuin else x
                    hoek.append((x, y))
                if (hoek[2][1] - hoek[1][1]) + (hoek[3][1] - hoek[0][1]) < 1e-3 or hoek[1][0] - hoek[0][0] < 1e-3:
                    continue
                pts = [(x, y, zf(x) - hel_(x) * (y - y0) - (.0005 if y < y0 - 1e-6 else 0.)) for x, y in hoek]
                s_ = [(x - xa + .25, y) for x, y in hoek]
                d_ = lambda y: (y - ya) / plank
                mb.los(pts, [n_(x, d_(y)) for x, y in hoek], mi, k_, (kt, s_), (0, 0, 1))
                if pts[1][0] - pts[0][0] > 1e-3:              # smal randje omlaag: zo kijk je tussen twee delen nooit door het dek heen
                    p, q = pts[0], pts[1]
                    mb.los([p, q, (q[0], q[1], q[2] - .007), (p[0], p[1], p[2] - .007)], [n_(p[0], .06), n_(q[0], .06), n_(q[0], .09), n_(p[0], .09)], mi, k_,
                           (kt, [s_[0], s_[1], s_[1], s_[0]]), (0, -1, 0))
                if naam == 'Dek_Bak' and x0 < xa + 1e-4:      # en aan de voorkant niet onder het dek
                    p, q = pts[0], pts[3]
                    mb.los([p, q, (q[0], q[1], q[2] - .014), (p[0], p[1], p[2] - .014)], [n_(p[0], .06), n_(q[0], .94), n_(q[0], .94), n_(p[0], .06)], mi, k_,
                           (kt, [s_[0], s_[3], s_[3], s_[0]]), (-1, 0, 0))
                if onder:
                    mb.los([(x, y, z - dik) for x, y, z in pts], [n2(x, d_(y)) for x, y in hoek], 'Hout_Planken', k2, (ko, s_), (0, 0, -1))
    # zaagkant van de luikgaten: anders kijk je tussen de boven- en onderkant van het dek door
    for g in gaten:
        ga, gb, gd = g[0], g[1], g[3]
        if g[2] > 0 or not onder:
            continue
        z_ = lambda x, y: zf(x) - hel_(x) * (y - y0)
        n_, k_ = mb.nerf(hout), tint(.04, tuple(.85 * c for c in kl))
        kg = mb.kaart(gb - ga + 2 * gd + .04, dik + .01)
        m = max(1, round((gb - ga) / .4))
        for i in range(m):
            a, b = ga + (gb - ga) * i / m, ga + (gb - ga) * (i + 1) / m
            mb.los([(a, gd, z_(a, gd)), (b, gd, z_(b, gd)), (b, gd, z_(b, gd) - dik), (a, gd, z_(a, gd) - dik)],
                   [n_(a, .2), n_(b, .2), n_(b, .5), n_(a, .5)], mi, k_, (kg, [(a - ga, 0), (b - ga, 0), (b - ga, dik), (a - ga, dik)]), (0, -1, 0))
        for j, (x, naar) in enumerate(((ga, 1), (gb, -1))):
            o = gb - ga + .01 + j * (gd + .01)
            mb.los([(x, y0 + .002, z_(x, y0)), (x, gd, z_(x, gd)), (x, gd, z_(x, gd) - dik), (x, y0 + .002, z_(x, y0) - dik)],
                   [n_(0, .6), n_(gd, .6), n_(gd, .9), n_(0, .9)], mi, k_, (kg, [(o, 0), (o + gd - y0, 0), (o + gd - y0, dik), (o, dik)]), (naar, 0, 0))
    return mb.build(naam, coll or C_ROMP)


G_LADDER = (F.X(1968), F.X(2288), -.1, .41)
G_LUIK = (F.X(4072), F.X(4698), -.1, .74)
G_KLEIN = (F.X(5255), F.X(5577), -.1, .39)
G_ACHTER = (F.X(1962), F.X(2287), -.1, .70)
G_TUSSEN = (F.X(1959), F.X(2288), -.1, .44)
G_RUIM = (F.X(3962), F.X(4677), -.1, .755)


def bouw_ruimvloer():
    """Lichte vloer onder de vaten. De voorrand volgt de lijn op de foto: achter de honingkleurige voorste plank, bij de achtersteven
    achter de gezaagde lat. Verder naar achteren ligt de gewone vloer."""
    dek('Dek_Ruim_Vloer', lambda x: Z_RUIM - .012, F.X(2300), F.X(6150), y0=.62, onder=False)
    mb = MB()
    lijn_, plank_ = lijn(F.VLOER_RAND), lijn(F.PLATEN['vloerrand_achter'][3][:4] + F.PLATEN['vloerrand_midden'][3][1:7])

    def begin(u):                             # waar de blik langs de rand van de plank op de vloer komt: (y, z)
        z = F.plek(u, plank_(u), .004)[2] + .002
        a, b = 0., .5
        for _ in range(30):
            y = (a + b) / 2
            a, b = (y, b) if F.plek(u, lijn_(u), y)[2] > z else (a, y)
        return y, z
    y1 = begin(2315)[0]
    us, voor = [2030, 2064, 2098, 2125, 2152, 2178, 2198, 2216] + [2250 + 36 * i for i in range(109)], []
    for u in us:
        if u < 2315:
            y = float(np.interp(u, (2030, 2315), (.004, y1)))
            x, y, z = F.plek(u, lijn_(u) + 1.5, y)
            ys = y + .09
            if u < 2217:                      # hier begint de schaduw, gemeten op de foto
                ys = max(y + .002, 10 * ((F.oog(x)[1] - z) / (F.oog(x)[1] - F.Z(F.tussen(F.VLOER_DONKER, u))) - 1))
            voor.append((x, y, z, ys, .34))
        else:
            y, z = begin(u)
            voor.append((F.plek(u, lijn_(u), y)[0], y, z, y + .12, .62))
    n_ = mb.nerf('paneel', .4)

    def P(i, j):
        x, y, z, ys, y_ = voor[i]
        return Vector((x, (y, ys, (ys + y_) / 2, y_)[j], z))
    mb.rooster(P, lambda i, j: [n_(P(a, b).x, P(a, b).y / .4) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], len(us) - 1, 3, 13.3, .62,
               'Hout_Planken', lambda i, j: (.013, .010, .008) if j and us[i] < 2215 else (1, 1, 1), naar=(0, 0, 1), glad=False, gewicht=1.5, st=lambda i, j: (P(i, j).x - voor[0][0], P(i, j).y))
    mb.build('Dek_Ruim_Rand', C_ROMP)


def bouw_dekken():
    with eigen_toeval(16, 805):
        bouw_ruimvloer()
    dek('Dek_Tussendek', Z_TUSSEN, x_aft_b(Z_TUSSEN(-10.4)) + .03, F.X(6815), (G_TUSSEN, G_RUIM), rand=F.DEKRANDEN['tussendek'], kl=(.70, .58, .60))
    dek('Dek_Opperdek', Z_OPPER, F.X(712), F.X(6975), (G_LADDER, G_LUIK, G_KLEIN), rand=F.DEKRANDEN['opperdek'], kl=(.88, .82, .82))
    dek('Dek_Achterdek', Z_ACHTER, F.X(434), F.X(3140), (G_ACHTER,), rand=F.DEKRANDEN['achterdek'],
        hel=KIM, kl=(.88, .80, .80), nis=True)
    with eigen_toeval(11, 951):
        dek('Dek_Bak', Z_BAK, X_BAK0, F.X(7150), rand=F.DEKRANDEN['bak'], hel=HEL_BAK, kl=(.74, .68, .70))
    # kopse plank langs het begin van de bak
    mb = MB()
    w = half_w(X_BAK0, 4.3) + .012
    with eigen_toeval(20, 26):
        mb.balk((X_BAK0 + .020, .010, 4.3875), (X_BAK0 + .020, w, 4.3875 - .0247 * w), .05, .055, 'ceder', (0, 0, 1), .004,
                koppen=(1, 0), kl=(1.45, 1.33, 1.28), kopkl=(.62, .54, .57))
    # dekbalken: korte koppen in de snede, erachter lopen ze door tot de huid
    for dekn, lijst in F.BALKEN.items():
        for u0, u1, v0, v1 in lijst:
            x0, x1, z0, z1 = F.X(u0), F.X(u1), F.Z(v1), F.Z(v0)
            w = half_w((x0 + x1) / 2, z0) + .03
            xm, zm = (x0 + x1) / 2, (z0 + z1) / 2
            mb.balk((xm, .002, zm), (xm, .16, zm), x1 - x0, z1 - z0, 'grenen', (0, 0, 1), .0045, foto=True, koppen=(1, 0))
            if w > .4:
                mb.balk((xm, .16, zm), (xm, w, zm - {'achterdek': KIM, 'bak': HEL_BAK(xm)}.get(dekn, 0.) * (w - .16)), x1 - x0 - .004, z1 - z0 - .004, 'grenen', (0, 0, 1), .006, koppen=(0, 0),
                        gewicht=.45, kl=tint(.05, (.97, .93, .88)))
    # doorlopende ligger achter de koppen van het opperdek
    # Bij de matrozen (te lang voor dit dek) springt hij achter hun hoofd langs: gezien vanaf de foto blijft het een rechte band.
    def bij_huid(u):
        y = .4
        for _ in range(40):
            p = F.plek(u, F.V(Z_OPPER(F.X(u)) - .135), y)
            y = .6 * y + .4 * max(half_w(p[0], p[2]) - .045, .05)
        return y
    for u0, u1, y in ((770, 1462, .24), (1452, 1574, 1.50), (1564, 1960, .24), (1956, 3176, .74), (3168, 4060, .70), (4050, 4712, .93), (4706, 5590, .62),
                      (5580, 6800, .58)):
        n = max(1, round((u1 - u0) / 500))
        for i in range(n):
            ua, ub = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
            va, vb = [F.V(Z_OPPER(F.X(u)) - .135) for u in (ua, ub)]
            a, b = F.plek(ua, va, y + .03), F.plek(ub, vb, (bij_huid(6800) if ub > 6799 else y) + .03)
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


SCHADUW_VLAK = {}                            # 'Schaduw_...' -> veelhoeken die alleen schaduw geven


def schaduw_op(naam, vlak, lamp, *veelhoeken, los=.012):
    """Legt een schaduw precies op de plek waar hij op de foto ligt. vlak: drie punten van de wand, veelhoeken: beeldpunten van de foto.
    De veelhoek komt vlak voor de wand te hangen, in de richting van de lamp verschoven, en is zelf niet te zien."""
    a, b, c = [Vector(p) for p in vlak]
    n, L = (b - a).cross(c - a).normalized(), Vector(lamp)
    if n.dot(L - a) < 0:
        n = -n
    for veelhoek in veelhoeken:
        q = []
        for u, v in veelhoek:
            lo, hi = -1., 4.
            f = lambda y: (Vector(F.plek(u, v, y)) - a).dot(n)
            for _ in range(40):
                m = (lo + hi) / 2
                if (f(m) > 0) == (f(lo) > 0):
                    lo = m
                else:
                    hi = m
            p = Vector(F.plek(u, v, lo))
            q.append(tuple(p + (L - p) * (los / (L - p).dot(n))))
        SCHADUW_VLAK.setdefault(naam, []).append(q)


def bouw_schaduwvlakken():
    for naam, vlakken in SCHADUW_VLAK.items():
        me = bpy.data.meshes.new(naam)
        punten, zijden = [], []
        for q in vlakken:
            zijden.append(tuple(range(len(punten), len(punten) + len(q))))
            punten += q
        me.from_pydata(punten, [], zijden)
        ob = bpy.data.objects.new(naam, me)
        C_LICHT.objects.link(ob)
        ob.visible_camera = ob.visible_glossy = ob.visible_diffuse = ob.visible_transmission = False


def bouw_kajuiten():
    mb = MB()
    zo, za = Z_OPPER, lambda x, y=0.: achter(x, y) - .05
    # kajuit met het waarschuwingsbord: voorpaneel, schuin paneel en zijwand
    y0 = .56
    lb, rb, ro, lo = hoek(985, 940, y0), hoek(1457, 962, y0), hoek(1491, 1528.6, y0), hoek(1022, 1528.6, y0)
    lb.z, rb.z = za(lb.x, lb.y), za(rb.x, rb.y)
    lo.z, ro.z = zo(lo.x), zo(ro.x)
    kier = (.17, .11, .07)                    # donkere kieren tussen de panelen
    mb.bord((lb, rb, ro, lo), .045, 'paneel', rijen=3, naden=(.274, .6475), kl=[(.60, .62, .66), (.60, .62, .66), (.57, .52, .54)], rand_kl=kier, gewicht=2.2)
    s0, s1 = hoek(1589, 1020, 1.22), hoek(1617.6, 1509.6, 1.22)
    s0.z, s1.z = za(s0.x, s0.y), zo(s1.x)
    mb.bord((rb, s0, s1, ro), .045, 'paneel', rijen=1, kl=(1.16, 1.02, 1.04), rand_kl=kier, staand=True, gewicht=2.6)
    e0, e1 = Vector((s0.x + .02, 2.32, za(s0.x, 2.32))), Vector((s1.x + .02, 2.32, zo(s1.x)))
    mb.bord((s0, e0, e1, s1), .045, 'paneel', naar=(1, -.2, 0), rijen=1, kl=(.55, .64, .78))
    mb.build('Kajuit_Bord', C_INT)
    # Op de foto valt over deze kajuit de schaduw van de dekrand en van balkkoppen die op het model niet te zien zijn. De lamp Licht_Bord
    # schijnt alleen hier en kent alleen deze schaduwen.
    lamp_ = (2.9, -16., 15.3)
    schaduw_op('Schaduw_Bord', (lb, rb, ro), lamp_, ((960, 920), (1478, 920), (1470.3, 1172.3), (1445.8, 1202.5), (1420.2, 1201), (1421, 1175), (1434, 1159),
               (1435.8, 1145.6), (1438.7, 1137.8), (1444, 1116.4), (1449.3, 1077.3), (1400, 1072.2), (1241.5, 1056.4), (1216, 1085), (1193, 1083),
               (1193, 1055.8), (1197, 1051.8), (997.2, 1027.7), (990, 1035.4), (960, 1040)))
    schaduw_op('Schaduw_Bord', (rb, s0, ro), lamp_, ((1450, 930), (1590, 930), (1597, 1098), (1484.9, 1098), (1477.8, 1093.3), (1477.4, 1098), (1460, 1098)),
               ((1460, 1098), (1477.4, 1098), (1476.7, 1105.8), (1484.9, 1098), (1597, 1098), (1606, 1289), (1603.3, 1291), (1593.3, 1298.5), (1576.6, 1285.3),
                (1577.3, 1260.4), (1587.3, 1251.6), (1589.8, 1240.9), (1595.8, 1191.1), (1515.1, 1123.6), (1470.3, 1172.3), (1462, 1172)))
    schaduw_op('Schaduw_Bord', (s0, e0, s1), lamp_, ((1586.5, 930), (1760, 930), (1760, 1560), (1640, 1560), (1653, 1472), (1651, 1393), (1634, 1319), (1624.6, 1284.3), (1605.4, 1291)))
    mb = MB()
    # wand met de paneeldeur
    y = F.diepte(-6.6, 1510, zo(-6.6))
    lb, rb, ro, lo = hoek(1762, 1005, y), hoek(2433, 1023, y), hoek(2409, 1511, y), hoek(1757, 1508, y)
    for p in (lb, rb):
        p.z = za(p.x, p.y)
    for p in (lo, ro):
        p.z = zo(p.x)
    mb.bord((lb, rb, ro, lo), .045, 'paneel', rijen=3, naden=(.183, .598), kl=(1.36, 1.33, 1.48), gewicht=2.2)
    # de schaduw van de rand van het achterdek ligt op de foto iets lager op de wand, en loopt naar rechts af
    schaduw_op('Schaduw_Wand', (lb, rb, ro), (2.9, -16., 18.3), ((1750, 1170), (2440, 1170), (2440, 1259.4), (2421, 1258.4), (2162, 1244), (2150, 1243.5), (2136, 1250),
               (2118, 1275), (2092, 1270), (2092, 1221), (2004, 1217), (1960, 1211), (1826, 1206), (1803, 1252), (1779, 1252), (1779, 1216), (1750, 1216)))
    for u, v in ((1767, 1040), (1767, 1215), (1767, 1474), (2423, 1057), (2406, 1275), (2400, 1482), (2392, 1410)):
        p = hoek(u, v, y - .002)
        mb.draai(p, p + Vector((0, -.004, 0)), [(0, .013), (1, .011)], 10, 'IJzer', (.05, .04, .035), dicht=(0, 1))
    # deur: roodbruin raamwerk, twee lichte bovenpanelen, een onderpaneel
    P = lambda u, v, d: hoek(u, v, y - d)
    rood = (.47, .46, .58)
    mb.bord((P(2004, 1137, .012), P(2168, 1137, .012), P(2150, 1511, .012), P(1988, 1511, .012)), .02, 'ceder', kl=(.20, .14, .13), rug=False)
    sch = lambda v: (2004 + (1988 - 2004) * (v - 1137) / 374, 2168 + (2150 - 2168) * (v - 1137) / 374)
    def lat(u0, v0, u1, v1, dk=.02, kl=rood, br=.0):
        mb.bord((P(u0, v0, .012 + dk), P(u1, v0, .012 + dk), P(u1, v1, .012 + dk), P(u0, v1, .012 + dk)), dk, 'ceder', kl=kl, rug=False, fase=.004)
    for v0, v1, t0, t1 in ((1137, 1511, 0, .125), (1137, 1511, .875, 1), (1235.5, 1303.5, .44, .56)):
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
        mb.bord((P(u0, 1240, .02), P(u1, 1240, .02), P(u1 - 2, 1301, .02), P(u0 - 2, 1301, .02)), .01, 'paneel', kl=(.26, .24, .31), rug=False, fase=.008)
    MB().bord((P(2018, 1326, .02), P(2139, 1326, .02), P(2132, 1490, .02), P(2011, 1490, .02)), .01, 'dek', rug=False, rijen=4, staand=True)     # telt niet mee, houdt alleen het toeval gelijk
    with eigen_toeval(15, 0):
        mb.bord((P(2026, 1156, .02), P(2143, 1156, .02), P(2141, 1210, .02), P(2024, 1210, .02)), .01, 'paneel', kl=(.26, .24, .31), rug=False, fase=.004)
        # onderpaneel van een stuk, met de brede donkere vlammen die op de foto te zien zijn (u bij een aantal hoogten)
        hoog = (1325, 1345, 1370, 1395, 1420, 1450, 1490)
        vlam = [[float(np.interp(v, hoog, l)) for v in np.linspace(1490, 1326, 9)] for l in
                ((2028, 2030, 2033, 2038, 2045, 2055, 2070), (2053.5, 2056, 2061, 2069, 2078, 2088, 2100), (2086, 2087, 2090, 2094, 2097.5, 2103, 2110),
                 (2107.5, 2108.5, 2111, 2115, 2118, 2121.5, 2126), (2122, 2123, 2125, 2127, 2128.5, 2130, 2131.5))]
        u_op, v_op = lambda i, j: 2011 + 7 * j / 8 + 121 * i / 44, lambda j: 1490 - 164 * j / 8

        def kl_op(i, j):
            k = 0.
            for l in vlam:
                d = u_op(i, j) - l[j]
                k = max(k, math.exp(-(-d / 8.) ** 1.1) if d <= 0 else math.exp(-(d / 1.8) ** 2))
            return tuple(c * (1 - s * k) for c, s in zip((.39, .37, .46), (.60, .68, .74)))
        np_ = mb.nerf('grenen')
        mb.rooster(lambda i, j: P(u_op(i, j), v_op(j), .02), lambda i, j: [np_(-v_op(jj) / 315, ii / 44) for ii, jj in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))],
                   44, 8, .39, .53, 'Hout_Planken', lambda i, j: [kl_op(i, j), kl_op(i + 1, j), kl_op(i + 1, j + 1), kl_op(i, j + 1)], naar=(0, -1, 0), glad=False)
    p = P(2023, 1492, .034)
    mb.draai(p, p + Vector((0, -.03, 0)), [(0, .008), (.4, .008), (.5, .016), (1, .012)], 10, 'IJzer', (.42, .38, .34))

    # bank bij de achtersteven: L-vormige kist met een open, donkere kop
    zt, zb = F.Z(1395), zo(F.X(777)) - .0
    xa, xb = F.X(777), F.X(645)
    dik = .05
    kl = (1.02, .99, .94)
    yw, ys = 1.53, 1.285                       # achterwand van de hoek, en waar de slagschaduw op de voorkant begint
    mb.bord((Vector((F.X(641), 0, zt - .003)), Vector((xa + .010, 0, zt - .003)), Vector((xa + .010, yw - .01, zt - .003)), Vector((F.X(641) - .02, yw - .01, zt - .003))),
            .022, 'dek', kl=(.32, .32, .46), rand_kl=(1.25, 1.2, 1.45), naar=(0, 0, 1), rijen=2, fase=.003)
    mb.bord((Vector((xa + .014, 0, zt - .003)), Vector((xa + .014, yw - .01, zt - .003)), Vector((xa + .014, yw - .01, zt - .061)), Vector((xa + .014, 0, zt - .061))),
            .015, 'dek', kl=(.44, .46, .485), naar=(1, 0, 0), fase=.003)
    mb.bord((Vector((xa, 0, zt - .03)), Vector((xa, ys, zt - .03)), Vector((xa, ys, zb - .02)), Vector((xa, 0, zb))), dik, 'paneel', naar=(1, 0, 0), kl=(.54, .565, .515), rand_kl=(.57, .575, .565), fase=.002)
    mb.bord((Vector((xa, ys, zt - .03)), Vector((xa, yw + .02, zt - .03)), Vector((xa, yw + .02, zb - .02)), Vector((xa, ys, zb - .02))), .02, 'paneel', naar=(1, 0, 0), kl=(3.4, 2.9, 1.95), fase=.001)
    mb.bord((Vector((xa, yw, zt - .02)), Vector((-9.4, yw, zt - .02)), Vector((-9.4, yw, zb - .02)), Vector((xa, yw, zb - .02))), .03, 'paneel', kl=(4.3, 4.3, 2.95), rand_kl=kl)
    mb.bord((Vector((F.X(641), yw - .012, zt)), Vector((-9.4, yw - .012, zt)), Vector((-9.4, 2.3, zt)), Vector((F.X(641), 1.86, zt))),
            .050, 'dek', kl=(1.0, .98, .94), rand_kl=(2.4, 2.43, 2.13), naar=(0, 0, 1), rijen=3, fase=.0008)

    # donkere afsluiting achter de open kop van de bank en onder het einde van het opperdek
    don = (.30, .24, .20)
    xs = lambda z: x_aft(max(z, 3.12)) - .10
    mb.bord((Vector((xs(3.50) + .02, .30, 3.50)), Vector((xs(3.50) + .02, 1.80, 3.50)), Vector((xs(2.96) + .02, 1.16, 2.96)), Vector((xs(2.96) + .02, .30, 2.96))),
            .03, 'ceder', naar=(1, 0, 0), kl=don, rijen=2, rug=False)
    mb.bord((Vector((F.X(715), .29, 2.96)), Vector((F.X(900), .29, 2.96)), Vector((F.X(900), .29, 2.76)), Vector((F.X(715), .29, 2.76))),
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
    grens = lijn([(1040, 2700), (1100, 2688), (1165, 2664), (1217, 2662), (1270, 2641), (1322, 2639), (1375, 2621), (1427, 2604), (1480, 2570)])
    ny, nz, ns_ = 18, 18, [mb.nerf('paneel') for _ in range(3)]

    def op_ds(i, j):
        y, t = .012 + (w - .03) * i / ny, j / nz
        return (x0 + (x0b - x0) * t - .0035, y, (z1 - KIM * y) * (1 - t) + (z0 + .012) * t)

    def kl_ds(i, j):
        u, v = F.beeld(*op_ds(i, j))
        k = smooth01(-13, 13, u - grens(v))
        return tuple(a * (1 + (b - 1) * k) for a, b in zip((.53, .53, .54), (1.62, 2.1, 1.60)))
    mb.rooster(op_ds, lambda i, j: [ns_[min(j * 3 // nz, 2)](op_ds(ii, jj)[1], .03 + .94 * (jj * 3 / nz - min(j * 3 // nz, 2))) for ii, jj in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))],
               ny, nz, w, 1.6, 'Hout_Planken', lambda i, j: [kl_ds(i, j), kl_ds(i + 1, j), kl_ds(i + 1, j + 1), kl_ds(i, j + 1)], naar=(-1, 0, 0), glad=False)
    # schot aan het einde van het achterdek, van staande delen
    xt0, xt1, xb0, xb1 = F.X(3181), F.X(3199), F.X(3175), F.X(3195)
    zt, zb = F.Z(725), F.Z(1565)
    w = half_w(X_BREUK, 4.4) + .02
    top = lambda y_: float(np.interp(y_, (0, .9, 1.7, 2.4, 3.0, 3.7), (zt, 5.59, 5.52, 5.435, 5.33, 5.18)))
    xd = lambda z: xb0 + (xt0 - xb0) * (z - zb) / (zt - zb)
    ms = MB(1.1)
    def kl_op(y_):                             # boven het dek is het schot op de foto grauwer, vooraan het lichtst
        u = F.U(X_BREUK) + (F.U(F.oog(X_BREUK)[0]) - F.U(X_BREUK)) * y_ / (y_ + F.AFSTAND)
        return tuple(float(np.interp(u, (2895, 2932, 3085, 3137), k)) for k in ((.174, .166, .22, .196), (.426, .389, .36, .258), (1.17, 1.09, .816, .413)))

    def kl_bs(p):
        # vooraan boven vangt het schot in de foto minder licht dan de lampen hier geven
        rij = [np.interp(p[0], (3040, 3070, 3120, 3152), k) for k in ((1.25, 1.3, .46, .33), (1.42, 1.4, .95, .62))]
        g = float(np.interp(p[1], (1150, 1390), rij))
        return (1.7 * g, 1.55 * g, 1.45 * g)
    # Naden en deur liggen waar ze op de foto liggen. De voorkant is een fijn net, zodat de schaduw van het dek er zacht in verloopt.
    naden_ = [0, .76, 1.336, 1.652, 2.367, 2.85, w]
    for a, b in zip(naden_, naden_[1:]):
        q = [Vector((xt0, b, top(b))), Vector((xt0, a, top(a))), Vector((xb0, a, zb)), Vector((xb0, b, zb))]
        ms.bord((q[1], q[2], q[3], q[0]), .06, 'ceder', naar=(-1, 0, 0), kl=(1., 1., 1.), rand_kl=(.76, .81, 1.10), fase=.003)
        m_, nz = max(1, round((b - a) / .24)), 14
        n_, z_ = ms.nerf('ceder'), lambda j, y_: zb + (min(top(y_), achter(X_BREUK, y_)) - .03 - zb) * j / nz
        y_ = lambda i: a + .004 + (b - a - .008) * i / m_
        # boven het dek: eigen net, van boven naar onder
        z2 = lambda j, y_: top(y_) - .004 + (achter(X_BREUK, y_) - .02 - top(y_) + .004) * j / 5
        n2 = ms.nerf('grenen')
        ms.rooster(lambda i, j: (xd(z2(j, y_(i))) - .0035, y_(i), z2(j, y_(i))), lambda i, j: [n2(z2(jj, y_(ii)), (y_(ii) - a) / (b - a)) for ii, jj in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))],
                   m_, 5, b - a, .9, 'Hout_Planken', lambda i, j: [kl_op(y_(ii)) for ii in (i, i + 1, i + 1, i)], naar=(-1, 0, 0), glad=False, st=lambda i, j: (y_(i) - a, .9 * j / 5))
        ms.rooster(lambda i, j: (xd(z_(j, y_(i))) - .0035, y_(i), z_(j, y_(i))), lambda i, j: [n_(z_(jj, y_(ii)), (y_(ii) - a) / (b - a)) for ii, jj in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))],
                   m_, nz, b - a, 1.5, 'Hout_Planken', lambda i, j: kl_bs(F.beeld(xd(z_(j + .5, y_(i + .5))), y_(i + .5), z_(j + .5, y_(i + .5)))), naar=(-1, 0, 0), glad=False, st=lambda i, j: (y_(i) - a, 1.5 * j / nz))

    def op_schot(u, v, dk):
        """Punt op het schot dat in de foto op (u, v) ligt, dk ervoor."""
        y_ = 1.5
        for _ in range(40):
            p = F.plek(u, v, y_)
            y_ -= (p[0] - (xd(p[2]) - dk)) * 2.6
            y_ = min(max(y_, 0.), 3.6)
        return Vector(p)
    # de deur: donker raamwerk met vier ruitjes en een hoog onderpaneel, hoeken (u, v) uit de foto
    for hoeken, dk, kl_ in ((((2962, 1062), (3018, 1074), (3009.5, 1480), (2955, 1444)), .010, (2.05, 1.52, 1.85)),
                            (((2975, 1091), (2989, 1094), (2987.5, 1154), (2973.5, 1150)), .013, (3.6, 4.5, 6.4)), (((2995.5, 1095), (3010.5, 1098), (3009, 1159), (2994, 1154.5)), .013, (3.6, 4.5, 6.4)),
                            (((2973, 1175.5), (2986.5, 1179), (2985, 1240), (2971.5, 1235)), .013, (3.6, 4.5, 6.4)), (((2993, 1181), (3008, 1185), (3006.5, 1248), (2991.5, 1243)), .013, (3.6, 4.5, 6.4)),
                            (((2969.5, 1260), (3005.5, 1272), (3001.5, 1454), (2966, 1437)), .013, (3.7, 3.7, 3.2))):
        q = [op_schot(u, v, dk) for u, v in hoeken]
        ms.bord(q, dk - .004, 'ceder' if dk < .012 else 'paneel', naar=(-1, 0, 0), kl=kl_ if dk < .012 else tuple(.37 * c * f for c, f in zip(kl_, (1., .93, .86))), rug=False, fase=.002, staand=True)
    ms.build('Kajuit_Breukschot', C_INT)
    x0_, x1_ = F.X(3126), F.X(3184)
    mb.bord((Vector((x0_, .16, achter(x0_, .16) - .004)), Vector((x1_, .16, achter(x1_, .16) - .004)), Vector((x1_, w - .04, achter(x1_, w) - .004)),
             Vector((x0_, w - .04, achter(x0_, w) - .004))), .045, 'dek', naar=(0, 0, 1), rijen=1, kl=(.32, .38, .50))
    # grijze koker achter het dwarsschot, zoals op het museummodel
    c = F.plek(2764, 1441, 2.12)
    kz_ = lambda t, h: tuple(c * float(np.interp(t, (0, .10, .70, .80, 1), (.8, 1, 1, .20, .13))) * float(np.interp(math.sin(math.tau * h), (-1, -.07, .48, .89, 1), kk)) for c, kk in ((.112, (1.25, 1.2, 1.03, .94, .9)), (.091, (1.4, 1.34, .99, .70, .62)), (.058, (1.4, 1.34, .975, .59, .5))))
    mb.draai((c[0], 2.12, zo(c[0])), (c[0], 2.12, za(c[0], 2.12) + .02), [(t, .49) for t in (0, .10, .4, .70, .80, 1)], 40, 'Effen', kz_, vloei=True)

    # schot onder de bak, schuin naar achteren, met zware bovenregel
    x0, x1 = F.X(5595), F.X(5618)
    zt, zb = F.Z(1190), zo(x0)
    w = half_w(x0 - .14, 4.3) + .012
    dx = -.063 * w
    t0, t1 = F.X(5628), F.X(5642)
    q = [Vector((t0 - .03, 0, zt)), Vector((t0 - .03, w, zt - HEL_SCHOT * w)), Vector((x0 + dx, w, zb)), Vector((x0, 0, zb))]
    mb.bord(q, .075, 'paneel', naar=(-1, 0, 0), rijen=2, kl=(.93, .92, .90), naden=(.36,))
    zt2, zb2 = F.Z(1134), F.Z(1190)
    a, b = Vector((F.X(5630), -.004, (zt2 + zb2) / 2)), Vector((F.X(5630), w, (zt2 + zb2) / 2 - HEL_SCHOT * w))
    mb.balk(a, b, .14, zt2 - zb2, 'grenen', (0, 0, 1), .006, kl=(1.05, 1.04, 1.0), koppen=(1, 0))
    # tussenschot onder de bak
    x0 = F.X(5922)
    w = half_w(x0, 3.4)
    q = [Vector((F.X(5945), 0, Z_BAK(x0) - .05)), Vector((F.X(5945), w, bak(x0, w) - .05)), Vector((x0, w, zo(x0))), Vector((x0, 0, zo(x0)))]
    mb.bord(q, .105, 'paneel', naar=(-1, 0, 0), rijen=1, kl=(1.03, 1.02, .98))
    # zware lichte stijl naast de boegspriet, met een schuine hoek
    mb.balk((F.X(6424), .1075, zo(F.X(6424)) - .01), (F.X(6445.5), .1075, Z_BAK(F.X(6445.5)) - .045), .215, 62 / 315, 'grenen', (1, 0, 0), .011,
            koppen=(0, 0), kl=(1.12, 1.30, 1.51))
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
# De plint die haaks op de snede naar achteren loopt geeft de diepte van het hek: hoogte en plaats langs het schip komen allebei op .74 uit.
TY = .76                                    # voorkant van de spijlen
TX0, TX1 = F.plek(4062, 1900, TY)[0], F.X(4725)


def bouw_tralies():
    with eigen_toeval(14, 956):
        _tralies()


def _tralies():
    mb = MB()
    licht, plint, rand = (1.45, 1.32, 1.40), (.11, .07, .07), (.80, .60, .62)
    vl, xa, xz = Z_TUSSEN, TX0 - .10, 1.5516

    def lat_(p, q, b, h, onder, boven):
        """Lat met een lichte bovenkant: het vernis is daar afgesleten."""
        p, q = Vector(p), Vector(q)
        mb.balk(p - Vector((0, 0, .002)), q - Vector((0, 0, .002)), b, h - .004, 'ceder', (0, 0, 1), .003, kl=onder)
        t = Vector((0, 0, h / 2 - .0035))
        mb.balk(p + t, q + t, b - .002, .007, 'grenen', (0, 0, 1), .002, kl=boven)
    # rode lat langs de achterrand en de zijkant van het luikgat, daarop de donkere plint
    lat_((xa, .7505, vl(xa) - .029), (xz, .7505, vl(xz) - .029), .031, .062, (2.9, 2.2, 2.1), (.85, .80, 1.15))
    lat_((1.517, .006, vl(xz) - .021), (1.517, .737, vl(xz) - .021), .070, .048, rand, (.57, .56, .94))
    lat_((xa, .795, vl(xa) + .020), (xz + .05, .795, vl(xz) + .020), .100, .040, plint, (.62, .55, .80))
    lat_((xz + .0528, -.004, vl(1.6) + .021), (xz + .0528, .748, vl(1.6) + .021), .1056, .037, plint, (.95, .85, 1.1))
    # spijlen van de achterwand: boven en onder apart gemeten, want ze staan niet helemaal recht
    zb = Z_OPPER(0) - .09
    for uo, ub in zip((4073, 4124.6, 4177, 4228.8, 4280, 4330.6, 4380.8, 4431.3, 4481.8, 4531.6, 4581),
                      (4079.4, 4131.6, 4185, 4237.1, 4289.1, 4340.3, 4390.9, 4441.9, 4493.1, 4543.1, 4592.5)):
        p, q = Vector(F.plek(uo, 1880, TY + .035)), Vector(F.plek(ub, 1580, TY + .035))
        p.y = q.y = TY + .035
        op = lambda z: p + (q - p) * ((z - p.z) / (q.z - p.z))
        mb.balk(op(vl(p.x) + .038), op(zb), .070, .0815, 'grenen', (1, 0, 0), .007, koppen=(0, 0), kl=tint(.04, licht), gewicht=2.6)
    mb.balk((xa, TY + .10, zb), (xz + .08, TY + .10, zb), .06, .07, 'dek', (0, 0, 1), .005, kl=(.95, .9, .85))
    # zijwand: ook een hek. Vanaf de foto schuiven de spijlen precies voor elkaar.
    for y in (.012, .168, .344, .526, TY):
        z0, z1 = vl(1.6) + .036, 2.672
        mb.balk((1.5975, y + .035, z0), (1.6145, y + .035, z1), .070, .0725, 'grenen', (1, 0, 0), .006, koppen=(0, 0),
                kl=tint(.04, (2.2, 1.9, 1.75) if y < .1 else (1.35, 1.30, 1.22)), gewicht=2.6)
    lat_((1.6205, -.012, 2.690), (1.6205, .85, 2.690), .111, .048, (.17, .14, .14), (1.75, 1.65, 2.9))
    # alleen schaduw: op de foto valt er rechts geen strookje licht langs het grote rooster
    ROOSTER_SCHADUW.append([(1.49, -.02, 2.965), (1.57, -.02, 2.965), (1.57, .16, 2.965), (1.49, .16, 2.965)])
    # latten langs de zijkanten van de andere luiken, met hun kopse kant op de foto
    for u0, u1, v0, v1, y1 in ((4070, 4079, 1573, 1593.5, .70), (4689, 4699.5, 1575.5, 1594, .70), (1963, 1971.3, 1569.5, 1585, .41), (2284.3, 2293, 1571.5, 1588, .41),
                               (5252, 5262.5, 1572, 1588, .39), (5586, 5597, 1573, 1588.5, .39), (1958, 1967, 1933, 1954.5, .44), (2279.5, 2289, 1948, 1965, .44)):
        a, b = F.plek(u0, v0, .008), F.plek(u1, v1, .008)
        mb.balk(((a[0] + b[0]) / 2, .008, (a[2] + b[2]) / 2), ((a[0] + b[0]) / 2, y1, (a[2] + b[2]) / 2), b[0] - a[0], a[2] - b[2], 'ceder', (0, 0, 1), .003, koppen=(1, 0), kl=rand)
    mb.build('Tussendek_Tralies', C_INT)


def bouw_luikstippen():
    """De vlekjes licht die door de gaatjes van de roosters op het hek en de balken vallen: van de foto overgenomen (lichtstippen.json),
    te fijn voor de lichtkaart. Elk vlekje ligt vlak voor het hout dat je op die plek ziet."""
    mb, sc_ = MB(), bpy.context.scene
    bpy.context.view_layer.update()
    dg, n = bpy.context.evaluated_depsgraph_get(), 0
    for r in json.load(open(os.path.join(MODELS_DIR, 'lichtstippen.json'), encoding='utf-8')):
        pts = list(zip(r[3::2], r[4::2]))
        cu, cv = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        pts = [(cu + (u - cu) * .88, cv + (v - cv) * .88) for u, v in pts]
        straal = lambda u, v: (Vector(F.plek(u, v, -.3)), (Vector(F.plek(u, v, .7)) - Vector(F.plek(u, v, -.3))).normalized())
        o, d = straal(sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        raak, p, nr, _, ob, _ = sc_.ray_cast(dg, o, d, distance=4.)
        if not raak or ob.name not in ('Tussendek_Tralies', 'Dekbalken') or abs(nr.dot(d)) < .2:
            continue
        p = p - d * .004
        hoek = [o_ + d_ * ((p - o_).dot(nr) / d_.dot(nr)) for o_, d_ in (straal(*q) for q in pts)]
        mb.los(hoek, [(0, 0)] * len(hoek), 'Licht_Stip', fotokleur(r[:3]), (0, [(0, 0)] * len(hoek)), -d)
        n += 1
    ob = mb.build('Luik_Lichtstippen', C_INT, licht=False)
    ob.visible_diffuse = ob.visible_glossy = ob.visible_shadow = False
    print('lichtstippen onder de luiken:', n)


# ------------------------------------------------------------------ trappen en roosters
def ladder(mb, a, b, y0, y1, n, br=.082, dik=.036, kl=(1.03, 1.03, 1.0), treden=None):
    """Ladder van a naar b (x, z) met twee wangen op y0 en y1 en n platte treden, gelijk verdeeld of op de plaatsen (0..1) in treden."""
    A, B = Vector((a[0], 0, a[1])), Vector((b[0], 0, b[1]))
    d = (B - A).normalized()
    for y in (y0, y1):
        o = Vector((0, y, 0))
        mb.balk(A + o, B + o, dik, br, 'grenen', (-d.z, 0, d.x), .006, kl=tint(.02, kl))
    for i in range(1, n + 1):
        p = A.lerp(B, treden[i - 1] if treden else i / (n + 1))
        ROOSTER_SCHADUW.append([tuple(p + Vector((s_ * .049, y, 0))) for s_, y in ((-1, y0 + .02), (1, y0 + .02), (1, y1 - .02), (-1, y1 - .02))])    # schaduw zo breed als op de foto
        mb.balk(p + Vector((0, y0 + .012, 0)), p + Vector((0, y1 - .012, 0)), .070, .022, 'grenen', (0, 0, 1), .004,
                kl=tint(.03, tuple(c * f for c, f in zip(kl, (.62, .55, .50)))))


def ladder_foto(mb, wang, y0, y1, treden, dik=.036, kl=(1.03, 1.03, 1.0), kl_tr=(.64, .57, .50), schuif=0., uit=0.):
    """Ladder met waterpas afgezaagde wangen. wang: de hoeken (lb, rb, ro, lo) van de voorste wang in beeldpunten, y0 en y1: het midden van
    de twee wangen, treden: hoogte van de bovenkant van elke trede, schuif: zoveel staat de achterste wang naar de boeg, uit: zoveel steken de treden uit."""
    lb, rb, ro, lo = [Vector(F.plek(u, v, y0 - dik / 2)) for u, v in wang]
    for y, dx in ((y0, 0.), (y1, schuif)):
        mb.bord([(p.x + dx, y - dik / 2, p.z) for p in (lb, rb, ro, lo)], dik, 'grenen', tint(.02, kl), (0, -1, 0), staand=True, fase=.004)
    for z in treden:
        xl, xr = [a.x + (b.x - a.x) * (a.z - z) / (a.z - b.z) for a, b in ((lb, lo), (rb, ro))]
        xl, xr = xl + .012, xr + uit
        ROOSTER_SCHADUW.append([(x, y, z - .011) for x, y in ((xl, y0 + .02), (xr, y0 + .02), (xr, y1 - .02), (xl, y1 - .02))])
        mb.balk(((xl + xr) / 2, y0 + .012, z - .011), ((xl + xr) / 2, y1 - .012, z - .011), xr - xl, .022, 'grenen', (0, 0, 1), .004, kl=tint(.03, kl_tr))


def roosterbord(mb, xl, a, b, xr, y0, y1, zt, zo, kolommen, rijen, laatste=99, kl=(1, 1, 1), kl_voor=(1, 1, 1), kl_links=(1, 1, 1), scheef=lambda x: 0.):
    """Rooster zoals op het museummodel: een plank uit een stuk, met een schuin gehakte rand en groepen rechthoekige gaatjes.
    Onderaan loopt hij van xl tot xr, het bovenvlak van a tot b. zt(x) en zo(x): boven- en onderkant. kolommen en rijen: (midden, halve maat)
    van de gaatjes; in de verste rij zijn alleen de eerste paar open. Het oogpunt ligt zo laag dat je door een echt gat alleen de binnenkant
    van het hout zou zien; in het museum zijn de gaatjes bijna zwart. Daarom ligt er een donkere bodem onder, die geen schaduw werpt.
    scheef(x): zoveel ligt het rooster daar naar achteren."""
    c, d = y0 + .012, y1 - .012
    xs = [a] + [x + s * h for x, h in kolommen for s in (-1, 1)] + [b]
    ys = [c] + [y + s * h for y, h in rijen for s in (-1, 1)] + [d]
    kt, n_ = mb.kaart(b - a + .02, d - c + .02), mb.nerf('paneel', d - c)
    for j, (p, q) in enumerate(zip(ys, ys[1:])):
        for i, (l, r) in enumerate(zip(xs, xs[1:])):
            h = [(l, p), (r, p), (r, q), (l, q)]
            if i % 2 and j % 2 and (j < len(ys) - 3 or i // 2 < laatste):
                continue
            mb.los([(x, y + scheef(x), zt(x)) for x, y in h], [n_(x, (y - c) / (d - c)) for x, y in h], 'Hout_Planken', kl,
                   (kt, [(x - a + .01, y - c + .01) for x, y in h]), (0, 0, 1))
    ROOSTER_BODEM.append([(x, y + scheef(x), zt(x) - .0065) for x, y in ((a, c), (b, c), (b, d), (a, d))])
    ROOSTER_SCHADUW.append([(x, y + scheef(x), zt(x) - .012) for x, y in ((a, c), (b, c), (b, d), (a, d))])      # de vlekjes licht liggen er los onder
    gelijk_ = lambda L: [i / max(1, round(L / .3)) for i in range(max(1, round(L / .3)) + 1)]
    for naar, (p0, p1), (q0, q1), hout, kl_, ts in (
            ((0, -1, .3), ((a, c), (b, c)), ((xl, y0), (xr, y0)), 'grenen', kl_voor, [(x - a) / (b - a) for x in xs]),
            ((0, 1, .3), ((a, d), (b, d)), ((xl, y1), (xr, y1)), 'dek', kl, [(x - a) / (b - a) for x in xs]),
            ((-1, 0, .3), ((a, c), (a, d)), ((xl, y0), (xl, y1)), 'dek', kl_links, [(y - c) / (d - c) for y in ys]),
            ((1, 0, .3), ((b, c), (b, d)), ((xr, y0), (xr, y1)), 'dek', kl, [(y - c) / (d - c) for y in ys])):
        L = math.dist(p0, p1)
        k, n_ = mb.kaart(L + .02, .07), mb.nerf(hout, .05)
        P = lambda p, q, t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
        for t0, t1 in zip(ts, ts[1:]):
            r = [(w[0], w[1] + scheef(w[0]), z_(w[0])) for w, z_ in ((P(p0, p1, t0), zt), (P(p0, p1, t1), zt), (P(q0, q1, t1), zo), (P(q0, q1, t0), zo))]
            mb.los(r, [n_(t0 * L, 0), n_(t1 * L, 0), n_(t1 * L, 1), n_(t0 * L, 1)], 'Hout_Planken', kl_, (k, [(.01 + t0 * L, .01), (.01 + t1 * L, .01), (.01 + t1 * L, .055), (.01 + t0 * L, .055)]), naar)


def rooster_foto(mb, voor, onder, rug, groepen, rijen, maat, diepte=(0., 0.), **kw):
    """Een roosterbord volgens de foto. voor en onder: boven- en onderlijn van de voorrand, (u, v) links en rechts. rug: v van de verre rand links.
    groepen: (u eerste gat, u laatste gat, aantal) op de voorste rij. rijen: (v voorste rij, v achterste rij, aantal). maat: breedte en hoogte van een gat. diepte: zover ligt de voorrand links en rechts achter de snede."""
    t, o = [F.plek(u, v, d + .012) for (u, v), d in zip(voor, diepte)], [F.plek(u, v, d) for (u, v), d in zip(onder, diepte)]
    scheef = lambda x: diepte[0] + (diepte[1] - diepte[0]) * (x - o[0][0]) / (o[1][0] - o[0][0])
    lijn_ = lambda p: lambda x: p[0][2] + (p[1][2] - p[0][2]) * (x - p[0][0]) / (p[1][0] - p[0][0])
    zt, zo = lijn_(t), lijn_(o)

    def diep(u, v):
        y = .2
        for _ in range(12):
            x = F.plek(u, v, y)[0]
            y = F.diepte(x, v, zt(x))
        return y - scheef(x)
    u0, (va, vb, n) = groepen[0][0], rijen
    ya, yb = diep(u0, va), diep(u0, vb)
    hy = (diep(u0, va - maat[1] / 2) - diep(u0, va + maat[1] / 2)) / 2
    kol = [(F.plek(ua + (ub - ua) * i / (m - 1), va, ya + scheef(F.X(ua)))[0], maat[0] / 630 * (1 + ya / F.AFSTAND)) for ua, ub, m in groepen for i in range(m)]
    y1 = diep(voor[0][0], rug) + .012
    roosterbord(mb, o[0][0], t[0][0], t[1][0], o[1][0], 0., y1, zt, zo, kol, [(ya + (yb - ya) * i / (n - 1), hy) for i in range(n)], scheef=scheef, **kw)
    return y1


ROOSTER_BODEM, ROOSTER_SCHADUW = [], []


def bouw_trappen():
    mb = MB()
    X_, Z_ = F.X, F.Z
    with eigen_toeval(18, 508 + 368):
        ladder_foto(mb, ((1966.2, 967.8), (1992.5, 970), (2324.8, 1563), (2297, 1562.6)), .035, .44,
                    [F.plek(u, v, .053)[2] for u, v in ((2021, 1018.7), (2050, 1068.6), (2077, 1117.4), (2104, 1166.8), (2129, 1208.8), (2157, 1259.2),
                                                         (2181, 1302.2), (2205, 1346.8), (2231, 1391.4), (2257, 1441.3), (2281, 1483.3))], uit=.007)
        ladder_foto(mb, ((1973.2, 1570), (2002, 1570.5), (2310, 1945), (2277.5, 1945)), .035, .385,
                    [F.plek(2178 + 34.6 * (i - 4), 1592 + 42 * i, .367)[2] for i in range(8)], schuif=.01, kl_tr=(.36, .45, .50))
    # Tegen de bak. De schaduw van de voorste wang op het schot geeft de diepte (2,70): de bovenkant rust dan precies tegen de rand van het dek.
    with eigen_toeval(12, 330):
        wang = [Vector(F.plek(u, v, 2.70)) for u, v in ((5173.7, 1074), (5200, 1071.5), (4990, 1418.5), (4967, 1420.5))]
        kl = (2.5, 2.8, 2.7)
        for y, dx in ((2.70, 0.), (2.985, -.042)):
            mb.bord([(p.x + dx, y, p.z) for p in wang], .036, 'grenen', tint(.02, kl if dx == 0 else tuple(a * c for a, c in zip((.55, .52, .46), kl))), (0, -1, 0), staand=True)
        boven, voet = (wang[0] + wang[1]) / 2, (wang[2] + wang[3]) / 2
        for i in range(9):
            t = ((F.beeld(*voet)[1] - 1081.1 - 38.2 * i) / (F.beeld(*voet)[1] - F.beeld(*boven)[1]))
            p = voet.lerp(boven, t)
            mb.balk((p.x - .006, 2.732, p.z - .010), (p.x - .048, 2.99, p.z - .010), .082, .042, 'grenen', (0, 0, 1), .004, kl=tint(.03, (1.19, 1.10, .97)))
    mb.build('Trappen', C_INT)

    mb = MB()
    with eigen_toeval(13, 5586):
        rooster_foto(mb, ((4075, 1555.4), (4686, 1554.4)), ((4069.5, 1568), (4697, 1566)), 1505, ((4089, 4259.4, 8), (4295, 4461, 8), (4495, 4654, 8)),
                     (1551.6, 1508.4, 8), (13.2, 2.6), laatste=4, diepte=(.065, .13), kl=(1.06, .69, .95), kl_voor=(1.53, 1.49, 1.85), kl_links=(.54, .41, .48))
        rooster_foto(mb, ((5262, 1558.6), (5563, 1559.8)), ((5257, 1570), (5577, 1571.6)), 1529, ((5270, 5388, 7), (5418, 5536, 7)),
                     (1554.6, 1533.4, 6), (11, 2.2), kl=(.76, .62, .83), kl_voor=(1.50, 1.13, 1.48), kl_links=(.54, .40, .44))
        rooster_foto(mb, ((1966.5, 1557), (2283.7, 1559.2)), ((1959.3, 1567.7), (2292.5, 1570.8)), 1527.5, ((1988, 2109, 7), (2140.7, 2265.2, 7)),
                     (1551.6, 1531.2, 6), (10.7, 2.1), kl=(.52, .46, .58), kl_voor=(1.18, .74, 1.12), kl_links=(.19, .15, .18))
        rooster_foto(mb, ((1951, 1920.8), (2267, 1931.8)), ((1945, 1932.8), (2279, 1943.8)), 1872, ((1971.4, 2091.6, 7), (2124, 2246.4, 7)),
                     (1914.2, 1884.2, 6), (11, 2.8), kl=(.36, .39, .57), kl_voor=(1.56, 1.41, 2.21), kl_links=(.12, .096, .13))
        # op het achterdek: vanaf de foto zie je alleen de voorrand
        kol = [(X_(u), .0175) for ua, ub in ((1986, 2107), (2139, 2261)) for u in np.linspace(ua, ub, 7)]
        roosterbord(mb, X_(1958), X_(1964), X_(2283), X_(2289), .047, .70, lambda x: Z_ACHTER(x) + .039, lambda x: Z_ACHTER(x) - .006, kol,
                    [(.10 + .062 * i, .017) for i in range(9)], kl=(.36, .22, .20), kl_voor=(.42, .33, .30), kl_links=(.36, .28, .26))
    mb.plaat([(1956, 964), (1957, 957), (1961, 953), (1968, 951), (1982, 951), (2120, 960), (2268, 969), (2280, 971), (2287, 975), (2291, 981),
              (2290, 981), (2200, 977), (2080, 970), (1975, 963)], .0, .047, 'grenen', .005, foto=False, kl=(.97, .92, 1.25))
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
    # Achterin het ruim is het op de foto donker: daar houden deze schermen de lampen tegen, vlak voor de tweede rij vaten.
    for x0, x1, z0, z1 in ((-7.25, -2.95, .28, 1.60), (-2.95, -2.20, .28, 1.56), (-1.95, 1.26, .28, 1.60), (1.26, 1.53, .28, 1.48), (1.53, 6.1, .28, 1.60)):
        ROOSTER_SCHADUW.append([(x0, .635, z0), (x1, .635, z0), (x1, .635, z1), (x0, .635, z1)])
    # voorste rij in het tussendek: op de foto valt het licht daar niet verder dan ruim een meter het dek op, de voeten liggen in het donker
    ROOSTER_SCHADUW.append([(-8.35, .60, 2.21), (-7.35, .60, 2.21), (-7.35, .60, 2.62), (-8.35, .60, 2.62)])
    ROOSTER_SCHADUW.append([(-2.95, .30, .44), (-2.10, .30, .44), (-2.10, .64, .44), (-2.95, .64, .44)])
    # de schaduw links naast het voorste kanon is op de foto breder
    ROOSTER_SCHADUW.append([tuple(Vector(op_huid(u, v)) - Vector((-.02, .05, -.03))) for u, v in ((3565, 1300), (3549, 1332), (3536, 1370), (3561, 1370))])
    bouw_schaduwvlakken()
    me = bpy.data.meshes.new('Schaduw_Roosters')
    me.from_pydata([p for q in ROOSTER_SCHADUW for p in q], [], [tuple(range(4 * i, 4 * i + 4)) for i in range(len(ROOSTER_SCHADUW))])
    ob = bpy.data.objects.new('Schaduw_Roosters', me)
    C_LICHT.objects.link(ob)
    ob.visible_camera = ob.visible_glossy = ob.visible_diffuse = ob.visible_transmission = False


# ------------------------------------------------------------------ poorten in de boord
def bouw_poorten():
    """Geschutpoorten en kleine vensters. In een venster loopt de onderkant als een schuine plank naar buiten op."""
    mb = MB()
    # De drie geschutpoorten: vier latten die de boord volgen. Hoeken (u, v) uit de foto, buitenom en binnenom: linksboven, rechtsboven,
    # rechtsonder, linksonder. Kleur per lat: boven, rechts, onder, links.
    def wand(u, v):
        y = 3.5
        for _ in range(10):
            x, _y, z = F.plek(u, v, y)
            y = half_w(x, z)
        return Vector(F.plek(u, v, y))
    for bu, bi, kls in ((((3560, 1246.9), (3652.7, 1246.9), (3649.9, 1325.4), (3556.6, 1325.4)), ((3566.5, 1254.8), (3646.6, 1254.8), (3643.8, 1317.4), (3563.6, 1317.4)),
                         ((.14, .092, .074), (.20, .158, .153), (.20, .15, .14), (.16, .11, .10))),
                        (((4194, 1235), (4283.5, 1233.7), (4279, 1313.8), (4190, 1314.6)), ((4199.8, 1240.3), (4277, 1240.6), (4273, 1308), (4196.4, 1308)),
                         ((.33, .25, .22), (.59, .46, .34), (.35, .26, .24), (.33, .25, .22))),
                        (((4828, 1219), (4912.5, 1219), (4906.6, 1303.6), (4821, 1304)), ((4833, 1225.7), (4906, 1225.7), (4900.6, 1296.6), (4827.4, 1296.6)),
                         ((.216, .168, .19), (.35, .315, .315), (.3, .25, .25), (.61, .41, .45)))):
        D0, D1 = -.014, .110
        for s in range(4):
            t = (s + 1) % 4
            q = [wand(*bu[s]), wand(*bu[t]), wand(*bi[t]), wand(*bi[s])]
            V_, A_ = [p + Vector((0, D0, 0)) for p in q], [p + Vector((0, D1, 0)) for p in q]
            m, L, B = sum(q, Vector()) / 4, (q[1] - q[0]).length, .026
            n_, k, z_ = mb.nerf('ceder', .03), mb.kaart(L + .02, .34), 0.
            for pts, naar, b_ in ((V_, Vector((0, -1, 0)), B), (A_, Vector((0, 1, 0)), B), ([V_[0], V_[1], A_[1], A_[0]], (q[0] + q[1]) / 2 - m, D1 - D0),
                                  ([V_[3], V_[2], A_[2], A_[3]], (q[2] + q[3]) / 2 - m, D1 - D0)):
                mb.los(pts, [n_(0, 0), n_(L, 0), n_(L, 1), n_(0, 1)], 'Hout_Planken', kls[s], (k, [(0, z_), (L, z_), (L, z_ + b_), (0, z_ + b_)]), naar)
                z_ += b_ + .012
    for i, (x0, x1, z0, z1) in enumerate(POORTEN):
        groot = i < 3
        if groot:
            continue
        d = .024 if groot else .030
        y0 = min(half_w(x, z) for x in (x0, x1) for z in (z0, z1)) - (.02 if groot else .016)
        diep = max(buiten_w(x, z) for x in (x0, x1) for z in (z0, z1)) + .012 - y0
        kl = (.27, .21, .21) if groot else (.24, .18, .17)
        # de liggers lopen over de volle breedte door, de stijlen staan ertussen: zo blijft er geen kier in de hoeken
        for za, zb in ((z1, z1 + d), (z0 - d, z0)):
            mb.balk((x0 - d, y0 + diep / 2, (za + zb) / 2), (x1 + d, y0 + diep / 2, (za + zb) / 2), diep, zb - za, 'ceder', (0, 0, 1), .003, kl=tint(.08, kl))
        for xa, xb in ((x0 - d, x0), (x1, x1 + d)):
            mb.balk(((xa + xb) / 2, y0 + diep / 2, z0 - .004), ((xa + xb) / 2, y0 + diep / 2, z1 + .004), diep - .002, xb - xa, 'ceder', (1, 0, 0), .003,
                    kl=tint(.08, kl), koppen=(0, 0))
        if not groot:
            # schuine onderkant, een donkere kier onder het glas en een dichte onderhelft
            y1, h, in_ = y0 + diep + .002, .34 * (z1 - z0), .24 * (x1 - x0)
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
RH = F.ROND_H                               # hoogte van rond.png


def uv_vat(tegel, boog=F.VAT_BOOG):
    """De tekening uit de foto zit aan de voorkant (-boog tot +boog) en loopt daarna gespiegeld door. De vlakken
    van het vat hebben een naad precies op de spiegellijn, anders wordt de tekening daar uitgesmeerd."""
    i = F.VAT_TEGEL.index(tegel)
    x, y = (i % 8) * 256, (i // 8) * 192

    def f(l, h, t):
        g = 360 * (h if h <= .5 else h - 1)
        q = ((g / boog + 1) / 2) % 2
        q = .5 + ((2 - q if q > 1 else q) - .5) * boog / F.VAT_BOOG
        return (x + 3 + 250 * t) / 2048, 1 - (y + 3 + 186 * q) / RH
    return f


def uv_kop(a, b, r):
    return .31 + a * .16, 1 - (1568 + 27 * b / max(r, 1e-6)) / RH


def vat(mb, p0, p1, buik, kop, tegel, seg=32, kl=(1, 1, 1), fijn=True, gewicht=None, dop=None, diep=.022, wand=.024, kopkl=None, rand=.008, mi='Vat_Gelakt'):
    """Vat met gebogen duigen, gebroken randen en verdiepte koppen."""
    prof = []
    n = 11 if fijn else 5
    e = 1.5 * rand / (Vector(p1) - Vector(p0)).length
    dp = diep / (Vector(p1) - Vector(p0)).length
    prof.append((dp, kop - wand - .002))
    prof.append((0, kop - wand))
    prof.append((0, kop - rand))
    for i in range(n + 1):
        t = e + (1 - 2 * e) * i / n
        prof.append((t, kop + (buik - kop) * (1 - abs(2 * t - 1) ** 2)))
    prof += [(1, kop - rand), (1, kop - wand), (1 - dp, kop - wand - .002)]
    if not fijn:
        prof = [(0, kop - .012)] + prof[3:-3] + [(1, kop - .012)]
    f = uv_vat(tegel, F.VAT_BOOG if fijn else 45.)
    fel = (lambda t, h: tuple(F.VAT_FEL * c for c in kl(t, h))) if callable(kl) else tuple(F.VAT_FEL * c for c in kl)
    mb.draai(p0, p1, prof, seg, mi, fel, oog=True, vloei=True, uvf= lambda l, h, t: f(l, h, min(max(t, .004), .996)),
             kop=(mi, uv_kop, kopkl or tuple(1.15 * c for c in (kl(0, 0) if callable(kl) else kl))), gewicht=gewicht)
    if dop:
        d = (Vector(p1) - Vector(p0)).normalized()
        dz, r_, kd = dop
        c = Vector(p0) + d * .012 + Vector((0, 0, dz))
        mb.draai(c, c - d * .010, [(0, r_), (1, r_ - .002)], 18, 'Effen', srgb(kd), dicht=(0, 1))


def onderkant(kl):
    """Verloop over de ronding, gemeten op de foto: de bovenkant vangt veel licht, naar onderen wordt het bijna zwartbruin."""
    def f(t, h):
        d = float(np.interp(h, (0, .048, .083, .124, .178, .26, .5, .74, .82, .873, .917, .952, 1), (1, .76, .60, .55, .66, .62, .9, 1.2, 1.42, 1.12, 1.18, 1.10, 1)))
        return kl[0] * d, kl[1] * d ** 1.12, kl[2] * d ** 1.2
    return f


TWEEDE_RIJ = []


def bouw_lichtstippen():
    """Het rooster in het tussendek laat kleine vlekjes licht door op de vaten eronder. Te fijn voor de lichtkaart, dus als losse plekjes."""
    mb = MB()
    for u, v, b, h, w in F.LICHTSTIPPEN:
        y = .93
        for _ in range(12):                      # waar de blik de ronding van het vat raakt
            x, _, z = F.plek(u, v, y)
            a, e, zc = min(TWEEDE_RIJ, key=lambda r: abs((r[0] + r[1]) / 2 - x))
            r_ = .235 + .053 * (1 - min(abs(2 * (x - a) / (e - a) - 1), 1) ** 2)
            y = .93 - math.sqrt(max(r_ * r_ - (z - zc) ** 2, 0)) - .004
        s = -math.log(1 - .985 * min(w, .97) ** 2.2)
        kl = (s * 1.10, s * .93, s * .80)
        i0 = len(mb.v)
        mb.v += [F.plek(u + .62 * b * math.cos(math.tau * i / 8), v + .62 * h * math.sin(math.tau * i / 8), y) for i in range(8)]
        mb.v.append(F.plek(u, v, y - .001))
        for i in range(8):
            j = (i + 1) % 8
            uit_ = tuple(.35 * c for c in kl)
            mb.vlak((i0 + 8, i0 + j, i0 + i), [(0, 0)] * 3, 'Licht_Stip', [kl, uit_, uit_], (0, [(0, 0)] * 3), True)
    ob = mb.build('Vaten_Lichtstippen', C_LAD, licht=False)
    ob.visible_diffuse = ob.visible_glossy = ob.visible_shadow = False


def bouw_vaten():
    rng = random.Random(77)
    TWEEDE_RIJ.clear()
    for naam in F.VATEN:
        mb = MB(1.25)
        p0, p1, buik, kop = F.vat_maat(naam)
        h = rng.uniform(.78, .88)
        vat(mb, p0, p1, buik, kop, naam, kl=onderkant((h * 1.06, h * rng.uniform(.80, .88), h * rng.uniform(.56, .68))),
            **(dict(diep=.004, wand=.005, rand=.005, kopkl=(2.1, .96, 2.1)) if naam in ('S0', 'S3') else dict(rand=.003, mi='Touw_Doek') if naam == 'S1' else dict(rand=.003, dop=(.026, .030, (.46, .36, .21))) if naam == 'E1' else dict(rand=.003)))
        mb.build('Vat_%s' % naam, C_LAD)
    # liggend vat met de kop naar voren
    mb = MB(1.25)
    a, b = Vector(F.plek(1308, 2121, .06)), Vector(F.plek(1308, 2121, .06))
    b.y = .80
    vat(mb, a, b, .205, .188, 'S5', dop=(0, .036, (.74, .64, .47)), diep=.004, wand=.006)
    mb.build('Vat_S2', C_LAD)
    # Rijen erachter, tot aan de kim. Ze liggen in het donker en zijn daarom eenvoudiger.
    mb = MB(.30)
    n = 0
    # de tweede rij: op de foto kijk je er net onder het dek overheen, begin en eind zijn daar gemeten
    tweede = [('A1', 1912, 2130, 1.20), ('A2', 2133, 2345, 1.19), ('A3', 2345, 2602, 1.18), ('A4', 2604, 2830, 1.16), ('F1', 5203, 5425, 1.19), ('F3', 5582, 5806, 1.18)]
    for naam in F.VATEN:
        if naam in ('A1', 'A2', 'A3', 'A4', 'F1', 'F2', 'F3', 'F4') or naam[0] in 'SH':
            continue
        p0, p1, buik, kop = F.vat_maat(naam)
        tweede.append((naam, F.VATEN[naam][0], min(F.VATEN[naam][2], 3215 if naam[0] == 'B' else 9e9), (p0[2] + p1[2]) / 2))
    for naam, u0, u1, z in tweede:
        a, b = F.plek(u0, 2010, .93)[0], F.plek(u1, 2010, .93)[0]
        n += 1
        vat(mb, (a, .93, z), (b, .93, z), .288, .235, naam, seg=20, fijn=False, kl=(.62, .50, .40))
        TWEEDE_RIJ.append((a, b, z))
    # achter het gelakte vat links ligt er nog een met zijn kop naar voren
    q = F.plek(1658, 1957, .97)
    vat(mb, (q[0], .97, q[2]), (q[0], 1.62, q[2]), .215, .175, 'S3', seg=20, fijn=False, dop=(.005, .024, (.80, .66, .48)), kl=(.60, .46, .36), kopkl=(.42, .30, .22))
    # rechtop achter de voet van de grote mast
    vat(mb, (-2.55, 1.01, Z_RUIM), (-2.55, 1.01, 1.36), .325, .26, 'S3', seg=24, fijn=False, kl=(.55, .44, .34))
    for y in (1.52, 2.08, 2.62):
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
                vat(mb, (x - .395, y, z), (x + .395, y, z), .28, .215, rng.choice(F.VAT_TEGEL), seg=16, fijn=False,
                    kl=tuple(rng.uniform(.55, .70) * c for c in (1, .86, .76)))
    mb.build('Vaten_Achter', C_LAD)
    bouw_lichtstippen()
    # latten waar de onderste rij op rust
    mb = MB()
    for u0, u1 in ((1890, 2990), (3050, 3290), (3540, 3965), (4055, 4835), (4880, 5010), (5095, 6060), (6200, 6440)):
        a, b = F.X(u0), F.X(u1)
        n_k = len(KAARTEN)
        MB().balk((a, .22, 0), (b, .22, 0), .07, .055, 'grenen', (0, 0, 1), .008, kl=(1, 1, 1))      # telt niet mee, houdt alleen het toeval gelijk
        del KAARTEN[n_k:]
        mb.balk((a, .52, Z_RUIM + .03), (b, .52, Z_RUIM + .03), .07, .06, 'grenen', (0, 0, 1), .008, kl=(1.08, 1.05, .98))
    # ronde pennen die op de foto onder een paar vaten uitsteken
    with eigen_toeval(17, 0):
        for u, v, r_, kl in ((2177, 2381.5, 6, (.33, .19, .12)), (3620, 2387, 7, (.55, .32, .18)), (4104, 2385, 7.5, (.34, .19, .11)), (4575, 2385, 6.5, (.72, .42, .23))):
            p = Vector(F.plek(u, v, .235 if u > 2300 else .13))
            mb.draai(p + Vector((0, .2, 0)), p, [(0, r_ / 315), (.95, r_ / 315), (1, r_ / 480)], 12, 'Effen', srgb(kl), dicht=(0, 1))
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

    def mast(naam, as_, r, rij, kl=(1, 1, 1), top=0., voet=0.):
        """as_: punten (u, v) van onder naar boven."""
        mb = MB(1.1)
        (ua, va), (ub, vb) = as_[0], as_[-1]
        z0, z1 = Z_(va), Z_(vb)
        n = 26
        prof = [(0, r - .014), (.0035, r)] + [(i / n, r) for i in range(1, n)] + [(.9965, r), (1, r - .014)]
        if voet:                              # smalle lichte rand onderaan
            prof[:2], kl0 = [(0, r - .006), (.0004, r), (.0014, r)], kl
            kl = lambda t, h: tuple(voet * c for c in kl0(t, h)) if t < .001 else kl0(t, h)
        i0 = len(mb.v)
        mb.draai((X_(ua), 0, z0), (X_(ub), 0, z1), prof, 40, 'Mast_Gelakt', kl, uv_mast(rij), oog=True)
        hart = lijn([(Z_(v), X_(u)) for u, v in as_])
        recht = lijn([(z0, X_(ua)), (z1, X_(ub))])
        for i in range(i0, len(mb.v)):
            x, y, z = mb.v[i]
            # de bovenkant is niet helemaal haaks afgezaagd
            mb.v[i] = (x + hart(z) - recht(z), y, z + (top * (x - recht(z)) if z > z1 - .06 else 0))
        for i_, kr_ in enumerate(F.KRAGEN):       # houten ringen, met de tekening van de foto
            if kr_[0] != naam:
                continue
            xc, prof, r_, ac = F.kraag(i_)
            z0_, z1_ = prof[0][1], prof[-1][1]
            lp = np.concatenate([[0], np.cumsum([math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(prof, prof[1:])])])

            def uv_kraag(l, h, t, i_=i_, ac=ac, lp=lp):
                d = (math.tau * h - ac + math.pi) % math.tau - math.pi
                s_ = d / (F.KRAAG_BOOG * D2R)
                s_ = (2 - abs(s_)) * (1 if s_ > 0 else -1) if abs(s_) > 1 else s_
                q = abs(l - lp[1]) / (lp[-1] - lp[1])       # de onderkant krijgt de tekening van de bovenkant
                return (i_ * 256 + 128 + 125 * s_) / 2048, 1 - (1600 + 62.5 - 61 * min(q, 1)) / RH
            i1 = len(mb.v)
            mb.draai((xc, 0, z0_), (xc, 0, z1_), [((z - z0_) / (z1_ - z0_), ro) for ro, z in prof], 72, 'Vat_Gelakt', (F.VAT_FEL,) * 3, uv_kraag, dicht=(0, 0))
            if kr_[2] == 1946.5:              # op de foto ligt de achterste helft van deze ring net boven de dekrand
                mb.v[i1:] = [(x, y, z + .030 * smooth01(0, .05, y)) for x, y, z in mb.v[i1:]]
            if kr_[5] < 1:
                x0_ = xc - kr_[5] * kr_[3] / F.SCHAAL
                mb.v[i1:] = [(max(x, x0_), y, z) for x, y, z in mb.v[i1:]]
        mb.build(naam, C_TUIG)
    G_, F_ = F.MASTEN['Mast_Grootmast'][0], F.MASTEN['Mast_Fokkemast'][0]
    mast('Mast_Grootmast', G_, 71 / 315, 960, lambda t, h: meng((.52, .42, .30), (.75, .72, .86), smooth01(.36, .60, t)), top=.13, voet=1.7)
    # De fokkemast staat ver opzij van de lens: daardoor lijkt hij in de foto een kwart dikker dan hij is.
    mast('Mast_Fokkemast', F_, 53.5 / 315, 1088, top=.17)
    mb = MB(1.1)
    pa, pb = Vector((X_(3270), 0, Z_(1965))), Vector((X_(3253), 0, Z_(705)))
    r = 27 / 315
    mb.draai(pa, pb, [(0, r - .008), (.004, r), (.3, r), (.6, r), (.996, r), (1, r - .008)], 24, 'Mast_Gelakt', (.76, .70, .80), uv_mast(1088), oog=True)
    mb.build('Mast_Snauwmast', C_TUIG)
    # op het opperdek ligt om de grote mast een houten ring, die voor de doorsnede is doorgezaagd
    mb = MB(1.1)
    xc, h_, ri, ru, ym, n = X_(3440), .050, .221, .336, .020, 22
    zd = Z_OPPER(xc) - .004
    P = lambda r_, a, z: Vector((xc + r_ * math.cos(a), ym + r_ * math.sin(a), z))
    hk = [math.pi * i / n for i in range(n + 1)]
    n_, kr = mb.nerf('grenen'), (.46, .46, .60)
    k = mb.kaart(math.pi * ru + .02, ru - ri + h_ + .03)
    for a, b in zip(hk, hk[1:]):
        q = [P(ri, a, zd + h_), P(ru, a, zd + h_), P(ru, b, zd + h_), P(ri, b, zd + h_)]
        mb.los(q, [n_(p.x, .1 + .8 * (p.y - ym) / ru) for p in q], 'Hout_Planken', kr, (k, [(a * ru, 0), (a * ru, ru - ri), (b * ru, ru - ri), (b * ru, 0)]), (0, 0, 1))
        q = [P(ru, a, zd), P(ru, a, zd + h_), P(ru, b, zd + h_), P(ru, b, zd)]
        v0, v1 = ru - ri + .01, ru - ri + .01 + h_
        mb.los(q, [n_(a * ru, .1), n_(a * ru, .5), n_(b * ru, .5), n_(b * ru, .1)], 'Hout_Planken', kr, (k, [(a * ru, v1), (a * ru, v0), (b * ru, v0), (b * ru, v1)]),
               Vector((math.cos((a + b) / 2), math.sin((a + b) / 2), 0)))
    for a in (0., math.pi):
        q = [P(ri, a, zd), P(ru, a, zd), P(ru, a, zd + h_), P(ri, a, zd + h_)]
        mb.los(q, [n_(.3, .1), n_(.3 + ru - ri, .1), n_(.3 + ru - ri, .9), n_(.3, .9)], 'Hout_Planken', (.62, .62, .74),
               (mb.kaart(ru - ri + .01, h_ + .01), [(0, 0), (ru - ri, 0), (ru - ri, h_), (0, h_)]), (0, -1, 0))
    mb.build('Mast_Dekring', C_TUIG)
    # Boegspriet: loopt van de voet op het dek schuin langs de voorsteven omhoog.
    mb = MB(1.1)
    p0, p1 = Vector((X_(6494), 0, Z_(1518))), Vector((X_(8082.6), 0, Z_(226.5)))
    n = 24
    r0, r1 = 57 / 315, 45.6 / 315
    kap = .237 / (p1 - p0).length                                                          # over deze lengte loopt het eind rond toe
    r_ = lambda t: (r0 + (r1 - r0) * t) * (1 - max((t - 1 + kap) / kap, 0) ** 2.89) ** (1 / 2.89)
    prof = [(0, r0 - .012), (.003, r0)] + [(i / n, r_(i / n)) for i in range(1, n)] + [(1 - kap * (1 - s), r_(1 - kap * (1 - s))) for s in (.12, .36, .56, .72, .84, .925, .975, .995)]

    def sprietkleur(t, h):
        """Donkerder naar de punt. Langs de onderkant ligt weerschijn van de lichte zaal."""
        op = np.interp(t, (.35, .5, .65, .79, .91, 1), (0, 1.2, 2., 3.2, 1.6, 1.)) * smooth01(np.interp(t, (.5, .79), (.14, .08)), .21, h) * (1 - smooth01(.45, .6, h))
        # bij de voet loopt een smalle glans schuin naar beneden
        lijn_ = 1 - np.interp(t, (0, .035, .065, .08, .095, .11, .125, .2), (29, 26.5, 25.3, 23, 21.9, 19.6, 17.4, 15)) / 360
        gl = max(0., 1 - abs(h % 1 - lijn_) * 40)
        glans_ = [gl * np.interp(t, (0, .07, .095, .11, .13, .16), q) for q in ((1.7, 1.7, 1.4, 1., .4, 0), (2., 2., 1.5, 1., .4, 0), (3.8, 3.8, 2.7, 1.9, 1., 0))]
        return tuple(float(x * (1 + op + g)) for x, g in zip(meng((1.1, 1.08, .84), (.50, .52, .60), smooth01(.32, .66, t)), glans_))
    mb.draai(p0, p1, prof, 40, 'Spriet_Gelakt', sprietkleur, uv_mast(1216), oog=True, vloei=True)
    d = (p1 - p0).normalized()
    # het ronde eind staat een beetje scheef op de spriet
    w_ = d.cross(Vector((0, -1, 0)))
    for i, q in enumerate(mb.v):
        q = Vector(q)
        t = (q - p0).dot(d)
        los_ = q - p0 - d * t
        mb.v[i] = tuple(q - d * (.414 * los_.dot(w_) - .531 * los_.y) * min(max((t / (p1 - p0).length - .9) / (.1 - kap), 0), 1))
    # De voet is schuin afgezaagd. Op de foto zie je alleen de rand van de snede: het zaagvlak ligt van het oog af.
    sn_c, sn_n = Vector((7.217, -.103, 3.181)), Vector((-.096, .696, -.711))
    for i in range(80):
        q = Vector(mb.v[i])
        q += d * ((sn_c - q).dot(sn_n) / d.dot(sn_n))
        if i < 40:
            q += (p0 + d * (q - p0).dot(d) - q) * .06
        mb.v[i] = tuple(q)
    kop_ = next(i for i, f in enumerate(mb.f) if len(f) > 9)
    j0 = min(mb.f[kop_])
    for j in mb.f[kop_]:
        mb.v[j] = mb.v[j - j0]
    # de spriet is met de hand geschaafd en loopt een klein beetje krom
    krom = lijn([(X_(u), dv / 315) for u, dv in ((6494, 0), (6620, 1), (6800, 7), (7000, 12), (7200, 16), (7450, 17), (7600, 14), (7700, 10),
                                                 (7800, 4), (7900, -2), (7980, -7), (8070, -10))])
    mb.v = [(x, y, z - krom(x)) for x, y, z in mb.v]
    mb.kl = [k_ if len(f) < 9 or mb.v[f[0]][0] > 9 else (.6, .7, 1.1) for f, k_ in zip(mb.f, mb.kl)]
    mb.build('Boegspriet', C_TUIG)
    # Onder de snede staat de voet met een paar donkere, met de beitel gestoken vlakken op het dek.
    mb = MB()

    def op_snede(u, v):
        r = Vector(F.plek(u, v, 0)) - OOG_FOTO
        return OOG_FOTO + r * ((sn_c - OOG_FOTO).dot(sn_n) / r.dot(sn_n)) + sn_n * .004
    b_ = [Vector(F.plek(6454, 1466, .03))] + [op_snede(*q) for q in ((6464, 1493), (6475, 1507.5), (6493, 1523), (6509, 1533), (6528, 1539.5))]
    o_ = [Vector(F.plek(*q)) for q in ((6449, 1569, .03), (6473, 1569, .02), (6479, 1569, .02), (6527, 1569, .02))]
    m_ = Vector(F.plek(6475, 1546, -.05))
    with eigen_toeval(23, 0):
        n_, k = mb.nerf('ceder'), mb.kaart(.30, .30)
        for f, kl in (((b_[0], b_[1], b_[2], m_, o_[1], o_[0]), (3.6, 2.9, 3.3)), ((b_[2], b_[3], b_[4], m_), (.70, .50, .52)), ((m_, b_[4], o_[2], o_[1]), (.90, .72, 1.28)),
                      ((b_[4], b_[5], o_[3], o_[2]), (.64, .46, .43))):
            st = [(.03 + p.x - o_[0].x, .03 + p.z - o_[0].z) for p in f]
            mb.los(f, [n_(p.x - o_[0].x, .1 + 2.4 * (p.z - o_[0].z)) for p in f], 'Hout_Planken', kl, (k, st), (-.3, -1, -.2))
    mb.build('Boegspriet_Voet', C_TUIG)


# ------------------------------------------------------------------ vlaggenstok en vlag
def bouw_vlag():
    mb = MB()
    s0 = Vector((F.X(350), .10, F.Z(800)))
    s1 = s0 + Vector((-.29, 0, 2.02))
    mb.draai(s0, s1, [(0, .045), (1, .034)], 14, 'Mast_Gelakt', (1, 1, 1), uv_mast(1088))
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
        k, k2 = mb.kaart(3.6, 3.2), mb.kaart(3.6, 3.2)
        for (ya, za), (yb, zb) in zip(top, top[1:]):
            for x, nx in ((xc - .09, -1), (xc + .09, 1)):
                mb.los([(x, ya, -.72), (x, yb, -.72), (x, yb, zb), (x, ya, za)],
                       [n_(ya, .1), n_(yb, .1), n_(yb, .5 + .2 * zb), n_(ya, .5 + .2 * za)], 'Hout_Planken', kl,
                       (k if nx < 0 else k2, [(ya + .6, 0), (yb + .6, 0), (yb + .6, zb + .8), (ya + .6, za + .8)]), (nx, 0, 0))
            mb.los([(xc - .09, ya, za), (xc + .09, ya, za), (xc + .09, yb, zb), (xc - .09, yb, zb)],
                   [n_(ya, .1), n_(ya, .9), n_(yb, .9), n_(yb, .1)], 'Hout_Planken', kl,
                   (k, [(ya + .6, 2.8), (ya + .6, 2.98), (yb + .6, 2.98), (yb + .6, 2.8)]), (0, 0, 1))
        for y, z in (top[0], top[-1]):
            mb.los([(xc - .09, y, -.72), (xc + .09, y, -.72), (xc + .09, y, z), (xc - .09, y, z)],
                   [n_(0, .1), n_(0, .9), n_(1, .9), n_(1, .1)], 'Hout_Planken', kl,
                   (k if y < 0 else k2, [(0, 3), (.18, 3), (.18, 3.18), (0, 3.18)]), (0, -1 if y < 0 else 1, 0))
    mb.build('Standaard', C_STAND)
from mathutils.geometry import delaunay_2d_cdt


# ------------------------------------------------------------------ zakken: opgerold doek
WIT_DOEK = (F.ZAK_FEL,) * 3
_px = np.empty(F.DETAILS_B * F.DETAILS_H * 4, np.float32)
BEELD['details'].pixels.foreach_get(_px)
_px = _px.reshape(F.DETAILS_H, F.DETAILS_B, 4)


def detail_kleur(naam, u, v):
    """Kleur (lineair) van beeldpunt (u, v) in details.png."""
    s_, t_ = F.uv_detail(naam, u, v)
    c = _px[min(int(t_ * F.DETAILS_H), F.DETAILS_H - 1), min(int(s_ * F.DETAILS_B), F.DETAILS_B - 1)]
    fel = F.ZAK_FEL if naam.startswith('zak_') else 1.
    return [fel * q for q in srgb([float(q) for q in c[:3]])]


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
    return l * PX, 1 - (1412 + 120 * (d % 1)) / RH


LINNEN = (1.10, .70, .44)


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
            g = min(zacht(tegel, *q) / wit, 1.3)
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
            mb.vlak(f, [uvd(x[0]) for x in q], 'Doek_Foto', WIT_DOEK, (kt, [st(x[0]) for x in q]), True)
    for i in range(n):
        q = [ringen[-1][i], ringen[-1][(i + 1) % n], (m, mid)]
        mb.vlak([x[1] for x in q], [uvd(x[0]) for x in q], 'Doek_Foto', WIT_DOEK, (kt, [st(x[0]) for x in q]), True)
    # de rol zelf loopt vanaf de kop het ruim in
    weg, lang, krimp = np.array(z['weg'], float), z['lang'], z['krimp']
    zd = sum(map(ord, naam)) * 1.7
    om = float(np.hypot(*(np.roll(rand_, -1, 0) - rand_).T).sum()) * k
    kr = mb.kaart(om, lang + .05)
    # Per streng van de rol: tot waar hij op de foto te zien is. Daar valt een ring, zodat de overgang van foto naar gewoon doek een nette lijn is.
    baan = lambda p, t: m + weg * t + (p - m) * (1 + (krimp - 1) * t)
    tot = np.zeros(n)
    for i, p in enumerate(rand_):
        for t in np.linspace(.0125, 1, 80):
            q = baan(p, t)
            if binnen_veelhoek(kop, *q) or not binnen_veelhoek(z['omtrek'], *q):
                break
            tot[i] = t
    tot = np.median([np.roll(tot, -1), tot, np.roll(tot, 1)], axis=0)
    te_zien = tot > .02
    tot = np.where(te_zien, np.clip(tot, .04, .95), .32)
    eind = z.get('eind')
    gs = (0, .12, .35, .68, 1, 1.25, 1.6, 2) if eind else (0, .12, .35, .68, 1, 1.45, 2)
    vorige, NR = [x[1] for x in ringen[0]], len(gs)
    ts = [[g * s if g <= 1 else s + (1 - s) * (g - 1) for g in gs] for s in tot]
    # eind: ((u, diepte), ...) waar het verlichte deel in de schaduw verdwijnt; daarachter loopt de rol snel weg
    grens = [np.interp(baan(p, s)[0], *zip(*eind)) if eind else 0. for p, s in zip(rand_, tot)]
    plekken = [[p for p in rand_]]
    alle = [vorige]
    for a in range(1, NR):
        rij, pl = [], []
        for i, p in enumerate(rand_):
            t = ts[i][a]
            r = (p - m)
            e = r / max(np.hypot(*r), 1e-6)
            q = m + weg * t + r * (1 + (krimp - 1) * t)
            w = Vector((p[0] / 26 + zd, p[1] / 26, t * 3.2 * lang / .5))
            q = q + e * ((4.5 * ruis.noise(w * .55) - 3.5 * abs(ruis.noise(w * 1.1))) * smooth01(0, .35, t))
            pl.append(q)
            rij.append(len(mb.v))
            y = y0 + .020 + lang * t
            if eind:
                g = gs[a]
                y = y0 + .020 + (grens[i] - y0 - .020) * g ** 1.3 if g <= 1 else grens[i] + (y0 + lang - grens[i]) * (g - 1) ** .7
            mb.v.append(F.plek(q[0], q[1], y))
        alle.append(rij)
        plekken.append(pl)
    for a in range(NR - 1):
        for i in range(n):
            j = (i + 1) % n
            f = [alle[a][j], alle[a][i], alle[a + 1][i], alle[a + 1][j]]
            pl = [plekken[a][j], plekken[a][i], plekken[a + 1][i], plekken[a + 1][j]]
            ti, tj = ts[i], ts[j]
            s_ = (kr, [(om * (i + 1) / n, tj[a] * lang), (om * i / n, ti[a] * lang), (om * i / n, ti[a + 1] * lang), (om * (i + 1) / n, tj[a + 1] * lang)])
            if a < 4 and te_zien[i] and te_zien[j]:
                mb.vlak(f, [uvd(x) for x in pl], 'Doek_Foto', WIT_DOEK, s_, True)
            else:
                l = [(om * (i + 1) / n), om * i / n]
                mb.vlak(f, [uv_doek(tj[a] * lang, l[0]), uv_doek(ti[a] * lang, l[1]), uv_doek(ti[a + 1] * lang, l[1]), uv_doek(tj[a + 1] * lang, l[0])],
                        'Touw_Doek', tuple(np.multiply(.08 if eind and a == 4 else z.get('achterin', 1.), LINNEN)), s_, True)
    x_, y_ = rand_.T
    if float((x_ * np.roll(y_, -1) - np.roll(x_, -1) * y_).sum()) > 0:       # de kop kijkt naar de kijker
        mb.keer()
    p = [Vector(mb.v[i]) for i in alle[-1]]
    mb.los(p, [uv_doek(q.x, q.z % 1) for q in p], 'Touw_Doek', (.6, .58, .54), (mb.kaart(b, h, .3), [(q.x - p[0].x + b / 2, q.z - p[0].z + h / 2) for q in p]), (0, 1, 0))
    for a, b in F.RAFELS.get(naam, ()):
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.hypot(*(b - a))
        q = np.array((-d[1], d[0])) * .9
        pts = [F.plek(*(a + q), y0 + .004), F.plek(*(a - q), y0 + .004), F.plek(*(b - q * .5), y0 - .004), F.plek(*(b + q * .5), y0 - .004)]
        mb.los(pts, [uv_doek(.1, .2)] * 4, 'Touw_Doek', LINNEN, (mb.kaart(.03, .02), [(0, 0), (0, .01), (.02, .01), (.02, 0)]), (0, -1, 0))
    mb.build('Zak_' + naam, C_LAD)


def bouw_doekpunt():
    """Het lange doek op de vaten steekt links achter de staander uit, met een gerafelde rand."""
    mb = MB(1.)
    p = F.DOEKPUNT
    b, h = 140 / 315, 74 / 315
    kt = mb.kaart(b, h)
    st = lambda q: ((q[0] - 3930) / 315, (2052 - q[1]) / 315)
    m = (4000, 2012)
    y = lambda q: .37 + .03 * math.sin(q[0] * .09) + .02 * math.sin(q[1] * .11 + 1)
    for a, c in zip(p, p[1:] + p[:1]):
        q = [m, a, c]
        mb.los([F.plek(*r, y(r)) for r in q], [uv_doek((r[0] - 3900) / 315, (r[1] - 1970) / 315) for r in q], 'Touw_Doek', LINNEN, (kt, [st(r) for r in q]), (0, -1, 0))
    for (u, v), (u1, v1) in (((3944, 2001), (3925, 2004)), ((3942, 2003), (3914, 2007)), ((3940, 2005), (3921, 2003)), ((3939, 2008), (3930, 2012)),
                             ((3960, 2029), (3953, 2028)), ((3962, 2036), (3954, 2037)), ((3964, 2041), (3956, 2043))):
        mb.los([F.plek(u, v - .7, .36), F.plek(u, v + .7, .36), F.plek(u1, v1, .355)], [uv_doek(.1, .2)] * 3, 'Touw_Doek', LINNEN,
               (mb.kaart(.03, .02), [(0, 0), (0, .01), (.02, .01)]), (0, -1, 0))
    mb.build('Zak_16', C_LAD)


def bouw_lap(naam, z):
    """Lang stuk doek dat over de vaten ligt: voorkant uit de foto, bol naar voren, bovenkant naar achteren."""
    mb = MB(1.3)
    tegel, nu, nv = 'zak_' + naam, 60 if naam == '14' else 34, 12
    bo, on, vlak = z['boven'], z['onder'], z.get('vlak')

    def punt(i, j):
        a, s = i / nu, j / nv
        ub, ut = on[0][0] + (on[-1][0] - on[0][0]) * a, bo[0][0] + (bo[-1][0] - bo[0][0]) * a
        vb, vt = F.tussen(on, ub), F.tussen(bo, ut)
        return ub + (ut - ub) * s, vb + (vt - vb) * s

    def P(i, j, extra=0.):
        u, v = punt(i, j)
        s = j / nv
        g = min(zacht(tegel, u, v) / .62, 1.3)
        rnd = min(i, nu - i) / nu
        if vlak:
            y = z['y'] + .045 * max(0, 1 - s / .3) ** 2 + z['diep'] * max(0, (s - .45) / .55) ** 2
            return F.plek(u, v, y + .022 * (1 - g) + .04 * smooth01(.04, 0, rnd))
        y = z['y'] + (.08 * (1 - s / .25) ** 2 if s < .25 else z['diep'] * ((s - .25) / .75) ** 1.7)
        return F.plek(u, v, y + .055 * (1 - g) + .10 * smooth01(.05, 0, rnd))
    W, H = (bo[-1][0] - bo[0][0]) / 315, .45
    uvf = lambda i, j: [F.uv_detail(tegel, *punt(*q)) for q in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
    mb.rooster(P, uvf, nu, nv, W, H, 'Doek_Foto', WIT_DOEK, naar=(0, -1, .3))
    if vlak and vlak is not True:             # de bovenkant loopt onder het dek door naar achteren en ligt in de schaduw
        def B(i, j):
            u, v = punt(i, nv)
            y0_ = P(i, nv)[1]
            return F.plek(u, v - (v - F.tussen(vlak, u)) * (j / 4) ** .7, y0_ + (.34 - y0_) * j / 4)
        for j0, n_, kl in ((0, 1, (.70, .55, .42)), (1, 3, (5.6, 4., 2.7))):
            mb.rooster(lambda i, j: B(i, j + j0), lambda i, j: [uv_doek(a / nu * W, b / 4 * .3) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))],
                       nu, n_, W, .3 * n_ / 4, 'Touw_Doek', kl, naar=(0, -.3, 1))

    if naam == '14':                          # achter de verlichte rand loopt het doek in de schaduw door tot onder het dek
        def B(i, j):
            (u, v), y0_ = punt(i, nv), P(i, nv)[1]
            t = (j / 4) ** .8
            return F.plek(u, v + (1908 - v) * t, y0_ + (.80 - y0_) * t)
        mb.rooster(B, lambda i, j: [uv_doek(a / nu * W, b / 4 * .3) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], nu, 4, W, .3, 'Touw_Doek',
                   (.039, .017, .0082), naar=(0, -1, .3))
    if naam == '13':                          # een rol: achter de verlichte voorkant loopt hij onder het dek door naar achteren
        def R(i, j):
            a, t = i / nu, j / 4
            u, v = punt(i, nv)
            return F.plek(u - 215 * t, v - 91 * t - 5 * math.sin(math.pi * a) * t, P(i, nv)[1] + .80 * t)
        mb.rooster(R, lambda i, j: [uv_doek(a / nu * W, b / 4 * .8) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], nu, 4, W, .8, 'Touw_Doek', LINNEN, naar=(-.4, -.3, 1))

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
    bouw_doekpunt()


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
    borst = [(7386, 1010), (7389, 972), (7412, 957), (7450, 957), (7496, 963), (7534, 984), (7548, 1012), (7500, 1040), (7430, 1040)]
    d = [vorm(romp, yc, .235, (7435, 1080), 2.0), vorm(nek, yc, .20, (7385, 950)), vorm(borst, yc + .02, .13, (7465, 1005)),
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
        f = 1. - .18 * smooth01(1035, 1060, v) + .73 * smooth01(1130, 1240, v)
        s = float(np.interp(v, [850, 985, 993, 1060, 1110, 1125], [7500, 7420, 7372, 7327, 7306, 7270]))      # links van deze lijn ligt de nek in de schaduw van de spriet
        dof = .95 * smooth01(s + 8, s - 22, u) * smooth01(1135, 1105, v)
        if (c - m0).dot(voor) > .16 and c.z > m0.z - .2:                  # gezicht: ogen, neus en bek donkerder, zoals geschilderd
            a = min((c - o).length for o in oog_)
            b = min((c - neus_).length * .8, min((c - o).length for o in bek_) * 1.35)
            return meng(meng((1.75, 1.75, 1.75), (.20, 1., .9), 1 - smooth01(.022, .038, min(a, b))), (.24, 1.5, .85), dof)
        # rug onder de boegspriet: daar is de verf bijna zwart
        return meng((f, f, f), (.24, 1.5, .85), dof)
    klont('Boegbeeld_Leeuw', C_ROMP, d, kleur, 'Verf_Rood', .0105, 7, 11000,
          lambda c: F.uv_detail('lijf', *F.beeld(c.x, c.y if c.y < yc else 2 * yc - c.y, c.z)))
    # manen: het reliëf van de lokken komt uit de foto. De rand en de achterkant zie je daar niet: daar lopen de lokken door, om de kop heen.
    mb = MB(.9)
    n, K = 168, 12
    rand_ = gelijk(F.LEEUW_MANEN, n)
    m = np.array((7480., 912.))
    draai_om = float((rand_[:, 0] * np.roll(rand_[:, 1], -1) - np.roll(rand_[:, 0], -1) * rand_[:, 1]).sum()) > 0

    def voor_(f, w):
        """Dikte aan de fotokant: bol als een kop met haar. Links, onder de boegspriet, vlakker: anders valt de schaduw van de spriet erop."""
        d = m - np.array(w)
        l = .6 * smooth01(-.25, .35, d[0] / max(np.hypot(*d), 1.)) * smooth01(.2, .6, f)
        return .25 * math.sqrt(max(1 - f ** 2.4, 0.)) * (1 - l) + (.165 + .10 * (1 - f * f)) * l
    achter_ = lambda f: .15 * math.sin(math.pi * min(1., (1 - f) / .52))          # aan de andere kant een kraag rond het gezicht
    goud = lambda h: (2.45 * h, 2.36 * h, 2.24 * h)
    st = lambda w: ((w[0] - 7360) * px, (1050 - w[1]) * px)
    k_voor, k_rand, k_achter = mb.kaart(.72, .85), mb.kaart(2.4, .36), mb.kaart(.72, .85)
    rond = lambda a, r: np.mean([np.roll(a, k) for k in range(-r, r + 1)], 0)
    straal_ = np.hypot(*(rand_ - m).T)
    lengte_ = float(np.hypot(*(np.roll(rand_, -1, 0) - rand_).T).sum()) * px
    hoog = np.maximum(rond(np.max([np.roll(straal_, k) for k in range(-3, 4)], 0), 3), straal_)            # vloeiende lijn over de toppen van de lokken
    groef = hoog - straal_                                                                                # en zo diep liggen de gleuven ertussen, in beeldpunten
    hang = rond(np.roll(rand_[:, 1], -3) - np.roll(rand_[:, 1], 3), 5)
    hang = hang / np.abs(hang).max()                                                                     # lokken hangen naar de achterkant toe omlaag

    def lees_(a, i):
        i %= n
        k = int(i)
        return a[k % n] * (1 - i + k) + a[(k + 1) % n] * (i - k)

    def dik_(b_):
        return min(sum(helderheid('manen', b_[0] + a, b_[1] + b) for a in (-3, 0, 3) for b in (-3, 0, 3)) / 9 / .11, 1.7)

    def punt(w, diep):
        mb.v.append(tuple(F.plek(w[0], w[1], yc + diep)))
        return len(mb.v) - 1

    def schuif(i, t):
        """Zoveel plaatsen schuift een lok langs de rand op, van voor (t = 0) naar achter (t = 1)."""
        return 10. * smooth01(.42, 1.05, t) * lees_(hang, i) + 1.7 * math.sin(7. * t + .23 * i) * smooth01(.40, .70, t)
    richel = lambda x: 1 - abs(2 * (x % 1) - 1) ** 1.6

    def om_(i, i2, f, diepte, fijn):
        """Straal (deel van de omtrek op de foto) voorbij de rand: gleuven op hun verschoven plek, nooit buiten de omtrek."""
        r_, g_ = lees_(straal_, i), lees_(groef, i2)
        c_ = i2 / n * lengte_
        h2 = richel(c_ / .030 + .3 * math.sin(11 * c_))
        return min((f * lees_(hoog, i) - diepte * g_) / r_ - .016 * fijn * (1 - h2), 1.), 1 - .50 * diepte * smooth01(0., 9., g_) - .22 * fijn * (1 - h2)
    # elk punt: (nummer, plek van de verf op de foto, kleur, plek in de lichtkaart)
    ringen = []

    def randlicht(p):
        d = (p - m) / max(np.hypot(*(p - m)), 1.)
        return 1 - .60 * smooth01(-.30, -.75, d[1]) + (.65 + .5 * smooth01(.3, .7, d[1])) * smooth01(.40, .80, d[0] + .3 * max(d[1], 0)) * smooth01(-.70, -.30, d[1])
    for f in (.90, .95):
        rij = []
        for p in rand_:
            b_ = m + (p - m) * f
            g, zijde = dik_(b_), smooth01(.88, .95, f)
            straal = f - .045 * zijde * (1.7 - g)
            w = m + (p - m) * straal
            rij.append((punt(w, -voor_(f, p) - .036 * (g - .6) * (1 - zijde)), b_, goud((1.2 + .3 * zijde) * (1 + (randlicht(p) - 1) * (.35 + .65 * zijde))), st(w), straal, tuple(w)))
        ringen.append(rij)
    for k in range(1, K):
        t, rij = k / K, []
        sn, cs = math.sin(math.pi * t), math.cos(math.pi * t)
        for j in range(2 * n):
            i = j / 2
            p, i2 = lees_(rand_, i), i - schuif(i, t)
            if t <= .5:
                h_ = 1.5 * randlicht(p)
                r_ = ringen[1][int(i) % n][4] * (1 - i % 1) + ringen[1][(int(i) + 1) % n][4] * (i % 1)
                straal, diep = r_ + (1 - r_) * sn ** .8, -voor_(.95, p) * cs
            else:
                straal, h_ = om_(i, i2, .76 + .24 * sn ** .75, 1., smooth01(.5, .7, t))
                diep, h_ = -achter_(.76) * cs, h_ * (1.5 * randlicht(p) + (1.2 - 1.5 * randlicht(p)) * smooth01(.5, .85, t))
            w = m + (p - m) * straal
            b_ = m + (lees_(rand_, i2) - m) * (.955 - .03 * t)
            rij.append((punt(w, diep), b_, goud(h_), (i / n * lengte_, .02 + .32 * t)))
        ringen.append(rij)
    for f in (.76, .71, .655, .60, .54, .48, .41, .34, .26, .17, .08):
        rij = []
        for i, p in enumerate(rand_):
            i2 = i - schuif(i, 1.)
            b_ = m + (lees_(rand_, i2) - m) * (.925 - .9 * (.76 - f))
            straal, h_ = om_(i, i2, f, smooth01(.35, .76, f), smooth01(.35, .76, f))
            w = m + (p - m) * max(straal, .05)
            rij.append((punt(w, max(achter_(f) + .020 * (dik_(b_) - .6), .002)), b_, goud(1.2 * h_), st(w)))
        ringen.append(rij)

    def lap_(hoeken, kt, deel_=None):
        """hoeken: (ring, nummer). deel_: welke ring in de strook van de rand welke t heeft."""
        h = [ringen[r][q % len(ringen[r])] for r, q in hoeken]
        if deel_ is None:
            st_ = [x[3] for x in h]
        else:
            st_ = [(q / len(ringen[r]) * lengte_, .02 + .32 * (r - 1) / K) for r, q in hoeken]
        mb.vlak([x[0] for x in h], [F.uv_detail('manen', *x[1]) for x in h], 'Goud_Foto', [x[2] for x in h], (kt, st_), True)
    for r in range(len(ringen) - 1):
        kt, strook = (k_voor, None) if r == 0 else (k_rand, 1) if r <= K else (k_achter, None)
        n0, n1 = len(ringen[r]), len(ringen[r + 1])
        for i in range(n):
            if n0 == n1:
                for q in range(n0 // n):
                    e = i * (n0 // n) + q
                    lap_([(r + 1, e), (r + 1, e + 1), (r, e + 1), (r, e)], kt, strook)
            elif n0 < n1:
                for d_ in ([(r + 1, 2 * i), (r + 1, 2 * i + 1), (r, i)], [(r + 1, 2 * i + 1), (r, i + 1), (r, i)], [(r + 1, 2 * i + 1), (r + 1, 2 * i + 2), (r, i + 1)]):
                    lap_(d_, kt, strook)
            else:
                for d_ in ([(r + 1, i), (r, 2 * i + 1), (r, 2 * i)], [(r + 1, i), (r + 1, i + 1), (r, 2 * i + 1)], [(r + 1, i + 1), (r, 2 * i + 2), (r, 2 * i + 1)]):
                    lap_(d_, kt, strook)
    lap_([(len(ringen) - 1, i) for i in range(n)], k_achter)
    # Binnen de ring op .90 een gelijkmatig net: met steeds kleinere ringen komen er strepen naar het midden toe.
    rnd = [(x[5], x[0]) for x in ringen[0]]
    pol = [w for w, _ in rnd]
    binnen_ = [tuple(m + (p - m) * .885) for p in rand_]
    pts, stap = [Vector(p) for p in pol], 3.1
    for iy in range(int((max(p[1] for p in pol) - min(p[1] for p in pol)) / stap) + 1):
        for ix in range(int((max(p[0] for p in pol) - min(p[0] for p in pol)) / stap) + 1):
            u, v = min(p[0] for p in pol) + (ix + .5 * (iy % 2)) * stap, min(p[1] for p in pol) + iy * stap
            if binnen_veelhoek(binnen_, u, v):
                pts.append(Vector((u, v)))
    uv2, _, driehoek, *_ = delaunay_2d_cdt(pts, [], [list(range(len(pol)))], 1, 1e-4)
    nr_, hoek_ = [], np.arctan2(rand_[:, 1] - m[1], rand_[:, 0] - m[0])
    volg = np.argsort(hoek_)
    for k_, p in enumerate(uv2):
        if k_ < len(rnd) and (Vector(rnd[k_][0]) - p).length < .01:
            nr_.append(rnd[k_][1])
            continue
        d_ = np.array(p) - m
        f = float(np.hypot(*d_) / np.interp(math.atan2(d_[1], d_[0]), hoek_[volg], straal_[volg], period=math.tau))
        nr_.append(punt(p, -voor_(f, p) - .036 * (dik_(p) - .6)))
    for f_ in driehoek:
        q = [uv2[k_] for k_ in f_]
        f_ = list(f_)
        if (q[1] - q[0]).cross(q[2] - q[0]) < 0:
            f_, q = f_[::-1], q[::-1]
        f_, q = (f_, q) if draai_om else (f_[::-1], q[::-1])
        mb.vlak([nr_[k_] for k_ in f_], [F.uv_detail('manen', *p) for p in q], 'Goud_Foto', goud(1.2), (k_voor, [st(p) for p in q]), True)
    mb.keer()
    ob = mb.build('Boegbeeld_Manen', C_ROMP)
    ob.visible_shadow = False                 # op de foto valt er op het lijf geen schaduw van de manen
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

    def reling(punten, posten, dik, y_van, voet, kl, hel=0., br=None, post=1.):
        """punten: (u, v) van de leuning. posten: u onderaan. voet(u) -> v van de onderkant. hel: overhellen in beeldpunten."""
        pp = []
        for (u0, _), (u1, _) in zip(punten, punten[1:]):
            m = max(1, round((u1 - u0) / 90))
            pp += [u0 + (u1 - u0) * i / m for i in range(m)]
        pp = [Vector(F.plek(u, F.tussen(punten, u), y_van(u))) for u in pp + [punten[-1][0]]]
        # één doorlopende lat met gebroken randen
        sec, B, H, f_ = [], (br or dik * 1.25) / 2, dik / 2, .008
        for i, p in enumerate(pp):
            t = (pp[min(i + 1, len(pp) - 1)] - pp[max(i - 1, 0)]).normalized()
            nr = Vector((-t.y, t.x, 0)).normalized()
            op = t.cross(nr)
            op = op if op.z > 0 else -op
            sec.append([p + nr * a + op * b for a, b in ((-B, -H + f_), (-B, H - f_), (-B + f_, H), (B - f_, H), (B, H - f_), (B, -H + f_), (B - f_, -H), (-B + f_, -H))])
        om = np.concatenate([[0.], np.cumsum([(b - a).length for a, b in zip(pp, pp[1:])])])
        us = [F.beeld(*p)[0] for p in pp]
        mb.lijst(sec, 'ceder', (lambda t: kl(float(np.interp(t * om[-1], om, us)))) if callable(kl) else tint(.02, kl))
        kl = kl(1700) if callable(kl) else kl
        for u in posten:
            y = y_van(u)
            a = Vector(F.plek(u, voet(u), y))
            b = Vector(F.plek(u + hel, F.tussen(punten, u + hel), y))
            b.z -= dik * .4
            mb.draai(a, b, [(0, dik * .40 * post), (1, dik * .36 * post)], 10, 'Hout_Planken', tint(.03, tuple(.72 * c for c in kl)), dicht=(0, 0),
                     uvf=lambda l, h, t, n_=mb.nerf('ceder'): n_(l, abs(2 * h - 1)))
    # achterdek, verre kant
    ya = lambda u: min(half_w(max(F.plek(u, 900, 2.4)[0], -11.5), 4.9) - .10, 10 * (-5.30 / ((u - 4200) / 315 + 6.83) - 1) - .04 if u < 712 else 9.)       # het begin ligt op de hekbalk
    reling([(600, 843), (640, 846), (797, 859.6), (799, 859.8), (859, 862.6), (861, 862.7), (950, 866.5), (1225, 877), (1485, 888.5), (1930, 903), (2330, 913), (2834, 920)], (1143, 1703, 2255, 2815), .046, ya,
           lambda u: F.tussen([(1100, 908), (1700, 950), (2255, 985), (2820, 1008)], u),
           # links van de kajuit vangt hij meer licht dan de lampen hier geven
           lambda u: tuple((.34 if 798 < u < 860 else 1.) * float(np.interp(u, (600, 823, 957, 1270, 1538, 2834), k))
                           for k in ((2.1, 2.5, 3.4, 2.9, 1.5, 1.42), (1.8, 2.1, 2.8, 2.2, 1.25, 1.20), (2.4, 2.9, 3.4, 2.3, 1.5, 1.5))))
    # kuil
    yk = lambda u: op_huid(min(max(u, 3200), 5030), 1080)[1] + .055
    reling([(3199, 962), (3600, 957), (4000, 955), (4400, 959), (4740, 962), (5130, 947)], (3823, 4233, 4640, 5005), .066, yk,
           lambda u: F.tussen([(3195, 1074), (4000, 1068), (4740, 1060), (5030, 1058)], u), (1.55, 1.45, 1.50), 7, post=.78)
    # bak, langs de verre boord
    yb = lambda u: op_huid(min(max(u, 5040), 6900), 962)[1] + .03 if u < 6800 else lijn([(6800, op_huid(6800, 928)[1] + .03), (7153, .42)])(u)
    reling([(5034, 908), (5500, 889), (6075, 865), (6600, 845), (7153, 825)], (5060, 5475, 5930, 6460, 7065), .052, yb,
           lambda u: F.tussen([(5036, 972), (5500, 958), (6075, 946), (6600, 930), (7080, 918)], u), (1.22, 1.20, 1.45))
    # voorkant van de bak
    a, b = Vector((4.594, .03, 4.748)), Vector((4.624, 2.97, 4.667))
    eind = MB()                               # het verre eind werpt op de foto geen schaduw op de boord
    m = a.lerp(b, .86)
    with eigen_toeval(21, 51):
        mb.balk(a, m, .062, .046, 'ceder', (0, 0, 1), .008, kl=(1.33, .89, .67), koppen=(1, 0))
        eind.balk(m, b, .062, .046, 'ceder', (0, 0, 1), .008, kl=(.80, .45, .32), koppen=(0, 1))
        for t in (.077, .53, .979):
            p, deel = a.lerp(b, t), eind if t > .86 else mb
            hout, kl = ('grenen', (2.6, .87, .90)) if t < .1 else ('ceder', (4.9, 3.0, 2.8) if t < .8 else (1.9, 1.3, 1.1))
            deel.draai((p.x, p.y, bak(p.x, p.y) - .01), (p.x, p.y, p.z - .015), [(0, .021), (1, .019)], 10, 'Hout_Planken', kl, dicht=(0, 0),
                       uvf=lambda l, h, t, n_=mb.nerf(hout): n_(l, abs(2 * h - 1)))
    mb.build('Relingen', C_UIT)
    eind.build('Reling_Bak_Eind', C_UIT).visible_shadow = False


# ------------------------------------------------------------------ gangspil, windas en stuurwiel
BEUK = (.80, .66, .66)


def bouw_spil():
    """Gangspil: voet van twee schijven, een klokvormig lijf, dan twee ronde schijven met acht bomen ertussen en een lage bol bovenop."""
    mb = MB(1.2)
    x, y = F.plek(4912, 1500, .06)[0], .06
    z0 = Z_OPPER(x) - .025
    n_ = mb.nerf('grenen')
    uvf = lambda l, h, t: n_(l * .6, abs((h * 4) % 2 - 1))

    def stuk(prof, seg=44, kl=BEUK, dicht=(0, 0), uvf_=None):
        a, b = prof[0][0], prof[-1][0]
        mb.draai((x, y, a), (x, y, b), [((z - a) / (b - a), r) for z, r in prof], seg, 'Hout_Planken', kl, uvf_ or uvf, dicht=dicht)
    stuk([(z0, .178), (z0 + .006, .184), (2.9995, .184), (3.0055, .1785), (3.0056, .150)], kl=(.88, .71, .67))
    stuk([(3.005, .1635), (3.0805, .1635), (3.0865, .158), (3.0866, .150)], kl=(.67, .63, .55))
    stuk([(3.086, .1565), (3.112, .1514), (3.143, .1440), (3.176, .1371), (3.228, .1290), (3.281, .1228), (3.334, .1192), (3.387, .1169), (3.495, .1159), (3.518, .1155),
          (3.524, .110), (3.5241, .060)], kl=(.72, .54, .51))
    stuk([(3.52, .090), (3.562, .090)], 28, (.42, .28, .22))
    # onderste schijf, kern en kop
    stuk([(3.5579, .060), (3.558, .1655), (3.563, .171), (3.628, .171), (3.633, .1655), (3.6331, .050)], kl=lambda t, h: tuple(c * (.30 if .56 < h < .93 else 1.) for c in (1.12, .76, .74)))
    stuk([(3.632, .060), (3.7270, .060)], 24, (.90, .75, .80))
    stuk([(3.7256, .050), (3.7257, .1690), (3.7310, .1748), (3.7990, .1748), (3.8040, .1700), (3.8041, .1520), (3.7990, .1510), (3.7991, .1400)], 56, (.92, .55, .50))
    # de bol is van één plank gedraaid: de nerf loopt er recht overheen
    rs = [.1475, .1440, .138, .126, .110, .090, .066, .040, .012]
    zs = [3.799] + [3.805 + .067 * math.sqrt(1 - (r / .150) ** 2) for r in rs[1:]]
    nb = mb.nerf('grenen')

    def vlak_uv(l, h, t):
        z = zs[0] + t * (zs[-1] - zs[0])
        r = float(np.interp(z, zs, rs))
        w = math.tau * h
        px_, py_ = r * math.sin(w), -r * math.cos(w)
        return nb(px_ * .97 + py_ * .24, .5 + (py_ * .97 - px_ * .24) / .32)
    mb.draai((x, y, zs[0]), (x, y, zs[-1]), [((z - zs[0]) / (zs[-1] - zs[0]), r) for z, r in zip(zs, rs)], 56, 'Hout_Dek', (1.09, .82, 1.04), vlak_uv, dicht=(0, 1))

    # bomen: bij de naaf vierkant, naar het eind toe rond en dunner. De punten liggen waar ze op de foto liggen.
    C = Vector((x, y, 3.676))
    ts = [0., .03, .12, .24, .36, .48, .60, .72, .84, .95, 1.]
    nv = 16

    def boom(c0, c1):
        d = (c1 - c0).normalized()
        zij = d.cross(Vector((0, 0, 1))).normalized()
        op = zij.cross(d).normalized()
        L = (c1 - c0).length
        kl = tint(.03, (.98, .93, 1.12))
        nerven = [mb.nerf('grenen', .08) for _ in range(4)]

        def P(i, j):
            t = ts[i]
            w = math.tau * j / nv
            c, s_ = math.cos(w), math.sin(w)
            f = (.0395 + (.0262 - .0395) * smooth01(.0, 1., t)) / max(abs(c), abs(s_)) ** (1 - smooth01(.18, .92, t))
            return c0 + d * (L * t) + (zij * c + op * s_) * f

        def uv(i, j):
            q = ((j + 2) // 4) % 4
            e = lambda jj: (jj + 2 - 4 * ((j + 2) // 4)) / 4
            return [nerven[q](L * ts[i], e(j)), nerven[q](L * ts[i + 1], e(j)), nerven[q](L * ts[i + 1], e(j + 1)), nerven[q](L * ts[i], e(j + 1))]
        O = .30
        mb.rooster(P, uv, len(ts) - 1, nv, L, O, 'Hout_Planken', kl, naar=lambda m: m - (c0 + d * (m - c0).dot(d)), st=lambda i, j: (L * ts[i], O * j / nv))
        for i, naar in ((0, -d), (len(ts) - 1, d)):
            pts = [P(i, j) for j in range(nv)]
            m = sum(pts, Vector()) / nv
            uvk = [((3.5 + 5 * (p - m).dot(zij)) * 256 / 2048, 1 - (2016 + 500 * (p - m).dot(op)) / 2048) for p in pts]
            mb.los(pts, uvk, 'Hout_Planken', (.62, .52, .50) if i == 0 else (1.05, .95, 1.0), (mb.kaart(.09, .09), [((p - m).dot(zij) + .045, (p - m).dot(op) + .045) for p in pts]), naar)
    for graden, punt in ((-146.75, (4751.7, 1318.3)), (-101.75, (4712.7, 1343.3)), (-56.75, (4785, 1381.7)), (-11.75, (4941.7, 1388.3)), (33.25, (5090, 1371.7)),
                         (78.25, (5116.7, 1344)), (123.25, (5033.3, 1313.3)), (168.25, None)):
        az = (graden - .54) * D2R
        yt = y - .6174 * math.cos(az)
        t = Vector(F.plek(*punt, yt)) if punt else Vector((x + .6174 * math.sin(az), yt, 3.72))
        boom(C + (t - C).normalized() * .10, t)
    # de as loopt door tot op het tussendek
    zt = Z_TUSSEN(x)
    mb.draai((x, .13, zt), (x, .13, z0 + .02), [(0, .050), (1, .050)], 16, 'Hout_Planken', (.62, .48, .40), uvf, dicht=(0, 0))
    mb.build('Kaapstander', C_UIT)


def bouw_stuurwerk():
    mb = MB(1.1)
    y = .78
    P = lambda u, v, y_=y: Vector(F.plek(u, v, y_))
    kl = (1.12, .95, 1.22)
    n_, nb = mb.nerf('grenen'), mb.nerf('dek')
    uvb = lambda l, h, t: nb(l, abs((h * 4) % 2 - 1))
    uvf = lambda l, h, t: n_(l, abs((h * 4) % 2 - 1))
    # windas: rol met twee geschuinde flenzen, van boven vol in het licht en van onder donker
    a, b = P(1548, 755), P(1800, 762)
    L = (b - a).length
    k = (1 + y / 10) / 315
    prof = [(0, 13 * k), (.004, 18 * k), (.070, 18 * k), (.072, 14 * k), (.116, 14 * k), (.118, 57 * k), (.122, 61 * k), (.236, 62 * k), (.250, 60 * k), (.262, 51 * k),
            (.270, 44 * k), (.812, 43.5 * k), (.820, 54 * k), (.838, 62 * k), (.900, 62 * k), (.925, 60 * k), (.948, 54 * k), (.950, 16 * k), (1., 16 * k)]

    def rol(t, h):
        f = float(np.interp((h + .5) % 1 - .5, (-.5, -.25, -.125, 0, .07, .14, .22, .3, .5), (.8, 1.35, 1.30, .92, .66, .34, .27, .30, .8)))
        c = (.76, .82, .86) if t < .255 else (.92, .90, .95) if t < .815 else (1.75, 1.60, 1.85)
        if t < .071:
            c = (2.3, 3.4, 4.2) if t < .055 else (.5, .4, .4)
            f = max(f, .5)
        return tuple(p * q * f for p, q in zip(kl, c))
    mb.draai(a, b, prof, 40, 'Hout_Planken', rol, uvb, vloei=True)

    # Schragen: uit een plaat gezaagd, met een gebrande streep over de voorkant.
    # (hoogte 0..1, halve lengte, hoe donker) van de brandvlekken
    links = ((.985, .02, .5), (.70, .034, .9), (.635, .018, .55), (.572, .020, .85), (.525, .012, .7), (.478, .030, 1.), (.402, .024, 1.), (.318, .018, .8), (.255, .028, .95),
             (.185, .020, .95), (.150, .018, .95), (.085, .018, .55), (.02, .02, .35))
    rechts = ((.93, .10, 1.), (.72, .12, 1.), (.52, .10, 1.), (.40, .05, .9), (.272, .012, .7), (.240, .014, .8), (.205, .014, 1.), (.165, .018, 1.), (.125, .016, 1.), (.092, .012, 1.),
              (.02, .014, .45))
    for nr_, (u_o, u_b, vlek_) in enumerate(((1555.5, 1574.5, links), (1776, 1790, rechts))):
        o, t = P(u_o, 938, .42), P(u_b, 712, .74)
        o.z = achter(o.x, o.y) + .03
        br, dp = .0500, .19
        d_ = (t - o).normalized()
        vr = Vector((0, -1, 0))
        vr = (vr - d_ * vr.dot(d_)).normalized()
        zij = d_.cross(vr)
        zij = zij if zij.x > 0 else -zij
        H = (t - o).length
        tan_, room, zwart = (.72, .71, 1.36), (2.1, 1.95, 2.7), (.030, .025, .055)
        fk_ = (.75, .77, .80) if nr_ == 0 else (.95, .78, .64)
        tan_, room = [tuple(a_ * b_ for a_, b_ in zip(c_, fk_)) for c_ in (tan_, room)]
        plank = (.50, .74, 1.55)
        # voorkant als fijn raster: links hout, dan de brandstreep, rechts een lichte kant
        nu, nv = 9, 74
        nn = mb.nerf('grenen', .05)

        def verf(i, j, vlek_=vlek_, rechts_=nr_ == 1):
            x_, h_ = i / nu, j / nv
            c = meng(tan_, room, smooth01(.66, .80, x_) * (.9 if h_ > .05 else .5))
            m = .43 + .03 * math.sin(9 * h_ + 2 * rechts_) - .07 * (1 - h_)
            w = 0.
            for h0, hl, dk in vlek_:
                e = ((h_ - h0) / hl) ** 2 + ((x_ - m) / (.23 + .04 * math.sin(40 * h0) + (.35 if rechts_ and h0 > .38 else 0))) ** 2
                w = max(w, dk * (1 - smooth01(.45, 1.25, e)))
            w = max(w, (.40 if h_ < .75 else .2) * (1 - smooth01(.10, .30, abs(x_ - m))))           # flauwe bruine band eronder
            return meng(c, zwart, min(1.25 * w, 1.) ** .7)
        punt = lambda i, j: o + d_ * (H * j / nv) + vr * (dp / 2 - .029 + .0) + zij * (br * (i / nu - .5)) - vr * (dp / 2 - .029) + vr * .029
        mb.rooster(punt, lambda i, j: [nn(H * jj / nv, ii / nu) for ii, jj in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], nu, nv, br, H, 'Hout_Planken',
                   lambda i, j: [verf(i, j), verf(i + 1, j), verf(i + 1, j + 1), verf(i, j + 1)], naar=vr, glad=False, gewicht=1.6)

        def kist(p0, p1, dv, da, w, kls, dw=0.):
            """Balk van p0 naar p1 in het vlak van de plaat. dv, da: van de lijn naar voren en naar achteren, w: dikte langs het schip. kls: (voor, achter, zijkanten, koppen)."""
            e = (p1 - p0).normalized()
            q = zij.cross(e).normalized()
            q = q if q.y < 0 else -q
            l_ = (p1 - p0).length
            hk = lambda s_, f_, g_: p0 + e * (l_ * s_) + q * (dv if f_ else -da) + zij * (w / 2 * g_ + dw)
            kk, nn_ = mb.kaart(l_ + .02, 2 * (dv + da) + 2 * w + .05), mb.nerf('grenen', dv + da)
            z_ = 0.
            for kl_, naar, hs, b_ in ((kls[0], q, ((1, -1), (1, 1)), w), (kls[1], -q, ((0, -1), (0, 1)), w), (kls[2], zij, ((0, 1), (1, 1)), dv + da), (kls[2], -zij, ((0, -1), (1, -1)), dv + da)):
                if kl_:
                    ho = [(0, *hs[0]), (1, *hs[0]), (1, *hs[1]), (0, *hs[1])]
                    mb.los([hk(*c) for c in ho], [nn_(l_ * s_, i_) for s_, i_ in ((0, 0), (1, 0), (1, 1), (0, 1))], 'Hout_Planken', kl_,
                           (kk, [(0, z_), (l_, z_), (l_, z_ + b_), (0, z_ + b_)]), naar)
                z_ += b_ + .01
            for s_, naar in ((0, -e), (1, e)):
                if kls[3]:
                    mb.los([hk(s_, 0, -1), hk(s_, 1, -1), hk(s_, 1, 1), hk(s_, 0, 1)], [nn_(0, 0), nn_(0, 1), nn_(.05, 1), nn_(.05, 0)], 'Hout_Planken', kls[3],
                           (mb.kaart(dv + da, w), [(0, 0), (dv + da, 0), (dv + da, w), (0, w)]), naar)
        brand = (.030, .022, .045)
        kist(o, t, .029, dp - .029, br, (None, brand, plank, brand))
        o2, t2 = Vector((o.x - .012, 1.12, achter(o.x, 1.12) + .03)), Vector((t.x - .012, .95, t.z - .02))
        kist(o2, t2, .065, .065, br, (None, brand, tuple(.80 * c for c in plank), brand))
        # Voorkant van de achterste poot: links gebrand op twee plekken (een spleet en een sleutelgat), rechts gaaf hout.
        d2, H2 = (t2 - o2).normalized(), (t2 - o2).length
        q2 = zij.cross(d2).normalized()
        q2 = q2 if q2.y < 0 else -q2
        nt, gat = mb.nerf('grenen', .06), lambda h_: h_ < .125 or .255 < h_ < .99
        xs2, hs2 = (0, .47, .53, 1.), [0, .118, .132, .248, .262, .45, .65, .85, 1.]
        pt = lambda i, j: o2 + d2 * (H2 * hs2[j]) + q2 * .0652 + zij * (br * (xs2[i] - .5))
        kl2 = lambda i, j: tuple(.9 * c for c in brand) if i < 2 and gat(hs2[j]) else tuple(a_ * b_ for a_, b_ in zip(plank, (.92, .80, .72)))
        mb.rooster(pt, lambda i, j: [nt(H2 * hs2[jj], xs2[ii]) for ii, jj in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], 3, len(hs2) - 1, br, H2, 'Hout_Planken',
                   lambda i, j: [kl2(i, j), kl2(i + 1, j), kl2(i + 1, j + 1), kl2(i, j + 1)], naar=q2, glad=False, gewicht=1.2,
                   st=lambda i, j: (br * xs2[i], H2 * hs2[j]))
        # dwarsregel tussen de poten, met gebrande boven- en onderkant
        a1, b1 = o.lerp(t, .155) + Vector((0, .10, 0)), o2.lerp(t2, .155) - Vector((0, .04, 0))
        b1 = Vector((a1.x, b1.y, a1.z))
        zij2 = zij
        kk = mb.kaart(.9, .25)
        nn_ = mb.nerf('grenen', .1)
        h2 = .046
        for g_ in (-1, 1):
            q = [a1 + zij2 * (g_ * br / 2) - Vector((0, 0, h2)), b1 + zij2 * (g_ * br / 2) - Vector((0, 0, h2)), b1 + zij2 * (g_ * br / 2) + Vector((0, 0, h2)), a1 + zij2 * (g_ * br / 2) + Vector((0, 0, h2))]
            mb.los(q, [nn_(p.y, .5 + (p.z - a1.z) * 5) for p in q], 'Hout_Planken', tuple(.92 * c for c in plank), (kk, [(p.y - a1.y + .45 * (g_ > 0), p.z - a1.z + h2) for p in q]), zij2 * g_)
            q = [a1 - zij2 * (br / 2) + Vector((0, 0, g_ * h2)), b1 - zij2 * (br / 2) + Vector((0, 0, g_ * h2)), b1 + zij2 * (br / 2) + Vector((0, 0, g_ * h2)), a1 + zij2 * (br / 2) + Vector((0, 0, g_ * h2))]
            mb.los(q, [nn_(p.y, .5) for p in q], 'Hout_Planken', brand, (kk, [(p.y - a1.y + .45 * (g_ > 0), .12 + (i_ in (2, 3)) * br) for i_, p in enumerate(q)]), (0, 0, g_))
        um, va, vb, bb = ((1557.3, 932.5, 951.5, 25.3), (1773.5, 946.5, 960., 21.))[nr_]
        b0, o0 = Vector(F.plek(um, va, .10)), Vector(F.plek(um, vb, .10))
        zh, hh = (b0.z + o0.z) / 2 - achter(o0.x, .10), b0.z - o0.z
        mb.balk((o0.x, .10, achter(o0.x, .10) + zh), (o0.x, 1.24, achter(o0.x, 1.24) + zh), bb * 1.01 / 315, hh, 'ceder', (0, 0, 1), .005, kl=(.42, .40, .55), kopkl=(.40, .30, .42))

    # Stuurwiel, bijna op zijn kant gezien. Hoep, spaken en handvatten zijn uit één plaat gezaagd: licht hout met zwart gebrande kanten.
    c = P(1810, 762)
    R_ = 122 * k
    Ri = 106 * k
    dk = .0200                                # halve dikte
    ax = Vector((1, -.030, -.055)).normalized()
    e1 = Vector((.055, 0, 1)).normalized()
    e2 = ax.cross(e1).normalized()
    e2 = e2 if e2.y < 0 else -e2              # e2 wijst naar de kijker
    licht, zwart = (.80, .86, 1.45), (.018, .014, .022)
    nl = mb.nerf('grenen')
    plek_ = lambda r, w, h: c + (e1 * math.cos(w) + e2 * math.sin(w)) * r + ax * h
    seg = 64
    for r0, r1, h0, h1, naar, kl_ in ((Ri, R_, dk, dk, lambda m: ax, licht), (Ri, R_, -dk, -dk, lambda m: -ax, licht),
                                      (R_, R_, -dk, dk, lambda m: m - c, zwart), (Ri, Ri, -dk, dk, lambda m: c - m, zwart)):
        mb.rooster(lambda i, j: plek_(r1 if j else r0, math.tau * i / seg, h1 if j else h0),
                   lambda i, j: [nl(R_ * math.tau * ii / seg, .1 + .8 * jj) for ii, jj in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], seg, 1,
                   math.tau * R_, max(abs(r1 - r0), 2 * dk), 'Hout_Planken', kl_, naar=naar, glad=False)

    def lat(w, r0, r1, b0, b1, kl_vlak, kl_rand, kop=False):
        """Platte lat in het vlak van het wiel, op hoek w, van straal r0 tot r1 en breedte b0 tot b1."""
        d = e1 * math.cos(w) + e2 * math.sin(w)
        t = ax.cross(d).normalized()
        h = lambda r, b_, x_: c + d * r + t * b_ + ax * x_
        nn = mb.nerf('grenen', .05)
        kk = mb.kaart(r1 - r0, .30)
        z_ = 0.
        for q, naar, kl_, br_ in (([h(r0, -b0 / 2, dk), h(r1, -b1 / 2, dk), h(r1, b1 / 2, dk), h(r0, b0 / 2, dk)], ax, kl_vlak, b0),
                                  ([h(r0, -b0 / 2, -dk), h(r1, -b1 / 2, -dk), h(r1, b1 / 2, -dk), h(r0, b0 / 2, -dk)], -ax, kl_vlak, b0),
                                  ([h(r0, b0 / 2, -dk), h(r1, b1 / 2, -dk), h(r1, b1 / 2, dk), h(r0, b0 / 2, dk)], t, kl_rand, 2 * dk),
                                  ([h(r0, -b0 / 2, -dk), h(r1, -b1 / 2, -dk), h(r1, -b1 / 2, dk), h(r0, -b0 / 2, dk)], -t, kl_rand, 2 * dk)):
            mb.los(q, [nn(r0, 0), nn(r1, 0), nn(r1, 1), nn(r0, 1)], 'Hout_Planken', kl_, (kk, [(0, z_), (r1 - r0, z_), (r1 - r0, z_ + br_), (0, z_ + br_)]), naar)
            z_ += br_ + .012
        if kop:
            q = [h(r1, -b1 / 2, -dk), h(r1, b1 / 2, -dk), h(r1, b1 / 2, dk), h(r1, -b1 / 2, dk)]
            mb.los(q, [nn(0, 0), nn(.04, 0), nn(.04, 1), nn(0, 1)], 'Hout_Planken', kl_rand, (kk, [(0, z_), (b1, z_), (b1, z_ + 2 * dk), (0, z_ + 2 * dk)]), d)
    for i in range(8):
        w = (15 + 45 * i) * D2R
        lat(w, .035, Ri + .002, .050, .042, licht, zwart)
        lat(w, R_ - .002, R_ + .137, .052, .048, (.60, .52, .80), zwart, True)
    mb.draai(c - ax * .10, c + ax * .062, [(0, .034), (.50, .036), (.505, .050), (.96, .050), (1, .044)], 24, 'Hout_Planken', (1.11, 1.12, 1.49), uvf)
    mb.build('Stuurrad', C_UIT)


# ------------------------------------------------------------------ geschut, luikdeksel en ketting
# (x, y onder de knop, draaiing, hoogte van de mond, draaiing van de loop op het rolpaard, plek waar de boord begint, licht op de loop)
KANONNEN = [(-2.025, 2.923, .005, .503, 0., .742, (1.75, 1.55, 1.50), .86, ((.1, 1.3), (.27, 1.5), (.5, .52), (.61, .40))), (.67, 2.935, -.007, .503, 0., .684, (1.10, 1.04, 1.08), .748, ((.1, 1.95), (.25, 1.8), (.45, .90), (.61, .72))),
            (3.33, 2.85, .176, .52, -.215, .50, (.96, .74, .72), .748, ((.1, .77), (.6, .77)))]


def kanon(mb, x0, y0, draai_, hm, los_, bm, lk, lb, lv):
    """Scheepskanon op een rolpaard met trapjes, maten van de foto.
    Plaatselijk gebouwd: a opzij, b langs de loop naar de boord, h boven het dek, met het nulpunt onder de knop."""
    i0 = len(mb.v)
    zwart = (.0065, .0050, .0036)
    # voetplank
    mb.blok(-.226, .226, -.079, bm, .0, .053, 'noten', 'x', kl=(.65, .57, .47), kopkl=(.045, .05, .09), fase=.004)
    n_, k = mb.nerf('noten'), mb.kaart(.46, .9)
    mb.los([(-.222, -.075, .0532), (.222, -.075, .0532), (.222, bm, .0532), (-.222, bm, .0532)], [n_(-.222, 0), n_(.222, 0), n_(.222, 1), n_(-.222, 1)],
           'Hout_Planken', (1.75, 2.2, 2.6), (k, [(0, 0), (.444, 0), (.444, bm + .075), (0, bm + .075)]), (0, 0, 1))
    # wangen: vier treden, van boven bleek, van voren donker
    treden = [(.19, .2055, .2085), (.33, .256, .265), (.47, .305, .310), (.61, .363, .383)]
    for s in (-1, 1):
        au, ai = (s * .132, s * .102) if lb < .8 or s > 0 else (-.146, -.116)
        n_ = mb.nerf('ceder')
        kz, ki, kt = mb.kaart(.6, .33), mb.kaart(.6, .33, .5), mb.kaart(.9, .04)
        t_ = 0.
        vorig = .077
        for i, (b0, h0, h1) in enumerate(treden):
            b1 = min(treden[i + 1][0] if i < 3 else .75, bm)
            if b1 - b0 < .01:
                break
            h1 = h0 + (h1 - h0) * (b1 - b0) / ((treden[i + 1][0] if i < 3 else .75) - b0)
            zij = [(b0, .077), (b1, .077), (b1, h1), (b0, h0)]
            for a_, kk, naar, kl in ((au, kz, s, (.78, .84, 1.10)), (ai, ki, -s, (.40, .40, .60))):
                mb.los([(a_, b_, h_) for b_, h_ in zij], [n_(b_, h_ * 2) for b_, h_ in zij], 'Hout_Planken', kl, (kk, [(b_ - .19, h_ - .07) for b_, h_ in zij]), (naar, 0, 0))
            mb.los([(ai, b0, h0), (au, b0, h0), (au, b1, h1), (ai, b1, h1)], [n_(b0, .1), n_(b0, .5), n_(b1, .5), n_(b1, .1)], 'Hout_Planken', (.60, 1.50, 4.2),
                   (kt, [(t_, 0), (t_, .03), (t_ + b1 - b0, .03), (t_ + b1 - b0, 0)]), (0, 0, 1))
            t_ += b1 - b0 + .01
            mb.los([(ai, b0, vorig), (au, b0, vorig), (au, b0, h0), (ai, b0, h0)], [n_(vorig, .1), n_(vorig, .5), n_(h0, .5), n_(h0, .1)], 'Hout_Planken', (.22, .23, .46),
                   (kt, [(t_, 0), (t_, .03), (t_ + h0 - vorig, .03), (t_ + h0 - vorig, 0)]), (0, -1, 0))
            t_ += h0 - vorig + .01
            vorig = h1
        # wielen met twee ribbels in het loopvlak
        for b_, r in ((.15, .082), (min(.45, bm - .075), .070)):
            c0, c1 = Vector((s * .1335, b_, .053 + r)), Vector((s * .183, b_, .053 + r))
            mb.draai(c0, c1, [(0, r * .70), (.02, r * .93), (.09, r), (.25, r), (.31, r * .95), (.36, r * .95), (.42, r), (.60, r), (.66, r * .95), (.71, r * .95), (.77, r),
                              (.92, r), (.98, r * .93), (1, r * .70)], 24, 'Effen_Glans' if s > 0 else 'Effen',
                     lambda t, h, f_=((.80, .72, .60) if s > 0 else (.13, .085, .055)): tuple(a_ * b_ for a_, b_ in zip((.040, .010, .005) if .28 < t < .40 or .63 < t < .75 or t < .01 else (.130, .033, .0140), f_)), dicht=(1, 1), vloei=True)
            mb.draai(c1, c1 + Vector((s * .012, 0, 0)), [(0, r * .30), (1, r * .26)], 12, 'Effen', (.03, .010, .006))
    # assen, kalf met de stelwig ervoor, en de lichte dwarsroede
    for b_, r in ((.15, .082), (min(.45, bm - .075), .070)):
        mb.balk((-.136, b_ + .035, .092), (.136, b_ + .035, .092), .07, .05, 'ceder', (0, 0, 1), .003, kl=(.10, .10, .12), koppen=(0, 0))
    mb.blok(-.1155 if lb > .8 else -.1015, .092 if lb > .8 else .1015, .19, .23, .072, .152, 'grenen', 'x', kl=(.92, 1.25, 2.4), fase=.003)
    n_, k = mb.nerf('ceder'), mb.kaart(.12, .10)
    q = [(-.0245, .186, .073), (.0245, .186, .073), (.0545, .186, .153), (-.0545, .186, .153)]
    mb.los(q, [n_(p[0], p[2] * 4) for p in q], 'Hout_Planken', (.26, .31, .52), (k, [(p[0] + .06, p[2] - .085) for p in q]), (0, -1, 0))
    if bm > .62:
        mb.draai((-.110, .60, .330), (.142 if lb > .8 else .104, .60, .330), [(0, .008), (.01, .0105), (.99, .0105), (1, .008)], 10, 'Effen', (1.15, .72, .50))
    b_ = min(.60, bm - .05)
    mb.blok(-.101, .101, b_ + .034, b_ + .05, .06, .30, 'ceder', 'x', kl=(.12, .11, .13))
    mb.blok(-.040, .040, b_ - .03, b_ + .03, .30, .214 + (hm - .214) * b_ / .748 - .045, 'ceder', 'x', kl=(.12, .11, .14), fase=.003)
    # loop: zwarte knop en broek met glans, mat brons met twee donkere groeven, en een donkere mond
    A, B = Vector((0, 0, .214)), Vector((lb * math.sin(los_), lb * math.cos(los_), hm))
    d = B - A
    knop = [(.045 * math.sin(w), .045 * math.cos(w)) for w in [(-88 + 13 * i) * D2R for i in range(11)]]
    broek = [(b_, r) for b_, r in knop if b_ < .034] + [(.0345, .0285), (.040, .0265), (.044, .034), (.048, .048), (.054, .061), (.062, .071), (.072, .0775), (.082, .080),
                                                       (.091, .0805), (.097, .0790), (.0985, .0745), (.104, .0745)]
    buis = [(.1042, .0765), (.150, .0730), (.195, .0693), (.1975, .0672), (.2035, .0672), (.206, .0688), (.270, .0645), (.337, .0607), (.3395, .0588), (.3455, .0588),
            (.348, .0603), (.48, .0565), (.612, .0532)]
    mond = [(.6122, .0540), (.655, .0535), (.664, .0600), (.680, .0600), (.688, .0570), (.700, .0605), (.725, .0740), (.742, .0800), (.755, .0800), (.766, .0715),
            (.766, .0420), (.700, .0380)]
    groef = lambda b_: .1960 < b_ < .2040 or .3380 < b_ < .3460
    brons = tuple(a_ * f_ for a_, f_ in zip((.0558, .0382, .0233), lk))
    for prof, mi, kl_, dc in ((broek, 'IJzer', zwart, (1, 0)), (buis, 'Effen', None, (0, 0)), (mond, 'Effen', tuple(.17 * c for c in (.085, .062, .044)), (0, 1))):
        b0, b1 = prof[0][0], max(p[0] for p in prof)
        kf = kl_ or (lambda t, h, b0=b0, b1=b1: tuple((.28 if groef(b0 + t * (b1 - b0)) else 1.) * float(np.interp(b0 + t * (b1 - b0), *zip(*lv))) * c for c in brons))
        mb.draai(A + d * (b0 / .748), A + d * (b1 / .748), [((b_ - b0) / (b1 - b0), r) for b_, r in prof], 32, mi, kf, dicht=dc)
    # op zijn plek zetten
    c_, s_, zd = math.cos(draai_), math.sin(draai_), Z_OPPER(x0)
    for i in range(i0, len(mb.v)):
        a_, b_, h_ = mb.v[i]
        mb.v[i] = (x0 + a_ * c_ + b_ * s_, y0 - a_ * s_ + b_ * c_, zd + h_)


def bouw_geschut():
    for i, p in enumerate(KANONNEN):
        mb = MB(1.1)
        kanon(mb, *p)
        mb.build('Kanon_%d' % (i + 1), C_UIT)
    # Poortluiken: hangen open aan de buitenkant. Van binnen zie je er in het donker tegenaan, met de tinten van de foto.
    mb = MB(.5)
    # Wat je door de poort ziet, met de kleuren van de foto: banen (van v, tot v, van u, tot u, kleur boven, kleur onder).
    def eigen(c):
        s = [x / 255 for x in c]
        return tuple(-math.log(1 - .985 * (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4)) for x in s)
    md = MB(.1)
    zicht = (((1258.5, 1400, 3480, 3740, (42, 40, 34), (40, 37, 31)), (1200, 1258.5, 3480, 3740, (112, 92, 80), (112, 92, 80))),
             ((1180, 1248, 4100, 4380, (84, 92, 84), (84, 92, 84)), (1248, 1252, 4100, 4380, (22, 23, 16), (22, 23, 16)), (1252, 1277, 4100, 4380, (58, 65, 59), (55, 61, 54)),
              (1277, 1285, 4100, 4380, (40, 43, 40), (40, 43, 40)), (1285, 1400, 4100, 4380, (58, 60, 50), (58, 60, 50))),
             ((1180, 1240, 4740, 5000, (33, 29, 24), (33, 28, 23)), (1240, 1264, 4740, 5000, (33, 28, 23), (68, 73, 70)), (1264, 1400, 4740, 5000, (68, 73, 70), (74, 74, 67))))
    for nr_, ((x0, x1, z0, z1), banen) in enumerate(zip(POORTEN[:3], zicht)):
        a, b = huidpunt(x0 - .02, (z0 + z1) / 2, .10), huidpunt(x1 + .02, (z0 + z1) / 2, .10)
        y = max(a.y, b.y) + .16
        xm = (x0 + x1) / 2
        z_ = lambda v: (F.plek(F.beeld(xm, y, z0)[0], v, y)[2])
        zt = min(z1 + .05, z_(banen[0][0]))
        for v0, v1, u0, u1, kb, ko in banen:
            za, zb = min(z1 + .05, z_(v0)), max(z0 - .05, z_(v1))
            xa, xb = max(x0 - .10, F.plek(u0, v0, y)[0]), min(x1 + .24, F.plek(u1, v0, y)[0])
            if za - zb < .001:
                continue
            kb, ko = eigen(kb), eigen(ko)
            md.los([(xa, y, zb), (xb, y, zb), (xb, y, za), (xa, y, za)], [(0, 0)] * 4, 'Licht_Stip', [ko, ko, kb, kb], (0, [(0, 0)] * 4), (0, -1, 0))
        # de rechter dagkant, zoals je hem vanaf de foto ziet: donker, bij de voorste poort onderaan in het licht
        yp = None
        for hoeken, kl in ((), (([(4263, 1236), (4290, 1236), (4290, 1330), (4263, 1330)], (34, 24, 14)),),
                           (([(4884.5, 1252), (4930, 1200), (4930, 1330), (4884.5, 1330)], (39, 24, 13)), ([(4908, 1220), (4886.5, 1287), (4881.5, 1302), (4930, 1302), (4930, 1200)], (114, 70, 41))))[nr_]:
            yp = y - .002 if yp is None else yp - .002
            md.los([F.plek(u, v, yp) for u, v in hoeken], [(0, 0)] * len(hoeken), 'Licht_Stip', eigen(kl), (0, [(0, 0)] * len(hoeken)), (0, -1, 0))
        y += .0035
        mb.bord((Vector((x0 - .065, y, zt)), Vector((x1 + .065, y, zt)), Vector((x1 + .065, y, z0 - .055)), Vector((x0 - .065, y, z0 - .055))),
                .040, 'ceder', kl=(.86, .78, .72), rijen=3)
        y -= .0035
        for x in (x0 - .045, x1 + .045):
            mb.balk((x, y - .14, z1 + .06), (x, y + .02, z1 + .06), .03, .03, 'noten', (0, 0, 1), .003, kl=(.5, .5, .5))
    mb.build('Poortluiken', C_UIT)
    ob = md.build('Poort_Donker', C_UIT, licht=False)
    ob.visible_diffuse = ob.visible_glossy = False


def bouw_dekspullen():
    # Rond luikdeksel, schuin tegen een blok gelegd.
    mb = MB(1.1)
    c = Vector((-1.706, .90, 3.112))
    kt = 13.4 * D2R
    e1, e2 = Vector((1, 0, .03)).normalized(), Vector((0, math.cos(kt), math.sin(kt)))
    nr = e1.cross(e2).normalized()
    dik = .052

    def op_deksel(x, y, h=0.):
        """Plek op het schuine vlak die in de foto op U = 3500 + x/4 en V = 1390 + y/4 valt."""
        X_ = F.X(3500 + x / 4)
        o = Vector((F.oog(X_)[0], -F.AFSTAND, F.oog(X_)[1]))
        d = Vector((X_, 0, F.Z(1390 + y / 4))) - o
        q = o + d * ((c + nr * h - o).dot(nr) / d.dot(nr)) - c
        return Vector((q.dot(e1), q.dot(e2)))
    # omtrek, overgetrokken van de foto: een ronde boog, twee rechte zaagsneden en een flauw gebogen voorrand
    boog_ = [op_deksel(*p) for p in ((780, 490), (560, 440), (440, 410), (340, 375), (250, 345), (190, 315), (150, 285), (130, 262), (150, 215), (200, 180), (290, 150),
                                     (380, 130), (500, 110), (640, 95), (760, 90), (850, 90), (930, 97), (1000, 118), (1060, 152), (1130, 200), (1205, 262))]
    rand_ = [tuple(p) for p in gladde_lijn(boog_, 48) + [op_deksel(1050, 425), op_deksel(960, 503)]][::-1]
    nerf = Vector((.56, .83))                      # nerf loopt schuin
    dw = Vector((-.83, .56))
    stroken = [-.55, -.22, .06, .55]
    for z_, naar, kl in ((0, nr, (.52, .43, .47)), (-dik, -nr, (.5, .42, .42))):
        kt_ = mb.kaart(1.2, 1.2, 1.1 if z_ == 0 else .4)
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
    # klosje op de voorrand
    op = lambda x, y, h: (lambda q: c + e1 * q.x + e2 * q.y + nr * h)(op_deksel(x, y, h))
    p, q = op(612, 424, .034), op(690, 520, .034)
    mb.balk(p, q, (op(555, 440, .034) - op(665, 400, .034)).length, .066, 'grenen', nr, .008, kl=(.44, .38, .44), kopkl=(.36, .30, .32))
    # koperen pennen langs de rand, waarmee het deksel in het luik past
    for x0, y0, x1, y1 in ((120, 285, 35, 310), (155, 322, 45, 335), (190, 342, 70, 352), (235, 368, 160, 375), (285, 388, 195, 392), (350, 412, 285, 420),
                           (415, 430, 345, 442), (505, 457, 415, 465), (560, 482, 505, 490)):
        p, q = op(x0, y0, -.030), op(x1, y1, -.030)
        d = (q - p).normalized()
        mb.draai(p - d * .035, q, [(0, .0056), (.94, .0056), (1, .0036)], 8, 'Goud', srgb((.80, .64, .36)), dicht=(0, 1))
    for x0, y0, x1, y1 in ((125, 240, 55, 238), (150, 215, 90, 205), (170, 206, 145, 203), (295, 161, 255, 155), (360, 144, 330, 140)):
        p, q = op(x0, y0, -.040), op(x1, y1, -.040)
        mb.draai(p - (q - p).normalized() * .03, q, [(0, .0056), (1, .0050)], 8, 'Hout_Planken', (.16, .14, .16), dicht=(0, 1))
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
FIGUUR_LICHT = {}                            # onderdeel -> (nummers van de punten, gewicht, 'x' of '=', waarde, glans): zie LICHT in personen.py


def figuur_licht(naam, kant, namen, delen, soort, kleur, regels):
    """Zet de lichtvlekken en schaduwranden van de foto om naar licht per hoekpunt. Wordt pas bij de export op het gebakken licht gelegd."""
    uit, begin = [], 0
    lamp = np.array((-.36, -.72, .59))
    F.KANT = None if kant == 'beide' else kant
    try:
        for n_, d in zip(namen, delen):
            nr = np.arange(begin, begin + len(d['v']))
            begin += len(nr)
            if n_ not in regels:
                continue
            beeld = np.array([F.beeld(*p) for p in d['v']])
            for vlak, verf, waarde in regels[n_]:
                q = np.zeros((0, 2)) if vlak is None else np.array(vlak, float)             # None: de hele figuur
                afst, binnen = np.full(len(nr), 1e9), np.zeros(len(nr), bool)
                for a, b in zip(q, np.roll(q, -1, 0)):
                    r = b - a
                    t = np.clip(((beeld - a) @ r) / max(r @ r, 1e-9), 0, 1)
                    afst = np.minimum(afst, np.linalg.norm(beeld - a - t[:, None] * r, axis=1))
                    kruist = (a[1] > beeld[:, 1]) != (b[1] > beeld[:, 1])
                    binnen ^= kruist & (beeld[:, 0] < a[0] + (beeld[:, 1] - a[1]) * r[0] / (r[1] if abs(r[1]) > 1e-9 else 1e-9))
                w = np.clip(.5 + np.where(binnen, afst, -afst) / 2.4, 0, 1) if len(q) else np.ones(len(nr))      # rand van ruim twee beeldpunten breed
                m = (w > .01) & np.isin(soort[nr], verf if isinstance(verf, tuple) else (verf,))
                if not m.any():
                    print('licht op figuur: niets geraakt bij', n_, vlak and vlak[0])
                    continue
                if waarde[0] == 'x':
                    uit.append((nr[m], w[m], 'x', np.array(waarde[1:4], float), waarde[4]))
                else:
                    doel = np.array(fotokleur(waarde)) / np.maximum(kleur[nr[m]].mean(0), 1e-3)
                    if verf == 'Fig_Stof' and not naam.startswith('Bemanning'):
                        doel *= (.97, 1.07, 1.60)                                           # de stof van de doeken is in de textuur zelf al geel
                    vorm = .62 + .60 * np.clip(d['n'][m] @ lamp, 0, 1)                      # nog iets van de ronding
                    uit.append((nr[m], w[m], '=', doel * vorm[:, None] / vorm.mean(), .3 if 'Fig_Huid' in verf else 1.))
    finally:
        F.KANT = None
    FIGUUR_LICHT[naam] = uit


FIGUUR_DEEL = {}                             # onderdeel -> (materiaal per punt, nummer van de figuur per punt)
FIGUUR_TINT = {'Mensen_Opperdek': {'Fig_Huid': (.92, .86, .82), 'Fig_Lak': (.92, .86, .82), 'Fig_Haar': (1.04, .74, .60)},
               'Mensen_Tussendek': {'Fig_Huid': (.84, .80, .84), 'Fig_Lak': (.84, .80, .84), 'Fig_Haar': (.66, .37, .26), 'Fig_Stof': (1.90, 1.62, 1.30)}}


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
    FG.DEK.update(opper=Z_OPPER, tussen=Z_TUSSEN, achter=achter, bak=bak, platform=Z_PLATFORM,
                  brits_achter=rand(F.BRITS_ACHTER[0]), brits_boeg=rand(F.BRITS_BOEG[0]))
    for naam, lijst in (('Mensen_Opperdek', PS.OPPERDEK), ('Mensen_Tussendek', PS.TUSSENDEK), ('Bemanning', PS.BEMANNING)):
        for kant in ('links', 'rechts', 'beide'):
            wie = [p for p in lijst if FG.kant(p) == kant]
            groep = [FG.figuur(p) for p in wie]
            if not groep:
                continue
            ob = FG.bouw(naam + {'links': '_Achter', 'rechts': '_Voor', 'beide': '_Midden'}[kant], groep, C_FIG, [M[k] for k in ('Fig_Huid', 'Fig_Stof', 'Fig_Lak', 'Fig_Haar', 'Fig_Broek')])
            if kant != 'beide':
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
            for m_, f_ in FIGUUR_TINT.get(naam, {}).items():
                kl_[per_punt.astype(str) == m_, :3] *= f_
            FIGUUR_DEEL[ob.name] = (per_punt.astype(str), np.repeat(np.arange(len(groep)), [len(d['v']) for d in groep]))
            laag_.data.foreach_set('color', kl_.ravel())
            figuur_licht(ob.name, kant, [p['naam'] for p in wie], groep, per_punt.astype(str), kl_[:, :3], PS.LICHT)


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


def ontvang(naam, namen):
    """Deze lamp schijnt alleen op de genoemde onderdelen."""
    c = bpy.data.collections.get('Ontvangt_' + naam) or bpy.data.collections.new('Ontvangt_' + naam)
    for n in namen:
        if n in bpy.data.objects and n not in c.objects:
            c.objects.link(bpy.data.objects[n])
    bpy.data.objects[naam].light_linking.receiver_collection = c


def schaduw_van(naam, kies):
    """Alleen de onderdelen waarvoor kies(naam) waar is geven schaduw in het licht van deze lamp."""
    c = bpy.data.collections.get('Schaduw_' + naam) or bpy.data.collections.new('Schaduw_' + naam)
    for o in bpy.data.objects:
        if o.type == 'MESH' and kies(o.name) and o.name not in c.objects:
            c.objects.link(o)
    bpy.data.objects[naam].light_linking.blocker_collection = c


def niet_op(naam, namen):
    """Deze lamp schijnt op alles behalve de genoemde onderdelen."""
    c = bpy.data.collections.get('Niet_' + naam) or bpy.data.collections.new('Niet_' + naam)
    for n in namen:
        if n in bpy.data.objects and n not in c.objects:
            c.objects.link(bpy.data.objects[n])
    for o in c.collection_objects:
        o.light_linking.link_state = 'EXCLUDE'
    bpy.data.objects[naam].light_linking.receiver_collection = c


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


def weerschijn(naam, op, plek, straal, sterkte, kleur):
    """Zachte lichtplek zonder schaduw op één onderdeel. In het gelakte dek spiegelen felle planken: dat rekent de browser niet uit.
    Blender zelf wel, dus deze lamp gaat alleen aan bij het bakken."""
    ld = bpy.data.lights.new(naam, 'SPOT')
    ld.energy, ld.color, ld.shadow_soft_size, ld.use_shadow = sterkte, kleur, .01, False
    ld.spot_size, ld.spot_blend = 2 * math.atan(straal), 1.
    ob = bpy.data.objects.new(naam, ld)
    C_LICHT.objects.link(ob)
    ob.location = Vector(plek) + Vector((0, 0, 1))
    ob.hide_render = True
    ontvang(naam, (op,))


# De plaats van de lampen is teruggerekend uit de schaduwen op de foto: de schaduw van een paal op de vloer wijst precies
# van de lamp af. Achter en in het midden komt het licht van rechts, voor van links; bij het grote luik liggen er twee
# schaduwen naast elkaar. Een steile lamp maakt de voorste strook van de vloeren lichter. Verder is er bijna geen
# omgevingslicht: tussendek en ruim worden daardoor naar achteren vanzelf donker.


def bouw_licht():
    dek = (2.88, 3.0)
    # De voorvlakken dragen de kleuren van de foto zelf: daar moet het licht overal optellen tot wat er op de foto was.
    # Dat is het felst bij de grote mast en loopt af naar de boeg.
    lamp('Licht_Spiegel', (2.9, -16., 15.3), 174, .32, af=(-8.35, -7.9), boven=dek)
    lamp('Licht_Bord', (2.9, -16., 15.3), 174, .32, mik=-9.1, boven=dek)                   # alleen de kajuit met het bord, met de schaduwen van de foto
    ontvang('Licht_Bord', ('Kajuit_Bord',))
    schaduw_van('Licht_Bord', lambda n: n == 'Schaduw_Bord')
    lamp('Licht_Achter_Onder', (2.9, -16., 18.3), 187, .32, af=(-8.6, -7.9), onder=dek)
    lamp('Licht_Achter', (2.9, -16., 18.3), 141, .32, op=(-8.35, -7.9), af=(-5.6, -4.4))
    lamp('Licht_Midden', (3.7, -10.6, 13.3), 190, .20, op=(-5.6, -4.4), af=(-2.4, 3.4), mik=-1.65)
    lamp('Licht_Voor', (-17.9, -20., 28.8), 169, .50, op=(-2.4, 3.4), af=(4., 20.), mik=-.3, tot=(6.5, 6.9))
    # voorbij de fokkemast: boven de bak valt het licht iets steiler in dan eronder
    lamp('Licht_Boeg', (-17.9, -20., 28.8), 169, .50, op=(6.5, 6.9), af=(4., 20.), mik=-.3, onder=(4.50, 4.62))
    lamp('Licht_Bak', (-18.1, -20., 35.5), 185, .50, op=(6.5, 6.9), af=(4., 20.), mik=-.3, boven=(4.50, 4.62))
    lamp('Licht_Boven', (-3.6, -5.5, 18.2), 60, .30, op=(-6.2, -4.4), af=(-2.2, .4))
    # het schot aan het einde van het achterdek: onder het dek veel zwakker dan erboven
    lamp('Licht_Breuk', (-17.9, -20., 28.8), 10, .30, op=(-6., -5.5), mik=-3.2, onder=(4.70, 4.74))
    lamp('Licht_Breuk_Op', (-17.9, -20., 28.8), 34, .30, op=(-6., -5.5), mik=-3.2, boven=(4.70, 4.74))
    ontvang('Licht_Breuk', ('Kajuit_Breukschot',))
    ontvang('Licht_Breuk_Op', ('Kajuit_Breukschot',))
    schaduw_van('Licht_Breuk_Op', lambda n: n.startswith(('Kajuit', 'Dek_', 'Romp', 'Mast')))
    lamp('Licht_Boegwand', (-17.9, -20., 28.8), 2250, .40, op=(6.5, 6.9), mik=-.3, onder=(4.50, 4.62), kleur=(.60, .52, .54))
    ontvang('Licht_Boegwand', ('Romp_Huid_Boeg',))
    # op de foto valt de schaduw van de boegspriet net naast de manen van de leeuw
    lamp('Licht_Manen', (-18.1, -20., 35.5), 185, .50, op=(6.5, 6.9), af=(4., 20.), mik=-.3, boven=(4.50, 4.62))
    ontvang('Licht_Manen', ('Boegbeeld_Manen',))
    schaduw_van('Licht_Manen', lambda n: n != 'Boegspriet')
    niet_op('Licht_Bak', ('Boegbeeld_Manen',))
    niet_op('Licht_Boeg', ('Boegspriet_Voet',))                                            # ligt op de foto in de schaduw van de spriet
    for i, (x, y, straal, sterkte) in enumerate(((7.917, .272, .22, 34.), (8.211, .272, .22, 74.), (8.243, .536, .25, 84.))):
        weerschijn('Weerschijn_Boeg_%d' % i, 'Dek_Opperdek', (x, y, 2.968), straal, sterkte, (1., 1., 1.))
    for naam in ('Licht_Spiegel', 'Licht_Achter', 'Licht_Achter_Onder'):
        niet_op(naam, ('Kajuit_Bord',))
    vul('Vul_Bord', ('Kajuit_Bord',), (.2, 1., -.2), .18, (1., 1., 1.))
    vul('Vul_Kajuit', ('Kajuit_en_Schotten', 'Kajuit_Breukschot'), (0., 1., -.2), .125, (0., .25, 1.))
    vul('Vul_Spiegel', ('Kajuit_Spiegel',), (-.8, .5, -.3), .30, (.55, 1., 1.))
    vul('Vul_Boegwand', ('Romp_Huid_Boeg',), (.5, 1., -.2), .45, (1.2, 1., .8))
    vul('Vul_Voet', ('Boegspriet_Voet',), (.8, 1., -.2), 1.2, (1., 1., 1.))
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
doe('stippen', bouw_luikstippen)
doe('ankers', bouw_ankers)
bouw_licht()
bouw_camera()
nf = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == 'MESH' for p in o.data.polygons)
print('objecten:', len(bpy.data.objects), 'driehoeken:', nf, 'kaarten:', len(KAARTEN), 'tijd: %.1f s' % (time.time() - T0))


# ------------------------------------------------------------------ licht bakken
# De browser rekent geen schaduwen uit. Het licht van de museumlampen wordt hier één keer berekend en meegegeven:
# voor alles van hout in één gezamenlijke lichtkaart (tweede UV-laag 'Licht'), voor mensen en leeuw per hoekpunt.
APART = ('Kajuit_Bord', 'Kajuit_en_Schotten', 'Kajuit_Spiegel', 'Kajuit_Breukschot', 'Romp_Huid_Boeg',      # hebben een eigen lamp, dus los bakken
         'Boegbeeld_Manen', 'Dek_Opperdek', 'Boegspriet_Voet', 'Luik_Rooster_Bodem', 'Reling_Bak_Eind')   # de laatste twee laten het licht door
DEMPER = {'Romp_Huid_Boeg': 8.}               # zoveel feller dan de rest: dat deel van het licht staat in de hoekpuntkleur
LICHTKAART = {}


def _kies(obs):
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    for o in obs:
        o.select_set(True)
    vl.objects.active = obs[0]


def _bak(obs, **kw):
    sc.render.use_persistent_data = False     # anders houdt Cycles de scène van de laatste render vast
    _kies(obs)
    with bpy.context.temp_override(active_object=obs[0], object=obs[0], selected_objects=obs, selected_editable_objects=obs):
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, **kw)


def nerfdiepte(aan):
    """Het reliëf van de nerf is fijner dan de lichtkaart: tijdens het bakken staat het uit."""
    for m in M.values():
        for n in m.node_tree.nodes:
            if n.type == 'BUMP':
                n.mute = not aan


def kaartraster(maat, smal=.022, alleen=None):
    """Per beeldpunt: welke kaart er ligt, en of het een smal schuin kantje is. Zulke kantjes zijn dunner dan één beeldpunt."""
    nr, kant = np.full(maat * maat, -1, np.int32), np.zeros(maat * maat, bool)
    for o, krt, _ in LICHT_OBJ:
        if alleen and o.name != alleen:
            continue
        me = o.data
        me.calc_loop_triangles()
        nt, nl, np_ = len(me.loop_triangles), len(me.loops), len(me.polygons)

        def haal(rij, naam, n, soort):
            q = np.empty(n, soort)
            rij.foreach_get(naam, q)
            return q
        tl = haal(me.loop_triangles, 'loops', nt * 3, np.int32).reshape(-1, 3)
        tp = haal(me.loop_triangles, 'polygon_index', nt, np.int32)
        lv = haal(me.loops, 'vertex_index', nl, np.int32)
        co = haal(me.vertices, 'co', len(me.vertices) * 3, np.float32).reshape(-1, 3)[lv]
        uv = haal(me.uv_layers['Licht'].data, 'uv', nl * 2, np.float32).reshape(-1, 2) * maat
        opp = haal(me.polygons, 'area', np_, np.float32)
        ls, lt = haal(me.polygons, 'loop_start', np_, np.int32), haal(me.polygons, 'loop_total', np_, np.int32)
        volg = np.arange(1, nl + 1)
        volg[ls + lt - 1] = ls
        zijde = np.maximum.reduceat(np.linalg.norm(co[volg] - co, axis=1), ls)
        dun = (opp / np.maximum(zijde, 1e-9) < smal)[tp]
        # elke driehoek bemonsteren langs zijn langste zijde
        p = uv[tl]
        e = np.stack([np.linalg.norm(p[:, (i + 1) % 3] - p[:, i], axis=1) for i in range(3)], 1)
        i = e.argmax(1)
        r = np.arange(nt)
        A, B, C = p[r, i], p[r, (i + 1) % 3], p[r, (i + 2) % 3]
        d = B - A
        lang = np.maximum(np.linalg.norm(d, axis=1), 1e-6)
        hoog = np.abs(d[:, 0] * (C - A)[:, 1] - d[:, 1] * (C - A)[:, 0]) / lang
        nb, nh = np.ceil(lang * 1.6).astype(np.int64) + 1, np.ceil(hoog * 1.6).astype(np.int64) + 1
        k = nb * nh
        for g in np.array_split(np.arange(nt), max(1, int(k.sum() // 6_000_000) + 1)):
            idx = np.repeat(g, k[g])
            j = np.arange(len(idx)) - np.repeat(np.cumsum(k[g]) - k[g], k[g])
            t, s = (j // nb[idx] + .5) / nh[idx], (j % nb[idx] + .5) / nb[idx]
            q = (A[idx] + d[idx] * s[:, None]) * (1 - t)[:, None] + C[idx] * t[:, None]
            q = np.clip(q.astype(np.int64), 0, maat - 1)
            f = q[:, 1] * maat + q[:, 0]
            nr[f] = krt[tl[idx, 0]]
            kant[f[dun[idx]]] = True
    return nr, kant


def kantjes_mee(a, nr, kant):
    """Schuine kantjes krijgen het licht van het vlak waar ze bij horen, anders tekenen ze een dikke donkere lijn."""
    n = a.shape[0]
    p = a.reshape(-1, 3).copy()
    los = np.nonzero(kant)[0]
    ok = (nr >= 0) & ~kant
    for _ in range(6):
        som, tel = np.zeros((len(los), 3), np.float32), np.zeros(len(los), np.float32)
        for st in (1, -1, n, -n, n + 1, n - 1, -n + 1, -n - 1):
            b = np.clip(los + st, 0, n * n - 1)
            g = ok[b] & (nr[b] == nr[los])
            w = p[b[g]].sum(1) + 1e-4                       # een kantje vangt licht: het helderste buurvlak telt het zwaarst
            som[g] += p[b[g]] * w[:, None]
            tel[g] += w
        g = tel > 0
        p[los[g]] = som[g] / tel[g][:, None]
        ok[los[g]] = True
        los = los[~g]
        if not len(los) or not g.any():
            break
    return p.reshape(a.shape)


def ontkorrel(E):
    """Vult de lege plekken tussen de kaarten met hun buren en haalt de korrel eruit met de ruisfilter van Blender."""
    n = E.shape[0]
    nr, kant = kaartraster(n)
    a = kantjes_mee(E.astype(np.float32), nr, kant)
    vol = (nr >= 0).reshape(n, n)
    a[~vol] = 0
    # losse felle punten: licht dat via een glanzend randje op één beeldpunt viel
    buur = np.stack([np.roll(a.max(2), (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j])
    hoog = np.sort(buur, 0)[5]
    top = a.max(2)
    a *= (np.minimum(top, hoog * 1.6 + .02) / np.maximum(top, 1e-6))[..., None]
    for _ in range(24):
        if vol.all():
            break
        s, t = np.zeros_like(a), np.zeros((n, n), np.float32)
        for d, as_ in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
            v = np.roll(vol, d, as_)
            s += np.roll(a, d, as_) * v[..., None]
            t += v
        nieuw = ~vol & (t > 0)
        a[nieuw] = s[nieuw] / t[nieuw][:, None]
        vol |= nieuw
    im = bpy.data.images.new('_korrel', n, n, alpha=False, float_buffer=True, is_data=True)
    im.pixels.foreach_set(np.concatenate([a, np.ones((n, n, 1), np.float32)], 2).ravel())
    im.update()
    s2 = bpy.data.scenes.new('_korrel')
    ng = bpy.data.node_groups.new('_korrel', 'CompositorNodeTree')
    cam = bpy.data.objects.new('_korrel', bpy.data.cameras.new('_korrel'))
    pad = os.path.join(bpy.app.tempdir, 'korrel.exr')
    try:
        s2.collection.objects.link(cam)
        s2.camera = cam
        s2.render.engine = 'BLENDER_WORKBENCH'
        s2.render.resolution_x = s2.render.resolution_y = n
        s2.render.resolution_percentage = 100
        s2.view_settings.view_transform = 'Raw'
        ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        bron, filt, uit = ng.nodes.new('CompositorNodeImage'), ng.nodes.new('CompositorNodeDenoise'), ng.nodes.new('NodeGroupOutput')
        bron.image = im
        ng.links.new(bron.outputs[0], filt.inputs['Image'])
        ng.links.new(filt.outputs[0], uit.inputs[0])
        s2.compositing_node_group = ng
        s2.render.use_compositing = True
        ist = s2.render.image_settings
        ist.file_format, ist.color_mode, ist.color_depth = 'OPEN_EXR', 'RGB', '16'
        s2.render.filepath = pad
        bpy.ops.render.render(write_still=True, scene=s2.name)
        uit_ = _lees(pad)[..., :3]
    finally:
        bpy.data.scenes.remove(s2)
        bpy.data.node_groups.remove(ng)
        bpy.data.cameras.remove(cam.data)
        bpy.data.images.remove(im)
    return np.maximum(uit_, 0)


def bak_lichtkaart(maat=4096, samples=256):
    """Bakt direct en één keer weerkaatst licht zonder de kleur van het hout zelf. Geeft een float-array (maat, maat, 3)."""
    dichtheid = pak_lichtkaart(maat)
    im = bpy.data.images.get('Lichtkaart') or bpy.data.images.new('Lichtkaart', maat, maat, alpha=False, float_buffer=True, is_data=True)
    for m in M.values():
        nt = m.node_tree
        n = nt.nodes.get('Bakdoel') or nt.nodes.new('ShaderNodeTexImage')
        n.name, n.image = 'Bakdoel', im
        for q in nt.nodes:
            q.select = False
        n.select = True
        nt.nodes.active = n
    alle = [o for o, _, _ in LICHT_OBJ]
    los = [o for o in alle if o.name in APART]
    samen = [o for o in alle if o.name not in APART]
    kopie = []
    for o in samen:
        c = o.copy()
        c.data = o.data.copy()
        C_LICHT.objects.link(c)
        kopie.append(c)
    bpy.context.view_layer.update()
    _kies(kopie)
    with bpy.context.temp_override(active_object=kopie[0], object=kopie[0], selected_objects=kopie, selected_editable_objects=kopie):
        bpy.ops.object.join()
    k = kopie[0]
    k.name = 'Bak_Samen'
    oud, boom = (sc.cycles.samples, sc.cycles.sample_clamp_indirect), sc.cycles.use_light_tree
    sc.cycles.samples, sc.cycles.sample_clamp_indirect = samples, 6.
    nerfdiepte(False)
    weer = [o for o in C_LICHT.objects if o.name.startswith('Weerschijn_')]      # staan alleen nu aan
    for o in weer:
        o.hide_render = False
    try:
        for o in samen:
            o.hide_render = True
        kw = dict(target='IMAGE_TEXTURES', margin=3, margin_type='EXTEND', uv_layer='Licht')
        _bak([k], use_clear=True, **kw)
        k.hide_render = True
        for o in samen:                       # de lampen met een eigen lijst kennen alleen de echte onderdelen
            o.hide_render = False
        sc.cycles.samples, sc.cycles.use_light_tree = samples * 6, False      # anders komt een zwakke eigen lamp te weinig aan de beurt: spikkels
        for o in los:
            _bak([o], use_clear=False, **kw)
    finally:
        (sc.cycles.samples, sc.cycles.sample_clamp_indirect), sc.cycles.use_light_tree = oud, boom
        nerfdiepte(True)
        for o in samen:
            o.hide_render = False
        for o in weer:
            o.hide_render = True
        me = k.data
        bpy.data.objects.remove(k, do_unlink=True)
        bpy.data.meshes.remove(me)
    a = np.empty(maat * maat * 4, np.float32)
    im.pixels.foreach_get(a)
    LICHTKAART['ruw'] = a.reshape(maat, maat, 4)[..., :3].copy()
    for naam, f in DEMPER.items():
        LICHTKAART['ruw'].reshape(-1, 3)[kaartraster(maat, alleen=naam)[0] >= 0] /= f
    LICHTKAART['E'] = ontkorrel(LICHTKAART['ruw'])
    LICHTKAART['dichtheid'] = dichtheid
    return LICHTKAART['E']


def los_licht():
    """De onderdelen zonder plek in de lichtkaart: figuren en leeuw."""
    kaart_ = {o.name for o, _, _ in LICHT_OBJ}
    return [o for o in ROOT.all_objects if o.type == 'MESH' and o.name not in kaart_]


def bak_hoekpunten(samples=512, zacht=1):
    """Licht per hoekpunt, in een laag 'Licht_V'. zacht: aantal keer middelen met de buren, tegen korrel."""
    obs = los_licht()
    for o in obs:
        me = o.data
        a = me.color_attributes.get('Licht_V') or me.color_attributes.new('Licht_V', 'FLOAT_COLOR', 'POINT')
        me.color_attributes.active_color = a
    oud = sc.cycles.samples, sc.cycles.sample_clamp_indirect
    sc.cycles.samples, sc.cycles.sample_clamp_indirect = samples, 6.
    nerfdiepte(False)
    try:
        for o in obs:
            _bak([o], target='VERTEX_COLORS')
    finally:
        sc.cycles.samples, sc.cycles.sample_clamp_indirect = oud
        nerfdiepte(True)
    for o in obs:
        me = o.data
        n = len(me.vertices)
        c = np.empty(n * 4, np.float32)
        me.color_attributes['Licht_V'].data.foreach_get('color', c)
        c = c.reshape(n, 4)[:, :3].astype(np.float64)
        r = np.empty(len(me.edges) * 2, np.int32)
        me.edges.foreach_get('vertices', r)
        a, b = r.reshape(-1, 2).T
        gr = np.bincount(a, minlength=n) + np.bincount(b, minlength=n)
        for _ in range(zacht):
            s = np.stack([np.bincount(a, c[b, i], n) + np.bincount(b, c[a, i], n) for i in range(3)], 1)
            c = (c * 2 + s) / (2 + gr)[:, None]
        LICHTKAART[o.name] = c.astype(np.float32)
        if o.name in ('Vaten_Lichtstippen', 'Luik_Lichtstippen', 'Poort_Donker', 'Spiegel_Schaduw'):       # geven hun eigen kleur
            LICHTKAART[o.name] = np.ones((len(me.color_attributes['Tint'].data), 3), np.float32)


# ------------------------------------------------------------------ GLB voor de browser
# Hoekpuntkleur en lichtkaart staan er samengedrukt in, zodat donker en licht allebei genoeg stappen houden:
#   kleur = COLOR_0^2 * kleurschaal        licht = lichtkaart^3 * lichtschaal
KLEURSCHAAL = 6.
WEB = {   # materiaal: (textuur, ruwheid, glans, glanskleur, reliëf, hoe sterk de nerf de glans onderbreekt)
    'Hout_Snede': ('snede', .55, .06), 'Hout_Planken': ('planken', .55, .10), 'Hout_Dek': ('planken', .42, .20),
    'Vat_Gelakt': ('rond', .27, .72, (1., .72, .46), .05, 1.), 'Mast_Gelakt': ('rond', .38, .42, (1., .86, .68), .10),
    'Spriet_Gelakt': ('rond', .32, .46, (1., .53, .32), .10, .6),
    'Touw_Doek': ('rond', .85, .05), 'Doek_Foto': ('details', .85, .05), 'Goud_Foto': ('details', .30, 1., (1., .80, .42), .35),
    'Verf_Rood': ('details', .50, .10, (1., .70, .64)), 'Fig_Huid': (None, .26, .56, (1., .60, .44)), 'Fig_Stof': ('details', .78, .10),
    'Fig_Lak': (None, .22, .46, (1., .74, .62)), 'Fig_Broek': (None, .50, .20, (.94, 1., .90)), 'Fig_Haar': ('details', .28, .22, (1., .93, .82), .80), 'Effen': (None, .60, .15), 'Licht_Stip': (None, .9, 0.),
    'Effen_Lid': (None, .60, .15), 'Effen_Glans': (None, .30, .35), 'IJzer': (None, .24, .60, (1., .84, .68)), 'Goud': (None, .32, 1., (1., .80, .42)),
    'Standaard_Hout': ('planken', .42, .3)}


# Geschilderde huid en haar zijn op de foto donker met felle glimlichten. Het gebakken licht is daarvoor te gelijkmatig. Per verfsoort:
# hoe veel harder de schaduw wordt, waar die ophoudt, de tint, en hoe scherp de glans aan de lampkant blijft
DIEPTE = {'Fig_Huid': (2.8, .14, (.52, .48, .48), 4.), 'Fig_Lak': (2.6, .10, (.46, .37, .37), 4.), 'Fig_Haar': (2., .22, (1.25, 1.08, 1.08), 3.)}
MATGLANS = {'Bemanning': {'Fig_Huid': .5}, 'Mensen_Opperdek': {'Fig_Huid': .8},             # sterkte van de glimlichten per groep
            'Mensen_Tussendek': {'Fig_Huid': .9, 'Fig_Lak': 3.4, 'Fig_Haar': .5}}
# Hetzelfde voor onderdelen van hout: één getal, of een verloop langs X
DEELGLANS = {'Boegspriet': ((7.3, 9.25, 9.65, 9.95, 10.26, 10.66, 11.07, 11.32, 11.57, 11.82, 12.33), (.5, .8, 1.35, 1.2, .5, .5, .85, 2.1, 2.8, 1.5, 1.)),
             'Mast_Snauwmast': .35, 'Vaten_Achter': .5, 'Vat_A2': .65, 'Vat_A3': .7, 'Vat_A4': .75, 'Vat_B2': .65, 'Vat_C2': .7, 'Vat_L1': .8, 'Vat_L3': .85,
             'Vat_S2': .4, 'Vat_S3': .7, 'Vat_S5': .75, 'Vat_F2': 1.7, 'Vat_F3': 1.6, 'Vat_G1': 1.5, 'Vat_G2': 1.4, 'Vat_G3': 1.5, 'Vat_G4': 1.7,
             'Vat_H1': .2, 'Vat_H3': .6}


def verfdiepte(naam, E):
    """Vermenigvuldiger voor het licht en de glans per punt op de mensen. Per figuur, zodat ieder even licht blijft aan de lampkant.
    Wat van de foto af kijkt, wordt minder donker gemaakt: anders zijn het van achteren zwarte vlekken."""
    soort, wie = FIGUUR_DEEL[naam]
    L, f, g = E @ (.3, .6, .1), np.ones((len(E), 3)), np.ones(len(E))
    nor = np.empty(len(E) * 3, np.float32)
    bpy.data.objects[naam].data.vertices.foreach_get('normal', nor)
    achter_ = np.clip((nor[1::3] - .35) * 2.5, 0, 1)
    for i in range(wie.max() + 1):
        for verf, (macht, minst, tint, scherp) in DIEPTE.items():
            m = (wie == i) & (soort == verf)
            if m.sum() > 20:
                r = L[m] / max(np.quantile(L[m], .85), 1e-6)
                h = np.maximum(np.minimum(r ** (macht - 1), 1.4), minst + (3. - minst) * achter_[m])
                f[m] = h[:, None] * tint
                g[m] = np.clip(r ** scherp, 0, 1.5) / (h * np.dot(tint, (.3, .6, .1)))         # de glans volgt het licht, niet de tint
    return f, g


def zet_webkleur():
    """Laag 'Web' per onderdeel: tint, en bij de losse onderdelen tint keer gebakken licht. Als wortel opgeslagen."""
    top = 0.
    for o in ROOT.all_objects:
        if o.type != 'MESH':
            continue
        me = o.data
        t = me.color_attributes['Tint']
        n = len(t.data)
        c = np.empty(n * 4, np.float32)
        t.data.foreach_get('color', c)
        c = c.reshape(n, 4).copy()
        c[:, 3] = 1.
        if o.name in DEELGLANS:
            g, x = DEELGLANS[o.name], np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get('co', x)
            x = x[0::3]
            if t.domain == 'CORNER':
                i = np.empty(n, np.int32)
                me.loops.foreach_get('vertex_index', i)
                x = x[i]
            c[:, 3] = np.interp(x, *g) if isinstance(g, tuple) else g
        if o.name in LICHTKAART:              # het vierde getal is hier de hoeveelheid licht, voor de glans
            E, glans = LICHTKAART[o.name].astype(np.float64), np.ones(n)
            if o.name.startswith('Mensen'):
                f, glans = verfdiepte(o.name, E)
                E *= f
            for groep, regel in MATGLANS.items():
                if o.name.startswith(groep):
                    for verf, g in regel.items():
                        glans[FIGUUR_DEEL[o.name][0] == verf] *= g
            for nr, w, wijze, waarde, g in FIGUUR_LICHT.get(o.name, ()):
                if wijze == 'x':
                    E[nr] *= 1 - w[:, None] + w[:, None] * waarde
                    glans[nr] *= 1 - w + w * g
                else:
                    E[nr] = E[nr] * (1 - w[:, None]) + w[:, None] * waarde
                    glans[nr] = glans[nr] * (1 - w) + w * g
            c[:, :3] *= E
            c[:, 3] = E @ (.3, .6, .1) * glans
        c[:, :3] *= DEMPER.get(o.name, 1.)
        top = max(top, float(c.max()))
        c = np.sqrt(np.clip(c / KLEURSCHAAL, 0, 1))
        w = me.color_attributes.get('Web') or me.color_attributes.new('Web', 'FLOAT_COLOR', t.domain)
        w.data.foreach_set('color', c.astype(np.float32).ravel())
        me.color_attributes.active_color = w
        me.color_attributes.render_color_index = me.color_attributes.find('Web')      # deze laag wordt COLOR_0
        if 'Licht_V' in me.color_attributes:
            me.color_attributes.remove(me.color_attributes['Licht_V'])
    print('hoogste hoekpuntkleur %.2f (schaal %.1f)' % (top, KLEURSCHAAL))


def webp(a, path, kwaliteit):
    """a: (h, w, 3) in 0..1, van onder naar boven zoals Blender het bewaart. Geeft de bytes van het bestand."""
    _bewaar(a, path, 'WEBP', kwaliteit)
    with open(path, 'rb') as f:
        return f.read()


def verdekking():
    """Grof, onzichtbaar schip: daarmee kijkt de browser snel of een informatiepunt ergens achter zit."""
    v, f = [], []

    def vier(*p):
        f.append(tuple(range(len(v), len(v) + 4)))
        v.extend(tuple(q) for q in p)
    xs = [-11.6 + 20.6 * i / 26 for i in range(27)]
    zs = [.15, .7, 1.4, 2.2, 3.0, 3.8]
    for a, b in zip(xs, xs[1:]):
        for z0, z1 in zip(zs, zs[1:]):
            vier((a, half_w(a, z0) + .05, z0), (b, half_w(b, z0) + .05, z0), (b, half_w(b, z1) + .05, z1), (a, half_w(a, z1) + .05, z1))
        za, zb = boord(a), boord(b)
        vier((a, half_w(a, 3.8) + .05, 3.8), (b, half_w(b, 3.8) + .05, 3.8), (b, half_w(b, zb) + .05, zb), (a, half_w(a, za) + .05, za))
    for zf, x0, x1, gaten in ((Z_ACHTER, -11.8, F.X(3140), ()), (Z_BAK, X_BAK0, 8.6, ()), (Z_OPPER, -11., 8.6, (G_LUIK, G_LADDER)),
                              (Z_TUSSEN, -10.3, 8.1, (G_RUIM, G_TUSSEN)), (lambda x: .2, -6., 6., ())):
        n = max(1, round((x1 - x0) / 1.))
        for i in range(n):
            a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
            for p, q, y0, y1 in min_gaten((a, b, .02, 9.), gaten):
                wa, wb = [min(y1, half_w(x, zf(x))) for x in (p, q)]
                if max(wa, wb) > y0:
                    vier((p, y0, zf(p)), (q, y0, zf(q)), (q, max(wb, y0), zf(q)), (p, max(wa, y0), zf(p)))
    for x, z0, z1 in ((F.X(2710), 3., 4.7), (F.X(3187), 3., 5.6), (F.X(5610), 3., 4.4), (F.X(3000), .3, 2.9)):
        w = half_w(x, z0 + .8)
        vier((x, .02, z0), (x, w, z0), (x, w, z1), (x, .02, z1))
    for u0, u1, v0, v1, y in ((985, 1600, 960, 1528, .56), (1762, 2420, 1005, 1510, .98)):
        vier(F.plek(u0, v1, y), F.plek(u1, v1, y), F.plek(u1, v0, y), F.plek(u0, v0, y))
    for x, r, z0, z1 in ((F.X(3437), .20, .2, 6.6), (F.X(6137), .20, .2, 6.6), (F.X(3230), .10, 1.7, 5.7)):
        for (a, b), (c, d) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            vier((x + a * r, b * r, z0), (x + c * r, d * r, z0), (x + c * r, d * r, z1), (x + a * r, b * r, z1))
    for y in (.0, 1.9):
        vier((-10.2, y, -.25), (9.8, y, -.25), (9.6, y, .3), (-9.8, y, .3))
    me = bpy.data.meshes.new('Verdekking')
    me.from_pydata([tuple(map(float, p)) for p in v], [], f)
    ob = bpy.data.objects.new('Verdekking', me)
    ROOT.objects.link(ob)
    return ob


def schrijf_glb(path, tmp=None):
    """Schrijft de geometrie met Draco en voegt daarna zelf materialen, houttexturen en lichtkaart toe."""
    import struct
    tmp = tmp or bpy.app.tempdir
    E = LICHTKAART['E']
    schaal = float(np.quantile(E.max(2)[E.max(2) > 0], .9995)) * 1.02
    lk = np.clip(E / schaal, 0, 1) ** (1 / 3)
    beelden = {'licht': webp(lk, os.path.join(tmp, 'licht.webp'), 88)}
    for n, q in (('snede', 90), ('planken', 90), ('rond', 90), ('details', 92)):
        beelden[n] = webp(_lees(os.path.join(MODELS_DIR, 'textures', n + '.png'))[..., :3], os.path.join(tmp, n + '.webp'), q)
    zet_webkleur()
    dek_ = verdekking()
    kaats(False)
    for m in M.values():                      # alleen naam en vorm gaan door Blenders eigen export
        for n in list(m.node_tree.nodes):
            if n.type not in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL'):
                m.node_tree.nodes.remove(n)
    obs = [o for o in ROOT.all_objects if o.type in ('MESH', 'EMPTY')]
    _kies(obs)
    ruw = os.path.join(tmp, 'ruw.glb')
    props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    kw = dict(filepath=ruw, export_format='GLB', use_selection=True, export_apply=False, export_yup=True, export_texcoords=True,
              export_normals=True, export_materials='EXPORT', export_cameras=False, export_lights=False, export_extras=True,
              export_animations=False, export_skins=False, export_morph=False, export_image_format='NONE',
              export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_active_vertex_color_when_no_material=True,
              export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=10,
              export_draco_position_quantization=16, export_draco_normal_quantization=9, export_draco_texcoord_quantization=13,
              export_draco_color_quantization=10, export_draco_generic_quantization=10)
    bpy.ops.export_scene.gltf(**{k: v for k, v in kw.items() if k in props})
    bpy.data.meshes.remove(dek_.data, do_unlink=True)
    b = open(ruw, 'rb').read()
    jl = struct.unpack('<I', b[12:16])[0]
    js = json.loads(b[20:20 + jl])
    data = bytearray(b[28 + jl:])
    # beelden achteraan in het gegevensblok
    js['images'], js['textures'] = [], []
    js['samplers'] = [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}, {'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}]
    plek_ = {}
    for n, by in beelden.items():
        while len(data) % 4:
            data.append(0)
        js['bufferViews'].append({'buffer': 0, 'byteOffset': len(data), 'byteLength': len(by)})
        data += by
        js['images'].append({'name': n, 'mimeType': 'image/webp', 'bufferView': len(js['bufferViews']) - 1})
        js['textures'].append({'name': n, 'sampler': 1 if n == 'licht' else 0, 'extensions': {'EXT_texture_webp': {'source': len(js['images']) - 1}}})
        plek_[n] = len(js['textures']) - 1
    while len(data) % 4:
        data.append(0)
    los = {o.name for o in los_licht()}
    kaart_ = {}
    for nd in js['nodes']:
        if 'mesh' in nd:
            kaart_.setdefault(nd['mesh'], set()).add(nd['name'] in los)
    metlicht = {}
    for i, me in enumerate(js['meshes']):
        for p in me['primitives']:
            if 'material' in p:
                metlicht.setdefault(p['material'], set()).add(not any(kaart_.get(i, {False})))
    for i, mt in enumerate(js.get('materials', ())):
        naam = mt['name'].split('.')[0]
        w = tuple(WEB[naam]) + ((1., 1., 1.), 0., 0.)[len(WEB[naam]) - 3:]
        beeld_, ruwheid, glans, gkleur, rel, nerf_ = w
        assert len(metlicht.get(i, {True})) == 1, naam
        nieuw = {'name': naam, 'doubleSided': naam != 'Licht_Stip', 'pbrMetallicRoughness': {'metallicFactor': 0, 'roughnessFactor': ruwheid},
                 'extras': {'glans': glans, 'glanskleur': list(gkleur), 'relief': rel, 'nerf': nerf_}}
        if beeld_:
            nieuw['pbrMetallicRoughness']['baseColorTexture'] = {'index': plek_[beeld_]}
        if metlicht.get(i, {True}) == {True}:
            nieuw['occlusionTexture'] = {'index': plek_['licht'], 'texCoord': 1}
        js['materials'][i] = nieuw
    js['buffers'][0]['byteLength'] = len(data)
    for k in ('extensionsUsed', 'extensionsRequired'):
        js[k] = sorted(set(js.get(k, [])) - {'KHR_materials_specular', 'KHR_materials_ior', 'KHR_materials_clearcoat'} | {'EXT_texture_webp'})
    js['asset']['extras'] = {'lichtschaal': round(schaal, 4), 'kleurschaal': KLEURSCHAAL}
    js['asset']['generator'] = 'Blender %s + build_vigilantie.py' % bpy.app.version_string
    t = json.dumps(js, separators=(',', ':'), ensure_ascii=True).encode()
    t += b' ' * (-len(t) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(t) + 8 + len(data)))
        f.write(struct.pack('<I4s', len(t), b'JSON') + t)
        f.write(struct.pack('<I4s', len(data), b'BIN\0') + bytes(data))
    g = os.path.getsize(path)
    print('GLB %.2f MB: beelden %s, vorm %.2f MB, lichtschaal %.3f' % (
        g / 1e6, ', '.join('%s %.2f' % (n, len(q) / 1e6) for n, q in beelden.items()), len(b) / 1e6, schaal))
    if g >= 10_000_000:
        raise RuntimeError('De GLB is groter dan 10 MB.')
    return path


# ------------------------------------------------------------------ opslaan
if DO_EXPORT and MODELS_DIR:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(MODELS_DIR, 'vigilantie-wip.blend'), compress=True, copy=True)
    if DO_EXPORT == 'alles':
        bak_lichtkaart()
        bak_hoekpunten()
        schrijf_glb(os.path.join(MODELS_DIR, 'vigilantie.glb'))
        print('geschreven in', MODELS_DIR, '(de .blend is opgeslagen vóór het bakken)')
