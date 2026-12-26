# Wie staat, zit of ligt waar: per figuur de beeldpunten uit de foto (8400 x 2800). figuren.py maakt er houdingen van.
#
# l en r zijn links en rechts van de persoon zelf. yaw: (bekken, borst, hoofd) in graden, 0 = naar de kijker,
# 90 = naar de boeg, -90 = naar de achtersteven, 180 = van de kijker af. Bij armen is het derde getal de diepte:
# -1 = dat deel wijst naar de kijker toe, 1 = ervan af. enkel: (U van de enkel, V van de onderkant van de voet),
# of (U, V, diepte y) als de voet niet te zien is. los=True: richtingen ten opzichte van de borst in plaats van beeldpunten.


def arm(e, p, **k):
    return dict(elleboog=e, pols=p, **k)


def been(e, k, yaw=0, **kw):
    return dict(enkel=e, knie=k, voet_yaw=yaw, **kw)


# ------------------------------------------------------------------ bovendek, tot slaaf gemaakte mensen
OPPERDEK = [
    # tussen kleine mast en grote mast
    dict(naam='man_mast', wat='man', dek='opper', kruin=1182, bekken=3222, yaw=(82, 92, 90), borst=(6, 0), hoofd=(4, 0),
         been=dict(r=been((3208, 1543), (3228, 1436), 84), l=been((3262, 1534), (3268, 1428), 80)),
         arm=dict(r=arm((3232, 1306, -1), (3264, 1332, 1)), l=arm((3250, 1300, 1), (3276, 1330, -1)))),
    dict(naam='vrouw_mast', wat='vrouw', dek='opper', kruin=1164, bekken=3303, yaw=(72, 66, 88), borst=(-4, 0), hoofd=(-6, 0),
         been=dict(r=been((3317, 1509), (3336, 1408), 80), l=been((3274, 1497), (3292, 1400), 70)),
         arm=dict(r=arm((3314, 1291, -1), (3340, 1338, -1), krul=.4), l=arm((3316, 1287, 1), (3341, 1333, -1), krul=.4))),
    dict(naam='zit_mast_rechts', wat='man', dek='opper', houding='zit', kruin=1268, anker=('zit', 3522, 1374), yaw=(-14, -16, -22), bekken_helling=(-20, 0), doek_kl=(.40, .30, .24),
         borst=(24, 0), hoofd=(18, 0), been=dict(r=been((3500, 1386), (3498, 1322), -18), l=been((3524, 1386), (3532, 1322), -8)),
         arm=dict(r=arm((3489, 1322, -1), (3508, 1344, -1)), l=arm((3543, 1322, -1), (3518, 1346, -1)))),
    # voor de verre wand
    dict(naam='kind_links', wat='kind', dek='opper', kruin=1218, bekken=3743, yaw=(4, 6, 10), hoofd=(4, 0),
         been=dict(r=been((3727, 1388), (3730, 1346), 22), l=been((3757, 1389), (3755, 1346), -4)),
         arm=dict(r=arm((3723, 1284, 1), (3722, 1303, -1)), l=arm((3772, 1281, 1), (3781, 1300, -1)))),
    dict(naam='vrouw_rug', wat='vrouw', dek='opper', kruin=1154, bekken=3816, yaw=(186, 178, 188), borst=(0, -6), hoofd=(0, -4),
         been=dict(l=been((3799, 1451), (3790, 1366), 176), r=been((3840, 1448), (3835, 1366), 232)),
         arm=dict(l=arm((3778, 1252, -1), (3767, 1292, 1), krul=.4), r=arm((3866, 1252, -1), (3874, 1292, 1), krul=.4))),
    dict(naam='vrouw_hand_heup', wat='vrouw', dek='opper', kruin=1124, bekken=3987, yaw=(-34, -26, -42), borst=(0, 4), hoofd=(6, 3),
         been=dict(r=been((3961, 1398), (3956, 1336), -58), l=been((4021, 1399), (4011, 1327), -38)),
         arm=dict(r=arm((3959, 1210, 1), (3944, 1249, -1), krul=.35), l=arm((4034, 1223, 1), (4011, 1255, -1), krul=.45))),
    dict(naam='kind_rechts', wat='kind', dek='opper', kruin=1217, bekken=4110, yaw=(6, 4, 24), hoofd=(5, 0),
         been=dict(r=been((4094, 1388), (4097, 1343), -8), l=been((4122, 1390), (4120, 1346), 8)),
         arm=dict(r=arm((4087, 1282, 1), (4092, 1307, -1)), l=arm((4137, 1282, 1), (4131, 1305, -1)))),
    dict(naam='zit_luik_links', wat='man', dek='opper', houding='zit', kruin=1368, anker=('zit', 4070, 1508), yaw=(84, 84, 82), bekken_helling=(-22, 0),
         borst=(18, 0), hoofd=(26, 0), been=dict(r=been((4122, 1507), (4122, 1441), 84), l=been((4116, 1500), (4124, 1438), 80)),
         arm=dict(r=arm((4105, 1444, -1), (4131, 1462, 1), hand=(4139, 1479, 0), krul=.38), l=arm((4108, 1440, 1), (4134, 1460, 1), hand=(4141, 1476, 0), krul=.38))),
    # midden
    dict(naam='vrouw_midden', wat='vrouw', dek='opper', kruin=1150, bekken=4370, yaw=(2, 0, -22), hoofd=(-8, 0),
         been=dict(r=been((4351, 1456), (4352, 1363), 14), l=been((4395, 1449), (4400, 1361), 2)),
         arm=dict(r=arm((4319, 1253, 1), (4310, 1300, -1), krul=.42), l=arm((4423, 1250, 1), (4430, 1296, -1), krul=.42))),
    dict(naam='zit_achter_midden', wat='kind', dek='opper', houding='zit', lengte=.86, anker=('zit', 4352, 1390), yaw=(42, 34, 30), bekken_helling=(-20, 0),
         borst=(26, 0), hoofd=(18, 0), been=dict(r=been((4366, 1392), (4352, 1330), 48), l=been((4383, 1391), (4376, 1330), 52)),
         arm=dict(r=arm((4338, 1334, -1), (4360, 1342, -1)), l=arm((4384, 1332, -1), (4372, 1344, -1)))),
    dict(naam='vrouw_wand', wat='vrouw', dek='opper', kruin=1121, bekken=4516, yaw=(0, 2, 4), hoofd=(2, 0),
         been=dict(r=been((4489, 1398), (4489, 1332), -22), l=been((4545, 1396), (4542, 1325), 10)),
         arm=dict(r=arm((4473, 1213, 1), (4463, 1250, -1), krul=.35), l=arm((4569, 1216, 1), (4560, 1252, -1), krul=.75))),
    # bij de gangspil
    dict(naam='man_spil', wat='man', dek='opper', kruin=1123, bekken=4739, yaw=(6, 2, 8), hoofd=(0, 0),
         been=dict(r=been((4731, 1408), (4736, 1328), -6), l=been((4754, 1406), (4757, 1328), 44)),
         arm=dict(r=arm((4714, 1220, 1), (4720, 1262, -1), krul=.4), l=arm((4778, 1220, 1), (4772, 1262, -1), krul=.4))),
    dict(naam='vrouw_spil', wat='vrouw', dek='opper', kruin=1151, bekken=4775, yaw=(-72, -66, -84), borst=(-9, 0), hoofd=(-6, 0),
         been=dict(l=been((4797, 1466), (4778, 1382), -52), r=been((4742, 1453), (4752, 1366), -72)),
         arm=dict(l=arm((4806, 1256, -1), (4777, 1292, -1), krul=.4), r=arm((4760, 1252, 1), (4752, 1290, -1), krul=.4))),
    dict(naam='zit_achter_spil', wat='kind', dek='opper', houding='zit', lengte=.82, anker=('zit', 4772, 1392), yaw=(48, 40, 30), bekken_helling=(-20, 0),
         borst=(26, 0), hoofd=(16, 0), been=dict(r=been((4786, 1395), (4776, 1336), 60), l=been((4800, 1394), (4796, 1336), 56)),
         arm=dict(r=arm((4762, 1336, -1), (4782, 1346, -1)), l=arm((4800, 1334, -1), (4790, 1346, -1)))),
    dict(naam='zit_rug', wat='man', dek='opper', houding='zit', kruin=1388, anker=('zit', 4702, 1531), yaw=(196, 184, 206), bekken_helling=(-14, 0),
         borst=(18, -4), hoofd=(10, 0), been=dict(l=been((4672, 1514), (4677, 1470), 262), r=been((4700, 1500), (4708, 1450), 210)),
         arm=dict(l=arm((4664, 1463, -1), (4670, 1452, 1)), r=arm((4734, 1462, -1), (4724, 1454, 1)))),
    dict(naam='man_rug', wat='man', dek='opper', kruin=1185, bekken=5034, yaw=(206, 190, 200), borst=(0, -3), hoofd=(6, -3),
         been=dict(l=been((5005, 1534), (5003, 1442), 262), r=been((5062, 1541), (5051, 1442), 236)),
         arm=dict(l=arm((5010, 1304, -1), (5020, 1334, 1)), r=arm((5074, 1306, -1), (5046, 1334, 1)))),
    # bij het schot van de bak
    dict(naam='kind_achter_vrouw', wat='kind', dek='opper', kruin=1272, bekken=5311, yaw=(-84, -84, -80), hoofd=(2, 0),
         been=dict(r=been((5286, 1465), (5298, 1412), -84), l=been((5298, 1472), (5304, 1412), -84)),
         arm=dict(r=arm((5310, 1340, 1), (5304, 1368, -1)), l=arm((5316, 1340, -1), (5308, 1368, -1)))),
    dict(naam='vrouw_schot', wat='vrouw', dek='opper', kruin=1166, bekken=5325, leun=-.03, strek=.965, yaw=(-138, -172, -146), borst=(2, -14), hoofd=(2, -18),
         been=dict(l=been((5311, 1487), (5320, 1400), -92), r=been((5291, 1493), (5283, 1378), -70)),
         arm=dict(l=arm((5294, 1277, -1), (5264, 1312, 1), krul=.3), r=arm((5381, 1290, -1), (5367, 1328, -1), hand=(5358, 1344, -.03), krul=.45))),
    dict(naam='zit_schot', wat='man', dek='opper', houding='zit', kruin=1379, anker=('zit', 5447, 1525), yaw=(-66, -58, -64), bekken_helling=(-22, 0),
         borst=(30, 0), hoofd=(30, 0), been=dict(r=been((5393, 1526), (5390, 1446), -62), l=been((5410, 1527), (5410, 1450), -54)),
         arm=dict(r=arm((5383, 1462, -1), (5376, 1484, -1), krul=.3, knik=30), l=arm((5458, 1462, -1), (5406, 1474, -1), krul=.3))),
]

