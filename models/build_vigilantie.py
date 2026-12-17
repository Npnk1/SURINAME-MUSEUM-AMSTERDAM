# Bouwt een 3D-model van het slavenschip De Vigilantie (1778), naar het museummodel.
# Snauw, 22,6 m lang, 7,1 m breed, tussendek 1,4 m hoog. Romp aan de kijkerskant open (snede op de hartlijn).
# Assen: X = lengte (achtersteven -X, boeg +X), Y = breedte (snede op y=0, romp naar +Y), Z = hoogte (kiel z=0).
#
# Gebruik: open Blender (5.x), ga naar Scripting en voer dit bestand uit, of in de Python-console:
#   exec(open(r'<pad>/models/build_vigilantie.py', encoding='utf-8').read(), {'__name__': '__main__'})
# Het script maakt de scène eerst leeg en bouwt alles opnieuw op (romp, interieur, lading, figuren, licht, camera).
import bpy, bmesh, math, random
from mathutils import Vector, Matrix

R = random.Random(1778)
D2R = math.pi / 180.0


def srgb(c):
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


# ------------------------------------------------------------------ scène leegmaken
def reset():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for blocks in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for b in list(blocks):
            if b.users == 0:
                blocks.remove(b)


reset()

# ------------------------------------------------------------------ materialen
M = {}


def mat(name, rgb, rough=0.6, metal=0.0, double=False):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    col = srgb(rgb) + (1.0,)
    b.inputs['Base Color'].default_value = col
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    m.diffuse_color = col
    m.roughness = rough
    m.use_backface_culling = False   # dubbelzijdig: veilig voor weergave in de browser
    M[name] = m
    return m


mat('Hout_Romp_A', (0.80, 0.57, 0.33))
mat('Hout_Romp_B', (0.75, 0.52, 0.29))
mat('Hout_Romp_C', (0.85, 0.63, 0.38))
mat('Hout_Dek_A', (0.86, 0.67, 0.42))
mat('Hout_Dek_B', (0.81, 0.62, 0.38))
mat('Hout_Dek_C', (0.90, 0.72, 0.47))
mat('Hout_Wand', (0.91, 0.74, 0.48))
mat('Hout_Balk', (0.70, 0.47, 0.25))
mat('Hout_Kiel', (0.66, 0.42, 0.22))
mat('Hout_Mast', (0.60, 0.29, 0.13), 0.45)
mat('Hout_Vat', (0.52, 0.26, 0.11), 0.5)
mat('Hout_Vat_Band', (0.30, 0.15, 0.07), 0.5)
mat('Hout_Deur', (0.62, 0.40, 0.20))
mat('Donker', (0.07, 0.05, 0.04), 0.8)
mat('IJzer', (0.10, 0.10, 0.10), 0.5, 0.6)
mat('Zak_Wit', (0.93, 0.91, 0.86), 0.9)
mat('Figuur_Bemanning', (0.86, 0.85, 0.82), 0.75)
mat('Figuur_Bemanning_Broek', (0.27, 0.31, 0.28), 0.75)
mat('Figuur_Slaafgemaakten', (0.30, 0.29, 0.28), 0.75)
mat('Leeuw_Rood', (0.62, 0.08, 0.06), 0.45)
mat('Leeuw_Goud', (0.88, 0.66, 0.24), 0.35, 0.6)
mat('Vlag_Rood', (0.682, 0.110, 0.157), 0.8, double=True)
mat('Vlag_Wit', (0.95, 0.95, 0.95), 0.8, double=True)
mat('Vlag_Blauw', (0.129, 0.275, 0.545), 0.8, double=True)
mat('Standaard_Hout', (0.17, 0.10, 0.06), 0.4)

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
class MB:
    def __init__(s):
        s.v, s.f, s.mi, s.sm = [], [], [], []

    def add(s, verts, faces, mi=0, smooth=False):
        o = len(s.v)
        s.v.extend(tuple(p) for p in verts)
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
            k2 = (k + 1) % seg
            f.append((0, 1 + k2, 1 + k))
        for i in range(rings - 2):
            a0 = 1 + i * seg
            b0 = a0 + seg
            for k in range(seg):
                k2 = (k + 1) % seg
                f.append((a0 + k, a0 + k2, b0 + k2, b0 + k))
        last = 1 + (rings - 2) * seg
        for k in range(seg):
            k2 = (k + 1) % seg
            f.append((top, last + k, last + k2))
        return s.add(v, f, mi, smooth)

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

    def build(s, name, mats, coll, recalc=True):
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
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob


# ------------------------------------------------------------------ rompvorm
B = 3.55      # halve breedte (7,1 m)
ZB = 2.7      # hoogte van de grootste breedte
HTOP = 6.0


def x_aft(z):
    return -9.1 - 0.382 * max(z, 0.0)


def x_fwd(z):
    return 9.1 + 1.65 * math.sqrt(max(z, 0.0) / 5.3)


def f_sec(z):
    if z <= 0:
        return 0.0
    if z < ZB:
        t = 1 - z / ZB
        return (1 - t ** 2.4) ** (1 / 2.4)
    t = (z - ZB) / (HTOP - ZB)
    return 1 - 0.07 * t ** 1.6


def g_long(u, z):
    tw = 0.62 * min(max((z - 1.0) / 3.4, 0.0), 1.0)   # spiegel (platte achterkant) boven
    if u < 0.42:
        s_ = (0.42 - u) / 0.42
        return tw + (1 - tw) * (1 - s_ ** 2.2)
    s_ = (u - 0.42) / 0.58
    return max(0.0, 1 - s_ ** 2.3)


def half_w(X, z):
    xa, xf = x_aft(z), x_fwd(z)
    if X <= xa or X >= xf:
        return 0.0
    u = (X - xa) / (xf - xa)
    return B * f_sec(z) * g_long(u, z)


