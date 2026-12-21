# Bouwt een 3D-model van het slavenschip De Vigilantie (1778), naar het museummodel.
# Doorsnede naar de foto, met relatieve modelmaten. De open zijde ligt op y=0.
# Assen: X = lengte (achtersteven -X, boeg +X), Y = breedte (snede op y=0, romp naar +Y), Z = hoogte (kiel z=0).
#
# Gebruik: activeer MPFB 2.0.18 in Blender (5.3), ga naar Scripting en voer dit bestand uit, of in de Python-console:
#   exec(open(r'<pad>/models/build_vigilantie.py', encoding='utf-8').read(),
#        {'__name__': '__main__', '__file__': r'<pad>/models/build_vigilantie.py', 'DO_EXPORT': True})
# Het script maakt de scène eerst leeg en bouwt alles opnieuw op (romp, interieur, lading, figuren, licht, camera).
# Met DO_EXPORT = True slaat het daarna vigilantie-wip.blend op, rendert vigilantie-preview.png, bakt ambient
# occlusion in vertexkleuren (alleen voor de browser) en schrijft vigilantie.glb, allemaal naast dit bestand.
# compare_with_photo(pad) zet een render onder de museumfoto (img/vigilantie.jpg) voor de vergelijkingsrondes.
import bpy, bmesh, math, random, os
from bl_ext.blender_org.mpfb.services.humanservice import HumanService, TargetService
import numpy as np
from mathutils import Vector, Matrix

R = random.Random(1778)
D2R = math.pi / 180.0
DO_EXPORT = globals().get('DO_EXPORT', False)
_f = globals().get('__file__')
MODELS_DIR = os.path.dirname(os.path.abspath(_f)) if _f and os.path.exists(_f) else (
    os.path.dirname(bpy.data.filepath) if bpy.data.filepath else None)


