# Figuren van De Vigilantie: de tot slaaf gemaakte mensen en de bemanning.
#
# De lichamen komen uit MPFB 2.0.18 (MakeHuman hm08, CC0). De houding van iedere figuur is teruggerekend uit de foto:
# personen.py geeft per gewricht het beeldpunt en of het lichaamsdeel naar de kijker toe of van de kijker af wijst.
# Kleding en haar zijn eigen vormen over het lichaam. Daarna wordt elke figuur vereenvoudigd voor de browser.
# Alles staat in modelmaat (zie foto_maten.py): X = lengte van het schip, Y = de diepte in, Z = omhoog.
import bpy, math, time, json, hashlib
import numpy as np
from mathutils import Vector, Matrix, noise as ruis
from mathutils.bvhtree import BVHTree
import foto_maten as F

KAST = bpy.app.driver_namespace.setdefault('vig_lijven', {})        # lichamen, blijven bewaard tussen twee bouwbeurten
KLAAR = bpy.app.driver_namespace.setdefault('vig_figuren', {})      # kant-en-klare figuren, op inhoud van de opgave
D2R = math.pi / 180

# De museumfiguren zijn slanker dan het standaardlichaam: (schouders en romp, dikte van armen, dikte van benen, romp van opzij).
SLANK = {'man': (.96, .98, .94, .96), 'vrouw': (.90, .95, .92, .79), 'kind': (.96, .96, .96, .97), 'bemanning': (.89, .88, .88, .92),
         'zitter': (.99, 1.04, 1.0, 1.04), 'ligger': (1.03, 1.04, 1.02, 1.20)}

AFRIKA, EUROPA = dict(african=1., asian=0., caucasian=0.), dict(african=0., asian=0., caucasian=1.)
SOORT = {
    'man': dict(gender=1., age=.5, muscle=.64, weight=.40, proportions=.66, race=AFRIKA),
    'vrouw': dict(gender=0., age=.46, muscle=.55, weight=.43, proportions=.70, cupsize=.34, firmness=.75, race=AFRIKA),
    'zitter': dict(gender=1., age=.52, muscle=.66, weight=.46, proportions=.62, race=AFRIKA),
    'ligger': dict(gender=1., age=.5, muscle=.92, weight=.44, proportions=.62, race=AFRIKA),
    'kind': dict(gender=1., age=.17, muscle=.50, weight=.40, proportions=.5, race=AFRIKA),
    'bemanning': dict(gender=1., age=.60, muscle=.50, weight=.36, proportions=.62, race=EUROPA),
}


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def norm(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-9)


def alb(*c):
    """Kleur zoals op de foto in het volle licht (0-255) -> verfkleur. Zie de beeldkromme in make_textures.py."""
    c = np.asarray(c, float) / 255
    l = np.where(c > .04045, ((c + .055) / 1.055) ** 2.4, c / 12.92)
    return -np.log(1 - .985 * l) / 2.1


# ------------------------------------------------------------------ lichamen
def punt_normalen(v, f):
    f = np.asarray(f)
    n = np.zeros_like(v)
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    fn = np.cross(b - a, c - a)
    if f.shape[1] == 4:
        d = v[f[:, 3]]
        fn = fn + np.cross(c - a, d - a)
    for k in range(f.shape[1]):
        np.add.at(n, f[:, k], fn)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def verfijn(v, f, *extra, glad=True):
    """Eén stap Catmull-Clark op vierhoeken. extra: velden per punt die lineair meegaan."""
    f = np.asarray(f)
    n = len(v)
    e = np.concatenate([np.stack([f[:, k], f[:, (k + 1) % 4]], 1) for k in range(4)])
    es = np.sort(e, 1)
    uniek, terug, tel = np.unique(es, axis=0, return_inverse=True, return_counts=True)
    terug = terug.reshape(-1)
    m = len(f)
    fp = v[f].mean(1)
    em = v[uniek].mean(1)
    rand = tel == 1
    if glad:
        som = np.zeros((len(uniek), 3))
        np.add.at(som, terug, np.tile(fp, (4, 1)))
        ep = np.where(rand[:, None], em, (v[uniek].sum(1) + som) / 4)
        val = np.zeros(n)
        np.add.at(val, f.ravel(), 1)
        fs, rs = np.zeros((n, 3)), np.zeros((n, 3))
        np.add.at(fs, f.ravel(), np.repeat(fp, 4, 0))
        ev = np.zeros(n)
        for k in (0, 1):
            np.add.at(rs, uniek[:, k], em)
            np.add.at(ev, uniek[:, k], 1)
        q = np.maximum(val, 1)[:, None]
        vp = (fs / q + 2 * rs / np.maximum(ev, 1)[:, None] + (q - 3) * v) / q
        rv = np.zeros((n, 3))
        rn = np.zeros(n)
        for k in (0, 1):
            np.add.at(rv, uniek[rand, k], v[uniek[rand, 1 - k]])
            np.add.at(rn, uniek[rand, k], 1)
        vp = np.where((rn > 0)[:, None], rv / np.maximum(rn, 1)[:, None] / 4 + .75 * v, vp)
        vp = np.where((val > 0)[:, None], vp, v)
    else:
        ep, vp = em, v
    uit = [np.concatenate([vp, ep, fp])]
    for x in extra:
        uit.append(np.concatenate([x, x[uniek].mean(1), x[f].mean(1)]))
    k = terug.reshape(4, m).T
    nf = np.concatenate([np.stack([f[:, i], n + k[:, i], n + len(uniek) + np.arange(m), n + k[:, (i - 1) % 4]], 1) for i in range(4)])
    return [uit[0], nf] + uit[1:]


def lichaam(soort):
    """Lichaam in rusthouding, op lengte 1, met gewichten per bot. Voeten op z = 0, gezicht naar -Y."""
    opgave = json.dumps([SOORT[soort], SLANK[soort], VERSIE], sort_keys=True)
    if soort in KAST and KAST[soort].get('opgave') == opgave:
        return KAST[soort]
    from bl_ext.blender_org.mpfb.services.humanservice import HumanService
    from bl_ext.blender_org.mpfb.services.targetservice import TargetService
    d = TargetService.get_default_macro_info_dict()
    d.update(SOORT[soort])
    ob = HumanService.create_human(macro_detail_dict=d, mask_helpers=False, scale=.1)
    rig = HumanService.add_builtin_rig(ob, 'game_engine')
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    n = len(me.vertices)
    assert n == 19158, 'MPFB 2.0.18 met het volledige hm08-lichaam vereist'
    co = np.empty(n * 3)
    me.vertices.foreach_get('co', co)
    ev.to_mesh_clear()
    co = co.reshape(-1, 3)
    bn = [b.name for b in rig.data.bones]
    ouder = [bn.index(b.parent.name) if b.parent else -1 for b in rig.data.bones]
    kop = np.array([b.head_local for b in rig.data.bones])
    staart = np.array([b.tail_local for b in rig.data.bones])
    gi = {g.index: g.name for g in ob.vertex_groups}
    W = np.zeros((n, len(bn)))
    groep = {}
    for v in ob.data.vertices:
        for g in v.groups:
            nm = gi[g.group]
            if g.weight > 0:
                if nm in bn:
                    W[v.index, bn.index(nm)] = g.weight
                elif not nm.startswith('joint'):
                    groep.setdefault(nm, []).append(v.index)
    W /= W.sum(1, keepdims=True)
    vl = np.array([tuple(p.vertices) if len(p.vertices) == 4 else (*p.vertices, p.vertices[-1]) for p in ob.data.polygons])
    for o in (ob, rig):
        dat = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        (bpy.data.meshes if isinstance(dat, bpy.types.Mesh) else bpy.data.armatures).remove(dat)
    z0, H = co[:13380, 2].min(), np.ptp(co[:13380, 2])
    s = lambda p: (p - np.array([0, 0, z0])) / H
    co, kop, staart = s(co), s(kop), s(staart)
    # romp en ledematen slanker, hoofd blijft gelijk
    fr, fa, fb, fd = SLANK[soort]
    # de bemanning heeft een lang, smal gezicht
    hs = .90 if soort == 'bemanning' else 1.
    smal = lambda p: p * np.stack([1 - (1 - hs) * smooth(.862, .885, p[:, 2]), np.ones(len(p)), np.ones(len(p))], 1) * np.stack([1 - (1 - fr) * smooth(.875, .825, p[:, 2]), 1 - (1 - fd) * smooth(.875, .825, p[:, 2]) * smooth(.02, .16, p[:, 2]), np.ones(len(p))], 1)
    ruw = dict(i={b: k for k, b in enumerate(bn)}, kop=kop)
    lg_ = ligging(ruw, co, W)
    for naam, fk in (('arm', fa), ('been', fb)):
        for k_ in 'lr':
            q = lg_[naam + '_' + k_]
            hand = smooth(2.02, 1.85, q['t']) if naam == 'arm' else smooth(2.0, 1.8, q['t'])
            co = co - q['rv'] * ((1 - fk) * smooth(.35, .75, q['w']) * hand)[:, None]
    co, kop, staart = smal(co), smal(kop), smal(staart)
    lijf = vl[(vl.max(1) < 13380)]
    # binnenkant van mond en neus weglaten: vlakken die naar alle kanten dicht tegen iets aan kijken
    tree = BVHTree.FromPolygons([tuple(p) for p in co[:13380]], [tuple(q) for q in lijf])
    nv = punt_normalen(co[:13380], lijf)
    c, fn = co[lijf].mean(1), nv[lijf].mean(1)
    binnen = np.zeros(len(lijf), bool)
    for i in np.nonzero(c[:, 2] > .84)[0]:
        q, m = Vector(c[i]), Vector(fn[i]).normalized()
        a = m.orthogonal().normalized()
        b = m.cross(a)
        raak = sum(tree.ray_cast(q + m * 1.2e-3, r.normalized(), .05)[0] is not None
                   for r in (m, m + a * .7, m - a * .7, m + b * .7, m - b * .7))
        binnen[i] = raak >= 5
    lijf = lijf[~binnen]
    ogen = vl[(vl.min(1) >= 14598) & (vl.max(1) <= 14741)]
    pak = vl[(vl.min(1) >= 15328) & (vl.max(1) <= 18001)] - 15328
    pv, pf, pw = verfijn(co[15328:18002], pak, W[15328:18002])
    L = dict(opgave=opgave, bn=bn, ouder=ouder, kop=kop, staart=staart,
             v=co[:14742], W=W[:14742], lijf=lijf, ogen=ogen, groep={k: np.array(g) for k, g in groep.items()},
             pv=pv, pf=pf, pw=pw, i={b: k for k, b in enumerate(bn)})
    L['n'] = punt_normalen(L['v'], lijf)
    L['pn'] = punt_normalen(pv, pf)
    L['par'], L['ppar'] = ligging(L, L['v'], L['W']), ligging(L, pv, pw)
    KAST[soort] = L
    print('lichaam %-10s heup %.3f knie %.3f schouder %.3f nek %.3f' % (
        soort, kop[L['i']['thigh_l']][2], kop[L['i']['calf_l']][2], kop[L['i']['upperarm_l']][2], kop[L['i']['neck_01']][2]))
    return L