def smooth01(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def sheer(X):
    zs = 5.63 + 0.12 * min(max((-X - 6.0) / 5.0, 0), 1)
    zw = 5.28
    zf = 5.23 + 0.12 * min(max((X - 6.0) / 4.5, 0), 1)
    z = zs + (zw - zs) * smooth01(-2.75, -2.0, X)
    z = z + (zf - zw) * smooth01(3.4, 4.1, X)
    return z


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


# ------------------------------------------------------------------ romp
def build_hull():
    NU, NV = 72, 22
    verts, idx = [], {}
    for i in range(NU + 1):
        u = i / NU
        zt = 5.4
        for _ in range(6):
            Xt = x_aft(zt) + u * (x_fwd(zt) - x_aft(zt))
            zt = sheer(Xt)
        for j in range(NV + 1):
            z = zt * j / NV
            X = x_aft(z) + u * (x_fwd(z) - x_aft(z))
            y = B * f_sec(z) * g_long(u, z)
            idx[i, j] = len(verts)
            verts.append((X, y, z))
    faces, mis = [], []
    for i in range(NU):
        for j in range(NV):
            faces.append((idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]))
            Xc = verts[idx[i, j]][0]
            mis.append((j * 5 + int((Xc + 30) / 3.3 + (j % 3) * 0.4)) % 3)
    base = len(verts)
    for j in range(NV + 1):
        X, y, z = verts[idx[0, j]]
        verts.append((X, 0.0, z))
    for j in range(NV):
        if verts[idx[0, j + 1]][1] > 0.02:
            faces.append((base + j, idx[0, j], idx[0, j + 1], base + j + 1))
            mis.append(1)
    mb = MB()
    mb.add(verts, faces, mis, True)
    ob = mb.build('Romp_Huid', ['Hout_Romp_A', 'Hout_Romp_B', 'Hout_Romp_C'], C_ROMP, recalc=False)
    mod = ob.modifiers.new('Dikte', 'SOLIDIFY')
    mod.thickness = 0.12
    mod.offset = -1
    mod.use_even_offset = True
    return ob


def build_keel():
    mb = MB()
    pairs = []
    zst = sheer(-11.5) + 0.05
    for k in range(10):
        z = zst + (0.22 - zst) * k / 9
        pairs.append(((x_aft(z) - 0.26, z), (x_aft(z) + 0.03, z)))
    pairs.append(((x_aft(0) - 0.32, -0.15), (x_aft(0.22) + 0.35, 0.22)))
    n = 28
    xa, xb = x_aft(0) + 0.6, x_fwd(0) - 0.6
    for k in range(n + 1):
        X = xa + (xb - xa) * k / n
        pairs.append(((X, -0.15), (X, 0.22)))
    pairs.append(((x_fwd(0) + 0.32, -0.15), (x_fwd(0.22) - 0.35, 0.22)))
    zb = sheer(10.5) + 0.05
    for k in range(14):
        z = 0.22 + (zb - 0.22) * (k / 13)
        pairs.append(((x_fwd(z) + 0.26, z), (x_fwd(z) - 0.03, z)))
    mb.ribbon(pairs, -0.04, 0.18, 0)
    mb.build('Romp_Kiel_en_Stevens', ['Hout_Kiel'], C_ROMP)

    # spanten (wrangen) boven de kiel: lichte blokjes met donkere tussenruimtes
    mb = MB()
    xa, xb = x_aft(0.3) + 0.25, x_fwd(0.3) - 0.3
    X = xa
    while X < xb:
        mb.box(X, X + 0.2, -0.03, 0.22, 0.22, 0.33, 0)
        X += 0.32
    mb.box(xa, xb, 0.2, 0.26, 0.22, 0.33, 1)
    mb.build('Romp_Spanten', ['Hout_Kiel', 'Donker'], C_ROMP)

    # doodhout achter
    mb = MB()
    tops = []
    mb2 = []
    pts = [(x_aft(0) + 0.03, 0.0), (-8.15, 0.0), (-8.15, 0.6), (-8.75, 1.75), (x_aft(1.75) + 0.03, 1.75)]
    pairs = [((pts[0][0], 0.22), (-8.15, 0.22)), ((x_aft(1.0) + 0.03, 1.0), (-8.15 - 0.3, 1.0)), ((x_aft(1.75) + 0.03, 1.75), (-8.75, 1.75))]
    mb.ribbon(pairs, -0.03, 0.5, 0)
    mb.build('Romp_Doodhout', ['Hout_Kiel'], C_ROMP)


def deck(name, z_top, thick, xa, xb, y_in=0.0, coll=None, mats=('Hout_Dek_A', 'Hout_Dek_B', 'Hout_Dek_C'),
         step=0.35, plank=0.3, inset=0.03, min_w=0.25):
    xa = max(xa, x_aft(z_top) + 0.01)
    xb = min(xb, x_fwd(z_top) - 0.01)
    # alleen waar de romp breed genoeg is
    Xs_all = [xa + (xb - xa) * i / 400 for i in range(401)]
    ok = [X for X in Xs_all if half_w(X, z_top) - inset > y_in + min_w]
    if not ok:
        return None
    xa, xb = ok[0], ok[-1]
    n = max(2, int(math.ceil((xb - xa) / step)))
    Xs = [xa + (xb - xa) * i / n for i in range(n + 1)]
    W = [max(half_w(X, z_top) - inset, y_in + 0.02) for X in Xs]
    K = max(1, int(round((max(W) - y_in) / plank)))
    verts, faces, mis = [], [], []
    for i, X in enumerate(Xs):
        for k in range(K + 1):
            verts.append((X, y_in + (W[i] - y_in) * k / K, z_top))
    for i in range(n):
        for k in range(K):
            a = i * (K + 1) + k
            faces.append((a, a + K + 1, a + K + 2, a + 1))
            mis.append((k * 7 + int((Xs[i] + 30) / 3.1 + k * 0.45)) % len(mats))
    mb = MB()
    mb.add(verts, faces, mis, False)
    ob = mb.build(name, list(mats), coll or C_ROMP, recalc=False)
    mod = ob.modifiers.new('Dikte', 'SOLIDIFY')
    mod.thickness = thick
    mod.offset = -1
    return ob