# ------------------------------------------------------------------ bemanning
VUIST = dict(krul=.98)
BEMANNING = [
    dict(naam='wacht_kuil', wat='bemanning', dek='opper', kruin=1187, bekken=3871, yaw=(82, 80, 84), borst=(-5, 0), hoofd=(-14, 0),
         been=dict(r=been((3858, 1553), (3878, 1434), 86), l=been((3895, 1545), (3913, 1424), 76)),
         arm=dict(r=arm((3872, 1335, -1), (3899, 1373, 1), hand=(3906, 1386, .02), **VUIST), l=arm((3884, 1330, 1), (3912, 1356, -1), hand=(3924, 1364, -.03), **VUIST))),
    dict(naam='wacht_schot', wat='bemanning', dek='opper', kruin=1140, bekken=5229, yaw=(-86, -68, -98), borst=(-3, 0), hoofd=(-6, 0),
         been=dict(r=been((5199, 1435), (5204, 1352), -104), l=been((5230, 1446), (5230, 1356), -98)),
         arm=dict(r=arm((5203, 1231, -1), (5166, 1243, -1), hand=(5150, 1250, -.02), **VUIST), l=arm((5257, 1252, -1), (5234, 1297, -1), hand=(5222, 1312, -.02), **VUIST)),
         spullen=[('stok', 'r', [None, (5146, 1232, -.05), (5130, 1197, -.08)], .008),
                  ('touw', 'r', [(5130, 1197, -.08), (5113, 1214, -.05), (5118, 1240, .0), (5136, 1268, .05), (5154, 1282, .10)], .0045)]),
    dict(naam='wacht_achter', wat='bemanning', dek='achter', bekken=896, yaw=(72, 76, 106), borst=(-4, 0), hoofd=(-12, 0), lengte=1.18, hemd=.580,
         been=dict(r=been((870, 0, 1.32), (883, 802), 84), l=been((915, 0, 1.46), (930, 811), 84)),
         arm=dict(r=arm((870, 704, -1), (890, 733, -1), hand=(901, 745, -.05), **VUIST), l=arm((910, 706, 1), (931, 752, -1), hand=(940, 767, -.03), **VUIST))),
    dict(naam='wacht_reling', wat='bemanning', dek='achter', bekken=2845, yaw=(80, 86, 80), borst=(-3, 0), hoofd=(-12, 0), lengte=1.18,
         been=dict(r=been((2837, 0, 2.52), (2846, 935), 82), l=been((2862, 0, 2.72), (2882, 930), 78)),
         arm=dict(r=arm((2843, 834, -1), (2862, 873, 1), hand=(2874, 881, -.02), **VUIST), l=arm((2856, 830, 1), (2880, 868, -1), hand=(2886, 884, -.02), **VUIST))),
    dict(naam='wacht_breuk', wat='bemanning', dek='achter', haar='zwart', kruin=645, bekken=3018, yaw=(6, 10, 44), borst=(-3, -3), hoofd=(-10, 0),
         been=dict(r=been((2981, 0, .22), (2984, 905), 0), l=been((3032, 0, .30), (3056, 902), 18)),
         arm=dict(r=arm((2968, 780, -1), (2976, 834, -1), hand=(2980, 850, -.03), **VUIST), l=arm((3073, 786, 1), (3082, 830, -1), hand=(3088, 844, -.02), **VUIST))),
    dict(naam='bak_rug', wat='bemanning', dek='bak', kruin=750, bekken=5582, yaw=(150, 150, 148), hoofd=(-2, 0),
         been=dict(l=been((5559, 1064), (5564, 958), 142), r=been((5585, 1068), (5597, 958), 156)),
         arm=dict(l=arm((5542, 868, -1), (5545, 908, 1), hand=(5550, 924, .02), **VUIST), r=arm((5631, 868, -1), (5631, 912, 1), hand=(5628, 930, .02), **VUIST))),
    dict(naam='bak_midden', wat='bemanning', dek='bak', haar='zwart', kruin=739, bekken=5770, yaw=(-72, -54, -80), borst=(-3, 0), hoofd=(-10, 0),
         been=dict(r=been((5753, 1093), (5748, 986), -108), l=been((5774, 1090), (5783, 986), -96)),
         arm=dict(r=arm((5736, 862, -1), (5723, 914, -1), hand=(5712, 930, -.02), **VUIST), l=arm((5822, 868, -1), (5794, 912, -1), hand=(5782, 928, -.02), **VUIST))),
    dict(naam='bak_boeg', wat='bemanning', dek='bak', kruin=701, bekken=6406, yaw=(78, 84, 118), borst=(-8, -4), hoofd=(-2, 0),
         been=dict(r=been((6402, 1060), (6418, 950), 62), l=been((6397, 1056), (6411, 946), 66)),
         arm=dict(l=arm((6353, 822, -1), (6367, 860, 1), **VUIST), r=arm((6444, 836, -1), (6459, 874, -1), hand=(6462, 892, -.01), **VUIST))),
    # in het tussendek
    dict(naam='tussen_stok', wat='bemanning', dek='tussen', kruin=1572, bekken=1522, yaw=(-52, -56, -58), borst=(0, 0), hoofd=(8, 0),
         been=dict(r=been((1504, 1846), (1500, 1776), -40), l=been((1535, 1851), (1536, 1778), -20)),
         arm=dict(r=arm((1492, 1668, 1), (1480, 1658, -1), hand=(1474, 1650, -.02), **VUIST), l=arm((1510, 1678, -1), (1491, 1713, -1), hand=(1480, 1728, -.03), **VUIST)),
         spullen=[('stok', 'r', [None, (1468, 1640, -.04), (1453, 1610, -.08)], .007),
                  ('touw', 'r', [(1453, 1610, -.08), (1436, 1606, -.05), (1420, 1612, -.02), (1408, 1626, 0)], .004)]),
    dict(naam='tussen_trap', wat='bemanning', dek='tussen', leun=.11, kruin=1586, bekken=2349, yaw=(80, 78, 84), borst=(0, 0), hoofd=(0, 0),
         been=dict(r=been((2352, 1917), (2358, 1800), 84), l=been((2372, 1898), (2374, 1796), 78)),
         arm=dict(r=arm((2366, 1710, -1), (2426, 1714, -1), hand=(2440, 1718, 0), **VUIST), l=arm((2360, 1706, 1), (2374, 1738, -1), **VUIST))),
    dict(naam='tussen_donker', wat='bemanning', dek='tussen', lengte=1.05, bekken=2068, yaw=(-14, -10, -20), hoofd=(4, 0), driehoeken=2600, verf=.45,
         been=dict(r=been((2046, 1802), (2046, 1740), -20), l=been((2088, 1799), (2088, 1738), 6)),
         arm=dict(r=arm((2030, 1640, 1), (2024, 1676, -1), **VUIST), l=arm((2108, 1642, 1), (2110, 1680, -1), **VUIST))),
    dict(naam='tussen_touw', wat='bemanning', dek='tussen', kruin=1590, bekken=3118, yaw=(40, 28, 42), leun=.05, borst=(0, 0), hoofd=(4, 0),
         been=dict(r=been((3098, 1951), (3098, 1830), 72), l=been((3147, 1939), (3153, 1828), 74)),
         arm=dict(r=arm((3092, 1716, -1), (3156, 1741, -1), hand=(3174, 1750, 0), **VUIST), l=arm((3162, 1711, 1), (3177, 1757, -1), hand=(3190, 1776, -.02), **VUIST)),
         spullen=[('touw', 'r', [None, (3186, 1716, -.03), (3216, 1693, -.12), (3237, 1691, -.20), (3259, 1702, -.24)], .006)]),
    dict(naam='tussen_achter', wat='bemanning', dek='tussen', lengte=1.10, bekken=5496, yaw=(16, 20, 20), hoofd=(4, 0), driehoeken=2600,
         been=dict(r=been((5474, 1800), (5476, 1740), -10), l=been((5516, 1800), (5520, 1740), 20)),
         arm=dict(r=arm((5474, 1632, 1), (5494, 1656, -1), **VUIST), l=arm((5540, 1632, 1), (5550, 1668, -1), **VUIST))),
    dict(naam='tussen_schot', wat='bemanning', dek='tussen', lengte=1.10, bekken=4714, yaw=(90, 84, 92), vest=(.10, .085, .07), hoofd=(4, 0),
         been=dict(r=been((4712, 1936), (4720, 1822), 86), l=been((4726, 1924), (4736, 1818), 84)),
         arm=dict(r=arm((4738, 1712, -1), (4748, 1748, -1), hand=(4754, 1764, -.01), **VUIST), l=arm((4722, 1704, 1), (4732, 1746, -1), **VUIST))),
]