def ligging(L, v, W):
    """Plaats van elk punt langs been (0 heup, 1 knie, 2 enkel) en arm (0 schouder, 1 elleboog, 2 pols), en de hoek eromheen."""
    i, k = L['i'], L['kop']
    uit = {}
    for naam, (a, b, c), rest in (('been', ('thigh', 'calf', 'foot'), ('ball',)),
                                  ('arm', ('upperarm', 'lowerarm', 'hand'),
                                   tuple('%s_0%d' % (f, j) for f in ('index', 'middle', 'ring', 'pinky', 'thumb') for j in (1, 2, 3)))):
        for s in 'lr':
            p0, p1, p2 = k[i[a + '_' + s]], k[i[b + '_' + s]], k[i[c + '_' + s]]
            d0, d1 = p1 - p0, p2 - p1
            l0, l1 = np.linalg.norm(d0), np.linalg.norm(d1)
            d0, d1 = d0 / l0, d1 / l1
            t0, t1 = (v - p0) @ d0 / l0, (v - p1) @ d1 / l1
            laag = (v - p1) @ (d0 + d1) > 0
            t = np.where(laag, 1 + t1, np.minimum(t0, 1.))
            ax = np.where(laag[:, None], p1 + d1 * ((v - p1) @ d1)[:, None], p0 + d0 * ((v - p0) @ d0)[:, None])
            r = v - ax
            d = np.where(laag[:, None], d1, d0)
            voor = np.array([0, -1., 0]) if naam == 'been' else np.array([0, 0, 1.])
            e1 = voor - d * (d @ voor)[:, None]
            e1 /= np.linalg.norm(e1, axis=1, keepdims=True)
            e2 = np.cross(d, e1)
            w = sum(W[:, i[x + '_' + s]] for x in (a, b, c) + rest)
            uit[naam + '_' + s] = dict(t=t, h=np.arctan2((r * e2).sum(1), (r * e1).sum(1)), r=np.linalg.norm(r, axis=1), rv=r, w=w)
    return uit


# ------------------------------------------------------------------ houding
def Rx(a):
    c, s = math.cos(a * D2R), math.sin(a * D2R)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def Ry(a):
    c, s = math.cos(a * D2R), math.sin(a * D2R)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def Rz(a):
    c, s = math.cos(a * D2R), math.sin(a * D2R)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def stand(yaw=0, voor=0, zij=0):
    """Draaiing: yaw 0 = gezicht naar de kijker, 90 = naar de boeg. voor = vooroverbuigen, zij = opzij hellen."""
    return Rz(yaw) @ Ry(zij) @ Rx(voor)


def om_as(as_, a):
    x, y, z = norm(as_)
    c, s = math.cos(a), math.sin(a)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * K + (1 - c) * K @ K


def tussenstand(A, B, t):
    q = Matrix(A.tolist()).to_quaternion().slerp(Matrix(B.tolist()).to_quaternion(), t)
    return np.array(q.to_matrix())


def loodrecht(a, d):
    return a - d * (a @ d)


def frame(d, p):
    d = norm(d)
    p = norm(loodrecht(np.asarray(p, float), d))
    return np.stack([d, p, np.cross(d, p)], 1)


def zwaai(a, b):
    """Kortste draaiing van richting a naar b."""
    a, b = norm(a), norm(b)
    k = np.cross(a, b)
    s, c = np.linalg.norm(k), a @ b
    if s < 1e-7:
        return np.eye(3) if c > 0 else om_as(Vector(a).orthogonal(), math.pi)
    return om_as(k / s, math.atan2(s, c))


def bol(p, L, u, v, teken):
    """Eindpunt van een lichaamsdeel met lengte L vanaf p, dat in de foto op (u, v) ligt.
    teken -1: naar de kijker toe, +1: ervan af. Is het te ver weg, dan ligt het deel vlak in beeld."""
    ys = np.linspace(p[1] - 1.05 * L, p[1] + 1.05 * L, 121)
    a, b = np.array(F.plek(u, v, ys[0])), np.array(F.plek(u, v, ys[-1]))
    q = a + (b - a) * np.linspace(0, 1, 121)[:, None]
    d = np.linalg.norm(q - p, axis=1) - L
    w = np.nonzero(np.sign(d[1:]) != np.sign(d[:-1]))[0]
    if len(w):
        j = w[0] if teken < 0 else w[-1]
        t = d[j] / (d[j] - d[j + 1])
        q = q[j] + (q[j + 1] - q[j]) * t
    else:
        q = q[np.argmin(np.abs(d))]
    return p + norm(q - p) * L