def beams(mb, z_under, xa, xb, spacing=0.55, size=0.14, mi=0):
    xa = max(xa, x_aft(z_under) + 0.25)
    xb = min(xb, x_fwd(z_under) - 0.25)
    X = xa + 0.1
    while X < xb:
        w = half_w(X, z_under - size) - 0.02
        if w > 0.3:
            mb.box(X - size / 2, X + size / 2, 0.0, w, z_under - size, z_under, mi)
        X += spacing


# niveaus
Z_RUIM = 0.38
Z_TUSSEN = 2.0
Z_OPPER = 3.5
Z_ACHTER = 5.4
Z_BAK = 5.0
X_ACHTERDEK_EIND = -2.35
X_BAK_BEGIN = 3.75

build_hull()
build_keel()
deck('Dek_Ruim_Vloer', Z_RUIM, 0.05, -20, 20)
deck('Dek_Tussendek', Z_TUSSEN, 0.10, -20, 20)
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
def stair(mb, p0, p1, width=0.55, mi=0, tread=0.26):
    p0, p1 = Vector(p0), Vector(p1)
    side = Vector((0, 1, 0)) * (width / 2)
    for sgn in (-1, 1):
        mb.beam(p0 + side * sgn, p1 + side * sgn, 0.05, 0.16, mi, side=(0, 0, 1))
    L = (p1 - p0).length
    n = max(2, int(L / tread))
    for k in range(1, n):
        q = p0 + (p1 - p0) * (k / n)
        mb.box(q.x - 0.1, q.x + 0.1, q.y - width / 2, q.y + width / 2, q.z - 0.03, q.z + 0.03, mi)


# kajuit onder het achterdek
mb = MB()
Y_BACK = 2.45
zc0, zc1 = Z_OPPER, Z_ACHTER - 0.10
for X in (-9.17, -7.28, -6.11, -4.75, -3.77):
    w = min(Y_BACK, half_w(X, 4.3) - 0.02)
    mb.box(X - 0.03, X + 0.03, 0.0, w, zc0, zc1, 0)
mb.box(X_ACHTERDEK_EIND - 0.06, X_ACHTERDEK_EIND, 0.0, half_w(X_ACHTERDEK_EIND, 4.3) - 0.02, zc0, zc1, 0)
mb.box(-9.17, X_ACHTERDEK_EIND, Y_BACK, Y_BACK + 0.05, zc0, zc1, 0)
mb.box(-5.95, -5.4, Y_BACK - 0.03, Y_BACK, zc0, zc0 + 1.45, 1)            # deur
mb.box(-5.75, -5.6, Y_BACK - 0.05, Y_BACK - 0.03, zc0 + 0.7, zc0 + 0.78, 2)  # klink
# bak-schotten
for X in (5.14, 6.24, 7.41, 8.58):
    w = min(2.6, half_w(X, 4.1) - 0.02)
    if w > 0.3:
        mb.box(X - 0.03, X + 0.03, 0.0, w, Z_OPPER, Z_BAK - 0.10, 0)
mb.box(X_BAK_BEGIN, X_BAK_BEGIN + 0.06, 0.0, half_w(X_BAK_BEGIN, 4.1) - 0.02, Z_OPPER + 1.0, Z_BAK - 0.10, 0)
mb.build('Kajuit_en_Schotten', ['Hout_Wand', 'Hout_Deur', 'IJzer'], C_INT)

mb = MB()
stair(mb, (-5.85, 1.3, Z_OPPER), (-6.95, 1.3, Z_ACHTER))
stair(mb, (-4.9, 1.0, Z_TUSSEN), (-5.8, 1.0, Z_OPPER))
stair(mb, (3.2, 1.7, Z_OPPER), (3.72, 1.7, Z_BAK))
stair(mb, (2.55, 1.0, Z_RUIM), (2.55 - 0.9, 1.0, Z_TUSSEN))
mb.build('Trappen', ['Hout_Balk'], C_INT)

# slaapplatforms in het tussendek (twee lagen langs de wand)
Z_LAAG1 = Z_TUSSEN + 0.12
Z_LAAG2 = Z_TUSSEN + 0.77
deck('Tussendek_Platform_Onder', Z_LAAG1, 0.06, -8.6, 8.9, y_in=1.15, coll=C_INT,
     mats=('Hout_Dek_B', 'Hout_Dek_A', 'Hout_Dek_C'))
deck('Tussendek_Platform_Boven', Z_LAAG2, 0.06, -8.6, 8.9, y_in=1.72, coll=C_INT,
     mats=('Hout_Dek_B', 'Hout_Dek_A', 'Hout_Dek_C'))
mb = MB()
X = -8.2
while X < 8.7:
    if half_w(X, Z_LAAG2) > 2.0 and abs(X + 1.56) > 0.35 and abs(X - 6.79) > 0.35:
        mb.box(X - 0.035, X + 0.035, 1.715, 1.785, Z_TUSSEN, Z_OPPER - 0.24, 0)
    X += 1.1
# staanders op de snede
for X in (-7.9, -5.1, -2.9, 3.25, 5.2, 8.0):
    mb.box(X - 0.06, X + 0.06, 0.06, 0.18, Z_TUSSEN, Z_OPPER - 0.24, 0)
for X in (-6.4, -2.8, 0.25, 2.9, 5.0):
    mb.box(X - 0.07, X + 0.07, 0.06, 0.2, Z_RUIM, Z_TUSSEN - 0.24, 0)
mb.build('Staanders', ['Hout_Balk'], C_INT)