# ------------------------------------------------------------------ tussendek, tot slaaf gemaakte mensen
WIJD = dict(dij=(.21, -.04, -1), scheen=(.10, .03, -1), voet_voor=-24)
RECHT = dict(dij=(.05, -.02, -1), scheen=(.01, .03, -1), voet_voor=-56)
OPEN = dict(dij=(.14, -.04, -1), scheen=(.05, .03, -1), voet_voor=-54)
GEBOGEN = dict(dij=(.12, -.74, -.67), scheen=(.02, .66, -.75), voet_voor=20)
NAAST = dict(elleboog=(.13, .10, -1), pols=(-.08, -.06, -1), los=True)
ACHTER = dict(elleboog=(.55, .04, -.80), pols=(-.38, .10, .92), los=True)          # hand achter het hoofd, elleboog naar buiten
BUIK = dict(elleboog=(.34, .14, -.95), pols=(-.72, -.42, -.52), los=True)
HOOFD = dict(elleboog=(.92, .06, .38), pols=(-.55, .06, .83), los=True)
SCHOOT = dict(elleboog=(.30, .02, -.95), pols=(-.66, -.52, -.54), los=True)
DWARS = dict(elleboog=(.30, .16, -.95), pols=(-.90, -.42, -.05), los=True)
BORST = dict(elleboog=(.30, -.10, -.95), pols=(-.72, -.40, .56), los=True)