def srgb(c):
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def smooth01(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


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


# ------------------------------------------------------------------ houttextuur
def make_wood_image(name):
    """Eén gedeelde kleurkaart met grenen nerf uit de CC0-opname van D. Savva."""
    src = bpy.data.images.load(os.path.join(MODELS_DIR,'wood_table_diff_1k.jpg'),check_existing=False)
    w, h = src.size
    data = np.empty((h,w,4), dtype=np.float32)
    src.pixels.foreach_get(data.ravel())
    bpy.data.images.remove(src)
    # Houd de structuur van de planken, maar temper de donkere verwering
    # van het ruwe oppervlak voor de fijn gepolijste schaal van het model.
    grain = data[:,:,0]*.30 + data[:,:,1]*.6 + data[:,:,2]*.1
    lum = 1 + .132 * np.log(np.maximum(.001,grain)/np.median(grain))
    rgb = np.ones_like(data)
    rgb[:,:,:3] = np.clip(lum[:,:,None]*[.859,.776,.653], .16, 1)
    img = bpy.data.images.new(name, w, h, alpha=False)
    img.pixels.foreach_set(rgb.ravel())
    img.filepath_raw = os.path.join(bpy.app.tempdir, name+'.jpg')
    img.file_format = 'JPEG'
    img.save(quality=91)
    img.source = 'FILE'
    img.reload()
    img.pack()
    return img, tuple(float(x) for x in rgb[:,:,:3].mean(axis=(0,1), dtype=np.float64))

WOOD_IMG, WOOD_MEAN = make_wood_image('Hout_Planken')

# ------------------------------------------------------------------ materialen
M = {}


def _new_mat(name, rough, metal):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    m.roughness = rough
    m.use_backface_culling = False      # dubbelzijdig: veilig voor weergave in de browser
    M[name] = m
    return m, b


def mat(name, rgb, rough=0.6, metal=0.0):
    m, b = _new_mat(name, rough, metal)
    col = srgb(rgb) + (1.0,)
    b.inputs['Base Color'].default_value = col
    m.diffuse_color = col
    return m


def mat_wood(name, rgb, rough=0.62):
    """Houttextuur vermenigvuldigd met een tint (wordt in glTF baseColorTexture x baseColorFactor)."""
    m, b = _new_mat(name, rough, 0.0)
    nt = m.node_tree
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = WOOD_IMG
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    ins = {s.identifier: s for s in mix.inputs}
    outs = {s.identifier: s for s in mix.outputs}
    ins['Factor_Float'].default_value = 1.0
    tgt, mean = srgb(rgb), srgb(WOOD_MEAN)
    tint = tuple(min(1.0, a / max(b_, 1e-4)) for a, b_ in zip(tgt, mean))
    ins['B_Color'].default_value = tint + (1.0,)
    nt.links.new(tex.outputs['Color'], ins['A_Color'])
    nt.links.new(outs['Result_Color'], b.inputs['Base Color'])
    m.diffuse_color = srgb(rgb) + (1.0,)
    return m


# warm amber/honingkleurig zoals het museummodel; tussendek en ruim duidelijk donkerder
mat_wood('Hout_Romp', (.86, .643, .375))
mat_wood('Hout_Romp_Tussendek', (.36, .20, .12))
mat_wood('Hout_Romp_Ruim', (0.40, 0.24, 0.12))
mat_wood('Hout_Romp_Buiten', (0.78, 0.48, 0.24))
mat_wood('Hout_Dek', (.76, .514, .308))
mat_wood('Hout_Dek_Tussendek', (.69, .443, .286))
mat_wood('Hout_Dek_Ruim', (0.44, 0.27, 0.14))
mat_wood('Hout_Wand', (.86, .65, .401))
mat_wood('Hout_Balk', (0.70, 0.44, 0.22))
mat_wood('Hout_Kiel', (.559, .342, .209))
mat_wood('Hout_Vat', (0.50, 0.22, 0.09), 0.32)
mat_wood('Standaard_Hout', (.232, .145, .099), 0.45)
mat('Hout_Vat_Band', (.31, .178, .096), 0.45)
mat_wood('Hout_Mast', (.506, .272, .151), 0.35)
mat('Hout_Deur', (0.56, 0.36, 0.18))
mat('Donker', (0.07, 0.05, 0.04), 0.8)
mat('IJzer', (0.10, 0.10, 0.10), 0.5, 0.6)
mat('Zak_Wit', (0.92, 0.90, 0.85), 0.9)
mat('Leeuw_Rood', (.40, .076, .088), 0.38)
mat('Leeuw_Goud', (.73, .586, .321), 0.39, 0.38)
mat('Vlag_Rood', (0.682, 0.110, 0.157), 0.8)
mat('Vlag_Wit', (0.95, 0.95, 0.95), 0.8)
mat('Vlag_Blauw', (0.129, 0.275, 0.545), 0.8)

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


# ------------------------------------------------------------------ UV-hulpen
def uv_box(me, su=4.0, sv=2.0):
    """Doosprojectie: planken lopen langs X (of langs Y op dwarsschotten)."""
    uvl = me.uv_layers.new(name='UVMap')
    co = [v.co.copy() for v in me.vertices]
    lv = [0] * len(me.loops)
    me.loops.foreach_get('vertex_index', lv)
    out = [0.0] * (2 * len(me.loops))
    for poly in me.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            q = co[lv[li]]
            if az >= ax and az >= ay:
                uu, vv = q.x / su, q.y / sv
            elif ay >= ax:
                uu, vv = q.x / su, q.z / sv
            else:
                uu, vv = q.y / su, q.z / sv
            out[2 * li] = uu
            out[2 * li + 1] = vv
    uvl.data.foreach_set('uv', out)


def uv_vertex(me, vuv):
    uvl = me.uv_layers.new(name='UVMap')
    lv = [0] * len(me.loops)
    me.loops.foreach_get('vertex_index', lv)
    out = []
    for vi in lv:
        a = vuv[vi] if vi < len(vuv) and vuv[vi] is not None else (0.0, 0.0)
        out += [a[0], a[1]]
    uvl.data.foreach_set('uv', out)


# ------------------------------------------------------------------ mesh-bouwer
class MB:
    def __init__(s):
        s.v, s.f, s.mi, s.sm, s.uv = [], [], [], [], []

    def add(s, verts, faces, mi=0, smooth=False, uvs=None):
        o = len(s.v)
        vv = [tuple(p) for p in verts]
        s.v.extend(vv)
        s.uv.extend(uvs if uvs is not None else [None] * len(vv))
        for n, fc in enumerate(faces):
            s.f.append(tuple(i + o for i in fc))
            s.mi.append(mi[n] if isinstance(mi, (list, tuple)) else mi)
            s.sm.append(smooth[n] if isinstance(smooth, (list, tuple)) else smooth)
        return o

    def box(s, x0, x1, y0, y1, z0, z1, mi=0):
        v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
             (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        return s.add(v, f, mi)

    def beam(s, p0, p1, w, h, mi=0, side=(0, 1, 0)):
        p0, p1 = Vector(p0), Vector(p1)
        d = (p1 - p0).normalized()
        sv = Vector(side)
        sv = (sv - d * sv.dot(d))
        if sv.length < 1e-6:
            sv = Vector((1, 0, 0)) - d * d.x
        sv.normalize()
        nv = d.cross(sv).normalized()
        a, b = sv * (w / 2), nv * (h / 2)
        v = [p0 - a - b, p0 + a - b, p0 + a + b, p0 - a + b, p1 - a - b, p1 + a - b, p1 + a + b, p1 - a + b]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        return s.add(v, f, mi)

    def cyl(s, p0, p1, r0, r1=None, seg=10, mi=0, caps=True, smooth=True, squash=(1, 1, 1)):
        r1 = r0 if r1 is None else r1
        p0, p1 = Vector(p0), Vector(p1)
        d = (p1 - p0).normalized()
        a = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
        u = d.cross(a).normalized()
        w = d.cross(u)
        v = []
        for p, r in ((p0, r0), (p1, r1)):
            for k in range(seg):
                t = 2 * math.pi * k / seg
                o = r * (math.cos(t) * u + math.sin(t) * w)
                o = Vector((o.x * squash[0], o.y * squash[1], o.z * squash[2]))
                v.append(p + o)
        f, sm = [], []
        for k in range(seg):
            k2 = (k + 1) % seg
            f.append((k, k2, seg + k2, seg + k))
            sm.append(smooth)
        if caps:
            f.append(tuple(reversed(range(seg))))
            sm.append(False)
            f.append(tuple(range(seg, 2 * seg)))
            sm.append(False)
        return s.add(v, f, mi, sm)

    def sphere(s, c, r, seg=10, rings=6, mi=0, scale=(1, 1, 1), rot=None, smooth=True):
        c = Vector(c)

        def P(x, y, z):
            o = Vector((x * r * scale[0], y * r * scale[1], z * r * scale[2]))
            if rot is not None:
                o = rot @ o
            return c + o
        v = [P(0, 0, -1)]
        for i in range(1, rings):
            th = math.pi * i / rings - math.pi / 2
            for k in range(seg):
                ph = 2 * math.pi * k / seg
                v.append(P(math.cos(th) * math.cos(ph), math.cos(th) * math.sin(ph), math.sin(th)))
        v.append(P(0, 0, 1))
        top = len(v) - 1
        f = []
        for k in range(seg):
            f.append((0, 1 + (k + 1) % seg, 1 + k))
        for i in range(rings - 2):
            a0 = 1 + i * seg
            b0 = a0 + seg
            for k in range(seg):
                k2 = (k + 1) % seg
                f.append((a0 + k, a0 + k2, b0 + k2, b0 + k))
        last = 1 + (rings - 2) * seg
        for k in range(seg):
            f.append((top, last + k, last + (k + 1) % seg))
        return s.add(v, f, mi, smooth)

    def loft(s, rings, seg=10, mi=0, caps=True, smooth=True):
        """Buis door ellipsen: rings = [(centrum, richting, halve breedte (Y), halve hoogte), ...]."""
        v = []
        for c, d, ra, rb in rings:
            c, d = Vector(c), Vector(d).normalized()
            side = Vector((0, 1, 0))
            side = (side - d * side.dot(d)).normalized()
            up = d.cross(side).normalized()
            for k in range(seg):
                t = 2 * math.pi * k / seg
                v.append(c + side * (ra * math.cos(t)) + up * (rb * math.sin(t)))
        n = len(rings)
        f = []
        for i in range(n - 1):
            for k in range(seg):
                k2 = (k + 1) % seg
                f.append((i * seg + k, i * seg + k2, (i + 1) * seg + k2, (i + 1) * seg + k))
        if caps:
            c0, d0, a0, b0 = rings[0]
            c1, d1, a1, b1 = rings[-1]
            i0 = len(v)
            v.append(Vector(c0) - Vector(d0).normalized() * min(a0, b0) * 0.45)
            i1 = len(v)
            v.append(Vector(c1) + Vector(d1).normalized() * min(a1, b1) * 0.45)
            for k in range(seg):
                k2 = (k + 1) % seg
                f.append((i0, k2, k))
                f.append((i1, (n - 1) * seg + k, (n - 1) * seg + k2))
        return s.add(v, f, mi, smooth)

    def torus(s, c, axis, R_, r, segR=24, segr=8, lobes=0, amp=0.0, mi=0):
        c, a = Vector(c), Vector(axis).normalized()
        e1 = Vector((0, 1, 0))
        e1 = (e1 - a * e1.dot(a)).normalized()
        e2 = a.cross(e1)
        v = []
        for i in range(segR):
            th = 2 * math.pi * i / segR
            radial = e1 * math.cos(th) + e2 * math.sin(th)
            rr = r * (1 + amp * math.cos(lobes * th)) if lobes else r
            for k in range(segr):
                ph = 2 * math.pi * k / segr
                v.append(c + radial * (R_ + rr * math.cos(ph)) + a * (rr * math.sin(ph)))
        f = []
        for i in range(segR):
            i2 = (i + 1) % segR
            for k in range(segr):
                k2 = (k + 1) % segr
                f.append((i * segr + k, i2 * segr + k, i2 * segr + k2, i * segr + k2))
        return s.add(v, f, mi, True)

    def ribbon(s, pairs, y0, y1, mi=0):
        """Dikke strook langs een pad in het XZ-vlak, uitgetrokken in Y. pairs = [((xo,zo),(xi,zi)), ...]"""
        v = []
        for o, i in pairs:
            v += [(o[0], y0, o[1]), (i[0], y0, i[1]), (o[0], y1, o[1]), (i[0], y1, i[1])]
        n = len(pairs)
        f = []
        for k in range(n - 1):
            a, b = 4 * k, 4 * (k + 1)
            f += [(a, b, b + 1, a + 1), (a + 2, a + 3, b + 3, b + 2), (a, a + 2, b + 2, b), (a + 1, b + 1, b + 3, a + 3)]
        e = 4 * (n - 1)
        f += [(0, 1, 3, 2), (e, e + 2, e + 3, e + 1)]
        return s.add(v, f, mi)

    def slab_yz(s, tops, zbot, x0, x1, mi=0):
        """Plaat in het YZ-vlak met een vrije bovenrand: tops = [(y, ztop), ...]."""
        v = []
        for y, zt in tops:
            v += [(x0, y, zbot), (x0, y, zt), (x1, y, zbot), (x1, y, zt)]
        n = len(tops)
        f = []
        for k in range(n - 1):
            a, b = 4 * k, 4 * (k + 1)
            f += [(a, b, b + 1, a + 1), (a + 2, a + 3, b + 3, b + 2), (a + 1, b + 1, b + 3, a + 3), (a, a + 2, b + 2, b)]
        e = 4 * (n - 1)
        f += [(0, 1, 3, 2), (e, e + 2, e + 3, e + 1)]
        return s.add(v, f, mi)

    def xform(s, start, m4):
        for i in range(start, len(s.v)):
            s.v[i] = tuple(m4 @ Vector(s.v[i]))

    def build(s, name, mats, coll, recalc=True, uv='box', su=4.0, sv=2.0):
        me = bpy.data.meshes.new(name)
        me.from_pydata(s.v, [], s.f)
        for m in mats:
            me.materials.append(M[m] if isinstance(m, str) else m)
        if s.f:
            me.polygons.foreach_set('material_index', s.mi)
            me.polygons.foreach_set('use_smooth', s.sm)
        me.validate()
        if recalc:
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(me)
            bm.free()
        me.update()
        if uv == 'box':
            uv_box(me, su, sv)
        elif uv == 'vertex':
            uv_vertex(me, s.uv)
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob


# ------------------------------------------------------------------ rompvorm
B = 3.55          # halve breedte (7,1 m)
ZB = 2.7          # hoogte van de grootste breedte
HTOP = 5.9
UA = 0.45         # breedste punt iets achter het midden

# Fotoregistratie in het snijvlak, referentie van 2000 × 667.
# De kiellijn ligt op rij 597 en beide assen meten 75 pixels per eenheid.
Z_RUIM, Z_TUSSEN, Z_OPPER = .28, 1.76, 3.0
Z_ACHTER, Z_BAK = 4.78, 4.47
X_ACHTERDEK_EIND, X_BAK_BEGIN = -3.2, 4.46
Z_VAST = 4.1


def x_aft(z):
    return -10.64 - .195 * max(z, 0) - .055 * max(z-2, 0) - .179 * max(z-3.5, 0) + .083*smooth01(1.7,2.4,z)


def x_fwd(z):
    # De ronde voet van de steven gaat tangentieel over in de schuine boeg.
    t = min(1., max(z, 0) / 1.5)
    return 6.30 + 1.32 * math.sqrt(t * (2-t)) + .396 * z

def f_sec(z):
    """Spantvorm: V-vormige, opkomende bodem met ronde kim; boven de grootste breedte iets invallend."""
    if z <= 0:
        return 0.0
    if z < ZB:
        t = 1 - z / ZB
        return (1 - t ** 1.75) ** (1 / 1.75)
    t = (z - ZB) / (HTOP - ZB)
    return 1 - 0.08 * t ** 1.5


def g_long(u, z):
    """Breedte langs de lengte: onder scherp (run en intree), boven vol en rond (ronde achterkant, volle boeg)."""
    if u < UA:
        s_ = (UA - u) / UA
        k = smooth01(0.8, 3.8, z)
        sharp = 1 - s_ ** 1.9
        rond = math.sqrt(max(0.0, 1 - s_ ** 2.6))
        return (1 - k) * sharp + k * rond
    s_ = (u - UA) / (1 - UA)
    k = smooth01(0.3, 4.0, z)
    sharp = 1 - s_ ** 1.8
    vol = math.sqrt(max(0.0, 1 - s_ ** 2.4))
    return (1 - k) * sharp + k * vol


def half_w(X, z):
    xa, xf = x_aft(z), x_fwd(z)
    if X <= xa or X >= xf:
        return 0.0
    u = (X - xa) / (xf - xa)
    return B * f_sec(z) * g_long(u, z)


XM = 1.2


def sheer(X):
    """Zeeg: de bovenrand loopt vloeiend op naar achter en naar voren; langs het achterdek een verhoogde verschansing."""
    if X < XM:
        return 4.45 + .58 * ((XM-X)/13.5)**2 + .34*smooth01(-3.05, -3.45, X)
    return 4.45 + .41 * ((X-XM)/8.45)**2 + .16*smooth01(2.6, 3, X)

def col_top(u):
    zt = 5.0
    for _ in range(8):
        Xt = x_aft(zt) + u * (x_fwd(zt) - x_aft(zt))
        zt = sheer(Xt)
    return zt


def hull_z_at(X, y):
    """Laagste z waar de binnenhuid de halve breedte y bereikt (bisectie)."""
    lo, hi = 0.0, ZB
    if half_w(X, hi) < y:
        return None
    for _ in range(40):
        mid = (lo + hi) / 2
        if half_w(X, mid) < y:
            lo = mid
        else:
            hi = mid
    return hi


ROWS = sorted(set([0.0, 0.05, 0.13, 0.25, 0.35, Z_RUIM]
                  + [round(Z_RUIM + (Z_TUSSEN - 0.1 - Z_RUIM) * k / 7, 4) for k in range(1, 8)] + [Z_TUSSEN]
                  + [round(Z_TUSSEN + (Z_OPPER - 0.1 - Z_TUSSEN) * k / 6, 4) for k in range(1, 7)] + [Z_OPPER]
                  + [round(Z_OPPER + (Z_VAST - Z_OPPER) * k / 5, 4) for k in range(1, 6)]))


# ------------------------------------------------------------------ romp
def build_hull():
    NU = 84
    verts, uvs, idx = [], [], {}
    nrow = len(ROWS) + 3
    for i in range(NU + 1):
        u = i / NU
        zt = col_top(u)
        zs = ROWS + [Z_VAST + (zt - Z_VAST) * k / 3 for k in range(1, 4)]
        girth = 0.0
        prev = None
        for j, z in enumerate(zs):
            X = x_aft(z) + u * (x_fwd(z) - x_aft(z))
            y = B * f_sec(z) * g_long(u, z)
            if prev is not None:
                girth += (Vector((X, y, z)) - prev).length
            prev = Vector((X, y, z))
            idx[i, j] = len(verts)
            verts.append((X, y, z))
            uvs.append((X / 4.0, girth / 2.0))
    faces, mis = [], []
    for i in range(NU):
        for j in range(nrow - 1):
            faces.append((idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]))
            z0 = verts[idx[i, j]][2]
            mis.append(0 if z0 >= Z_OPPER - 1e-6 else (1 if z0 >= Z_TUSSEN - 1e-6 else 2))
    mb = MB()
    mb.add(verts, faces, mis, True, uvs=uvs)
    ob = mb.build('Romp_Huid', ['Hout_Romp', 'Hout_Romp_Tussendek', 'Hout_Romp_Ruim',
                                'Hout_Romp_Buiten', 'Hout_Romp_Buiten', 'Hout_Romp_Buiten'],
                  C_ROMP, recalc=False, uv='vertex')
    mod = ob.modifiers.new('Dikte', 'SOLIDIFY')
    mod.thickness = 0.12
    mod.offset = -1
    mod.use_even_offset = True
    mod.material_offset = 3
    mod.material_offset_rim = 3
    return ob


def profile_path():
    """Buitenlijn op de hartlijn: achtersteven (boven naar beneden), kiel, voorsteven (beneden naar boven)."""
    pts = []
    zt0 = col_top(0.0)
    for k in range(16):
        z = zt0 * (1 - k / 15)
        pts.append(Vector((x_aft(z), z)))
    xa, xb = x_aft(0), x_fwd(0)
    for k in range(1, 24):
        pts.append(Vector((xa + (xb - xa) * k / 24, 0.0)))
    zt1 = col_top(1.0) + .04
    for k in range(22):
        z = zt1 * (k / 21) ** 1.7
        pts.append(Vector((x_fwd(z), z)))
    return pts


def build_keel():
    pts = profile_path()
    pairs = []
    n = len(pts)
    for i, p in enumerate(pts):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, n - 1)]
        t = (b - a).normalized()
        N = Vector((t.y, -t.x))
        dep = .30 if abs(p.y) < .01 else .22
        if p.x > 6.29:
            dep += .24*(1-smooth01(2, 3.85, p.y))
            dep += .24*(1-smooth01(.18, .99, p.y))
            if p.y < .01:
                dep = .30
        o = p + N * dep
        if p.x > 6.29:
            # Laat de buitenlijn vloeiend uit de kiel omhoog lopen.
            o.y = max(o.y, -.30 + .16*max(0.,o.x-6.28)**2)
        q = p - N * 0.03
        pairs.append(((o.x, o.y), (q.x, q.y)))
    mb = MB()
    mb.ribbon(pairs, -0.06, 0.18, 0)
    mb.build('Romp_Kiel_en_Stevens', ['Hout_Kiel'], C_ROMP)

    # De buitenste stevenlaag vult de scheg onder de ronding van de boeg.
    mb = MB()
    mb.ribbon([((5.68,-.30),(5.68,-.08)),((6.28,-.295),(6.28,.04)),
               ((6.92,-.27),(6.92,.17)),((7.41,-.16),(7.41,.4)),
               ((7.73,.02),(7.73,.78)),((7.98,.37),(7.98,1.14)),
               ((8.19,.88),(8.19,1.52))],-.057,.18,0)
    mb.build('Romp_Scheg', ['Hout_Kiel'], C_ROMP)

    # wrangen boven de kiel: lichte blokjes met donkere tussenruimtes (zoals op het museummodel)
    mb = MB()
    xa, xb = -7.35, 5.86
    X = xa
    while X < xb:
        mb.box(X, X + 0.2, -0.03, 0.2, 0.005, .235, 0)
        X += 0.32
    mb.box(xa, xb, 0.18, 0.24, 0.005, .235, 1)
    mb.build('Romp_Spanten', ['Hout_Kiel', 'Donker'], C_ROMP)

    # Geprofileerde knie met een smalle oplegging voor de leeuw.
    pts = [(8.98, 2.2), (9.44, 2.8), (9.70, 3.21), (10.08, 3.55),
           (10.42, 3.95), (10.55, 4.35)]
    mb = MB()
    mb.ribbon([((x, z), (x_fwd(z)+.05, z)) for x, z in pts], -.10, .10, 0)
    mb.build('Romp_Galjoen', ['Hout_Kiel'], C_ROMP)