# tralies / afscheiding midden in het tussendek
mb = MB()
TX0, TX1, TY = 0.35, 2.2, 0.65
X = TX0
while X <= TX1 + 1e-6:
    mb.cyl((X, TY, Z_TUSSEN), (X, TY, Z_OPPER - 0.24), 0.024, seg=6, mi=0)
    X += 0.115
mb.beam((TX0 - 0.05, TY, Z_TUSSEN + 0.05), (TX1 + 0.05, TY, Z_TUSSEN + 0.05), 0.08, 0.1, 1)
mb.beam((TX0 - 0.05, TY, Z_OPPER - 0.29), (TX1 + 0.05, TY, Z_OPPER - 0.29), 0.08, 0.1, 1)
mb.build('Tussendek_Tralies', ['Hout_Mast', 'Hout_Balk'], C_INT)

# luik met rooster op het opperdek
mb = MB()
hx0, hx1, hy0, hy1 = 0.3, 2.25, 0.3, 1.35
zt = Z_OPPER + 0.15
mb.box(hx0, hx1, hy0, hy0 + 0.08, Z_OPPER, zt, 0)
mb.box(hx0, hx1, hy1 - 0.08, hy1, Z_OPPER, zt, 0)
mb.box(hx0, hx0 + 0.08, hy0, hy1, Z_OPPER, zt, 0)
mb.box(hx1 - 0.08, hx1, hy0, hy1, Z_OPPER, zt, 0)
y = hy0 + 0.13
while y < hy1 - 0.1:
    mb.box(hx0 + 0.08, hx1 - 0.08, y - 0.02, y + 0.02, zt - 0.03, zt, 1)
    y += 0.12
X = hx0 + 0.13
while X < hx1 - 0.1:
    mb.box(X - 0.02, X + 0.02, hy0 + 0.08, hy1 - 0.08, zt - 0.05, zt - 0.02, 1)
    X += 0.12
mb.build('Luik_Rooster', ['Hout_Balk', 'Hout_Mast'], C_INT)

# geschutpoorten (donkere openingen in de verschansing)
mb = MB()
PORTS = (-1.15, 0.05, 1.5, 2.75)
for X in PORTS:
    w = half_w(X, Z_OPPER + 0.75)
    mb.box(X - 0.17, X + 0.17, w - 0.02, w + 0.14, Z_OPPER + 0.57, Z_OPPER + 0.93, 0)
mb.build('Geschutpoorten', ['Donker'], C_ROMP)


# ------------------------------------------------------------------ lading in het ruim
def barrel_mesh(name):
    mb = MB()
    seg = 12
    L, rm, re = 0.95, 0.30, 0.25
    ts = [0.0, 0.07, 0.12, 0.3, 0.5, 0.7, 0.88, 0.93, 1.0]
    rings = []
    for t in ts:
        r = re + (rm - re) * math.sin(math.pi * t)
        x = -L / 2 + L * t
        rings.append([(x, r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg)) for k in range(seg)])
    verts = [p for ring in rings for p in ring]
    faces, mis = [], []
    for i in range(len(ts) - 1):
        for k in range(seg):
            k2 = (k + 1) % seg
            faces.append((i * seg + k, (i + 1) * seg + k, (i + 1) * seg + k2, i * seg + k2))
            mis.append(1 if i in (1, 6) else 0)
    sm = [True] * len(faces)
    faces.append(tuple(range(seg)))
    mis.append(1)
    sm.append(False)
    last = (len(ts) - 1) * seg
    faces.append(tuple(range(last, last + seg)))
    mis.append(1)
    sm.append(False)
    mb.add(verts, faces, mis, sm)
    ob = mb.build(name, ['Hout_Vat', 'Hout_Vat_Band'], C_LAD)
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    return me


def sack_mesh(name):
    mb = MB()
    mb.sphere((0, 0, 0), 0.18, seg=10, rings=6, scale=(2.0, 1.0, 0.85))
    mb.cyl((-0.25, 0, 0), (0.25, 0, 0), 0.155, seg=10, caps=False, squash=(1, 1, 0.85))
    ob = mb.build(name, ['Zak_Wit'], C_LAD)
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    return me


ME_VAT = barrel_mesh('Vat')
ME_ZAK = sack_mesh('Zak_Rol')
n_vat = [0]


def put(me, name, loc, rot=(0, 0, 0), scale=(1, 1, 1), coll=C_LAD):
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = [a * D2R for a in rot]
    ob.scale = scale
    return ob


def barrel_fits(X, y, z, L=0.95, r=0.3):
    for xx in (X - L / 2, X + L / 2):
        for zz in (z - r + 0.05, z):
            if half_w(xx, zz) < y + r + 0.03:
                return False
    return True


RUNS = [-5.82, -4.82, -3.82, -2.27, -0.72, 0.88, 1.88, 3.58, 4.58, 5.58, 7.73]
ROWS = [0.42, 1.06, 1.70, 2.34]
Z_V1 = Z_RUIM + 0.30
Z_V2 = Z_V1 + 0.58
SACK_AT = {(-3.82, 0.42), (-0.72, 0.42), (1.88, 0.42), (3.58, 0.42), (7.73, 0.42)}
for X in RUNS:
    for y in ROWS:
        for lay, z in ((0, Z_V1), (1, Z_V2)):
            if not barrel_fits(X, y, z):
                continue
            if lay == 1 and (X, y) in SACK_AT:
                put(ME_ZAK, 'Zak_%02d' % len(bpy.data.objects), (X + R.uniform(-0.1, 0.1), y + 0.05, Z_V1 + 0.42),
                    (0, 0, R.uniform(-8, 8)))
                continue
            n_vat[0] += 1
            put(ME_VAT, 'Vat_%03d' % n_vat[0], (X + R.uniform(-0.03, 0.03), y, z), (R.uniform(0, 360), 0, R.uniform(-2, 2)))