def houding(L, p):
    """Berekent per bot (draaiing, plaats van de kop). p: opgave met plaats en richtingen, alles in modelmaat."""
    s = p['lengte']
    i, K, st, ouder = L['i'], L['kop'] * s, L['staart'] * s, L['ouder']
    Rb, Rc, Rh = p['Rb'], p['Rc'], p['Rh']
    R = {}
    R['Root'] = R['pelvis'] = Rb
    for k, t in (('spine_01', .30), ('spine_02', .65), ('spine_03', 1.)):
        R[k] = tussenstand(Rb, Rc, t)
    R['neck_01'], R['head'] = tussenstand(Rc, Rh, .5), Rh
    pos = np.zeros((len(L['bn']), 3))
    pos[i['Root']] = np.asarray(p['bekken'], float) + Rb @ (K[i['Root']] - K[i['pelvis']])

    def zet(b):
        o = ouder[i[b]]
        if o >= 0:
            pos[i[b]] = pos[o] + R[L['bn'][o]] @ (K[i[b]] - K[o])
        return pos[i[b]]
    for b in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'head'):
        zet(b)
    for kant in 'lr':
        tk = 1 if kant == 'l' else -1
        # ---- been
        th, ca, fo, ba = ['%s_%s' % (x, kant) for x in ('thigh', 'calf', 'foot', 'ball')]
        h0, k0, e0, t0 = K[i[th]], K[i[ca]], K[i[fo]], K[i[ba]]
        h = zet(th)
        l1, l2 = np.linalg.norm(k0 - h0), np.linalg.norm(e0 - k0)
        b = p['been'][kant]
        kd = Rb @ stand(b.get('knie_yaw', 0)) @ np.array([0, -1., 0])       # waar de knieschijf heen wijst
        if 'enkel' in b:
            e = np.asarray(b['enkel'], float)
            d = e - h
            D = np.linalg.norm(d)
            if D > .998 * (l1 + l2):
                e = h + d / D * .998 * (l1 + l2)
                D = .998 * (l1 + l2)
            d = d / np.linalg.norm(d)
            a = (l1 * l1 - l2 * l2 + D * D) / (2 * D)
            r = math.sqrt(max(l1 * l1 - a * a, 0))
            if 'knie' in b:
                u, v = b['knie'][:2]
                m = h + d * a
                q = np.array(F.plek(u, v, m[1] + b.get('knie_y', 0)))
                w = loodrecht(q - m, d)
                kd = norm(loodrecht(kd, d)) * b.get('knie_voor', .5) + norm(w) * min(np.linalg.norm(w) / max(r, .02 * s), 1.5)
            kn = h + d * a + norm(loodrecht(kd, d)) * r
        else:
            kn = h + Rb @ norm(b['dij']) * l1
            e = kn + Rb @ norm(b['scheen']) * l2
        d1, d2 = norm(kn - h), norm(e - kn)
        buig = loodrecht(d1 - d2, d1)
        g = np.linalg.norm(buig)
        w = float(smooth(.06, .35, g))
        kv = norm(loodrecht(kd, d1)) * (1 - w) + (buig / max(g, 1e-9)) * w
        n0, n1 = norm(k0 - h0), norm(e0 - k0)
        voor = np.array([0, -1., 0])
        R[th] = frame(d1, kv) @ frame(n0, voor).T
        R[ca] = frame(d2, kv + 1e-3 * d1) @ frame(n1, voor).T
        zet(ca)
        zet(fo)
        if 'voet_yaw' in b:
            R[fo] = stand(b['voet_yaw'] - 2 * tk, b.get('voet_voor', 0), b.get('voet_zij', 0))
        else:
            R[fo] = R[ca] @ Rx(b.get('voet_voor', 0)) @ Rz(0)
        R[ba] = R[fo] @ Rx(b.get('teen', 0))
        zet(ba)
        # ---- arm
        cl, up, lo, ha, m1 = ['%s_%s' % (x, kant) for x in ('clavicle', 'upperarm', 'lowerarm', 'hand', 'middle_01')]
        a = p['arm'][kant]
        c = a.get('schouder', (0, 0))                                     # (omhoog, naar voren) in graden
        R[cl] = Rc @ Ry(-tk * c[0]) @ Rz(-tk * c[1])
        zet(cl)
        sp = zet(up)
        s0, el0, w0, m0 = K[i[up]], K[i[lo]], K[i[ha]], K[i[m1]]
        l1, l2 = np.linalg.norm(el0 - s0), np.linalg.norm(w0 - el0)
        if len(a['elleboog']) == 3 and not a.get('los'):
            ep = bol(sp, l1, *a['elleboog'])
        else:
            ep = sp + Rc @ norm(a['elleboog']) * l1
        if len(a['pols']) == 3 and not a.get('los'):
            wp = bol(ep, l2, *a['pols'])
        else:
            wp = ep + Rc @ norm(a['pols']) * l2
        n0, n1, n2 = norm(el0 - s0), norm(w0 - el0), norm(m0 - w0)
        d1, d2 = norm(ep - sp), norm(wp - ep)
        f0 = norm(loodrecht(n1, n0))
        buig = loodrecht(d2, d1)
        g = np.linalg.norm(buig)
        w = float(smooth(.08, .42, g))
        vf = zwaai(Rc @ n0, d1) @ Rc @ f0
        f1 = norm(loodrecht(vf, d1)) * (1 - w) + buig / max(g, 1e-9) * w
        R[up] = frame(d1, f1) @ frame(n0, f0).T
        R[lo] = frame(d2, f1 - 1e-3 * d1 if abs(f1 @ d2) < .97 else -d1) @ frame(n1, f0 if abs(f0 @ n1) < .97 else -n0).T
        dr = a.get('draai', 0) * tk * D2R
        R[lo] = om_as(d2, dr * .45) @ R[lo]
        zet(lo)
        zet(ha)
        R[ha] = om_as(d2, dr * .55) @ R[lo]
        if 'hand' in a:                                                   # richting van de hand in de foto
            hd = np.array(F.plek(a['hand'][0], a['hand'][1], pos[i[ha]][1] + a['hand'][2])) - pos[i[ha]]
            R[ha] = zwaai(R[ha] @ n2, hd) @ R[ha]
        elif 'knik' in a:                                                 # (buigen, opzij) van de pols in graden
            R[ha] = R[ha] @ om_as(np.cross(n2, L_palm(L, kant)), a['knik'] * D2R)
        # ---- vingers
        pn = L_palm(L, kant)
        krul = a.get('krul', .5)
        gm = norm(st[i['middle_01_' + kant]] - K[i['middle_01_' + kant]])
        for f, (g1, g2, g3) in (('index', (70, 85, 55)), ('middle', (76, 88, 55)), ('ring', (80, 88, 55)), ('pinky', (84, 86, 55))):
            o = R[ha]
            for j, gr in ((1, g1), (2, g2), (3, g3)):
                b_ = '%s_0%d_%s' % (f, j, kant)
                g0 = norm(st[i[b_]] - K[i[b_]])
                if j == 1 and f != 'middle':
                    o = o @ om_as(np.cross(g0, gm), .75 * math.acos(min(1., g0 @ gm)))
                ek = a.get('wijs', None) if f == 'index' and 'wijs' in a else krul
                o = o @ om_as(np.cross(g0, pn), gr * D2R * (ek + .06 * (f in ('ring', 'pinky')) * (krul < .9)))
                R[b_] = o
                zet(b_)
        o = R[ha]
        for j, gr in ((1, 18), (2, 34), (3, 40)):
            b_ = 'thumb_0%d_%s' % (j, kant)
            g0 = norm(st[i[b_]] - K[i[b_]])
            naar = norm(pn * .55 + norm(K[i['pinky_01_' + kant]] - K[i['index_01_' + kant]]))
            o = o @ om_as(np.cross(g0, naar), gr * D2R * min(krul * 1.15, 1.))
            R[b_] = o
            zet(b_)
    return R, pos


def L_palm(L, kant):
    """Richting waar de handpalm heen wijst, in rusthouding."""
    i, K = L['i'], L['kop']
    w = K[i['hand_' + kant]]
    n = norm(np.cross(K[i['index_01_' + kant]] - w, K[i['pinky_01_' + kant]] - w))
    return n if (L['staart'][i['thumb_03_' + kant]] - w) @ n > 0 else -n


def buig_punten(L, v, W, R, pos, s):
    """Punten in rusthouding (lengte 1) -> gebogen lichaam. Gemiddelde van lineair en duaal-quaternion mengen:
    geen ingeknepen gewrichten en ook geen bolle."""
    nb = len(L['bn'])
    v = v * s
    K = L['kop'] * s
    q = np.zeros((nb, 4))
    t = np.zeros((nb, 3))
    lin = np.zeros_like(v)
    for b, k in L['i'].items():
        r = R[b]
        t[k] = pos[k] - r @ K[k]
        qq = Matrix(r.tolist()).to_quaternion()
        q[k] = (qq.w, qq.x, qq.y, qq.z)
        w = W[:, k]
        a = w > 0
        lin[a] += w[a, None] * (v[a] @ r.T + t[k])
    # duaal deel: .5 * t * q
    d = np.empty((nb, 4))
    d[:, 0] = -.5 * (t * q[:, 1:]).sum(1)
    d[:, 1:] = .5 * (t * q[:, :1] + np.cross(t, q[:, 1:]))
    hoofd = np.argmax(W, 1)
    teken = np.sign((q[hoofd][:, None, :] * q[None]).sum(2))
    teken[teken == 0] = 1
    ww = W * teken
    Q, D = ww @ q, ww @ d
    n = np.linalg.norm(Q, axis=1, keepdims=True)
    Q, D = Q / n, D / n
    w0, x = Q[:, :1], Q[:, 1:]
    r = v + 2 * np.cross(x, np.cross(x, v) + w0 * v)
    tr = 2 * (w0 * D[:, 1:] - D[:, :1] * x + np.cross(x, D[:, 1:]))
    return .5 * lin + .5 * (r + tr)


# ------------------------------------------------------------------ verf
HUID, HUID_DIEP, HUID_LICHT = alb(74, 39, 25), alb(42, 17, 8), alb(112, 72, 56)
KROES, KROES_LICHT = alb(13, 10, 9), alb(30, 25, 22)
BLANK, BLANK_DIEP, BLANK_ROOD = alb(249, 230, 218), alb(196, 150, 130), alb(212, 142, 130)
HAAR, HAAR_LICHT, ZWART, ZWART_LICHT = alb(58, 32, 28), alb(112, 74, 66), alb(30, 23, 23), alb(74, 62, 60)
HEMD, HEMD_DIEP = alb(240, 230, 213), alb(122, 98, 76)
BROEK, BROEK_DIEP, BROEK_LICHT = alb(45, 53, 44), alb(14, 16, 12), alb(124, 132, 114)
LAARS, LAARS_LICHT = alb(16, 12, 10), alb(40, 34, 29)


def mengk(a, b, t):
    t = np.asarray(t, float)[..., None]
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


def ruisveld(p, schaal, zaad, stap=1):
    """Vloeiende ruis -1..1 per punt. schaal: aantal bobbels per lengte, per as."""
    q = np.asarray(p) * np.asarray(schaal, float) + np.array([zaad * 3.17 % 50, zaad * 7.31 % 50, zaad * 1.93 % 50])
    return np.array([ruis.noise(Vector(x)) for x in q])


def holte(v, n, f, stappen=2):
    """Holtes positief, bolle delen negatief, geschaald naar ongeveer -1..1."""
    f = np.asarray(f)
    e = np.unique(np.sort(np.concatenate([np.stack([f[:, k], f[:, (k + 1) % f.shape[1]]], 1) for k in range(f.shape[1])]), 1), axis=0)
    tel = np.zeros(len(v))
    som = np.zeros_like(v)
    ln = np.zeros(len(v))
    d = np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1)
    for a, b in ((0, 1), (1, 0)):
        np.add.at(som, e[:, a], v[e[:, b]])
        np.add.at(tel, e[:, a], 1)
        np.add.at(ln, e[:, a], d)
    q = np.maximum(tel, 1)
    k = ((som / q[:, None] - v) * n).sum(1) / np.maximum(ln / q, 1e-6)
    for _ in range(stappen):
        s2 = np.zeros(len(v))
        for a, b in ((0, 1), (1, 0)):
            np.add.at(s2, e[:, a], k[e[:, b]])
        k = .5 * k + .5 * s2 / q
    return np.clip(k / .16, -1, 1)


# ------------------------------------------------------------------ schillen
class Schillen:
    """Verzamelt de lagen van een figuur: punten, vlakken, kleur per punt, soort verf en hoeveel detail blijft."""

    def __init__(s):
        s.v, s.f, s.k, s.m, s.d, s.q, s.n = [], [], [], [], [], [], 0
        s.vast = []                       # (punten, vlakken, uv per hoek, kleur per punt): blijft zoals het is

    def voeg(s, v, f, kl, soort, detail, aantal=0):
        v = np.asarray(v, float)
        f = np.asarray(f, int)
        if f.shape[1] == 3:
            f = np.concatenate([f, f[:, 2:]], 1)
        s.v.append(v)
        s.f.append(f + s.n)
        s.k.append(np.broadcast_to(np.asarray(kl, float), (len(v), 3)))
        s.m.append(np.full(len(f), soort))
        s.d.append(np.broadcast_to(np.asarray(detail, float), (len(v),)))
        s.q.append(aantal)
        s.n += len(v)