def deck(name, z_top, thick, xa, xb, y_in=0.0, coll=None, mat_name='Hout_Dek', step=0.3, plank=0.3,
         inset=0.03, min_w=0.25):
    xa = max(xa, x_aft(z_top) + 0.01)
    xb = min(xb, x_fwd(z_top) - 0.01)
    Xs_all = [xa + (xb - xa) * i / 500 for i in range(501)]
    ok = [X for X in Xs_all if half_w(X, z_top) - inset > y_in + min_w]
    if not ok:
        return None
    xa, xb = ok[0], ok[-1]
    n = max(2, int(math.ceil((xb - xa) / step)))
    Xs = [xa + (xb - xa) * i / n for i in range(n + 1)]
    W = [max(half_w(X, z_top) - inset, y_in + 0.02) for X in Xs]
    K = max(1, int(round((max(W) - y_in) / plank)))
    verts = []
    for i, X in enumerate(Xs):
        for k in range(K + 1):
            verts.append((X, y_in + (W[i] - y_in) * k / K, z_top))
    faces = []
    for i in range(n):
        for k in range(K):
            a = i * (K + 1) + k
            faces.append((a, a + K + 1, a + K + 2, a + 1))
    mb = MB()
    mb.add(verts, faces, 0, False)
    ob = mb.build(name, [mat_name], coll or C_ROMP, recalc=False, uv='box')
    mod = ob.modifiers.new('Dikte', 'SOLIDIFY')
    mod.thickness = thick
    mod.offset = -1
    return ob


def beams(mb, z_under, xa, xb, spacing=.94, size=.145, mi=0):
    xa = max(xa, x_aft(z_under) + 0.25)
    xb = min(xb, x_fwd(z_under) - 0.25)
    X = xa + 0.1
    while X < xb:
        w = half_w(X, z_under - size) - 0.02
        if w > 0.3:
            mb.box(X - size / 2, X + size / 2, 0.0, w, z_under - size, z_under, mi)
        X += spacing


build_hull()
build_keel()
deck('Dek_Ruim_Vloer', Z_RUIM, 0.05, -20, 20, mat_name='Hout_Dek_Ruim')
deck('Dek_Tussendek', Z_TUSSEN, 0.10, -20, 20, mat_name='Hout_Dek_Tussendek')
deck('Dek_Opperdek', Z_OPPER, 0.10, -20, 20)
deck('Dek_Achterdek', Z_ACHTER, 0.10, -20, X_ACHTERDEK_EIND)
deck('Dek_Bak', Z_BAK, 0.10, X_BAK_BEGIN, 20)
mb = MB()
beams(mb, Z_TUSSEN - 0.10, -20, 20)
beams(mb, Z_OPPER - 0.10, -20, 20)
beams(mb, Z_ACHTER - 0.10, -20, X_ACHTERDEK_EIND)
beams(mb, Z_BAK - 0.10, X_BAK_BEGIN, 20)
mb.build('Dekbalken', ['Hout_Balk'], C_ROMP)


# ------------------------------------------------------------------ interieur
# Kajuit, paneeldeur, opstanden en open vakken naar de zaagsnede.
mb = MB()
z0, z1 = Z_OPPER, Z_ACHTER-.1
for X in (-10.23, -8.24, -4.74, X_ACHTERDEK_EIND):
    mb.box(X-.04, X+.04, .01, half_w(X,z0)-.02, z0, z1)
for xa, xb, y in ((-10.23,-8.24,.62), (-8.24,-4.74,1.42), (-4.74,-3.2,2.25)):
    mb.box(xa, xb, y, y+.05, z0, z1)
    mb.box(xa, xb, y-.035, y, z0, z0+.06, 1)
mb.box(-10.23, -8.36, .03, .62, z0, z1, 0)
# Lichte afgeschuinde oplegging boven de kajuitdeur.
mb.box(-8.24,-4.74,1.24,1.43,z1-.64,z1,0)
mb.box(-10.22, -8.34, .01, .6, z1-.18, z1, 0)
mb.box(-11.25, -10.92, .01, .62, z0, z0+.52)
mb.box(-11.44, -10.88, .01, .62, z0+.52, z0+.58, 1)
for i in range(6):
    x = -7.18+i*.084
    mb.box(x, x+.08, 1.36, 1.42, z0, z0+1.31, 1)
for z in (z0+.08, z0+1.15):
    mb.box(-7.2, -6.66, 1.33, 1.36, z, z+.068, 1)
mb.cyl((-6.74,1.30,z0+.74), (-6.74,1.36,z0+.74), .024, mi=2)
for X in (X_BAK_BEGIN, 5.57, 6.94, 8.44):
    w = min(2.6, half_w(X, Z_OPPER + .05)-.03)
    mb.box(X-.045, X+.045, .0, w, Z_OPPER, Z_BAK-.1)
mb.box(6.52,6.94,0,.68,Z_OPPER,Z_BAK-.1)
mb.box(3.35, X_BAK_BEGIN, 1.83, 2.82, Z_BAK-.1, Z_BAK)
mb.box(3.83, X_BAK_BEGIN, 1.62, 1.83, Z_OPPER, Z_BAK-.1)
mb.box(3.73, X_BAK_BEGIN, .02, 2.22, Z_BAK-.1, Z_BAK)
mb.build('Kajuit_en_Schotten', ['Hout_Wand', 'Hout_Deur', 'IJzer'], C_INT)

# Achtersteven met brede roerkoning, gefreesde bies, lichte las en kroonlijst.
mb = MB()
for za,zb,mi in ((.01,3.54,0),(3.56,4.35,2),(4.35,5.02,1),(5.02,5.44,0)):
    mb.ribbon([((x_aft(z)-.20,z), (x_aft(z)+.21,z)) for z in (za,zb)], -.085,.38,mi)
    for dx in (-.17,.165):
        mb.beam((x_aft(za)+dx,-.09,za), (x_aft(zb)+dx,-.09,zb),.018,.021,2)
mb.ribbon([((-11.08,2.94),(-10.82,2.94)),((-11.55,3.61),(-11.06,3.61)),
           ((-12.14,5.23),(-11.97,5.23))],-.03,.27,0)
mb.ribbon([((-12.27,5.51),(-12.26,5.39)),((-11.35,5.25),(-11.35,5.19)),
           ((-9.78,5.13),(-9.78,5.07))],0,.37,0)
mb.beam((-9.99,-.094,.04),(-11.04,-.094,3.54),.051,.033,2)
mb.ribbon([((-10.53,.0),(-9.94,0)),((-10.96,1.52),(-10.37,1.52)),
           ((-11.49,3.53),(-10.91,3.53))], -.04,.28,0)
mb.box(-10.15,-7.35,-.015,.29,0,.26,0)
mb.ribbon([((-10.34,.22),(-8.90,.22)),((-10.54,.66),(-9.02,.66)),
           ((-10.69,1.26),(-9.84,1.26)),((-11.08,1.68),(-10.12,1.68))],-.01,.34,0)
mb.build('Achtersteven_Snijwerk', ['Hout_Kiel','Hout_Wand','Hout_Deur'], C_ROMP)