# staande vaten bij de achtersteven
for X, y in ((-7.4, 0.5), (-6.85, 0.45), (-7.0, 1.05)):
    n_vat[0] += 1
    put(ME_VAT, 'Vat_%03d' % n_vat[0], (X, y, Z_RUIM + 0.475), (0, 90, R.uniform(0, 360)))
# losse zakken
for (X, y, z, rz) in ((-6.45, 0.4, Z_RUIM + 0.16, 80), (6.15, 0.5, Z_RUIM + 0.16, 10), (6.2, 0.55, Z_RUIM + 0.45, -20),
                      (-8.2, 0.3, Z_TUSSEN + 0.16, 0), (1.3, 0.35, Z_TUSSEN + 0.16, 0)):
    put(ME_ZAK, 'Zak_%02d' % len(bpy.data.objects), (X, y, z), (0, 0, rz))


# ------------------------------------------------------------------ masten en boegspriet
def mast(name, X, z0, z1, r0, r1, collars=(), bands=()):
    mb = MB()
    mb.cyl((X, 0, z0), (X, 0, z1), r0, r1, seg=16, mi=0)
    mb.sphere((X, 0, z1), r1, seg=16, rings=6, scale=(1, 1, 0.45), mi=0)
    for (za, zb_, rr) in collars:
        mb.cyl((X, 0, za), (X, 0, zb_), rr, seg=16, mi=0)
    for zz in bands:
        rr = r0 + (r1 - r0) * (zz - z0) / (z1 - z0) + 0.015
        mb.cyl((X, 0, zz), (X, 0, zz + 0.07), rr, seg=16, mi=1)
    return mb.build(name, ['Hout_Mast', 'IJzer'], C_TUIG)


mast('Mast_Grootmast', -1.56, Z_RUIM, 6.85, 0.23, 0.2,
     collars=((Z_OPPER, Z_OPPER + 0.14, 0.31), (Z_TUSSEN, Z_TUSSEN + 0.1, 0.29)), bands=(1.15, 2.9, 4.4, 5.6))
mast('Mast_Fokkemast', 6.79, Z_RUIM, 6.85, 0.24, 0.21,
     collars=((Z_BAK, Z_BAK + 0.14, 0.32), (Z_OPPER, Z_OPPER + 0.1, 0.3), (Z_TUSSEN, Z_TUSSEN + 0.1, 0.3)),
     bands=(1.15, 2.9, 4.2, 5.8))
mast('Mast_Snauwmast', -2.15, Z_TUSSEN, 6.1, 0.1, 0.085, bands=(4.6, 5.5))

mb = MB()
p0, p1 = Vector((7.8, 0, 3.45)), Vector((12.75, 0, 7.6))
mb.cyl(p0, p1, 0.26, 0.16, seg=16, mi=0)
mb.sphere(p1, 0.16, seg=16, rings=6, mi=0)
for t in (0.55, 0.75, 0.9):
    q = p0 + (p1 - p0) * t
    q2 = p0 + (p1 - p0) * (t + 0.012)
    mb.cyl(q, q2, 0.26 + (0.16 - 0.26) * t + 0.015, seg=16, mi=1)
mb.build('Boegspriet', ['Hout_Mast', 'IJzer'], C_TUIG)

# vlaggenstok en Nederlandse vlag op de achtersteven
mb = MB()
s0, s1 = Vector((-11.22, 0, 5.45)), Vector((-11.62, 0, 7.95))
mb.cyl(s0, s1, 0.045, 0.035, seg=8)
mb.sphere(s1 + Vector((0, 0, 0.05)), 0.07, seg=8, rings=5, mi=1)
mb.build('Vlaggenstok', ['Hout_Mast', 'Leeuw_Goud'], C_TUIG)

mb = MB()
FW, FH, NXF, NZF = 1.45, 0.97, 12, 6
verts, faces, mis = [], [], []
for i in range(NXF + 1):
    d = FW * i / NXF
    for j in range(NZF + 1):
        h = FH * j / NZF
        zz = 7.86 - FH + h
        sx = s0.x + (s1.x - s0.x) * (zz - s0.z) / (s1.z - s0.z)
        yy = 0.09 * math.sin(2 * math.pi * d / 0.95) * (d / FW) ** 0.8
        verts.append((sx - d, yy, zz - 0.06 * (d / FW) ** 2))
for i in range(NXF):
    for j in range(NZF):
        a = i * (NZF + 1) + j
        faces.append((a, a + 1, a + NZF + 2, a + NZF + 1))
        mis.append(2 if j < 2 else (1 if j < 4 else 0))
mb.add(verts, faces, mis, True)
mb.build('Vlag_Nederland', ['Vlag_Rood', 'Vlag_Wit', 'Vlag_Blauw'], C_TUIG, recalc=False)

# ------------------------------------------------------------------ boegbeeld: steigerende rode leeuw met gouden manen
mb = MB()
ax = Vector((0.55, 0, 0.835)).normalized()          # lichaamsas schuin omhoog naar voren
rb = ax.to_track_quat('X', 'Z').to_matrix()
mb.sphere((10.74, 0, 4.28), 0.56, seg=14, rings=9, scale=(1.0, 0.4, 0.5), rot=rb, mi=0)       # lijf
mb.sphere((10.98, 0, 4.66), 0.27, seg=12, rings=8, scale=(1.0, 0.85, 1.05), mi=0)             # borst
mb.sphere((10.55, 0, 3.98), 0.25, seg=12, rings=8, scale=(1.05, 0.9, 1.0), mi=0)              # heup
# manen: grote gouden kraag met losse plukken
mb.sphere((11.02, 0, 4.98), 0.33, seg=14, rings=9, scale=(0.95, 0.95, 1.15), mi=1)
for k in range(9):
    a_ = -40 + 30 * k
    d = Vector((math.cos(a_ * D2R), 0, math.sin(a_ * D2R)))
    c = Vector((10.95, 0, 4.98)) + d * 0.33
    for sy in (-0.14, 0.14):
        mb.sphere(c + Vector((0, sy, 0)), 0.12, seg=8, rings=5, mi=1)