def spiegel(d):
    """Zelfde lichaamsdeel aan de rechterkant."""
    return {k: ((-v[0],) + tuple(v[1:]) if k in ('dij', 'scheen', 'elleboog', 'pols') else v) for k, v in d.items()}


def lig(naam, wat, u, v, yaw=180, benen=(RECHT, RECHT), armen=(NAAST, NAAST), lengte=1.0, kin=4, draai=0, rol=0, **k):
    """Op de rug. u, v: midden van het haar op de foto. yaw 180: hoofd naar de kijker, 90: hoofd naar achteren, -90: naar de boeg.
    kin: hoeveel de kin op de borst rust. draai: hoofd opzij. rol: lichaam op zijn zij."""
    d = dict(naam=naam, wat=wat, dek='tussen', houding='lig', lengte=lengte, anker=('kruin', u, v, .056), yaw=(yaw, yaw, yaw),
             bekken_helling=(-92, rol * .4), borst=(-89, rol), hoofd=(-90 + kin, draai), bekken_hoog=.060, doek='wit', driehoeken=4400,
             been=dict(l=dict(benen[0]), r=spiegel(benen[1])), arm=dict(l=dict(armen[0]), r=spiegel(armen[1])))
    d.update(k)
    return d


def ver(naam, u, v, dek='tussen', wat='man', **k):
    """Mensen diep in het donker: weinig driehoeken, op de foto is alleen hun doek te zien."""
    plat = dict(RECHT, voet_voor=-62)
    return lig(naam, wat, u, v, dek=dek, kin=32, grof=True, driehoeken=1100, benen=(plat, plat), huid=.26, doek_kl=(.62, .56, .48), **k)