# slaapplatforms in het tussendek: twee lagen langs de wand
Z_LAAG1 = Z_TUSSEN + .018
Z_LAAG2 = Z_TUSSEN + .45
Y_LAAG1, Y_LAAG2 = .65, 1.94
deck('Tussendek_Platform_Onder', Z_LAAG1, 0.06, -8.9, 9.0, y_in=Y_LAAG1, coll=C_INT, mat_name='Hout_Dek_Tussendek')
deck('Tussendek_Platform_Boven', Z_LAAG2, 0.06, -8.9, 9.0, y_in=Y_LAAG2, coll=C_INT, mat_name='Hout_Dek_Tussendek')
POST_DX = 1.15
BAYS = []
X = -8.6
while X < 9.0:
    BAYS.append(X)
    X += POST_DX
mb = MB()
for X in BAYS:
    # Draagstijlen tussen de voorste rij en de mensen dichter bij de scheepswand.
    if half_w(X, Z_LAAG1) > 1.96:
        mb.box(X - 0.035, X + 0.035, 1.85, 1.92, Z_TUSSEN, Z_OPPER - 0.24, 0)
for X in (-8.88, -3.76, -.58, 2.08, 2.77, 6.94):
    if half_w(X, Z_TUSSEN) > 0.4:
        mb.box(X - 0.06, X + 0.06, 0.06, 0.18, Z_TUSSEN, Z_OPPER - 0.24, 0)
for X in (-8.87, -7.43, -3.76, -.58, 2.08, 2.77):
    mb.box(X - 0.07, X + 0.07, 0.06, 0.2, Z_RUIM, Z_TUSSEN - 0.24, 0)
mb.build('Staanders', ['Hout_Balk'], C_INT)

# tralies en zijschot onder het grote luik
TX0, TX1, TY = -.43, 1.50, .49
mat_wood('Hout_Licht', (.96, .76, .47))
mat('Klinknagel', (.77, .55, .30), .36, .44)
mb = MB()
txe = TX1 - .16
tz0, tz1 = Z_TUSSEN + .063, Z_OPPER - .10
mb.box(TX0 - .035, txe + .04, TY - .048, TY + .048, Z_TUSSEN, tz0, 0)
mb.beam((txe, TY, tz0 - .032), (TX1, .014, tz0 - .032), .063, .064, 0, side=(1, 0, 0))
for z in (tz0, tz1 - .054):
    mb.box(TX0 - .035, txe + .04, TY - .06, TY + .06, z, z + .054, 0)
    mb.beam((txe, TY, z + .027), (TX1, .014, z + .027), .083, .054, 0, side=(1, 0, 0))
mb.beam((txe, TY, (tz0 + tz1)/2), (TX1, .014, (tz0 + tz1)/2),
        .050, tz1 - tz0 - .10, 1, side=(1, 0, 0))
for i in range(12):
    x = TX0 + (txe - TX0) * i/11
    mb.box(x - .037, x + .037, TY - .034, TY + .034, tz0 + .054, tz1 - .054, 1)
    for z in (tz0 + .027, tz1 - .027):
        mb.cyl((x, TY - .06, z), (x, TY - .071, z), .014, seg=6, mi=2)
mb.build('Tussendek_Tralies', ['Hout_Balk', 'Hout_Licht', 'Klinknagel'], C_INT)


# Ladders met platte treden, twee boven elkaar naast de kajuitdeur.
def ladder(mb, x0, x1, y0, y1, z0, z1, n):
    for y in (y0, y1):
        mb.beam((x0, y, z0), (x1, y, z1), .048, .087)
    for k in range(1, n):
        t = k/n
        x, z = x0 + t*(x1-x0), z0 + t*(z1-z0)
        mb.box(x - .058, x + .058, y0 + .023, y1 - .023, z - .020, z + .020, 1)


mb = MB()
ladder(mb, -6.02, -7.08, .045, .78, Z_TUSSEN, Z_OPPER - .04, 7)
ladder(mb, -6.02, -7.08, .045, .78, Z_OPPER, Z_ACHTER - .04, 9)
ladder(mb, 2.66, 3.38, 1.93, 2.55, Z_OPPER, Z_BAK - .04, 7)
mb.build('Trappen', ['Hout_Licht', 'Hout_Dek'], C_INT)


# Gekruiste latjes, met een donkere bodem onder de vierkante mazen.
def rooster(mb, xa, xb, ya, yb, z, nx, ny):
    b = .037
    mb.box(xa, xb, ya, yb, z + .001, z + .004, 2)
    for y in (ya, yb-b):
        mb.box(xa, xb, y, y+b, z, z+.040, 0)
    for x in (xa, xb-b):
        mb.box(x, x+b, ya+b, yb-b, z, z+.040, 0)
    for k in range(1, nx):
        x = xa+b + (xb-xa-2*b)*k/nx
        mb.box(x-.015, x+.015, ya+b, yb-b, z+.006, z+.037, 1)
    for k in range(1, ny):
        y = ya+b + (yb-ya-2*b)*k/ny
        mb.box(xa+b, xb-b, y-.015, y+.015, z+.007, z+.035, 1)


mb = MB()
rooster(mb, TX0, TX1, .012, .87, Z_OPPER, 22, 9)
rooster(mb, 3.36, 4.38, .016, .60, Z_OPPER, 14, 7)
for z in (Z_TUSSEN, Z_OPPER, Z_ACHTER):
    rooster(mb, -7.08, -6.02, .014, .77, z, 13, 9)
mb.build('Luik_Rooster', ['Hout_Dek', 'Hout_Balk', 'Donker'], C_INT)


# Twee korte kettingen bij de voet van de grote mast. De ovale schakels
# liggen om en om plat en op hun kant, samen in één ijzeren mesh.
mb = MB()
for x0, y0, x1, y1 in ((-2.20, 1.07, -1.65, .49), (-1.65, .49, -1.28, 1.69)):
    n = round(math.hypot(x1-x0, y1-y0)/.067)
    for i in range(n + 1):
        t = i/n
        x = x0 + (x1-x0)*t + .055*math.sin(math.pi*t)
        y = y0 + (y1-y0)*t
        a = math.atan2(y1-y0, x1-x0 + .055*math.pi*math.cos(math.pi*t))
        start = len(mb.v)
        mb.torus((0, 0, 0), (0, 0, 1), .026, .0078, segR=10, segr=5)
        mb.xform(start, Matrix.Translation((x, y, Z_OPPER + (.034 if i%2 else .018))) @
                 Matrix.Rotation(a, 4, 'Z') @ Matrix.Rotation((84 if i%2 else 11)*D2R, 4, 'X') @
                 Matrix.Diagonal((1.66, 1, 1, 1)))
for x, y in ((-2.20, 1.07), (-1.65, .49), (-1.28, 1.69)):
    mb.box(x-.067, x+.067, y-.054, y+.054, Z_OPPER, Z_OPPER+.022, 1)
    mb.cyl((x, y, Z_OPPER+.022), (x, y, Z_OPPER+.071), .017, seg=8)
    mb.cyl((x, y, Z_OPPER+.071), (x, y, Z_OPPER+.081), .035, seg=8)
mb.build('Opperdek_Kettingen', ['IJzer', 'Klinknagel'], C_INT, uv=None)

# Kleine poorten in de opstaande boord en drie verdiepte geschutpoorten.
mb = MB()
PORTS = (-2.13, .15, 2.36)
for X, z, r in ([(x, 3.66, .176) for x in PORTS] +
                [(x, 4.23, .081) for x in (-2.16,-1.15,.16,1.36,1.88,3.08)]):
    w = half_w(X, z)-.055
    mb.box(X-r, X+r, w-.04, w+.04, z-r, z+r)
    for sgn in (-1, 1):
        a, b = X+sgn*r, z+sgn*r
        mb.box(a-.018, a+.018, w-.085, w, z-r, z+r, 1)
        mb.box(X-r-.018, X+r+.018, w-.085, w, b-.018,b+.018, 1)
    if r < .1:
        mb.box(X-r+.01, X+r-.01, w-.045,w-.042,z,z+r-.01,2)
mb.build('Geschutpoorten', ['Donker','Hout_Deur','Zak_Wit'], C_ROMP)

# ------------------------------------------------------------------ lading in het ruim
def put(me, name, loc, rot=(0, 0, 0), scale=(1, 1, 1), coll=C_LAD):
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = [a * D2R for a in rot]
    ob.scale = scale
    return ob


def cargo_mesh(ob):
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    return me


def barrel_mesh(name):
    # Gedraaid buikprofiel met vijf smalle banden en verdiept kops hout.
    seg = 16
    prof = [(-.385, .169), (-.402, .176), (-.402, .191), (-.387, .205)]
    for x in (-.351, -.186, 0, .186, .351):
        for dx in (-.008, .008):
            t = x + dx
            prof.append((t, .285 - .52 * t*t))
    prof += [(.387, .205), (.402, .191), (.402, .176), (.385, .169)]
    verts, uvs, faces, mis = [], [], [], []
    for i, (x, r) in enumerate(prof):
        for k in range(seg):
            a = math.tau * k / seg
            y, z = r * math.cos(a), r * math.sin(a)
            verts.append((x, y, z))
            uvs.append((.5 + x * .78, .48 + z * 1.66 + .55 * x*x + .38 * y))
            if i:
                j, h = i*seg + k, i*seg + (k+1)%seg
                faces.append((j-seg, h-seg, h, j))
                mis.append(int(i in (5, 7, 9, 11, 13)))
    sm = [True] * len(faces)
    faces.extend((tuple(reversed(range(seg))), tuple(range(len(verts)-seg, len(verts)))))
    mb = MB()
    mb.add(verts, faces, mis+[0, 0], sm+[False, False], uvs=uvs)
    return cargo_mesh(mb.build(name, ['Vat_Eik', 'Hout_Vat_Band'], C_LAD, uv='vertex'))


def sack_mesh(name):
    # Gekreukte rollen wit doek zoals aan de zaagzijde van het museummodel.
    # Drie omgeslagen randen aan de voorkant, platgedrukte onderzijde.
    seg = 18
    prof = [(.15, -.245), (.23, -.248), (.28, -.268), (.34, -.247),
            (.46, -.254), (.51, -.273), (.60, -.248), (.70, -.261),
            (.75, -.285), (.84, -.255), (.94, -.28), (1, -.265),
            (.95, -.20), (1.01, -.075), (1.04, .08), (.95, .235), (.64, .29)]
    verts, faces = [], []
    for i, (r, y) in enumerate(prof):
        for k in range(seg):
            a = math.tau * k / seg
            t = r * (.239 + .015*math.sin(3*a+5*y) + .018*math.cos(5*a+3*r)
                     + .011*math.cos(8*a + 4*y))
            verts.append((t * math.cos(a), y + .021 * math.cos(2*a+r),
                          max(-.204, .89*t*math.sin(a))))
            if i:
                j, h = i*seg + k, i*seg + (k+1)%seg
                faces.append((j-seg, j, h, h-seg))
    faces.extend((tuple(range(seg)), tuple(reversed(range(len(verts)-seg, len(verts))))))
    mb = MB()
    mb.add(verts, faces, smooth=True)
    return cargo_mesh(mb.build(name, ['Zak_Wit'], C_LAD, uv=None))