mb.sphere((11.3, 0, 5.0), 0.19, seg=12, rings=8, scale=(1.0, 0.9, 1.0), mi=0)                # kop
mb.sphere((11.48, 0, 4.94), 0.12, seg=10, rings=6, scale=(1.0, 0.9, 0.8), mi=0)               # snuit
for sy in (-1, 1):
    mb.sphere((11.17, sy * 0.12, 5.17), 0.06, seg=8, rings=5, mi=0)                             # oren
# voorpoten: een hoog geheven, een lager
mb.cyl((11.0, -0.15, 4.6), (11.36, -0.17, 4.72), 0.085, 0.065, seg=8, mi=0)
mb.sphere((11.4, -0.17, 4.74), 0.085, seg=8, rings=5, mi=1)
mb.cyl((10.98, 0.15, 4.5), (11.3, 0.17, 4.36), 0.085, 0.065, seg=8, mi=0)
mb.sphere((11.34, 0.17, 4.35), 0.085, seg=8, rings=5, mi=1)
# achterpoten
for sy in (-1, 1):
    mb.cyl((10.56, sy * 0.15, 3.95), (10.66, sy * 0.15, 3.48), 0.11, 0.08, seg=8, mi=0)
    mb.sphere((10.69, sy * 0.15, 3.46), 0.09, seg=8, rings=5, scale=(1.3, 1, 0.7), mi=1)
# staart met gouden pluim
mb.cyl((10.4, 0, 3.92), (10.33, 0, 3.6), 0.04, 0.035, seg=6, mi=0)
mb.cyl((10.33, 0, 3.6), (10.42, 0, 3.38), 0.035, 0.03, seg=6, mi=0)
mb.sphere((10.44, 0, 3.34), 0.07, seg=8, rings=5, mi=1)
mb.build('Boegbeeld_Leeuw', ['Leeuw_Rood', 'Leeuw_Goud'], C_UIT)

# ------------------------------------------------------------------ uitrusting aan dek
# reling achterdek
mb = MB()


def railing(mb, xa, xb, z_deck, height, z_ref, step=0.55, inward=0.07):
    pts = []
    X = xa
    while X <= xb + 1e-6:
        w = half_w(X, z_ref) - inward
        if w > 0.4:
            pts.append(Vector((X, w, z_deck)))
        X += step
    for p in pts:
        mb.cyl(p, p + Vector((0, 0, height)), 0.03, seg=6, smooth=False)
    for a, b in zip(pts, pts[1:]):
        mb.beam(a + Vector((0, 0, height)), b + Vector((0, 0, height)), 0.08, 0.06, side=(0, 1, 0))
        mb.cyl(a + Vector((0, 0, height * 0.5)), b + Vector((0, 0, height * 0.5)), 0.018, seg=6, smooth=False)
    return pts


railing(mb, -10.95, X_ACHTERDEK_EIND - 0.1, Z_ACHTER, 0.65, Z_ACHTER + 0.2)
# borstwering over de breedte bij de kampanje-rand
pa = []
y = 0.35
while y < half_w(X_ACHTERDEK_EIND - 0.1, Z_ACHTER + 0.2) - 0.05:
    pa.append(Vector((X_ACHTERDEK_EIND - 0.1, y, Z_ACHTER)))
    y += 0.55
for p in pa:
    mb.cyl(p, p + Vector((0, 0, 0.65)), 0.03, seg=6, smooth=False)
mb.beam(pa[0] + Vector((0, 0, 0.65)), pa[-1] + Vector((0, 0, 0.65)), 0.08, 0.06, side=(1, 0, 0))
railing(mb, X_BAK_BEGIN + 0.1, 10.6, Z_BAK, 0.62, Z_BAK + 0.2)
# dekselrand op de verschansing van de kuil
pts = []
X = X_ACHTERDEK_EIND
while X <= X_BAK_BEGIN + 1e-6:
    pts.append(Vector((X, half_w(X, 5.28) + 0.03, 5.31)))
    X += 0.5
for a, b in zip(pts, pts[1:]):
    mb.beam(a, b, 0.2, 0.06, side=(0, 1, 0))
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
mb.xform(n0, Matrix.Translation((-6.95, 1.55, Z_ACHTER)) @ Matrix.Rotation(22 * D2R, 4, 'Z'))
mb.build('Stuurrad', ['Hout_Mast'], C_UIT)

# kaapstander in de kuil
mb = MB()
cx, cy = 3.0, 0.9
mb.cyl((cx, cy, Z_OPPER), (cx, cy, Z_OPPER + 0.08), 0.42, seg=16)
mb.cyl((cx, cy, Z_OPPER + 0.08), (cx, cy, Z_OPPER + 0.7), 0.3, 0.24, seg=12)
mb.cyl((cx, cy, Z_OPPER + 0.7), (cx, cy, Z_OPPER + 0.9), 0.33, seg=16)
for k in range(4):
    a = math.pi * k / 4
    d = Vector((math.cos(a), math.sin(a), 0))
    c = Vector((cx, cy, Z_OPPER + 0.82))
    mb.cyl(c - d * 0.85, c + d * 0.85, 0.03, seg=6, smooth=False)
mb.build('Kaapstander', ['Hout_Mast'], C_UIT)