TUSSENDEK = [
    dict(naam='kind_staand', wat='kind', dek='tussen', kruin=1699, bekken=1425, yaw=(72, 76, 74), hoofd=(8, 0), doek='wit',
         been=dict(r=been((1416, 1914), (1420, 1866), 84), l=been((1444, 1905), (1439, 1862), 76)),
         arm=dict(r=arm((1410, 1792, -1), (1417, 1816, -1)), l=arm((1447, 1784, 1), (1464, 1800, -1)))),
    dict(naam='zit_achter', wat='man', dek='tussen', houding='zit', kruin=1754, anker=('zit', 1494, 1895), yaw=(180, 180, 184), bekken_helling=(-14, 0), doek='wit',
         borst=(20, 0), hoofd=(14, 0), been=dict(l=been((1474, 1862), (1470, 1822), 190), r=been((1514, 1862), (1518, 1822), 170)),
         arm=dict(l=arm((1465, 1830, -1), (1488, 1834, 1)), r=arm((1530, 1831, -1), (1506, 1834, 1)))),
    dict(naam='man_staand', wat='man', dek='tussen', lengte=1.09, bekken=2694, strek=.965, yaw=(-62, -54, -60), hoofd=(8, 0), doek='wit', rok=(.602, .512), benen_dik=.013,
         been=dict(l=been((2702, 1893), (2688, 1803), -60), r=been((2660, 1889), (2644, 1790), -66)),
         arm=dict(l=arm((2716, 1682, -1), (2702, 1726, -1), krul=.4), r=arm((2684, 1686, 1), (2670, 1680, -1), krul=.5))),
    dict(naam='kind_schot', wat='kind', dek='tussen', kruin=1696, bekken=2910, yaw=(-34, -30, -40), hoofd=(10, 0), doek='wit', rok=(.545, .395),
         been=dict(r=been((2900, 1893), (2900, 1842), -30), l=been((2918, 1893), (2918, 1842), -16)),
         arm=dict(r=arm((2892, 1764, 1), (2886, 1792, -1)), l=arm((2930, 1764, 1), (2914, 1792, -1)))),
    dict(naam='zit_schot_links', wat='man', dek='tussen', houding='zit', kruin=1776, anker=('zit', 3004, 1928), yaw=(74, 70, 64), bekken_helling=(-20, 0), doek='wit',
         borst=(26, 0), hoofd=(16, 0), been=dict(r=been((3052, 1935), (3050, 1866), 78), l=been((3056, 1928), (3054, 1862), 74)),
         arm=dict(r=arm((3034, 1862, -1), (3058, 1868, -1)), l=arm((3046, 1856, 1), (3062, 1862, -1)))),
    dict(naam='zit_mast', wat='man', dek='tussen', houding='zit', kruin=1803, anker=('zit', 3893, 1960), yaw=(180, 180, 186), bekken_helling=(-14, 0), doek='wit',
         borst=(18, 0), hoofd=(12, 0), been=dict(l=been((3874, 1924), (3870, 1880), 186), r=been((3912, 1924), (3914, 1880), 172)),
         arm=dict(l=arm((3853, 1882, -1), (3882, 1886, 1)), r=arm((3934, 1880, -1), (3906, 1884, 1)))),
    dict(naam='zit_paal', wat='man', dek='tussen', houding='zit', lengte=1.0, anker=('zit', 5013, 1924), yaw=(120, 110, 100), bekken_helling=(-16, 0), doek='wit',
         borst=(26, 0), hoofd=(16, 0), been=dict(l=been((5058, 1902), (5056, 1840), 110), r=been((5062, 1912), (5060, 1846), 104)),
         arm=dict(l=arm((5046, 1846, 1), (5064, 1852, 1)), r=arm((5036, 1862, -1), (5060, 1862, 1)))),
    dict(naam='man_paal', wat='man', dek='tussen', lengte=1.09, bekken=5140, yaw=(128, 136, 122), hoofd=(6, 0), doek='wit', rok=(.632, .530), benen_dik=.012,
         been=dict(l=been((5118, 1925), (5127, 1812), 120), r=been((5163, 1934), (5174, 1810), 108)),
         arm=dict(l=arm((5112, 1690, 1), (5116, 1740, 1), krul=.4), r=arm((5180, 1700, -1), (5179, 1752, 1), krul=.4))),
    dict(naam='zit_hoek', wat='man', dek='brits_achter', houding='zit', lengte=.98, anker=('zit', 858, 1716), yaw=(78, 74, 80), bekken_helling=(-20, 0), doek='wit',
         borst=(26, 0), hoofd=(14, 0), been=dict(r=been((900, 1723), (896, 1660), 84), l=been((904, 1716), (900, 1658), 80)),
         arm=dict(r=arm((886, 1664, -1), (906, 1690, -1), krul=.3), l=arm((890, 1660, 1), (912, 1684, 1), krul=.3))),
    # kooien achterin
    lig('achter_boven_1', 'man', 991, 1728, yaw=158, benen=(OPEN, RECHT), dek='brits_achter', lengte=.98),
    lig('achter_boven_2', 'man', 1148, 1723, yaw=177, benen=(RECHT, OPEN), dek='brits_achter', lengte=.98),
    lig('achter_boven_3', 'vrouw', 1292, 1734, yaw=168, armen=(BUIK, NAAST), dek='brits_achter', lengte=.96),
    lig('achter_onder_1', 'vrouw', 1031, 1878, yaw=168, lengte=.98),
    lig('achter_onder_2', 'vrouw', 1187, 1878, yaw=172, armen=(NAAST, BUIK), lengte=.96),
    lig('achter_onder_3', 'kind', 1322, 1880, yaw=178, lengte=.80),
    # voorste rij achter de trap langs
    lig('rij_1', 'man', 1641, 1890, yaw=180, benen=(GEBOGEN, OPEN), armen=(NAAST, NAAST)),
    lig('rij_2', 'man', 1757, 1880, yaw=176, benen=(RECHT, OPEN)),
    lig('rij_3', 'man', 1868, 1882, yaw=179, benen=(GEBOGEN, RECHT), armen=(NAAST, NAAST)),
    lig('rij_4', 'vrouw', 1952, 1857, yaw=167, armen=(BUIK, NAAST), rol=-22, lengte=.98),
    lig('rij_5', 'man', 2146, 1861, yaw=181, armen=(ACHTER, NAAST)),
    lig('rij_6', 'man', 2377, 1868, yaw=174, armen=(HOOFD, NAAST)),
    lig('rij_7', 'man', 2522, 1877, yaw=177, armen=(ACHTER, NAAST)),
    lig('achter_mast', 'man', 3228, 1832, yaw=182),
    lig('achter_vrouw', 'man', 3586, 1830, yaw=192, huid=.22, doek_kl=(.10, .08, .06)),
    # in de lengte van het schip
    lig('languit', 'man', 2619, 1905, yaw=80, kin=2, kop=1., lijf='man', dik=.004, benen=(dict(WIJD, dij=(.16, -.17, -.97), scheen=(.06, .20, -.97)), dict(OPEN, voet_voor=-24)), armen=(SCHOOT, SCHOOT), lengte=1.13, driehoeken=6000,
        rok=(.618, .505), benen_dik=.007),
    lig('paar_man', 'man', 3770, 1906, beide=True, yaw=-99, kin=4, kop=1.04, lijf='man', dik=.004, rok=(.622, .500), benen_dik=.012, benen=(dict(GEBOGEN, dij=(.03, -.45, -.89), scheen=(.0, .50, -.87), voet_voor=-4), dict(GEBOGEN, dij=(.0, -.34, -.94), scheen=(.0, .40, -.92), voet_voor=-4)), armen=(DWARS, NAAST), lengte=1.22,
        driehoeken=6000),
    lig('paar_vrouw', 'vrouw', 3772, 1878, beide=True, yaw=-97, kin=4, kop=.98, rok=(.615, .500), benen_dik=.010, benen=(dict(GEBOGEN, dij=(.03, -.47, -.88), scheen=(.0, .56, -.83), voet_voor=-4), dict(GEBOGEN, dij=(.0, -.36, -.93), scheen=(.0, .44, -.90), voet_voor=-4)), armen=(NAAST, NAAST), lengte=1.28, driehoeken=6000),
    lig('voor_vrouw', 'vrouw', 4850, 1923, yaw=182, benen=(GEBOGEN, RECHT), armen=(NAAST, BUIK)),
    lig('knieen_op', 'man', 5558, 1884, yaw=-96, kin=10, rol=34, kop=1., benen=(dict(GEBOGEN, dij=(.06, -.68, -.73), scheen=(.0, .64, -.77)), dict(GEBOGEN, dij=(.08, -.48, -.87), scheen=(.0, .47, -.88))), armen=(DWARS, BORST),
        lengte=1.09, driehoeken=6000, rok=(.618, .505), benen_dik=.006),
    dict(naam='man_tralies', wat='man', dek='tussen', doek_kl=(.34, .22, .16), lengte=1.13, bekken=4150, yaw=(-14, -10, -12), hoofd=(10, 0), doek='wit', rok=(.602, .475), benen_dik=.006,
         been=dict(l=been((4154, 1861), (4157, 1766), -10), r=been((4134, 1858), (4138, 1764), -24)),
         arm=dict(l=arm((4173, 1634, 1), (4168, 1680, -1), krul=.4), r=arm((4121, 1636, 1), (4124, 1682, -1), krul=.4))),
    lig('rechts_1', 'man', 5266, 1854, yaw=178),
    lig('rechts_2', 'man', 5388, 1850, yaw=182, armen=(BUIK, NAAST)),
    lig('rechts_3', 'man', 5494, 1842, yaw=178, benen=(GEBOGEN, RECHT)),
    lig('rechts_4', 'vrouw', 5697, 1910, yaw=183, armen=(NAAST, NAAST)),
    lig('rechts_5', 'vrouw', 5750, 1885, yaw=180, armen=(NAAST, BUIK)),
    lig('rechts_6', 'vrouw', 5976, 1904, yaw=181, rol=14, armen=(NAAST, NAAST)),
    lig('rechts_7', 'man', 6104, 1884, yaw=180, armen=(NAAST, NAAST)),
    # rechts van de fokkemast
    dict(naam='fokke_staand', wat='man', dek='tussen', lengte=1.02, huid=.40, bekken=6187, yaw=(-20, -16, -20), hoofd=(8, 0), doek='wit', doek_kl=(2.6, 2.5, 2.5),
         been=dict(r=been((6177, 0, .5), (6177, 1800), -20), l=been((6199, 0, .5), (6199, 1800), 0)),
         arm=dict(r=arm((6158, 1688, 1), (6152, 1722, -1)), l=arm((6222, 1684, 1), (6230, 1722, -1)))),
    lig('fokke_onder', 'man', 6284, 1868, huid=.28, yaw=100, kin=6, armen=(BUIK, NAAST), lengte=.98),
    # voorin
    lig('boeg_boven', 'man', 6531, 1707, yaw=86, kin=4, dek='brits_boeg', huid=.62, benen=(dict(RECHT, voet_voor=-14), dict(RECHT, voet_voor=-20)), armen=(BORST, BUIK), lengte=.83, dik=.012, rok=(.622, .515)),
    lig('boeg_onder', 'man', 6461, 1900, yaw=87, kin=4, benen=(RECHT, OPEN), armen=(BUIK, NAAST), lengte=.88, dik=.012, rok=(.615, .53)),
    # diep in het donker
    ver('ver_0', 2830, 1856, yaw=172), ver('ver_00', 2576, 1748), ver('ver_1', 1594, 1758), ver('ver_2', 1741, 1759), ver('ver_3', 1856, 1754), ver('ver_4', 3362, 1838), ver('ver_5', 3728, 1819),
    ver('ver_6', 3859, 1822), ver('ver_7', 4824, 1843), ver('ver_8', 4928, 1836, wat='vrouw'), ver('ver_9', 5970, 1816),
    ver('plat_1', 1600, 1676, 'platform'), ver('plat_2', 1822, 1668, 'platform'), ver('plat_3', 2747, 1664, 'platform', wat='vrouw'),
    ver('plat_4', 3316, 1672, 'platform'), ver('plat_5', 3644, 1672, 'platform'), ver('ver_10', 2241, 1812), ver('ver_11', 5790, 1806),
    ver('ver_12', 4300, 1832), ver('ver_13', 4445, 1818),
]