mat_wood('Vat_Eik', (.619, .353, .212), .36)
ME_VAT = barrel_mesh('Vat')
ME_ZAK = sack_mesh('Zak_Rol')
n_vat, n_zak = [0], [0]
cargo_rng = random.Random(1778)


def vat(x, y, z, length=.80, radius=.285, tilt=0):
    n_vat[0] += 1
    put(ME_VAT, 'Vat_%03d' % n_vat[0], (x, y, z),
        (cargo_rng.uniform(-175, 175), tilt, cargo_rng.uniform(-2, 2)),
        (length/.804, radius/.285, radius/.285))


def rij(x0, x1, aantal, z, r=.285, y=.335):
    step = (x1-x0)/aantal
    for i in range(aantal):
        vat(x0 + (i+.5)*step, y, z, step-.004, r, cargo_rng.uniform(-2.2, 2.2))


def zak(x, z, w, h, tilt=0, y=.34, d=.57):
    n_zak[0] += 1
    put(ME_ZAK, 'Zak_%02d' % n_zak[0], (x, y, z),
        (cargo_rng.uniform(-7, 7), tilt, cargo_rng.uniform(-6, 6)), (w/.48, d/.57, h/.42))


# Voorste vakken tussen staanders en mastvoeten. De buitenste vaten
# volgen de kromming van de romp. De witte rollen vullen open plekken.
Z_V1, Z_V2 = Z_RUIM+.285, Z_RUIM+.855
vat(-9.24, .26, 1.13, .52, .181, 35)
vat(-8.51, .33, .92, .91, .231, 74)
vat(-7.88, .33, .83, .67, .27)
vat(-7.85, .33, 1.30, .65, .20)
for a, b, count in ((-6.95, -3.86, 4), (-3.68, -2.83, 1), (-2.09, -.72, 2),
                    (-.46, 1.99, 3), (2.18, 2.66, 1), (2.87, 5.86, 4)):
    rij(a, b, count, Z_V1)
for a, b, count in ((-7.35, -4.25, 4), (-3.68, -2.84, 1), (-1.57, -.72, 1),
                    (-.46, 1.58, 3), (2.87, 5.86, 4)):
    rij(a, b, count, Z_V2, .266)
vat(6.65, .33, .676, .67, .26, -8)
vat(6.66, .33, 1.19, .68, .234, -7)
vat(7.36, .30, .98, .75, .257, -32)
for spec in ((-9.36, 1.455, .68, .31, 16), (-7.16, .60, .40, .53, 12),
             (-4.03, 1.118, .423, .523, -22), (-3.49, 1.514, .391, .266, -15),
             (-3.07, 1.491, .437, .249, 15), (-1.85, 1.139, .581, .564, -12),
             (.507, 1.523, 1.85, .246, 0), (1.81, 1.02, .404, .358, 17),
             (1.80, 1.406, .421, .393, -16), (2.425, 1.11, .428, .491, -17),
             (3.219, 1.502, .482, .238, 9), (4.39, 1.499, .512, .246, 15),
             (5.66, 1.508, .363, .256, -8), (7.82, 1.375, .365, .356, -24)):
    zak(*spec)

# Dezelfde gedeelde meshes naar binnen toe, tot aan de opkomende kim.
for y in (.924, 1.51, 2.096):
    for i in range(-10, 9):
        x = i*.81 + .18
        floor = [hull_z_at(x+dx, y+.184) for dx in (-.37, .37)]
        if None in floor:
            continue
        bottom = max(Z_RUIM, *floor)
        for z in (bottom+.285, bottom+.855):
            if z+.285 <= Z_TUSSEN-.104:
                vat(x, y, z)

# ------------------------------------------------------------------ masten en boegspriet
def mast(name, X, z0, z1, r0, r1, collars=(), bands=()):
    mb = MB()
    mb.cyl((X, 0, z0), (X, 0, z1), r0, r1, seg=16, mi=0)
    mb.sphere((X, 0, z1), r1, seg=16, rings=6, scale=(1, 1, 0.45), mi=0)
    for (za, zb_, rr) in collars:
        mb.cyl((X, 0, za), (X, 0, zb_), rr, seg=20, mi=2)
        mb.cyl((X,0,za-.025), (X,0,za), rr-.06, rr, seg=20, mi=0)
    for zz in bands:
        rr = r0 + (r1 - r0) * (zz - z0) / (z1 - z0) + 0.015
        mb.cyl((X, 0, zz), (X, 0, zz + 0.07), rr, seg=16, mi=1)
    ob = mb.build(name, ['Hout_Mast', 'IJzer', 'Hout_Wand'], C_TUIG, uv='box')
    uv = ob.data.uv_layers.active.data
    for loop in ob.data.loops:
        p = ob.data.vertices[loop.vertex_index].co
        uv[loop.index].uv = p.z/3.3, (p.x+p.y)/1.9
    return ob


for name, x, dek in (('Mast_Grootmast', -2.42, Z_OPPER), ('Mast_Fokkemast', 6.14, Z_BAK)):
    spar = mast(name, x, .14, 6.48, .222, .207,
         collars=[(z-.057, z+.013, .316) for z in sorted({Z_TUSSEN, Z_OPPER, dek})])
    if name == 'Mast_Fokkemast':
        for v in spar.data.vertices:
            v.co.x += .014*(v.co.z-2.8)
mast('Mast_Snauwmast', -3.0, Z_TUSSEN, 5.74, .096, .087)

mb = MB()
p0, p1 = Vector((7.1, 0, 3.04)), Vector((12.23, 0, 7.23))
mb.cyl(p0, p1, .19, .151, seg=24)
mb.sphere(p1, .151, seg=16, rings=6)
spriet = mb.build('Boegspriet', ['Hout_Mast'], C_TUIG)
for loop in spriet.data.loops:
    p = spriet.data.vertices[loop.vertex_index].co
    spriet.data.uv_layers.active.data[loop.index].uv = (p.x+p.z)/5, (p.x-p.z+p.y)/2

# vlaggenstok en Nederlandse vlag op de achtersteven
ZT_ACHTER = col_top(0.0)
mb = MB()
s0 = Vector((-11.51, 0, ZT_ACHTER - 0.35))
s1 = s0 + Vector((-.29, 0, 2.08))
mb.cyl(s0, s1, 0.045, 0.035, seg=8)
mb.sphere(s1 + Vector((0, 0, 0.05)), 0.07, seg=8, rings=5, mi=1)
mb.build('Vlaggenstok', ['Hout_Mast', 'Leeuw_Goud'], C_TUIG)

mb = MB()
FW, FH, NXF, NZF = 1.16, .773, 12, 6
verts, faces, mis = [], [], []
ztop_flag = s1.z - 0.09
for i in range(NXF + 1):
    d = FW * i / NXF
    for j in range(NZF + 1):
        h = FH * j / NZF
        zz = ztop_flag - FH + h
        sx = s0.x + (s1.x - s0.x) * (zz - s0.z) / (s1.z - s0.z)
        yy = 0.09 * math.sin(2 * math.pi * d / 0.95) * (d / FW) ** 0.8
        verts.append((sx - d, yy, zz - 0.06 * (d / FW) ** 2))
for i in range(NXF):
    for j in range(NZF):
        a = i * (NZF + 1) + j
        faces.append((a, a + 1, a + NZF + 2, a + NZF + 1))
        mis.append(2 if j < 2 else (1 if j < 4 else 0))
mb.add(verts, faces, mis, True)
mb.build('Vlag_Nederland', ['Vlag_Rood', 'Vlag_Wit', 'Vlag_Blauw'], C_TUIG, recalc=False, uv=None)

# ------------------------------------------------------------------ boegbeeld
def bouw_boegleeuw():
    """Geverfde, steigerende leeuw op de knie onder de boegspriet."""
    mb = MB()

    # U en V zijn punten op de museumfoto, diepte is t.o.v. de kiel.
    # Ook de stralen van de dwarsdoorsneden zijn in pixels opgegeven.
    def punt(u, v, diepte):
        return Vector(((u - 1000) / 75, diepte / 75, (597 - v) / 75))

    def ovaal(u, v, d, breedte, hoogte, diepte, mi=0, hoek=0):
        mb.sphere(punt(u, v, d), 1 / 75, seg=10, rings=6, mi=mi,
                  scale=(breedte, diepte, hoogte), rot=Matrix.Rotation(hoek * D2R, 3, 'Y'))

    def baan(knopen, mi=0, seg=10):
        pad = [punt(*k[:3]) for k in knopen]
        ringen = []
        for i, p in enumerate(pad):
            richting = pad[min(i + 1, len(pad) - 1)] - pad[max(i - 1, 0)]
            ringen.append((p, richting, knopen[i][3] / 75, knopen[i][-1] / 75))
        mb.loft(ringen, seg=seg, mi=mi)

    # Heup, lendenen, ribbenkast, schouders en hals.
    baan([(1744, 305, 0, 7, 9), (1748, 297, 0, 15, 17), (1753, 288, 0, 19, 20),
          (1757, 280, 0, 17, 19), (1760, 271, 0, 18, 22), (1762, 261, 0, 21, 26),
          (1766, 250, 0, 22, 25), (1771, 240, 0, 18, 20), (1775, 226, 0, 13, 14)], seg=16)
    # De staart krult langs de rug tegen de knie.
    baan([(1747, 296, 0, 4), (1735, 290, 0, 4), (1728, 281, 0, 3.4),
          (1727, 268, 0, 3), (1732, 255, 0, 3), (1739, 244, 0, 3),
          (1741, 237, 0, 5), (1746, 230, 0, 3), (1747, 226, 0, .6)])

    for zijde in (-1, 1):
        s = zijde
        # Gespannen achterpoten schrijlings om de boeg, hiel en gebogen voet.
        baan([(1756, 286, 12*s, 9, 10), (1754, 295, 15*s, 12, 14),
              (1748, 306, 16*s, 12, 15), (1746, 314, 16*s, 10, 13),
              (1748, 321, 16*s, 8, 9), (1745, 327, 15*s, 7, 7),
              (1735, 333, 13*s, 5, 5), (1729, 340, 11*s, 5, 6),
              (1728, 345, 10*s, 5, 5)])
        ovaal(1733, 347, 10*s, 9, 5, 6, hoek=11)
        for teen in (-1, 0, 1):
            ovaal(1739, 349, 10*s + teen*3.4, 4, 3.5, 2.5, hoek=16)

        # Het verste voorbeen komt iets hoger uit bij de borst.
        h = -11 if s > 0 else 0
        baan([(1771, 242, 13*s, 11, 10), (1776, 249, 17*s, 11, 12),
              (1777, 257 + .4*h, 18*s, 9, 9), (1780, 262 + .55*h, 18*s, 8, 8),
              (1788, 264 + .7*h, 17*s, 8, 8), (1799, 264 + h, 14*s, 6, 7),
              (1803, 265 + h, 13*s, 6, 6)])
        ovaal(1804, 265 + h, 13*s, 8, 8, 8, hoek=10)
        for teen in (-1, 0, 1):
            ovaal(1807, 268 + h, 13*s + teen*4, 4.5, 5, 3, hoek=-15)

    # Vergulde kraag, schedel en snuit. De kruin raakt de boegspriet.
    ovaal(1770, 217, 0, 18, 30, 20, 1, 28)
    ovaal(1781, 207, 0, 15, 16, 16, 1, 12)
    ovaal(1789, 211, 0, 12, 9, 11, 1, -8)
    ovaal(1792, 223, 0, 10, 6, 9, 1, 4)
    ovaal(1797, 219, 0, 7, 1.8, 8, 2)
    ovaal(1801, 210, 0, 3.1, 2.8, 5, 2)
    for s in (-1, 1):
        ovaal(1774, 201, 13*s, 5, 7, 4, 1, -20)
        ovaal(1797, 215, 5*s, 7, 5, 6, 1)
        ovaal(1790, 207, 12*s, 1.9, 1.5, 1.6, 2)
        ovaal(1787, 204, 12*s, 6, 2, 3, 1, 13)
        # Gesneden lokken in reliëf met een golvende, spitse uitloop.
        for i in range(5):
            u, v = 1764 + 5*i, 200 + 3*i
            d = (10, 15, 17, 16, 12)[i] * s
            baan([(u, v, d, 2), (u - 5, v + 6, d, 4), (u - 6, v + 12, d, 4.6),
                  (u - 5, v + 18, d, 4.5), (u - 9, v + 26, d, 4),
                  (u - 15, v + 30, .95*d, 3), (u - 15, v + 35, .9*d, .5)], 1, 8)
        baan([(1785, 217, 10*s, 4), (1784, 224, 13*s, 6), (1780, 229, 15*s, 5),
              (1776, 233, 16*s, 4), (1778, 239, 15*s, 3), (1783, 241, 12*s, .5)], 1, 8)
        baan([(1786, 225, 6*s, 4), (1784, 233, 8*s, 6), (1790, 239, 7*s, 5),
              (1794, 244, 6*s, 3), (1794, 249, 6*s, .6)], 1, 8)
    return mb.build('Boegbeeld_Leeuw', ['Leeuw_Rood', 'Leeuw_Goud', 'Donker'], C_UIT, uv=None)