# twee kanonnen bij de poorten
mb = MB()
for X in (PORTS[0], PORTS[2]):
    w = half_w(X, Z_OPPER + 0.75)
    y1 = w - 0.25
    mb.box(X - 0.28, X + 0.28, y1 - 0.75, y1, Z_OPPER + 0.1, Z_OPPER + 0.42, 0)
    for yy in (y1 - 0.65, y1 - 0.1):
        for sx in (-1, 1):
            mb.cyl((X + sx * 0.3, yy, Z_OPPER + 0.1), (X + sx * 0.24, yy, Z_OPPER + 0.1), 0.1, seg=10, mi=0)
    mb.cyl((X, y1 - 1.05, Z_OPPER + 0.73), (X, w + 0.05, Z_OPPER + 0.75), 0.13, 0.09, seg=12, mi=1)
    mb.sphere((X, y1 - 1.05, Z_OPPER + 0.73), 0.1, seg=10, rings=5, mi=1)
mb.build('Kanonnen', ['Hout_Balk', 'IJzer'], C_UIT)


# ------------------------------------------------------------------ figuren (abstract, zonder gezicht)
def fig_mesh(kind, matname):
    mb = MB()
    LEG = 1 if 'Bemanning' in matname else 0
    if kind == 'staand':
        for sx in (-1, 1):
            mb.cyl((sx * 0.085, 0, 0.0), (sx * 0.08, 0, 0.80), 0.062, 0.078, seg=8, mi=LEG)
            mb.cyl((sx * 0.21, 0, 1.30), (sx * 0.25, 0.02, 0.80), 0.052, 0.042, seg=8)
            mb.sphere((sx * 0.25, 0.02, 0.77), 0.045, seg=6, rings=4)
        mb.cyl((0, 0, 0.76), (0, 0, 0.9), 0.155, 0.165, seg=12, squash=(1, 0.62, 1), mi=LEG)
        mb.cyl((0, 0, 0.9), (0, 0, 1.33), 0.165, 0.19, seg=12, squash=(1, 0.62, 1))
        mb.sphere((0, 0, 1.33), 0.19, seg=12, rings=4, scale=(1, 0.62, 0.35))
        mb.cyl((0, 0, 1.36), (0, 0, 1.43), 0.05, seg=8)
        mb.sphere((0, 0, 1.50), 0.105, seg=10, rings=7, scale=(0.9, 0.95, 1.12))
    elif kind == 'zittend':
        mb.cyl((0, 0.05, 0.10), (0, 0.0, 0.66), 0.16, 0.185, seg=12, squash=(1, 0.62, 1))
        mb.sphere((0, 0, 0.66), 0.185, seg=12, rings=4, scale=(1, 0.62, 0.35))
        mb.cyl((0, 0, 0.68), (0, -0.03, 0.76), 0.05, seg=8)
        mb.sphere((0, -0.07, 0.82), 0.105, seg=10, rings=7, scale=(0.9, 0.95, 1.12))
        for sx in (-1, 1):
            mb.cyl((sx * 0.09, -0.02, 0.12), (sx * 0.10, -0.42, 0.42), 0.075, 0.06, seg=8)
            mb.cyl((sx * 0.10, -0.42, 0.42), (sx * 0.10, -0.55, 0.04), 0.058, 0.05, seg=8)
            mb.cyl((sx * 0.20, -0.02, 0.62), (sx * 0.13, -0.36, 0.45), 0.05, 0.042, seg=8)
    elif kind == 'zij':
        # op de zij, knieen opgetrokken, gezicht naar -Y; voeten bij x=0, hoofd richting +X
        mb.cyl((0.62, 0, 0.17), (1.16, 0, 0.18), 0.155, 0.185, seg=12, squash=(1, 0.62, 1))
        mb.sphere((1.16, 0, 0.18), 0.185, seg=12, rings=4, scale=(0.35, 0.62, 1), rot=None)
        mb.cyl((1.18, 0, 0.18), (1.27, -0.02, 0.17), 0.05, seg=8)
        mb.sphere((1.36, -0.04, 0.17), 0.105, seg=10, rings=7, scale=(1.12, 0.95, 0.9))
        for zl in (0.09, 0.22):
            mb.cyl((0.64, 0, zl), (0.33, -0.36, zl), 0.075, 0.06, seg=8)
            mb.cyl((0.33, -0.36, zl), (0.02, -0.14, zl), 0.058, 0.048, seg=8)
        for zl in (0.1, 0.24):
            mb.cyl((1.1, -0.02, zl), (0.88, -0.26, zl), 0.05, 0.044, seg=8)
            mb.cyl((0.88, -0.26, zl), (1.12, -0.33, zl), 0.044, 0.04, seg=8)
    ob = mb.build('tmp', [matname, matname + '_Broek'] if 'Bemanning' in matname else [matname], C_FIG)
    me = ob.data
    me.name = 'Figuur_%s_%s' % (kind, 'bemanning' if 'Bemanning' in matname else 'slaafgemaakt')
    bpy.data.objects.remove(ob, do_unlink=True)
    return me


ME_STAAND_S = fig_mesh('staand', 'Figuur_Slaafgemaakten')
ME_ZIT_S = fig_mesh('zittend', 'Figuur_Slaafgemaakten')
ME_ZIJ_S = fig_mesh('zij', 'Figuur_Slaafgemaakten')
ME_STAAND_B = fig_mesh('staand', 'Figuur_Bemanning')
cnt = {'s': 0, 'b': 0}


def person(me, kind_tag, loc, rot=(0, 0, 0), scale=0.95):
    key = 'b' if kind_tag == 'Bemanning' else 's'
    cnt[key] += 1
    name = ('Bemanning_%02d' if key == 'b' else 'Slaafgemaakte_%03d') % cnt[key]
    return put(me, name, loc, rot, (scale,) * 3, coll=C_FIG)


# kuil (opperdek midscheeps): tot slaaf gemaakte mensen staand en zittend
for (X, y, rz) in ((-2.0, 1.25, 10), (-1.0, 2.0, -10), (-0.6, 2.9, 25), (-0.05, 1.75, 0), (0.6, 2.6, -15),
                   (1.2, 1.95, 10), (1.8, 2.9, -5), (2.6, 2.2, 20), (3.25, 2.4, -10)):
    person(ME_STAAND_S, 'S', (X, y, Z_OPPER), (0, 0, rz))