def laag(v, n, W, f, kies, uit, kl, rand=.010):
    """Stuk van een lichaam als aparte schil in rusthouding. uit: dikte per punt. Randen klappen naar binnen om."""
    f = np.asarray(f)[kies]
    gebr = np.unique(f)
    nieuw = np.full(len(v), -1)
    nieuw[gebr] = np.arange(len(gebr))
    g = nieuw[f]
    uit = np.broadcast_to(np.asarray(uit, float), (len(v),))[gebr]
    kl = np.broadcast_to(np.asarray(kl, float), (len(v), 3))[gebr]
    p = v[gebr] + n[gebr] * uit[:, None]
    w = W[gebr]
    if rand:
        e = np.concatenate([np.stack([g[:, k], g[:, (k + 1) % 4]], 1) for k in range(4)])
        e = e[e[:, 0] != e[:, 1]]
        sl = np.sort(e, 1)
        _, terug, tel = np.unique(sl, axis=0, return_inverse=True, return_counts=True)
        e = e[tel[terug.reshape(-1)] == 1]
        if len(e):
            r = np.unique(e)
            k2 = np.full(len(p), -1)
            k2[r] = len(p) + np.arange(len(r))
            p = np.concatenate([p, v[gebr][r] + n[gebr][r] * (uit[r] - rand)[:, None]])
            w = np.concatenate([w, w[r]])
            kl = np.concatenate([kl, kl[r] * .8])
            g = np.concatenate([g, np.stack([e[:, 1], e[:, 0], k2[e[:, 0]], k2[e[:, 1]]], 1)])
    return p, w, g, kl


def bolle_omtrek(p):
    p = p[np.lexsort((p[:, 1], p[:, 0]))]

    def half(q):
        h = []
        for x in q:
            while len(h) > 1 and np.cross(h[-1] - h[-2], x - h[-2]) <= 0:
                h.pop()
            h.append(x)
        return h[:-1]
    return np.array(half(p) + half(p[::-1]))


def wikkel(P, Rm, o, s, z_boven, z_onder, rijen=6, seg=40, marge=.008, zaad=1, plooi=.006, rafel=.006, wijd=0., dik=.010, vorm=0., bol=0., rond=0.):
    """Doek rond een deel van het lichaam: per hoogte de bolle omtrek van de punten, met plooien en een ongelijke zoom.
    P: punten in de ruimte. Rm, o: draaiing en plaats van het bekken of de borst. Hoogtes in lichaamslengte ten opzichte van o."""
    q = (P - o) @ Rm / s
    rng = np.random.default_rng(zaad)
    h = np.arange(seg) / seg * math.tau
    fase = rng.uniform(0, math.tau, 8)
    golf = lambda n, k: np.sin(n * h + fase[k])
    vouw = (.45 * golf(5, 0) + .35 * golf(9, 1) + .30 * golf(14, 2) + .2 * golf(3, 3))
    zoom = rafel * (.6 * golf(4, 4) + .5 * golf(7, 5) + .5 * golf(11, 6))
    zoom_b = rafel * .35 * (golf(3, 7) + golf(8, 2))
    uit, vorige = [], None
    for k in range(rijen + 1):
        t = k / rijen
        z = z_boven + (z_onder - z_boven) * t
        a = q[np.abs(q[:, 2] - z) < .020][:, :2]
        if len(a) < 6:
            a = q[np.argsort(np.abs(q[:, 2] - z))[:24]][:, :2]
        hl = bolle_omtrek(a)
        c = (hl.max(0) + hl.min(0)) / 2
        if vorige is not None:
            c = .5 * c + .5 * vorige
        vorige = c
        r = np.zeros(seg)
        e0, e1 = hl - c, np.roll(hl, -1, 0) - c
        for i, a_ in enumerate(h):
            u = np.array([math.cos(a_), math.sin(a_)])
            m = np.array([-u[1], u[0]])
            d0, d1 = e0 @ m, e1 @ m
            j = (d0 * d1 <= 0) & (np.abs(d0 - d1) > 1e-12)
            x = (e0 @ u) + ((e1 - e0) @ u) * np.where(j, d0 / np.where(j, d0 - d1, 1), 0)
            r[i] = max(np.where(j, x, 0).max(), .02)
        r = np.maximum(r, (np.roll(r, 1) + r + np.roll(r, -1)) / 3)
        if vorm:
            # verste punt van het lichaam zelf per richting: dan blijft het dal tussen twee rondingen half bestaan
            ah = np.arctan2(a[:, 1] - c[1], a[:, 0] - c[0]) % math.tau
            ar = np.hypot(a[:, 0] - c[0], a[:, 1] - c[1])
            e_ = np.array([max(ar[np.abs((ah - x + math.pi) % math.tau - math.pi) < .16].max(initial=0), .75 * r_) for x, r_ in zip(h, r)])
            e_ = (np.roll(e_, 1) + 2 * e_ + np.roll(e_, -1)) / 4
            r = r * (1 - vorm) + np.minimum(e_, r) * vorm
        r += marge * (.35 + .65 * min(1., 3 * t)) + wijd * t + bol * math.sin(math.pi * min(1, .15 + .85 * t)) + plooi * (.25 + .75 * t) * vouw
        r -= rond * math.exp(-t / .09)
        uit.append((c, r, z + zoom_b * (1 - t) + zoom * t))
    ringen = []

    def ring(c, r, z):
        return np.stack([c[0] + r * np.cos(h), c[1] + r * np.sin(h), np.broadcast_to(z, (seg,))], 1)
    c, r, z = uit[0]
    ringen.append(ring(c, r - dik, z - .004))
    for c, r, z in uit:
        ringen.append(ring(c, r, z))
    ringen.append(ring(c, r - dik, z + .004))
    v = np.concatenate(ringen)
    n = len(ringen)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(seg), indexing='ij')
    i, j = i.ravel(), j.ravel()
    j2 = (j + 1) % seg
    f = np.stack([i * seg + j, (i + 1) * seg + j, (i + 1) * seg + j2, i * seg + j2], 1)
    diep = np.concatenate([np.full(seg, .9)] + [np.clip(.35 - .9 * vouw * (.3 + .7 * k / rijen), 0, 1) for k in range(rijen + 1)] + [np.full(seg, .9)])
    # textuur: rondom de tegel, naad achter (hoek 90 graden = rug). Hoogte in dezelfde maat als de omtrek.
    om = np.median([r.mean() for _, r, _ in uit]) * math.tau
    a0 = (j / seg - .25) % 1.
    a1 = a0 + 1 / seg
    hg = np.concatenate([[0]] + [[(z_boven - z_onder) * k / rijen] for k in range(rijen + 1)] + [[(z_boven - z_onder)]])
    uv = np.stack([np.stack([a0, hg[i] / om], 1), np.stack([a0, hg[i + 1] / om], 1), np.stack([a1, hg[i + 1] / om], 1), np.stack([a1, hg[i] / om], 1)], 1)
    return o + (v * s) @ Rm.T, f, uv, diep


def doek_uv(uv, wit, zaad):
    """Van (rondom 0..1, omlaag in omtrekken) naar een plek in details.png."""
    x, y, w, h = F.DOEK_PLEK['wit' if wit else 'roze']
    rng = np.random.default_rng(zaad)
    a, b = uv[..., 0], uv[..., 1] * w
    if rng.random() < .5:
        a = 1 - a
    b = b + rng.uniform(0, max(h - 2 - b.max(), 0))
    return np.stack([(x + 1 + a * (w - 2)) / F.DETAILS_B, 1 - (y + 1 + np.minimum(b, h - 2)) / F.DETAILS_H], -1)


def dikker(L, romp=0., been=0.):
    """Voller lichaam: de huid schuift naar buiten, behalve bij hoofd, handen en voeten."""
    arm, ta, _, bn, tb, _ = kies_deel(L, L['par'], L['W'])
    z = L['v'][:, 2]
    op = (1 - smooth(.80, .86, z) * (arm < .3)) * (1 - smooth(1.55, 1.85, ta) * smooth(.3, .6, arm)) * (1 - smooth(1.55, 1.9, tb) * smooth(.3, .6, bn))
    w = smooth(.3, .6, bn)
    uit = op * (romp * (1 - w) + been * w)
    N = dict(L)
    N['v'] = L['v'] + L['n'] * uit[:, None]
    N['n'] = punt_normalen(N['v'], L['lijf'])
    return N