leeuw = bouw_boegleeuw()

# ------------------------------------------------------------------ uitrusting aan dek
mb = MB()


def railing(mb, xa, xb, z_deck, above, step=0.55, inward=0.07):
    """Reling op het dek langs de verschansing; de bovenregel volgt de zeeg (above = hoogte boven de romprand)."""
    pts = []
    X = xa
    while X <= xb + 1e-6:
        zt = sheer(X)
        w = half_w(X, zt - 0.05) - inward
        if w > 0.4:
            pts.append((Vector((X, w, z_deck)), zt + above))
        X += step
    for p, ztop in pts:
        mb.cyl(p, Vector((p.x, p.y, ztop)), 0.03, seg=6, smooth=False)
    for (a, za), (b, zb_) in zip(pts, pts[1:]):
        mb.beam((a.x, a.y, za), (b.x, b.y, zb_), 0.08, 0.06, side=(0, 1, 0))
    return pts


railing(mb, x_aft(Z_ACHTER) + 0.35, X_ACHTERDEK_EIND - 0.1, Z_ACHTER, .055, step=1.16)
# Opstaande beschutting naast de snauwmast. Langs de kuil staat een open reling.
mb.ribbon([((-4.18, Z_ACHTER),(-3.29,Z_ACHTER)),((-4.18,5.15),(-3.29,5.15)),
           ((-3.90,5.45),(-3.29,5.64))], .87,.96)
railing(mb, 2.93, 9.75, Z_BAK, .315, step=1.08)
pts = []
for k in range(6):
    x = -3.17 + 1.25*k
    z = sheer(x)
    w = half_w(x,z-.03)
    mb.cyl((x,w,z-.03),(x,w,z+.37),.023,seg=6)
    pts.append((x,w,z+.37))
for a,b in zip(pts,pts[1:]):
    mb.beam(a,b,.055,.047)

mb.build('Relingen', ['Hout_Balk'], C_UIT)

# stuurrad met trommel op het achterdek
mb = MB()
n0 = len(mb.v)
hz = 0.62
for xx in (-0.32, 0.32):
    mb.beam((xx, -0.25, 0), (xx, 0, hz + 0.05), 0.07, 0.07, side=(1, 0, 0))
    mb.beam((xx, 0.25, 0), (xx, 0, hz + 0.05), 0.07, 0.07, side=(1, 0, 0))
mb.cyl((-0.36, 0, hz), (0.36, 0, hz), 0.17, seg=14, mi=0)
mb.cyl((0.36, 0, hz), (0.55, 0, hz), 0.04, seg=8, mi=0)
RW = 0.5
pts = []
for k in range(16):
    a = 2 * math.pi * k / 16
    pts.append(Vector((0.5, RW * math.cos(a), hz + RW * math.sin(a))))
for a, b in zip(pts, pts[1:] + pts[:1]):
    mb.cyl(a, b, 0.03, seg=6, smooth=False)
for k in range(8):
    a = 2 * math.pi * k / 8
    d = Vector((0, math.cos(a), math.sin(a)))
    mb.cyl(Vector((0.5, 0, hz)), Vector((0.5, 0, hz)) + d * (RW + 0.14), 0.022, seg=6, smooth=False)
mb.sphere((0.5, 0, hz), 0.07, seg=8, rings=5)
mb.xform(n0, Matrix.Translation((-8.1, .57, Z_ACHTER)) @ Matrix.Rotation(8 * D2R, 4, 'Z'))
mb.build('Stuurrad', ['Hout_Balk'], C_UIT)

# kaapstander in de kuil
mb = MB()
cx, cy = 2.32, .94
mb.cyl((cx, cy, Z_OPPER), (cx, cy, Z_OPPER + 0.08), 0.42, seg=16)
mb.cyl((cx, cy, Z_OPPER + 0.08), (cx, cy, Z_OPPER + 0.7), 0.3, 0.24, seg=12)
mb.cyl((cx, cy, Z_OPPER + 0.7), (cx, cy, Z_OPPER + 0.9), 0.33, seg=16)
for k in range(4):
    a = math.pi * k / 4
    d = Vector((math.cos(a), math.sin(a), 0))
    c = Vector((cx, cy, Z_OPPER + 0.82))
    mb.cyl(c - d * 0.85, c + d * 0.85, 0.03, seg=6, smooth=False)
mb.xform(0, Matrix.Translation((cx, cy, Z_OPPER)) @ Matrix.Diagonal((.647,.68,.89,1)) @
         Matrix.Translation((-cx,-cy,-Z_OPPER)))
mb.build('Kaapstander', ['Hout_Wand'], C_UIT)

# twee kanonnen bij de poorten
mb = MB()
for X in PORTS:
    w = half_w(X, Z_OPPER + 0.75)
    y1 = w - 0.25
    mb.box(X - 0.28, X + 0.28, y1 - 0.75, y1, Z_OPPER + 0.1, Z_OPPER + 0.42, 0)
    for yy in (y1 - 0.65, y1 - 0.1):
        for sx in (-1, 1):
            mb.cyl((X + sx * 0.3, yy, Z_OPPER + 0.1), (X + sx * 0.24, yy, Z_OPPER + 0.1), 0.1, seg=10, mi=0)
    mb.cyl((X, y1 - 1.05, Z_OPPER + 0.65), (X, w + 0.05, Z_OPPER + 0.65), 0.107, 0.09, seg=12, mi=1)
    mb.sphere((X, y1 - 1.05, Z_OPPER + 0.65), 0.1, seg=10, rings=5, mi=1)
mb.build('Kanonnen', ['Hout_Balk', 'IJzer'], C_UIT)


# ------------------------------------------------------------------ figuren
# MPFB 2.0.18, MakeHuman hm08 en game_engine-gewichten (CC0, zie CREDITS.md).
# We bewaren uitsluitend de geklede, vereenvoudigde poses. Alle herhalingen
# delen hun mesh, zowel in Blender als in de browser.


mat('Verf_Omber', (.32, .178, .119), .49)
mat('Verf_Kastanje', (.376, .208, .15), .49)
mat('Verf_Bemanning', (.78, .59, .465), .52)
mat('Linnen', (.922, .879, .80), .69)
mat('Broek_Groen', (.126, .209, .159), .63)
mat('Haar', (.103, .066, .053), .62)
mat('Schoenen', (.152, .09, .059), .59)


def adult(female):
    d = TargetService.get_default_macro_info_dict()
    d.update(age=.49, gender=0. if female else 1., weight=.51, muscle=.46)
    body = HumanService.create_human(macro_detail_dict=d, mask_helpers=True, scale=.1)
    rig = HumanService.add_builtin_rig(body, 'game_engine')
    bpy.context.view_layer.update()
    return body, rig


def point_bone(rig, name, vec):
    bone = rig.pose.bones[name]
    m = bone.matrix.copy()
    q = (bone.tail-bone.head).rotation_difference(Vector(vec).normalized())
    bone.matrix = Matrix.Translation(m.translation) @ q.to_matrix().to_4x4() @ m.to_3x3().to_4x4()
    bpy.context.view_layer.update()


def pose_body(rig, kind):
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    if kind == 'zittend':
        point_bone(rig, 'spine_02', (0, -.195, 1))
        point_bone(rig, 'neck_01', (0, -.46, 1))
    if kind in ('wacht', 'gebogen', 'rust'):
        point_bone(rig, 'head', (.12, -.23, 1))
    for k, s in (('l', 1), ('r', -1)):
        thigh = (.094*s, -.06*s, -1)
        shin = (.032*s, .093*s, -1)
        arm = (.18*s, -.12*s, -1)
        wrist = (-.08*s, -.26-.14*s, -1)
        if kind == 'matroos':
            arm, wrist = (.135*s, .12*s, -1), (-.09*s, -.21-.23*s, -1)
        elif kind == 'wacht':
            arm, wrist = ((.24*s, -.54, -1), (-.46*s, -1, -.21)) if s == 1 else (arm, wrist)
        elif kind == 'rust':
            arm, wrist = (.24*s, .04, -1), (-.58*s, -.7, -.87)
        elif kind == 'zittend':
            thigh, shin = (.49*s, -1, .61), (-.32*s, -.94, -.69)
            arm, wrist = (.16*s, -.63, -1), (-.54*s, -1, -.21)
        elif kind in ('liggend', 'gebogen'):
            thigh, shin = (.024*s, -.03, -1), (.01*s, .04, -1)
            arm, wrist = (.065*s, -.08, -1), (-.046*s, -.12, -1)
            if kind == 'gebogen' and s > 0:
                thigh, shin = (.09, -.38, -1), (-.04, .36, -1)
                arm, wrist = (.21, -.19, -1), (-.94, -.64, -.4)
        for part, direction in (('thigh', thigh), ('calf', shin), ('foot', (.13*s, -1, -.47)),
                                ('upperarm', arm), ('lowerarm', wrist), ('hand', wrist)):
            point_bone(rig, part+'_'+k, direction)