for (X, y, rz) in ((-1.0, 0.75, 5), (2.55, 0.55, -10), (4.4, 1.4, 10), (5.4, 2.0, -15)):
    person(ME_ZIT_S, 'S', (X, y, Z_OPPER), (0, 0, rz))
# bemanning
for (X, y, z, rz) in ((-0.2, 0.6, Z_OPPER, -5), (3.5, 1.9, Z_OPPER, 0),
                      (-9.6, 1.6, Z_ACHTER, 10), (-3.35, 2.2, Z_ACHTER, -5), (-2.85, 1.0, Z_ACHTER, 15),
                      (5.1, 2.0, Z_BAK, 0), (5.65, 1.3, Z_BAK, -10), (7.7, 1.5, Z_BAK, 5)):
    person(ME_STAAND_B, 'Bemanning', (X, y, z), (0, 0, rz))

# tussendek: liggende mensen op de vloer en op twee lagen platforms
LEN = 1.62 * 0.95
HALF_T = 0.118 * 0.95


def lying_ok(X0, y, zs):
    xa, xb = X0, X0 + LEN
    if xa < -8.4 or xb > 8.9:
        return False
    for xx in (xa, xb):
        if half_w(xx, zs + 0.15) < y + 0.32:
            return False
    for mx in (-1.56, 6.79, -2.15):
        if y < 0.45 and xa - 0.3 < mx < xb + 0.3:
            return False
    if y < 0.95 and xa < TX1 + 0.15 and xb > TX0 - 0.15:
        return False
    for px in (-7.9, -5.1, -2.9, 3.25, 5.2, 8.0, -4.9, -5.8):
        if y < 0.55 and xa - 0.1 < px < xb + 0.1:
            return False
    return True


rows = [(0.45, Z_TUSSEN), (1.02, Z_TUSSEN), (1.42, Z_LAAG1), (2.0, Z_LAAG1), (2.58, Z_LAAG1),
        (2.05, Z_LAAG2), (2.62, Z_LAAG2), (3.12, Z_LAAG2)]
for ri, (y, zs) in enumerate(rows):
    X = -8.3 + (ri % 3) * 0.35
    k = 0
    while X < 8.9:
        X0 = X + R.uniform(-0.08, 0.08)
        if lying_ok(X0, y, zs):
            head_fwd = (k + ri) % 2 == 0
            yy = y + R.uniform(-0.03, 0.03)
            side = R.random() < 0.55
            if side:
                if head_fwd:
                    person(ME_ZIJ_S, 'S', (X0 + 0.1, yy, zs), (0, 0, R.uniform(-4, 4)))
                else:
                    person(ME_ZIJ_S, 'S', (X0 + LEN - 0.1, yy, zs), (0, 0, 180 + R.uniform(-4, 4)))
            elif head_fwd:
                person(ME_STAAND_S, 'S', (X0, yy, zs + HALF_T), (-90, 0, -90 + R.uniform(-3, 3)))
            else:
                person(ME_STAAND_S, 'S', (X0 + LEN, yy, zs + HALF_T), (-90, 0, 90 + R.uniform(-3, 3)))
            k += 1
        X += LEN + 0.16

# ------------------------------------------------------------------ standaard (donker hout)
mb = MB()
mb.box(-9.6, 9.6, -1.0, 2.6, -0.98, -0.78, 0)
mb.box(-9.45, 9.45, -0.88, 2.48, -0.78, -0.72, 0)
for Xc in (-5.2, 5.0):
    tops = []
    for k in range(13):
        y = -0.7 + (0.15 - (-0.7)) * k / 12
        tops.append((y, -0.15))
    y = 0.2
    while y < 2.9:
        z = hull_z_at(Xc - 0.1, y)
        z2 = hull_z_at(Xc + 0.1, y)
        if z is None or z2 is None:
            break
        tops.append((y, min(z, z2) - 0.14))
        y += 0.15
    mb.slab_yz(tops, -0.72, Xc - 0.09, Xc + 0.09, 0)
mb.build('Standaard', ['Standaard_Hout'], C_STAND)

# ------------------------------------------------------------------ licht, camera, render
WORLD_LIGHT = 0.35
EXPOSURE = -0.9
sc = bpy.context.scene
for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
sc.render.resolution_x = 2000
sc.render.resolution_y = 667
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
bg_light.inputs[0].default_value = srgb((0.85, 0.85, 0.84)) + (1.0,)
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
try:
    sc.eevee.use_fast_gi = True
    sc.eevee.use_raytracing = True
except Exception as e:
    print('eevee:', e)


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


area('Licht_Hoofd', (-6, -15, 15), (0, 1.5, 3), 12, 6, 10000, (1.0, 0.9, 0.78))
area('Licht_Vul', (12, -14, 3), (0, 1.5, 3), 10, 6, 2600, (0.95, 0.97, 1.0))
area('Licht_Boven', (0, 2, 16), (0, 1.5, 3), 24, 8, 2600, (1.0, 0.95, 0.88))

cam_d = bpy.data.cameras.new('Camera_Foto')
cam = bpy.data.objects.new('Camera_Foto', cam_d)
C_LICHT.objects.link(cam)
W, DIST, EYE_Z, CX, CZ = 28.4, 24.0, 5.8, -0.2, 3.55
cam.location = (CX, -DIST, EYE_Z)
cam.rotation_euler = (math.pi / 2, 0, 0)
cam_d.sensor_fit = 'HORIZONTAL'
cam_d.sensor_width = 36
cam_d.lens = 36 * DIST / W
cam_d.shift_y = (CZ - EYE_Z) / W
cam_d.clip_end = 200
sc.camera = cam

nf = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
print('objecten:', len(bpy.data.objects), 'vlakken (zonder modifiers):', nf,
      'vaten:', n_vat[0], 'figuren:', cnt)