# ------------------------------------------------------------------ licht en schaduw op de figuren
# Op de foto valt het lamplicht met harde randen over de mensen: door de roosters, langs balken en palen en langs de rand van het dek.
# Die randen zijn te fijn voor het gebakken licht. Per figuur: (veelhoek in beeldpunten, verfsoort, kleur zoals op de foto (0..255)) of
# (veelhoek, verfsoort, ('x', r, g, b, glans)) om het gebakken licht te vermenigvuldigen. Veelhoek None: de hele figuur.
# Geldt alleen in het bestand voor de browser.
def vak(u0, v0, u1, v1):
    return ((u0, v0), (u1, v0), (u1, v1), (u0, v1))


STOF, HUID, BROEK, HAAR = 'Fig_Stof', ('Fig_Huid', 'Fig_Lak'), 'Fig_Broek', 'Fig_Haar'
LICHT = {
    # bovendek: doeken en broeken die op de foto lichter of donkerder zijn
    'vrouw_mast': [(None, STOF, ('x', 2.7, 2.4, 2.7, 1))],
    'man_mast': [(None, STOF, ('x', 1.6, 1.5, 1.5, 1))],
    'kind_links': [(None, STOF, ('x', 1.5, 1.5, 1.65, 1))],
    'kind_rechts': [(None, STOF, ('x', 1.65, 1.5, 1.6, 1))],
    'zit_luik_links': [(None, STOF, ('x', 2.6, 2.35, 2.6, 1))],
    'vrouw_midden': [(None, STOF, ('x', 1.35, 1.12, 1.18, 1))],
    'vrouw_wand': [(None, STOF, ('x', 1.32, 1.17, 1.16, 1))],
    'man_spil': [(None, STOF, ('x', 1.6, 1.4, 1.4, 1))],
    'vrouw_spil': [(None, STOF, ('x', 1.65, 1.45, 1.38, 1))],
    'zit_rug': [(None, STOF, ('x', 2.6, 2.3, 2.35, 1))],
    'vrouw_schot': [(None, STOF, ('x', 2.3, 1.9, 2.0, 1))],
    'zit_schot': [(None, STOF, ('x', 4.2, 4.2, 4.3, 1))],
    'wacht_kuil': [(None, BROEK, ('x', 1.62, 1.44, 1.38, 1))],
    'wacht_schot': [(None, BROEK, ('x', 1.42, 1.17, 1.02, 1))],
    'wacht_achter': [(None, BROEK, ('x', 1.46, 1.32, 1.27, 1))],
    'wacht_breuk': [(None, BROEK, ('x', .52, .46, .46, 1)), (None, STOF, ('x', .78, .78, .8, 1))],
    'bak_rug': [(None, BROEK, ('x', 1.95, 1.75, 1.75, 1))],
    'bak_midden': [(None, BROEK, ('x', 1.95, 1.78, 1.78, 1))],
    'bak_boeg': [(None, BROEK, ('x', 1.36, 1.22, 1.2, 1))],
    # bemanning in het tussendek
    'tussen_touw': [
        (((3060, 1640), (3078, 1661), (3136, 1659), (3139, 1690), (3138, 1760), (3060, 1760)), STOF, ('x', 1.75, 1.85, 2.0, 1)),
        (((3040, 1570), (3230, 1570), (3230, 1657), (3136, 1658), (3078, 1660), (3040, 1668)), STOF, (66, 41, 28)),
        (((3137, 1655), (3230, 1655), (3230, 1770), (3137, 1770)), STOF, (86, 62, 48)),
        (vak(3090, 1580, 3170, 1656), HUID, ('x', .72, .55, .42, .4)),
        (vak(3160, 1712, 3210, 1800), HUID, (232, 212, 194)),
        (vak(3076, 1770, 3112, 1850), BROEK, ('x', 2.6, 2.6, 2.6, 1))],
    'tussen_stok': [
        (None, BROEK, ('x', .6, .57, .55, 1)),
        (((1474, 1756), (1492, 1749), (1536, 1700), (1552, 1706), (1552, 1794), (1474, 1794)), BROEK, (72, 71, 61)),
        (((1494, 1748), (1536, 1700), (1500, 1700), (1470, 1720), (1470, 1754)), BROEK, (22, 14, 8)),
        (vak(1460, 1697, 1503, 1750), HUID, (232, 204, 194)),
        (vak(1526, 1694, 1537, 1704), STOF, (150, 138, 122))],
    'tussen_trap': [
        (None, BROEK, ('x', 1.4, 1.36, 1.5, 1)),
        (((2338, 1654), (2362, 1652), (2380, 1674), (2379, 1698), (2425, 1700), (2425, 1742), (2396, 1728), (2370, 1721), (2350, 1702)), STOF, (216, 205, 195)),
        (vak(2320, 1721, 2378, 1740), STOF, (222, 214, 206)),
        (((2320, 1610), (2340, 1650), (2351, 1703), (2370, 1721), (2320, 1721)), STOF, (72, 52, 38)),
        (vak(2366, 1735, 2392, 1760), HUID, (236, 218, 208))],
    # staande en zittende mensen in het tussendek
    'man_staand': [
        (vak(2630, 1690, 2740, 1760), STOF, (72, 46, 33)),
        (((2668, 1712), (2682, 1710), (2696, 1714), (2698, 1734), (2684, 1746), (2670, 1744), (2667, 1728)), STOF, (216, 202, 188)),
        (((2709, 1708), (2734, 1706), (2734, 1748), (2711, 1746), (2708, 1732)), STOF, (247, 240, 234)),
        (vak(2690, 1600, 2740, 1760), HUID, ('x', .55, .47, .42, .25))],
    'kind_staand': [(vak(1395, 1780, 1420, 1830), STOF, (140, 113, 95))],
    'kind_schot': [(vak(2880, 1780, 2940, 1830), STOF, (106, 86, 71))],
    'man_paal': [
        (vak(5090, 1700, 5146, 1775), STOF, (112, 86, 66)),
        (vak(5146, 1700, 5200, 1775), STOF, (244, 238, 226)),
        (vak(5080, 1600, 5143, 1712), HUID, ('x', .9, .7, .5, .25)),
        (vak(5146, 1648, 5172, 1712), HUID, (88, 57, 47))],
    'man_tralies': [
        (vak(4100, 1650, 4200, 1712), STOF, (78, 49, 27)),
        (vak(4140, 1796, 4168, 1862), HUID, (64, 40, 30))],
    # kooien achterin
    'achter_boven_1': [
        (vak(1030, 1660, 1110, 1730), STOF, (83, 55, 44)),
        (((1061, 1681), (1070, 1680), (1080, 1698), (1078, 1703), (1068, 1703)), STOF, (238, 232, 222))],
    'achter_boven_2': [(vak(1170, 1660, 1250, 1740), STOF, (86, 62, 51))],
    'achter_boven_3': [
        (vak(1260, 1680, 1380, 1740), STOF, (112, 92, 78)),
        (vak(1260, 1680, 1313, 1740), STOF, (243, 238, 230)),
        (vak(1346, 1690, 1361, 1709), STOF, (224, 218, 208))],
    'achter_onder_1': [(vak(1020, 1810, 1110, 1880), STOF, (76, 53, 46))],
    'achter_onder_2': [(vak(1170, 1810, 1260, 1880), STOF, (70, 51, 42))],
    # liggende mensen
    'rij_6': [(vak(2360, 1810, 2440, 1850), STOF, (70, 50, 44))],
    'rij_7': [(vak(2470, 1805, 2550, 1850), STOF, (104, 86, 76))],
    'rechts_5': [(vak(5682, 1826, 5750, 1864), STOF, (240, 235, 226))],
}