def evaluated_mesh(ob):
    return bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))


def dressed_pose(body, rig, base, kind, female=False, crew=False):
    pose_body(rig, kind)
    me = evaluated_mesh(body)
    assert len(me.vertices) == len(base.vertices) == 13380, 'MPFB hm08 met verborgen hulpgeometrie vereist'
    me.materials.clear()
    skin = 'Verf_Bemanning' if crew else ('Verf_Kastanje' if female else 'Verf_Omber')
    for material in [skin, 'Linnen', 'Broek_Groen', 'Haar', 'Schoenen']:
        me.materials.append(M[material])
    height = max(v.co.z for v in base.vertices)
    # Verf het linnen en de broek in de rusthouding. Het reliëf volgt daarna
    # de geposeerde normaal, ook bij gebogen knieën, schouders en ellebogen.
    amounts = [0.] * len(me.vertices)
    for face, orig in zip(me.polygons, base.polygons):
        x, y, z = orig.center/height
        x = abs(x)
        material = 0
        if z > .952 - max(-.025, min(.038, (y+.023)*.98)):
            material = 3
        elif crew:
            if z < .057:
                material = 4
            elif z < .575 and x < .20:
                material = 2
            elif .55 < z < .856 and x < .27:
                material = 1
        elif (.466 < z < .588 and x < .16) or (female and .635 < z < .806 and x < .102):
            material = 1
        face.material_index = material
        face.use_smooth = True
        if material:
            for i in face.vertices:
                amounts[i] = max(amounts[i], (.0, .013, .020, .009, .012)[material])
    offsets = [v.normal * amounts[v.index] for v in me.vertices]
    for v, delta in zip(me.vertices, offsets):
        v.co += delta
    # Omgeslagen zoom over het bekken. De voorste panden vallen schuin
    # over elkaar. Bij de zittende houding ligt de zoom op de bovenbenen.
    if not crew:
        bm = bmesh.new()
        bm.from_mesh(me)
        prev = []
        for j, (h, width, depth) in enumerate(((.586,.093,.069), (.568,.104,.077),
                                              (.553,.102,.077), (.502,.111,.084), (.453,.114,.080))):
            row = []
            for i in range(24):
                a = math.tau*i/24
                fold = 1+.036*math.cos(7*a+j*.29)
                z = h + .006*math.cos(a+.38)
                y = .006+depth*math.sin(a)*fold
                if kind == 'zittend' and j >= 3:
                    y -= (j-2)*.036
                    z += (j-2)*max(0.,-math.sin(a))*.054
                row.append(bm.verts.new((width*math.cos(a)*fold*height,y*height,z*height)))
            if prev:
                for i in range(24):
                    f = bm.faces.new([prev[i-1],row[i-1],row[i],prev[i]])
                    f.material_index = 1
                    f.smooth = True
            prev = row
        bm.to_mesh(me)
        bm.free()
    me.update()
    tmp = bpy.data.objects.new('Vormstudie', me)
    C_FIG.objects.link(tmp)
    mod = tmp.modifiers.new('Vereenvoudiging', 'DECIMATE')
    reclining = kind in ('liggend', 'gebogen')
    mod.ratio = .086 if reclining else .128
    mod.use_collapse_triangulate = True
    bpy.context.view_layer.update()
    result = evaluated_mesh(tmp)
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.meshes.remove(me)
    result.name = ('Bemanning_' if crew else 'Persoon_') + kind + ('_V' if female else '')
    if reclining:
        result.transform(Matrix.Rotation(-math.pi/2,4,'X'))
    result.transform(Matrix.Scale(1/height, 4))
    bottom = min(v.co.z for v in result.vertices)
    centre = (max(v.co.y for v in result.vertices)+min(v.co.y for v in result.vertices))/2
    result.transform(Matrix.Translation((0, -centre if reclining else 0, -bottom)))
    if reclining:
        # De platte kant van de draperie en het achterhoofd rusten op de brits.
        for v in result.vertices:
            v.co.z = max(0., v.co.z - .019)
    result.update()
    triangles = sum(len(p.vertices)-2 for p in result.polygons)
    print(result.name, triangles, 'driehoeken')
    assert 2000 <= triangles <= 4000
    return result


def make_poses():
    poses = {}
    for female, kinds in ((False, ('staand','zittend','liggend','gebogen','matroos','wacht')),
                          (True, ('staand','rust','zittend','liggend'))):
        body, rig = adult(female)
        base = evaluated_mesh(body)
        for kind in kinds:
            me = dressed_pose(body,rig,base,kind,female,kind in ('matroos','wacht'))
            poses[kind+('_V' if female else '')] = me
        bpy.data.meshes.remove(base)
        mesh, arm = body.data, rig.data
        bpy.data.objects.remove(body, do_unlink=True)
        bpy.data.objects.remove(rig, do_unlink=True)
        bpy.data.meshes.remove(mesh)
        bpy.data.armatures.remove(arm)
    return poses


poses = make_poses()
cnt = {'bemanning': 0, 'opperdek': 0, 'tussendek': 0}
fig_rng = random.Random(1778)


def person(kind, x, y, deck, angle, scale=1):
    crew = kind in ('matroos','wacht')
    group = 'bemanning' if crew else ('opperdek' if deck >= Z_OPPER else 'tussendek')
    cnt[group] += 1
    h = scale*fig_rng.uniform(.969,1.025)
    put(poses[kind], '%s_%02d_%s' % (group.capitalize(),cnt[group],kind),
        (x,y,deck), (0,0,angle), (h,h,h), C_FIG)


def at_pixel(kind, u, y, deck, angle, height=1.):
    person(kind, (u-1000)/75*(1+y/27), y, deck, angle, height)


for u,y,z,a in ((214,.51,Z_ACHTER,77), (677,1.71,Z_ACHTER,65), (717,.28,Z_ACHTER,27),
                (1327,.96,Z_BAK,170), (1376,.42,Z_BAK,-30), (1526,.82,Z_BAK,148),
                (924,.75,Z_OPPER,-34), (1242,1.61,Z_OPPER,-39),
                (359,.35,Z_TUSSEN,38), (562,.28,Z_TUSSEN,57), (741,.44,Z_TUSSEN,22)):
    at_pixel('wacht' if u in (717,924,562,741) else 'matroos', u,y,z,a,.975 if z == Z_TUSSEN else 1.)
for u,y,a,k in ((784,1.16,135,'staand'),(793,1.65,80,'staand'),(794,.59,61,'rust_V'),
                (884,2.52,65,'staand_V'),(921,1.45,-55,'staand_V'),(917,2.16,-64,'rust_V'),
                (952,2.39,-16,'staand'),(977,1.64,38,'staand_V'),(1040,2.4,157,'staand'),
                (1043,1.27,-20,'rust_V'),(1075,2.41,8,'staand_V'),(1126,2.64,37,'staand'),
                (1134,1.46,31,'staand_V'),(1209,.38,68,'staand'),(1266,1.11,14,'rust_V')):
    at_pixel(k,u,y,Z_OPPER,a,.92)
# Op de rand van de luikroosters, met de handen tussen de knieën.
for x,y,a,k in ((-.245,.49,35,'zittend'), (1.34,.44,-46,'zittend'), (3.90,.47,-22,'zittend_V')):
    person(k,x,y,Z_OPPER+.04,a,.978)

# Hoofden naar de open zijde, enkele dwarsliggende en omgekeerde poses.
# De smalle uiteinden van het schip hebben losse korte planken.
for j,(level,yp) in enumerate(((Z_LAAG1,1.16),(Z_LAAG2,2.47))):
    for i in range(44):
        x = -8.48+i*.358
        if min(half_w(x+dx,level) for dx in (-.15,.15)) < yp+.53:
            continue
        if j == 0 and (-7.26 < x < -5.99 or -3.4 < x < -2.07 or -.53 < x < 1.77 or 2.81 < x < 4.53):
            continue
        k = 'liggend_V' if i%4 == 1 else ('gebogen' if i%3 == 0 else 'liggend')
        angle = 0 if i%7 in (3,6) else 180
        person(k,x,yp,level,angle+fig_rng.uniform(-4,4),.96)
for x,y,a in ((-5.10,.35,80),(-2.72,1.08,-86),(.08,1.35,87),(1.24,1.32,-87),
              (3.42,.51,95),(4.52,.38,-84),(5.61,.42,92)):
    person('gebogen',x,y,Z_LAAG1 if y > Y_LAAG1 else Z_TUSSEN,a,.96)

# Lage losse britsen in beide uiteinden van het tussendek.
mb = MB()
for xa, xb, xs in ((-10.25, -8.92, (-9.93, -9.55, -9.20)), (6.99, 7.98, (7.21, 7.55))):
    mb.box(xa,xb,.01,.99,Z_LAAG2-.064,Z_LAAG2,0)
    for x in xs:
        for i,z in enumerate((Z_TUSSEN,Z_LAAG2)):
            if half_w(x,z) > .82:
                person('liggend' if i else 'gebogen',x,.456,z,180 if i else 0,.875)
mb.build('Britsen_Uiteinden',['Hout_Dek_Tussendek'],C_INT)

# ------------------------------------------------------------------ standaard (donker hout)
mb = MB()
mb.box(-9.6, 9.6, -1.0, 2.6, -0.98, -0.78, 0)
mb.box(-9.45, 9.45, -0.88, 2.48, -0.78, -0.72, 0)
for Xc in (-5.2, 5.0):
    tops = []
    for k in range(13):
        y = -0.7 + (0.15 - (-0.7)) * k / 12
        tops.append((y, -0.2))
    y = 0.2
    while y < 2.9:
        z = hull_z_at(Xc - 0.1, y)
        z2 = hull_z_at(Xc + 0.1, y)
        if z is None or z2 is None:
            break
        tops.append((y, min(z, z2) - 0.14))
        y += 0.12
    mb.slab_yz(tops, -0.72, Xc - 0.09, Xc + 0.09, 0)
mb.build('Standaard', ['Standaard_Hout'], C_STAND)

# Ankers in modelcoördinaten, op de snede of op het voorste zichtbare oppervlak.
# Koppel elk punt aan het bijbehorende onderdeel, zodat het meebeweegt.
# De reis en het verzet zijn thema's, geen exacte locaties van gebeurtenissen.
def anker(naam, onderdeel, positie):
    punt = bpy.data.objects.new(naam, None)
    punten.objects.link(punt)
    punt.empty_display_size = 0.075
    punt.parent = bpy.data.objects[onderdeel]
    punt.location = positie  # alle onderstaande onderdelen hebben de oorsprong (0,0,0)