def liggend(soort, hoofd=.89):
    """Lichaam voor wie ligt: van bovenaf het hoofd gezien telt een hoge borstkas, met smalle heupen en een kleiner hoofd, zoals bij de
    beeldjes in het museum."""
    naam = 'lig_%s_%.2f' % (soort, hoofd)
    B = lichaam(soort)
    if naam in KAST and KAST[naam]['opgave'] == B['opgave']:
        return KAST[naam]
    L = dict(B)
    arm = np.zeros(len(B['v']))
    for b, k in B['i'].items():
        if any(w in b for w in ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')):
            arm += B['W'][:, k]
    v = B['v'].copy()
    x, y, z = v.T
    romp = 1 - smooth(.15, .60, arm)
    borst = smooth(.60, .69, z) * smooth(.865, .80, z) * romp
    heup = smooth(.40, .47, z) * smooth(.63, .57, z) * romp
    yb, yh = B['kop'][B['i']['spine_03']][1], B['kop'][B['i']['pelvis']][1]
    y = yb + (y - yb) * (1 + (.20 if soort == 'ligger' else .08) * borst)
    y = yh + (y - yh) * (1 - .12 * heup)
    x = x * (1 + .05 * borst - .09 * heup)
    h0 = B['kop'][B['i']['head']]
    w = (1 - hoofd) * smooth(.862, .890, z)
    if soort == 'vrouw':                                                 # in het museum hebben ze allemaal brede schouders
        x, y = x * (1 + .13 * (1 - w)), y * 1.10
    L['v'] = np.stack([x * (1 - w), h0[1] + (y - h0[1]) * (1 - w), .866 + (z - .866) * (1 - w)], 1)
    L['n'] = punt_normalen(L['v'], B['lijf'])
    KAST[naam] = L
    return L


# ------------------------------------------------------------------ figuur samenstellen
def gezicht(L, donker):
    """Verf van hoofd en ogen, in rusthouding: huid, lippen, wenkbrauwen, oogkassen."""
    v = L['v']
    og = [v[L['groep']['helper-%s-eye' % s]].mean(0) for s in 'lr']
    basis = np.tile(HUID if donker else BLANK, (len(v), 1))
    h = holte(v, L['n'], L['lijf'])
    if donker:
        basis = mengk(basis, HUID_DIEP, np.clip(h * 1.3, 0, 1) * .9)
        basis = mengk(basis, HUID_LICHT, np.clip(-h, 0, 1) * .42)
    else:
        basis = mengk(basis, BLANK_DIEP, np.clip(h, 0, 1) * .8)
    lip = np.zeros(len(v))
    lip[L['groep']['lips']] = 1
    basis = mengk(basis, alb(96, 48, 40) if donker else BLANK_ROOD, lip * .75)
    for e in og:
        d = v - e
        voor = d[:, 1] < .012
        kas = np.exp(-((d[:, 0] / .0115) ** 2 + ((d[:, 2] - .001) / .0062) ** 2)) * voor
        basis = mengk(basis, HUID_DIEP * .8 if donker else alb(128, 84, 70), np.clip(kas * (.55 if donker else .85), 0, 1))
        x = d[:, 0] * np.sign(e[0])
        boog = .0112 + .0016 * np.cos(np.clip((x - .002) / .014, -1.4, 1.4) * 1.3) - .0010
        wb = np.exp(-((d[:, 2] - boog) / (.0020 if donker else .0027)) ** 2) * smooth(-.0135, -.009, x) * smooth(.0175, .012, x) * voor
        basis = mengk(basis, KROES * .8 if donker else HAAR * .9, np.clip(wb * (.75 if donker else 1.15), 0, 1))
    if not donker:
        # ingevallen wangen: een donkere lijn van het oor naar de mondhoek, en schaduw onder de kaak
        for e in og:
            sx = np.sign(e[0])
            a_, b_ = e + np.array([sx * .024, .040, -.018]), e + np.array([-sx * .004, -.004, -.037])
            t_ = np.clip(((v - a_) @ (b_ - a_)) / ((b_ - a_) @ (b_ - a_)), 0, 1)
            q_ = np.linalg.norm(v - a_ - t_[:, None] * (b_ - a_), axis=1)
            basis = mengk(basis, BLANK_DIEP * .80, .72 * np.exp(-(q_ / .0062) ** 2) * (v[:, 0] * sx > 0) * (1 - .35 * t_))
        onder_ = np.clip(-L['n'][:, 2], 0, 1) * smooth(.905, .885, v[:, 2]) * smooth(.84, .86, v[:, 2])
        basis = mengk(basis, BLANK_DIEP * .85, .6 * onder_)
        # blos op wangen en neus, stoppels langs de kaak
        for e in og:
            d = v - (e + np.array([np.sign(e[0]) * .006, -.004, -.021]))
            basis = mengk(basis, BLANK_ROOD, .28 * np.exp(-(d ** 2).sum(1) / .011 ** 2))
    # ogen
    for e in og:
        k = np.linalg.norm(v[14598:14742] - e, axis=1) < .02
        idx = 14598 + np.nonzero(k)[0]
        d = v[idx] - e
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        a = -d[:, 1]
        wit = alb(150, 126, 108) if donker else alb(236, 226, 214)
        basis[idx] = np.where((a > .90)[:, None], alb(22, 13, 9) if donker else alb(60, 44, 34), wit)
    return basis


def kap(L, dik, krul, zaad, slaap=0., wijk=0., zwart=False):
    """Haar als kapje over de schedel. dik: gemiddelde dikte. slaap: hoever het voor de oren naar beneden loopt. wijk: wijkende haarlijn."""
    v, n = L['v'], L['n']
    sc = np.zeros(len(v), bool)
    sc[L['groep']['scalp']] = True
    oor = np.zeros(len(v), bool)
    oor[L['groep']['ears']] = True
    z = v[:, 2]
    # haarlijn: voorhoofd, slaap, boven het oor, nek (diepte y ten opzichte van het oog -> onderkant van het haar)
    ey, ez = v[L['groep']['helper-l-eye']].mean(0)[1:]
    lijn_ = ez + np.interp(v[:, 1] - ey, [-.02, .004, .022, .040, .060, .085, .11], [.036, .031, .020, .004, .004, -.020, -.030]) + wijk * smooth(.050, .010, v[:, 1] - ey)
    sc |= (~oor) & (z > lijn_) & (z > .86)
    if slaap:
        # bakkebaarden en nek
        ex = np.abs(v[L['groep']['helper-l-eye']].mean(0)[0])
        ey = v[L['groep']['helper-l-eye']].mean(0)[1]
        sc |= (~oor) & (np.abs(v[:, 0]) > ex + .017) & (v[:, 1] > ey + .020) & (v[:, 1] < ey + .055) & (z > .915 - slaap) & (z < .97)
        sc |= (~oor) & (v[:, 1] > ey + .070) & (z > .885) & (z < .97)
    f = L['lijf']
    kies = sc[f].all(1)
    # dikte loopt naar de rand toe af
    af = np.where(sc, 1., 0.)
    for _ in range(3):
        g = np.zeros(len(v))
        t = np.zeros(len(v))
        m = af[f].mean(1)
        for k in range(4):
            np.add.at(g, f[:, k], m)
            np.add.at(t, f[:, k], 1)
        af = np.where(sc, g / np.maximum(t, 1), 0)
    top = smooth(.93, .985, z)
    ru = np.zeros(len(v))
    ix = np.unique(f[kies])
    if krul:
        ru[ix] = .85 * ruisveld(v[ix], (105, 105, 105), zaad) + .35 * ruisveld(v[ix], (210, 210, 210), zaad + 5)
    else:
        # gekamd haar: groeven van voorhoofd naar achteren
        ru[ix] = .42 * ruisveld(v[ix], (130, 22, 40), zaad)
    uit = np.maximum(dik * (.40 + .60 * smooth(.55, 1., af)) * (1 + (.25 if krul else .55) * top) * (1 + ru), .0016 if krul else .0022)
    licht = np.clip(.30 + .8 * ru, 0, 1)
    a, b = (ZWART, ZWART_LICHT) if zwart else (HAAR, HAAR_LICHT)
    kl = mengk(KROES, KROES_LICHT, licht) if krul else mengk(a, b, np.clip(.12 + 1.3 * ru, 0, 1))
    return kies, uit, kl


def kies_deel(L, par, W):
    i = L['i']
    arm = np.maximum(par['arm_l']['w'], par['arm_r']['w'])
    t_arm = np.where(par['arm_l']['w'] >= par['arm_r']['w'], par['arm_l']['t'], par['arm_r']['t'])
    been = np.maximum(par['been_l']['w'], par['been_r']['w'])
    ln = par['been_l']['w'] >= par['been_r']['w']
    t_been = np.where(ln, par['been_l']['t'], par['been_r']['t'])
    h_been = np.where(ln, par['been_l']['h'], par['been_r']['h'])
    h_arm = np.where(par['arm_l']['w'] >= par['arm_r']['w'], par['arm_l']['h'], par['arm_r']['h'])
    return arm, t_arm, h_arm, been, t_been, h_been


def kleed_bemanning(L, zaad, S, zet, detail=1., verf=1., vest=None, p_zoom=.545):
    """Hemd met opgestroopte mouwen, kuitbroek en laarzen, over het gladde pak heen. p_zoom: hoogte van de zoom van het hemd."""
    v, n, W, f = L['pv'], L['pn'], L['pw'], L['pf']
    arm, ta, ha, been, tb, hb = kies_deel(L, L['ppar'], W)
    z, y = v[:, 2], v[:, 1]
    r1 = ruisveld(v, (17, 17, 6.5), zaad)
    r2 = ruisveld(v, (34, 34, 15), zaad + 3)
    rib = lambda r: (1 - np.abs(np.clip(r * 1.6, -1, 1)))                      # scherpe rug, ronde dalen
    opm = arm > .45
    # hemd
    hals = z - .42 * y
    op_ = p_zoom - .5385                                                  # hoeveel de zoom van het hemd hoger zit
    m_hemd = np.where(opm, ta < 1.36, (z > .532 + op_) & (hals < .872))
    plooi = .60 * rib(r1) + .40 * rib(r2) - .5
    los = smooth(.72, .57 + op_, z) * (1 - smooth(.30, .50, arm))
    uit = .0040 + .0018 * los + plooi * (.0088 + .004 * los)
    mouw = smooth(.05, .45, ta) * smooth(.35, .55, arm)
    ring_ = np.sin(ta * 34 + 1.4 * np.sin(ha + zaad) + 3 * r1)
    uit = uit * (1 - mouw) + mouw * (.0044 + .0032 * smooth(.35, .9, ta) + .0022 * ring_ * smooth(.45, .85, ta) + .0080 * plooi)
    rol = smooth(1.225, 1.250, ta) * smooth(.35, .55, arm)
    uit = np.where(rol > 0, uit * (1 - rol) + rol * (.0105 + .0022 * np.sin(ta * 130 + ha)), uit)
    diep = np.clip(.30 - 2.1 * plooi - .40 * ring_ * mouw * smooth(.45, .85, ta), 0, 1)
    oksel = np.exp(-((ta - .16) / .16) ** 2) * smooth(.12, .4, arm) * smooth(.80, .74, z) * .55
    kl = mengk(HEMD, HEMD_DIEP, np.clip(diep ** 1.4 * .74 + oksel, 0, .9))
    if vest:                                                              # donker vest over het hemd, de mouwen blijven licht
        kl = mengk(kl, kl * np.array(vest), 1 - smooth(.25, .45, arm))
    hoek_ = np.arctan2(v[:, 0], -y)
    zoom = smooth(.552 + op_, .536 + op_, z) * (1 - smooth(.3, .5, arm))
    uit = uit + zoom * (.002 + .003 * np.sin(26 * hoek_ + zaad))
    uit = np.where((z < .60 + op_) & (arm < .3), np.maximum(uit, .0048), uit)

    def rechte_zoom(m, bij, naar):
        """Zet de punten op de rand van een kledingstuk op één lijn, anders volgt de zoom de zigzag van het net."""
        fm = m[f].all(1)
        rand_ = np.zeros(len(v), bool)
        rand_[np.unique(f[fm])] = True
        buiten = np.zeros(len(v), bool)
        buiten[np.unique(f[~fm])] = True
        w_ = v.copy()
        r_ = rand_ & buiten & bij
        w_[r_, 2] = naar[r_]
        return w_
    v_ = rechte_zoom(m_hemd, (z < .60 + op_) & (arm < .3), p_zoom + .0022 * np.sin(5 * hoek_ + zaad) + .0014 * np.sin(11 * hoek_ + 2 * zaad))
    zet(laag(v_, n, W, f, m_hemd[f].all(1), uit, kl * verf, .013), 1, .48)
    # broek
    m_broek = ((z < .585 + op_) & (been < .5) & ~opm & (z > .40)) | ((been >= .5) & (tb < 1.19) & (z < .585 + op_))
    bol_ = np.exp(-((tb - .95) / .27) ** 2)
    pl = .5 * rib(r1) + .5 * rib(r2) - .5
    uit = .0040 + .0050 * smooth(.15, .6, tb) + .0095 * bol_ + pl * (.0080 + .0095 * smooth(.2, .8, tb))
    rimpel = smooth(1.05, 1.17, tb)
    uit = uit * (1 - .62 * rimpel) + rimpel * .0032 * np.sin(13 * hb + zaad)
    diep = np.clip(.45 - 1.4 * pl, 0, 1)
    kl = mengk(mengk(BROEK, BROEK_DIEP, diep * .85), BROEK_LICHT, np.clip(pl * 2.2 - .35, 0, 1) * .42)
    kl = mengk(kl, alb(176, 172, 152), smooth(1.150, 1.166, tb) * .30)
    uit = uit - np.where((been < .5) | (tb < .3), smooth(.515 + op_, .545 + op_, z) * np.maximum(uit - .0004, 0), 0)     # onder het hemd ligt hij strak
    v_ = rechte_zoom(m_broek, (been >= .5) & (tb > 1.05), z + (tb - 1.168) * .25)
    zet(laag(v_, n, W, f, m_broek[f].all(1), uit, kl * verf, .012), 4, .48)
    # laarzen
    m_laars = (been > .5) & (tb > 1.10)
    schacht = smooth(1.75, 1.25, tb)
    uit = .0046 + .0052 * schacht + .0030 * r1 * schacht
    p = v + n * uit[:, None]
    p[:, 2] = np.maximum(p[:, 2], -.0035)
    kl = mengk(LAARS, LAARS_LICHT, np.clip(.2 + .5 * r2, 0, 1) * .5)
    zool = p[:, 2] < .004
    kl = np.where(zool[:, None], LAARS * .7, kl)
    q, w, g, k = laag(p, n, W, f, m_laars[f].all(1), 0., kl, .010)
    zet((q, w, g, k), 4, .48)


def figuur(p):
    """Maakt één figuur uit een opgave (zie personen.py) en geeft punten, driehoeken, kleur, verfsoort en normalen."""
    vorm = [round(hoog(DEK[p['dek']], x / 2, y), 4) for x in range(-22, 20) for y in (0., 1.5, 3.)] + [round(BOORD(x, z), 3) for x in range(-11, 10) for z in (2., 3.5, 4.7)]
    sleutel = hashlib.md5(json.dumps([p, vorm, VERSIE, SOORT[p['wat']], SLANK[p['wat']], F.DOEK_PLEK], sort_keys=True, default=str).encode()).hexdigest()
    if sleutel not in KLAAR:
        # de foto is links van de grote mast vanuit een andere plek genomen dan rechts ervan
        F.KANT = kant(p)
        try:
            KLAAR[sleutel] = _figuur(p, sleutel)
        finally:
            F.KANT = None
    return KLAAR[sleutel]


def kant(p):
    if p.get('beide'):          # vlak bij de naad: vanuit beide oogpunten te zien, net als op de foto
        return 'beide'
    return 'links' if (p['bekken'] if 'bekken' in p else p['anker'][1]) < F.NAAD else 'rechts'


def _figuur(p, sleutel):
    ligt = p.get('houding') == 'lig'
    if ligt:
        L = liggend(p.get('lijf', 'ligger' if p['wat'] == 'man' else p['wat']), p.get('kop', .89))
    else:
        L = lichaam('zitter' if p.get('houding') == 'zit' and p['wat'] in ('man', 'vrouw') else p['wat'])
    if 'dik' in p or 'benen_dik' in p:
        L = dikker(L, p.get('dik', 0.), p.get('benen_dik', p.get('dik', 0.)))
    zaad = p.get('zaad', 1 + int(sleutel[:4], 16) % 97)
    donker = p['wat'] != 'bemanning'
    q = plaats(L, p)
    s = q['lengte']
    R, pos = houding(L, q)
    S = Schillen()

    def zet(l, soort, detail, aantal=0):
        v, w, f, kl = l
        S.voeg(buig_punten(L, v, w, R, pos, s), f, kl, soort, detail, aantal)
    v, n, W, f = L['v'], L['n'], L['W'], L['lijf']
    arm, ta, ha, been, tb, hb = kies_deel(L, L['par'], W)
    z = v[:, 2]
    kl = gezicht(L, donker)
    if donker:
        zl = ruisveld(v[::1], (9, 9, 9), zaad) * .10
        kl = kl * (1 + zl)[:, None] * p.get('huid', 1.)
        vlek = smooth(.05, .5, ruisveld(v, (34, 34, 20), zaad + 9))
        kl = mengk(kl, HUID_LICHT, .30 * vlek * (z < .87))
    # detail: gezicht en handen houden meer driehoeken
    det = np.full(len(v), .48)
    det = np.where(z > .872, .60, det)
    det = np.where((z > .872) & (v[:, 1] < v[L['groep']['helper-l-eye']].mean(0)[1] + .020), 1., det)
    det = np.where((arm > .5) & (ta > 1.93), .95, det)
    det = np.where((been > .5) & (tb > 1.9), .50, det)
    grof = p.get('grof', False)                                          # diep in het donker: één eenvoudige schil
    if grof:
        det[:] = .3
    kort = p.get('haar') == 'zwart'                                       # kort zwart haar met een wijkende haarlijn
    haar_kies, haar_uit, haar_kl = kap(L, .0040 if donker else .0055 if kort else .0074, donker, zaad, 0. if donker or kort else .006, .012 if kort else 0., kort)
    onder_haar = haar_kies & (haar_uit[f].min(1) > (.0030 if donker else .0048 if kort else .0058))
    if grof:
        vel = np.ones(len(f), bool)
        kl[np.unique(f[haar_kies])] = KROES
    elif donker:
        vel = ~onder_haar
    else:
        vel = (((z > .80) & (arm < .5)) | ((arm > .5) & (ta > .80)))[f].all(1) & ~onder_haar
    # onder dek is de verf glanzend gelakt en donkerder
    onder = p['dek'] not in ('opper', 'achter', 'bak')
    lak = 2 if donker and onder and not grof else 0
    if onder:
        kl = kl * np.array((.58, .55, .56) if donker else (.92, .80, .70))
    zet(laag(v, n, W, f, vel, 0., kl, 0), lak, 0.)
    S.d[-1] = det[np.unique(f[vel])]
    if not grof:
        zet(laag(v, n, W, L['ogen'], np.ones(len(L['ogen']), bool), 0., kl, 0), 0, 1.)
        if donker:                                                        # knobbels en kleur komen uit details.png
            haar_kl = np.ones((len(v), 3)) * p.get('haar_kl', 1.)
        zet(laag(v, n, W, f, haar_kies, haar_uit, haar_kl, .008), 3 if donker else 0, .5, (420 if ligt else 560) if donker else 0)
    if donker:
        wit = p.get('doek', 'roze') == 'wit'
        doek_wit = np.array((1., 1.03, 1.35)) if wit else np.ones(3)             # katoen, niet crème
        lijfp = buig_punten(L, v[:13380], W[:13380], R, pos, s)
        i = L['i']
        nietarm = arm[:13380] < .35
        heup = nietarm & (z[:13380] < .66) & (z[:13380] > .30) & (tb[:13380] < (.14 if ligt else 1.02))
        z_b = L['kop'][i['pelvis']][2]
        if p.get('houding') == 'zit':
            kies = nietarm & (((been[:13380] < .5) & (z[:13380] < .640)) | ((been[:13380] >= .5) & (tb[:13380] < .20)))
            as_ = stand(p.get('yaw', (0, 0, 0))[0], .25 * p.get('bekken_helling', (0, 0))[0])
            top = .052 + p.get('doek_hoog', 0.)
            pt, ff, uv, diep = wikkel(lijfp[kies], as_, pos[i['pelvis']], s, top, -.071, 4 if grof else 7, 18 if grof else 40, .0045, zaad, .0065, .0065, wijd=.004, bol=.004)
            S.vast.append((pt, ff, doek_uv(uv, wit, zaad), (1 - .42 * diep)[:, None] * doek_wit))
        else:
            maten = {'vrouw': (.600, .466), 'man': (.606, .482), 'kind': (.585, .435)}[p['wat']]
            if ligt:                                                      # een smalle doek, de benen blijven vrij
                maten = (maten[0] - .004, maten[1] + .044)
            maten = p.get('rok', maten)
            vr = p['wat'] == 'vrouw'
            pt, ff, uv, diep = wikkel(lijfp[heup], R['pelvis'], pos[i['pelvis']], s, maten[0] - z_b, maten[1] - z_b, 4 if grof else 7, 18 if grof else 40,
                                      .0035 if ligt else .0080, zaad, .0045 if ligt else .0030 if vr else .0070, .0060 if ligt else .0030 if vr else .011,
                                      wijd=0. if ligt else .001 if vr else .003, dik=.005 if ligt else .010)
            S.vast.append((pt, ff, doek_uv(uv, wit, zaad), (1 - .42 * diep)[:, None] * doek_wit * np.array(p.get('doek_kl', (1., 1., 1.)))))
        if p['wat'] == 'vrouw':
            z_c = L['kop'][i['spine_03']][2]
            borst = nietarm & (z[:13380] < .84) & (z[:13380] > .62) & (arm[:13380] < .12)
            pt, ff, uv, diep = wikkel(lijfp[borst], R['spine_03'], pos[i['spine_03']], s, (.752 if ligt else .788) - z_c, (.672 if ligt else .676) - z_c, 4 if grof else 7, 18 if grof else 40, .0060, zaad + 1, .0022, .0022, vorm=.72, rond=.007)
            S.vast.append((pt, ff, doek_uv(uv, wit, zaad + 1), (1 - .42 * diep)[:, None] * doek_wit))
    else:
        kleed_bemanning(L, zaad, S, zet, verf=p.get('verf', 1.) * (np.array((.97, .89, .80)) if onder else 1.), vest=p.get('vest'), p_zoom=p.get('hemd', .545))
    for d in p.get('spullen', ()):
        spul(S, d, pos, L, R, s)
    uit = vereenvoudig(S, p.get('driehoeken', 6000 if donker else 6500), (L, R['head'], pos[L['i']['head']], s), zaad)
    if BOORD:                                                             # niets door de boord heen
        x, y, z = uit['v'].T
        if y.max() > min(BOORD(a, b) for a in (x.min(), x.max()) for b in (max(z.min(), .3), z.max())) - .02:
            uit['v'][:, 1] = np.minimum(y, [max(BOORD(a, b) - .02, .02) if c > .3 else 9. for a, b, c in zip(x, z, y)])
    uit['pos'], uit['R'], uit['lengte'] = pos, R, s
    return uit


def spul(S, d, pos, L, R, s):
    """Losse spullen in de hand: stok, touw. d: (soort, hand, [(u, v, y), ...], dikte)."""
    soort, hand, lijn, dik = d
    i = L['i']
    palm = pos[i['middle_01_' + hand]] + R['hand_' + hand] @ L_palm(L, hand) * .020 * s
    pt = [palm if q is None else np.array(F.plek(q[0], q[1], palm[1] + q[2])) for q in lijn]
    kl = {'stok': alb(58, 34, 22), 'touw': alb(170, 128, 88)}[soort]
    pt = [Vector(x) for x in pt]
    n = 5
    ringen, vl = [], []
    for k, q in enumerate(pt):
        t = (pt[min(k + 1, len(pt) - 1)] - pt[max(k - 1, 0)]).normalized()
        a = t.orthogonal().normalized()
        b = t.cross(a)
        r = dik * (1 - .45 * k / (len(pt) - 1))
        ringen += [q + (a * math.cos(j * math.tau / n) + b * math.sin(j * math.tau / n)) * r for j in range(n)]
    for k in range(len(pt) - 1):
        for j in range(n):
            vl.append((k * n + j, k * n + (j + 1) % n, (k + 1) * n + (j + 1) % n, (k + 1) * n + j))
    S.voeg(np.array(ringen), np.array(vl), kl, 0, 0.)


def minder(v, f, kl, lg, det, doel):
    """Minder driehoeken met behoud van de vorm. lg: nummer van de schil per vlak, det: 0..1, hoeveel detail er per punt blijft."""
    drie = f[:, 2] == f[:, 3]
    me = bpy.data.meshes.new('_fig')
    me.from_pydata(v.tolist(), [], [tuple(q[:3]) if t else tuple(q) for q, t in zip(f, drie)])
    me.polygons.foreach_set('material_index', lg.astype(np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
    for _ in range(int(lg.max()) + 1):
        me.materials.append(None)
    a = me.color_attributes.new('Tint', 'FLOAT_COLOR', 'POINT')
    a.data.foreach_set('color', np.concatenate([kl, np.ones((len(kl), 1))], 1).astype(np.float32).ravel())
    ob = bpy.data.objects.new('_fig', me)
    bpy.context.scene.collection.objects.link(ob)
    g = ob.vertex_groups.new(name='detail')
    det = np.minimum(det, .96)                                            # gewicht 0 zou een punt helemaal vastzetten
    for w in np.unique(np.round(det, 2)):
        g.add(np.nonzero(np.round(det, 2) == w)[0].tolist(), float(1 - w), 'REPLACE')
    n0 = int((~drie).sum() * 2 + drie.sum())
    md = ob.modifiers.new('d', 'DECIMATE')
    md.ratio = min(.999, doel / n0)
    md.use_collapse_triangulate = True
    md.vertex_group, md.vertex_group_factor = 'detail', .0008      # klein: de vorm telt zwaarder dan de lengte van de randen
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m2 = ev.to_mesh()
    nv, nt = len(m2.vertices), len(m2.polygons)
    v2, f2, l2, k2 = np.empty(nv * 3), np.empty(nt * 3, np.int32), np.empty(nt, np.int32), np.empty(nv * 4, np.float32)
    m2.vertices.foreach_get('co', v2)
    m2.loops.foreach_get('vertex_index', f2)
    m2.polygons.foreach_get('material_index', l2)
    m2.color_attributes['Tint'].data.foreach_get('color', k2)
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    return v2.reshape(-1, 3), f2.reshape(-1, 3), k2.reshape(-1, 4)[:, :3], l2


BOORD = None                                # halve breedte van de romp op (x, z), gezet door build_vigilantie.py


def vereenvoudig(S, doel, kop, zaad):
    """Terug naar het gevraagde aantal driehoeken; gezicht en handen houden het meeste. De schaduwwerking komt van het fijne model.
    Het haar heeft een eigen aantal: het ruwe oppervlak zou anders alle driehoeken van het lichaam opeisen."""
    start = np.cumsum([0] + [len(x) for x in S.v])
    nrm = punt_normalen(np.concatenate(S.v), np.concatenate(S.f))
    los = [k for k, q in enumerate(S.q) if q]
    groepen = [([k for k in range(len(S.v)) if k not in los], doel - sum(S.q[k] for k in los))] + [([k], S.q[k]) for k in los]
    v2, f2, k2, l2, o2 = [], [], [], [], 0
    for ks, d in groepen:
        o = np.cumsum([0] + [len(S.v[k]) for k in ks])
        r = minder(np.concatenate([S.v[k] for k in ks]), np.concatenate([S.f[k] - start[k] + o[j] for j, k in enumerate(ks)]),
                   np.concatenate([S.k[k] for k in ks]), np.concatenate([np.full(len(S.f[k]), k) for k in ks]), np.concatenate([S.d[k] for k in ks]), d)
        v2.append(r[0])
        f2.append(r[1] + o2)
        k2.append(r[2])
        l2.append(r[3])
        o2 += len(r[0])
    v2, f2, k2, l2 = [np.concatenate(x) for x in (v2, f2, k2, l2)]
    # normalen van het fijne model, per schil
    from mathutils.kdtree import KDTree
    n2 = punt_normalen(v2, f2)
    soort = np.array([m[0] for m in S.m])
    for k in range(len(S.v)):
        ix = np.unique(f2[l2 == k])
        if not len(ix):
            continue
        t = KDTree(len(S.v[k]))
        for j, q in enumerate(S.v[k]):
            t.insert(q, j)
        t.balance()
        for j in ix:
            m = nrm[start[k] + t.find(v2[j])[1]]
            if m @ n2[j] > .3:
                n2[j] = m
    # met de hand geschilderd: de glans loopt niet strak over de huid
    vel = np.unique(f2[(l2 == 0) & (soort[l2] != 1)])
    n2[vel] += .15 * np.stack([ruisveld(v2[vel], (30, 30, 30), zaad + 31 * k) for k in range(3)], 1)
    n2 /= np.maximum(np.linalg.norm(n2, axis=1, keepdims=True), 1e-9)
    ex, ey, ew, eh = F.DOEK_PLEK['effen']
    wit = np.array([(ex + ew / 2) / F.DETAILS_B, 1 - (ey + eh / 2) / F.DETAILS_H])
    uv, mi = np.tile(wit, (len(f2), 3, 1)), soort[l2]
    haar = soort[l2] == 3
    if haar.any():                                                        # vanaf de kruin uitgerold over het haarvlak
        L, Rk, pk, s = kop
        q = L['kop'][L['i']['head']] + (v2[f2[haar]] - pk) @ Rk / s
        sc = L['v'][L['groep']['scalp']]
        lo, hi = sc.min(0), sc.max(0)
        d = q - np.array((0, (lo[1] + hi[1]) / 2, hi[2] - (hi[1] - lo[1]) * .5))
        d /= np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-9)
        as_ = norm((0, .35, .94))
        zij = np.cross(as_, (1, 0, 0))
        t = np.minimum(np.arccos(np.clip(d @ as_, -1, 1)) / 2.2, 1)
        a = np.arctan2(d @ zij, d[..., 0])
        hx, hy, hw, hh = F.DOEK_PLEK['haar']
        uv[haar] = np.stack([(hx + hw / 2 + np.cos(a) * t * (hw / 2 - 2)) / F.DETAILS_B, 1 - (hy + hh / 2 + np.sin(a) * t * (hh / 2 - 2)) / F.DETAILS_H], -1)
    # vaste delen ongewijzigd erbij
    for v_, f_, u_, k_ in S.vast:
        n_ = punt_normalen(v_, f_)
        t_ = np.concatenate([f_[:, [0, 1, 2]], f_[:, [0, 2, 3]]])
        uv = np.concatenate([uv, np.concatenate([u_[:, [0, 1, 2]], u_[:, [0, 2, 3]]])])
        f2 = np.concatenate([f2, t_ + len(v2)])
        v2, n2, k2 = np.concatenate([v2, v_]), np.concatenate([n2, n_]), np.concatenate([k2, k_])
        mi = np.concatenate([mi, np.ones(len(t_), int)])
    return dict(v=v2, f=f2, kl=k2, mi=mi, n=n2, uv=uv)


VERSIE = 22


# ------------------------------------------------------------------ plaatsen
def hoog(zf, x, y):
    """Bovenkant van een dek. Sommige dekken lopen naar de boord toe af."""
    return zf(x, y) if zf.__code__.co_argcount > 1 else zf(x)


def op_dek(u, v, zf, h=0.):
    """Punt h boven dek zf dat op (u, v) ligt."""
    y = .8
    for _ in range(12):
        x = F.plek(u, v, y)[0]
        y = float(np.clip(F.diepte(x, v, hoog(zf, x, y) + h), -1., 6.))
    return np.array(F.plek(u, v, y))


DEK = {}


def voet(L, u, v, zf, h, s, kant, b):
    """Plaats van de enkel. u: midden van de enkel, v: laagste punt van de voet in de foto (tenen of hiel)."""
    i, K = L['i'], L['kop']
    en = K[i['foot_' + kant]]
    te, hi = L['staart'][i['ball_' + kant]] - en, np.array([0, .034, -en[2]])
    te[2] = -en[2]
    R = Rz(b.get('voet_yaw', 0) - (2 if kant == 'l' else -2))
    dy = min((R @ (te * 1.12))[1], (R @ hi)[1]) * s
    y = op_dek(u, v, zf)[1] - dy
    x = F.plek(u, v, y)[0]
    return np.array([x, y, hoog(zf, x, y) + h])


def plaats(L, p):
    """Zet een opgave uit beeldpunten om in maten voor houding(): lengte, plaats van het bekken en de enkels."""
    zf = DEK[p['dek']]
    i, K = L['i'], L['kop']
    s = p.get('lengte', 1.)
    q = dict(p)
    yb, yc, yh = p.get('yaw', (0, 0, 0))
    q['Rb'] = stand(yb, *p.get('bekken_helling', (0, 0)))
    q['Rc'] = stand(yc, *p.get('borst', (0, 0)))
    q['Rh'] = stand(yh, *p.get('hoofd', (0, 0)))
    H0 = K[i['foot_l']][2]
    been = {k: dict(b) for k, b in p.get('been', {}).items()}
    for k in 'lr':
        been.setdefault(k, {})
    kruin_ix = None
    for ronde in range(6 if 'kruin' in p and 'lengte' not in p else 1):
        q['lengte'] = s
        q['been'] = {k: dict(b) for k, b in been.items()}
        if p.get('houding', 'sta') == 'sta':
            E = {}
            for k in 'lr':
                b = q['been'][k]
                e = b['enkel']
                h = (H0 + b.get('hiel', 0)) * s
                if len(e) == 3:                                             # diepte opgegeven (voeten niet te zien)
                    x = F.plek(e[0], e[1], e[2])[0]
                    E[k] = np.array([x, e[2], hoog(zf, x, e[2]) + h])
                else:
                    E[k] = voet(L, e[0], e[1], zf, h, s, k, b)
                b['enkel'] = E[k]
            y = (E['l'][1] + E['r'][1]) / 2 + p.get('leun', 0.)
            x = F.plek(p['bekken'], 1300, y)[0]
            hoogte = []
            for k in 'lr':
                if k not in p.get('steun', 'lr'):
                    continue
                th, ca, fo = [K[i[a + '_' + k]] * s for a in ('thigh', 'calf', 'foot')]
                l = (np.linalg.norm(ca - th) + np.linalg.norm(fo - ca)) * p.get('strek', .985)
                o = q['Rb'] @ (th - K[i['pelvis']] * s)
                dx = E[k][:2] - (np.array([x, y]) + o[:2])
                hoogte.append(E[k][2] + math.sqrt(max(l * l - dx @ dx, 1e-6)) - o[2])
            q['bekken'] = np.array([x, y, min(hoogte)])
        else:
            a = p['anker']                                                 # (bot, u, v, hoogte boven het dek)
            q['bekken'] = np.zeros(3)
            for k in 'lr':
                b = q['been'][k]
                if 'enkel' in b:
                    e = b['enkel']
                    h = (H0 + b.get('hiel', 0)) * s
                    b['enkel'] = voet(L, e[0], e[1], zf, h, s, k, b) if len(e) == 2 else np.array([F.plek(*e)[0], e[2], hoog(zf, F.plek(*e)[0], e[2]) + h])
            bot = a[0]
            if bot == 'zit':                                               # onderkant van de billen op het dek
                y = op_dek(a[1], a[2], zf)[1] + .070 * s
                x = F.plek(a[1], a[2], y)[0]
                doel, bot = np.array([x, y, zf(x) + .074 * s]), 'pelvis'
            else:
                doel = op_dek(a[1], a[2], zf, a[3] * s)
            # plaats van het bot ten opzichte van het bekken: alleen romp en hoofd tellen mee
            R = {}
            for b_, t in (('pelvis', 0), ('spine_01', .30), ('spine_02', .65), ('spine_03', 1.)):
                R[b_] = tussenstand(q['Rb'], q['Rc'], t)
            R['neck_01'], R['head'] = tussenstand(q['Rc'], q['Rh'], .5), q['Rh']
            pt, vor = np.zeros(3), 'pelvis'
            if bot == 'kruin':
                pt = R['head'] @ (np.array([0, -.012, 1.]) - K[i['head']]) * s
            for b_ in ('spine_01', 'spine_02', 'spine_03', 'neck_01', 'head'):
                if bot == 'pelvis':
                    break
                pt = pt + R[vor] @ (K[i[b_]] - K[i[vor]]) * s
                vor = b_
                if b_ == bot:
                    break
            q['bekken'] = doel - pt
            if 'bekken_hoog' in p:
                x = q['bekken'][0]
                q['bekken'][2] = zf(x) + p['bekken_hoog'] * s
            if a[0] == 'kruin':
                # het midden van het haar hoort op (u, v) te liggen, zoals het in de foto gemeten is
                ix = L['groep']['scalp']
                for _ in range(5):
                    R_, pos_ = houding(L, q)
                    b_ = np.array([F.beeld(*x) for x in buig_punten(L, L['v'][ix], L['W'][ix], R_, pos_, s)])
                    m_ = (b_.min(0) + b_.max(0)) / 2
                    k_ = (1 + q['bekken'][1] / F.AFSTAND) / F.SCHAAL
                    c_ = F.oog(q['bekken'][0])[1]
                    dy = (m_[1] - a[2]) * k_ * F.AFSTAND / max(c_ - q['bekken'][2], .5)      # lager in beeld is dichterbij
                    q['bekken'][1] += dy
                    q['bekken'][0] += (a[1] - m_[0]) * k_ + (q['bekken'][0] - F.oog(q['bekken'][0])[0]) * dy / F.AFSTAND
                    if 'bekken_hoog' in p:
                        q['bekken'][2] = zf(q['bekken'][0]) + p['bekken_hoog'] * s
        if 'kruin' in p and 'lengte' not in p:
            R, pos = houding(L, q)
            if kruin_ix is None:
                z = L['v'][:13380, 2]
                kruin_ix = np.nonzero(z > .90)[0]
            pt = buig_punten(L, L['v'][kruin_ix], L['W'][kruin_ix], R, pos, s)
            vk = min(F.beeld(*x)[1] for x in pt[np.argsort(-pt[:, 2])[:40]]) - (2. if p['wat'] != 'bemanning' else 5.)
            vv = max(F.beeld(*q['been'][k]['enkel'])[1] for k in 'lr' if 'enkel' in q['been'][k])
            s = s * ((vv - p['kruin']) / (vv - vk)) ** .9
    q['lengte'] = s
    return q


def bouw(naam, delen, coll, materialen):
    """Zet een aantal figuren samen in één object. Eén object per groep scheelt tekenbeurten in de browser."""
    v, f, kl, mi, n, uv, o = [], [], [], [], [], [], 0
    for d in delen:
        v.append(d['v'])
        f.append(d['f'] + o)
        kl.append(d['kl'])
        mi.append(d['mi'])
        n.append(d['n'])
        uv.append(d['uv'])
        o += len(d['v'])
    v, f, kl, mi, n, uv = [np.concatenate(x) for x in (v, f, kl, mi, n, uv)]
    me = bpy.data.meshes.new(naam)
    me.from_pydata(v.tolist(), [], f.tolist())
    for m in materialen:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', mi.astype(np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
    a = me.color_attributes.new('Tint', 'FLOAT_COLOR', 'POINT')
    a.data.foreach_set('color', np.concatenate([kl, np.ones((len(kl), 1))], 1).astype(np.float32).ravel())
    me.color_attributes.active_color = a
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.astype(np.float32).ravel())
    me.update()
    me.normals_split_custom_set_from_vertices(n.tolist())
    ob = bpy.data.objects.new(naam, me)
    coll.objects.link(ob)
    return ob