punten = sub('Informatiepunten')
anker('Vlag', 'Vlag_Nederland', (s1.x - FW / 2, -0.10, ztop_flag - FH / 2))
anker('Kajuit', 'Kajuit_en_Schotten', (-7.56, .32, 3.72))
anker('Bovendek', 'Dek_Achterdek', (-3.49, .24, 4.93))
anker('Reis', 'Mast_Grootmast', (-2.42, -.22, 5.86))
anker('AanDek', 'Dek_Opperdek', (1.34, .25, 3.68))
anker('Verzet', 'Tussendek_Platform_Boven', (5.15, .55, Z_LAAG2 - .135))
anker('Tussendek', 'Dek_Tussendek', (-7.47, .44, Z_LAAG2 - .135))
anker('Scheiding', 'Tussendek_Tralies', ((TX0 + TX1) / 2, TY - .09, 2.33))
anker('Ruim', 'Dek_Ruim_Vloer', (4.54, 0.10, 1.17))
anker('Schip', 'Boegspriet', (10.49, -.21, 5.82))

# ------------------------------------------------------------------ licht, camera, render
WORLD_LIGHT = .052
EXPOSURE = -0.75
sc = bpy.context.scene
for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
sc.render.resolution_x = 2000
sc.render.resolution_y = 800
sc.render.resolution_percentage = 100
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
bg_light = nt.nodes.new('ShaderNodeBackground')
bg_cam = nt.nodes.new('ShaderNodeBackground')
lp = nt.nodes.new('ShaderNodeLightPath')
mix = nt.nodes.new('ShaderNodeMixShader')
bg_light.inputs[0].default_value = srgb((0.92, 0.86, 0.78)) + (1.0,)
bg_light.inputs[1].default_value = WORLD_LIGHT
bg_cam.inputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
bg_cam.inputs[1].default_value = 2.0 ** (-EXPOSURE)
nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs[0])
nt.links.new(bg_light.outputs[0], mix.inputs[1])
nt.links.new(bg_cam.outputs[0], mix.inputs[2])
nt.links.new(mix.outputs[0], out.inputs[0])
try:
    sc.view_settings.view_transform = 'Standard'
except TypeError as e:
    print('view transform:', e)
sc.view_settings.exposure = EXPOSURE
for attr, val in (('use_fast_gi', True), ('use_raytracing', True), ('use_shadows', True),
                  ('fast_gi_distance', 1.5), ('shadow_ray_count', 3), ('shadow_step_count', 8)):
    try:
        setattr(sc.eevee, attr, val)
    except Exception as e:
        print('eevee', attr, e)


def area(name, loc, target, size, size_y, energy, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.shape = 'RECTANGLE'
    ld.size, ld.size_y, ld.energy, ld.color = size, size_y, energy, color
    ob = bpy.data.objects.new(name, ld)
    C_LICHT.objects.link(ob)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return ob


# warm museumlicht: twee zachte lampen steil van boven, zodat elk dek schaduw werpt in de laag eronder
# (tussendek en ruim worden achterin donker); een zwak, laag vullicht houdt de figuren leesbaar
area('Licht_Hoofd', (-7.3, -8.7, 18.5), (-0.5, 1.5, 2.5), 2.1, 1.65, 9400, (1.0, .90, .77))
area('Licht_Rechts', (7, -8, 17), (2, 1.5, 2.5), 4, 3, 3700, (1.0, .9, .8))
area('Licht_Vul', (0, -22, 2.6), (0, 1.5, 3), 18, 4, 850, (0.92, 0.94, 1.0))
# smalle, lage strook op tussendekhoogte: de lichte figuren op de platforms blijven leesbaar tegen het donkere hout
area('Licht_Tussendek', (0, -6.5, 2.45), (0, 1.3, 2.35), 18, 0.6, 970, (1.0, 0.89, 0.75))

cam_d = bpy.data.cameras.new('Camera_Foto')
cam = bpy.data.objects.new('Camera_Foto', cam_d)
C_LICHT.objects.link(cam)
W_, DIST, EYE_Z, CX, CZ = 2000/75, 27, 5.44, 0, (597-333.5)/75
cam.location = (CX, -DIST, EYE_Z)
cam.rotation_euler = (math.pi / 2, 0, 0)
cam_d.sensor_fit = 'HORIZONTAL'
cam_d.sensor_width = 36
cam_d.lens = 36 * DIST / W_
cam_d.shift_y = (CZ - EYE_Z) / W_
cam_d.clip_end = 200
sc.camera = cam
sc.render.filepath = '//vigilantie-preview.png'
# Laat de werkversie op de hele snede openen.
if bpy.context.screen:
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.color_type = 'MATERIAL'
            space.region_3d.view_perspective = 'CAMERA'
            space.region_3d.view_camera_zoom = 8.0

nf = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
print('objecten:', len(bpy.data.objects), 'vlakken (zonder modifiers):', nf, 'vaten:', n_vat[0], 'figuren:', cnt)


# ------------------------------------------------------------------ AO bakken, export, preview, opslaan
AO_OBJECTS = ('Romp_Huid', 'Romp_Kiel_en_Stevens', 'Romp_Spanten', 'Romp_Galjoen', 'Dek_Ruim_Vloer', 'Dek_Tussendek',
              'Dek_Opperdek', 'Dek_Achterdek', 'Dek_Bak', 'Dekbalken', 'Kajuit_en_Schotten', 'Trappen',
              'Tussendek_Platform_Onder', 'Tussendek_Platform_Boven', 'Staanders', 'Tussendek_Tralies',
              'Luik_Rooster', 'Relingen', 'Standaard')


def bake_ao(names=AO_OBJECTS, samples=64, dist=0.9, lift=0.45):
    """Bakt ambient occlusion in een vertexkleur 'AO' (alleen gebruikt in de glTF, voor de browser).
    Let op: past de modifiers van deze objecten toe. Sla de .blend dus vóór het bakken op."""
    sc = bpy.context.scene
    prev = sc.render.engine
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.world.light_settings.distance = dist
    dg = bpy.context.evaluated_depsgraph_get()
    for name in names:
        ob = bpy.data.objects.get(name)
        if ob is None:
            continue
        if ob.modifiers:
            new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
            old = ob.data
            ob.modifiers.clear()
            ob.data = new
            if old.users == 0:
                bpy.data.meshes.remove(old)
            new.name = name
        me = ob.data
        attr = me.color_attributes.get('AO') or me.color_attributes.new('AO', 'FLOAT_COLOR', 'POINT')
        me.color_attributes.active_color = attr
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
        vals = [0.0] * (4 * len(attr.data))
        attr.data.foreach_get('color', vals)
        for i in range(0, len(vals), 4):
            a = lift + (1 - lift) * vals[i]
            vals[i] = vals[i + 1] = vals[i + 2] = a
            vals[i + 3] = 1.0
        attr.data.foreach_set('color', vals)
        dg = bpy.context.evaluated_depsgraph_get()
    sc.render.engine = prev


def export_glb(path):
    objs = [o for o in ROOT.all_objects if o.type in ('MESH', 'EMPTY')]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    kw = dict(filepath=path, export_format='GLB', use_selection=True, export_apply=True, export_yup=True,
              export_texcoords=True, export_normals=True, export_materials='EXPORT',
              export_cameras=False, export_lights=False, export_extras=False,
              export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
              export_draco_position_quantization=15, export_draco_normal_quantization=11,
              export_draco_texcoord_quantization=13, export_draco_color_quantization=8)
    opt = {'export_image_format': 'JPEG', 'export_jpeg_quality': 82, 'export_image_quality': 82,
           'export_animations': False, 'export_vertex_color': 'ACTIVE',
           'export_all_vertex_colors': False, 'export_active_vertex_color_when_no_material': True}
    for k, v in opt.items():
        if k in props:
            kw[k] = v
    bpy.ops.export_scene.gltf(**kw)
    with open(path, 'rb') as f:
        glb = f.read()
    if b'KHR_draco_mesh_compression' not in glb or len(glb) >= 8_000_000:
        raise RuntimeError('Controleer Draco-ondersteuning en de bestandsgrootte van de GLB.')


def _load_pixels(path, w=None, h=None):
    im = bpy.data.images.load(path, check_existing=False)
    if w and h:
        im.scale(w, h)
    W_, H_ = im.size
    a = np.array(im.pixels[:], dtype=np.float32).reshape(H_, W_, 4)
    bpy.data.images.remove(im)
    return a


def _save_pixels(a, path):
    h, w = a.shape[:2]
    im = bpy.data.images.new('tmp_px', w, h, alpha=True)
    im.pixels.foreach_set(a.ravel())
    im.filepath_raw = path
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)


def render_preview(path, samples=96):
    """Rendert met transparante achtergrond en legt het resultaat op wit (zoals de museumfoto)."""
    sc = bpy.context.scene
    sc.eevee.taa_render_samples = samples
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.render.film_transparent = True
    old_path = sc.render.filepath
    try:
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
    finally:
        sc.render.filepath = old_path
    a = _load_pixels(path)
    al = a[..., 3:4]
    a[..., :3] = a[..., :3] * al + (1.0 - al)
    a[..., 3] = 1.0
    _save_pixels(a, path)


def compare_with_photo(out_path, photo_path=None, samples=24, w=1400):
    """Museumfoto boven, render in het midden en een 50%-overlay onderaan."""
    photo_path = photo_path or os.path.join(os.path.dirname(MODELS_DIR or '.'), 'img', 'vigilantie.jpg')
    h = int(round(w * 667 / 2000))
    tmp = os.path.join(bpy.app.tempdir, 'vergelijk_render.png')
    sc = bpy.context.scene
    original = sc.render.resolution_y, sc.eevee.taa_render_samples
    try:
        sc.render.resolution_y = round(sc.render.resolution_x * 667 / 2000)
        render_preview(tmp, samples)
    finally:
        sc.render.resolution_y, sc.eevee.taa_render_samples = original
    photo = _load_pixels(photo_path, w, h)
    render = _load_pixels(tmp, w, h)
    out = np.concatenate([.5 * photo + .5 * render, render, photo], axis=0)
    _save_pixels(out, out_path)
    return out_path


if DO_EXPORT and MODELS_DIR:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(MODELS_DIR, 'vigilantie-wip.blend'), compress=True)
    render_preview(os.path.join(MODELS_DIR, 'vigilantie-preview.png'))
    # De kleine versie verschijnt tijdens het decoderen van het model.
    poster = bpy.data.images.load(os.path.join(MODELS_DIR, 'vigilantie-preview.png'), check_existing=False)
    poster.scale(1200, 480)
    poster.filepath_raw = os.path.join(MODELS_DIR, 'vigilantie-preview.webp')
    poster.file_format = 'WEBP'
    poster.save(quality=86)
    bpy.data.images.remove(poster)
    bake_ao()
    export_glb(os.path.join(MODELS_DIR, 'vigilantie.glb'))
    print('geëxporteerd naar', MODELS_DIR, '(de .blend is opgeslagen vóór het bakken)')
