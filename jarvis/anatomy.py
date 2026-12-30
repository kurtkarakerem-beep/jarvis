"""İnsan anatomisi: deri, kaslar, iskelet, organlar, damarlar, sinirler. Hepsi hesapla çizildi; genel ve sade bir ders maketidir.

Ölçüler: boy 1.9 birim, y yukarı, z izleyene doğru, x sağ (maketin solu).
"""
from __future__ import annotations

import math

import numpy as np

LAYERS = (("deri", "Deri", -1.4), ("kas", "Kaslar", -.84), ("iskelet", "İskelet", -.28), ("organ", "Organlar", .28), ("damar", "Damarlar", .84), ("sinir", "Sinirler", 1.4))
SKIN, MUSCLE, FIBER, BONE, ARTERY, VEIN, NERVE = "#6fd6ff", "#ff6a5a", "#ff9a86", "#f3ead2", "#ff4a55", "#5b8cff", "#ffe071"


def _path(points):
    points = np.asarray(points, float)
    return np.stack([points[:-1], points[1:]], 1)


def _smooth(keys, n):
    """(y, ...) anahtarlarının arasını yumuşakça doldurur."""
    keys = np.asarray(keys, float)
    t, at = np.linspace(0, len(keys) - 1, n), np.arange(len(keys))
    out = np.empty((n, keys.shape[1]))
    slope = np.gradient(keys, axis=0)
    k = np.minimum(t.astype(int), len(keys) - 2)
    u = (t - at[k])[:, None]
    out[:] = (2 * u ** 3 - 3 * u ** 2 + 1) * keys[k] + (u ** 3 - 2 * u ** 2 + u) * slope[k] + (3 * u ** 2 - 2 * u ** 3) * keys[k + 1] + (u ** 3 - u ** 2) * slope[k + 1]
    return out


def tube(keys, rings=10, around=18, ribs=8):
    """keys: (x, y, z, yarıçap x, yarıçap z). Yatay halkalar ve boyuna çizgilerle gövde parçası."""
    k = _smooth(keys, rings)
    a = np.linspace(0, math.tau, around, endpoint=False)
    grid = np.stack([k[:, :1] + np.abs(k[:, 3:4]) * np.cos(a), np.repeat(k[:, 1:2], around, 1), k[:, 2:3] + np.abs(k[:, 4:5]) * np.sin(a)], 2)
    loops = np.stack([grid, np.roll(grid, -1, 1)], 2).reshape(-1, 2, 3)
    fine = _smooth(keys, rings if rings < 7 else round(rings * 1.4))
    b = np.linspace(0, math.tau, ribs, endpoint=False)
    long = np.stack([fine[:, :1] + np.abs(fine[:, 3:4]) * np.cos(b), np.repeat(fine[:, 1:2], ribs, 1), fine[:, 2:3] + np.abs(fine[:, 4:5]) * np.sin(b)], 2)
    return np.concatenate([loops, np.stack([long[:-1], long[1:]], 2).reshape(-1, 2, 3)])


def blob(at, r, rows=5, columns=8, n=20):
    """Yumurta biçimli organ."""
    from .hologram import ball
    return ball(1, rows=rows, columns=columns, n=n) * r + at


def spindle(a, b, r, fibers=8, n=9, flat=1.0, bend=(0, 0, 0)):
    """Kas: iki kirişe doğru incelen lif demeti."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    way = (b - a) / max(1e-6, np.linalg.norm(b - a))
    side = np.cross(way, (0, 0, 1.0))
    side /= max(1e-6, np.linalg.norm(side))
    front = np.cross(side, way)
    t = np.linspace(0, 1, n)[:, None]
    belly = np.sin(math.pi * t) ** .8 * r + .15 * r
    line = a + (b - a) * t + np.sin(math.pi * t) * np.asarray(bend, float)
    out = []
    for c in np.linspace(0, math.tau, fibers, endpoint=False):
        out.append(_path(line + belly * (side * math.cos(c) + front * math.sin(c) * flat)))
    ring = np.linspace(0, math.tau, 13)[:, None]
    for k in (n // 3, 2 * n // 3):
        out.append(_path(line[k] + belly[k] * (side * np.cos(ring) + front * np.sin(ring) * flat)))
    return np.concatenate(out)


def fan(root, edge0, edge1, fibers=9, n=5, out=.012):
    """Yelpaze kas: bir noktadan bir kenara açılan lifler."""
    root, e0, e1 = (np.asarray(v, float) for v in (root, edge0, edge1))
    t = np.linspace(0, 1, n)[:, None]
    lines = []
    for k in np.linspace(0, 1, fibers):
        end = e0 + (e1 - e0) * k
        lines.append(_path(root + (end - root) * t + np.sin(math.pi * t) * (0, 0, math.copysign(out, root[2] + end[2]))))
    return np.concatenate([*lines, _path([e0, e1])])


def mirror(lines):
    return np.concatenate([lines, lines * (-1, 1, 1)])


ARM = [(.172, .60, 0, .046, .05), (.186, .50, 0, .041, .045), (.198, .38, 0, .034, .038), (.205, .29, 0, .028, .032), (.212, .20, .008, .030, .031), (.219, .10, .016, .021, .022), (.222, .045, .02, .017, .013)]
LEG = [(.078, .07, 0, .078, .085), (.083, -.06, .004, .071, .077), (.083, -.22, .008, .057, .06), (.079, -.36, .008, .046, .049), (.077, -.43, .01, .043, .047), (.078, -.55, -.008, .044, .053), (.077, -.70, -.006, .031, .036), (.075, -.84, -.004, .023, .026), (.075, -.89, 0, .025, .032)]
TORSO = [(0, .665, -.004, .052, .05), (0, .635, -.004, .105, .062), (0, .585, 0, .150, .080), (0, .50, .004, .152, .093), (0, .40, .002, .136, .088), (0, .29, 0, .117, .075), (0, .20, 0, .125, .076), (0, .11, -.004, .148, .088), (0, .04, -.004, .142, .085)]
HEAD = [(0, .955, -.008, .012, .014), (0, .94, -.006, .046, .056), (0, .90, -.004, .070, .086), (0, .845, .002, .075, .093), (0, .79, .006, .068, .086), (0, .74, .012, .053, .070), (0, .705, .016, .034, .046)]
NECK = [(0, .735, -.012, .046, .046), (0, .69, -.012, .044, .045), (0, .655, -.008, .056, .05)]


def _hand(swell=1.0):
    """El ayası ve beş parmak."""
    out = [tube([(.222, .045, .02, .016, .012), (.224, .01, .022, .012, .028), (.225, -.03, .024, .011, .031)], 5, 12, 6)]
    for k, (z, long) in enumerate(((.050, .055), (.034, .066), (.014, .070), (-.004, .058))):
        out.append(tube([(.225, -.03, z - .004, .007 * swell, .007 * swell), (.225, -.03 - long * .55, z, .006 * swell, .006 * swell), (.222, -.03 - long, z, .003, .003)], 4, 6, 4))
    out.append(tube([(.221, .015, .044, .008, .009), (.218, -.012, .066, .007, .007), (.215, -.034, .072, .003, .004)], 4, 6, 4))
    return np.concatenate(out)


def _foot():
    from .hologram import ball
    return ball(1, rows=4, columns=10, n=18) * (.034, .027, .088) + (.077, -.918, .042)


def skin():
    face = [blob((.026 * s, .845, .085), (.012, .006, .006), 1, 4, 10) for s in (-1, 1)]
    face += [_path([(0, .85, .094), (.0, .81, .112), (-.012, .802, .098), (.012, .802, .098), (0, .81, .112)]), _path([(-.022, .77, .088), (0, .774, .094), (.022, .77, .088), (0, .765, .092), (-.022, .77, .088)])]
    ears = mirror(blob((.077, .83, .0), (.006, .022, .014), 2, 4, 10))
    return [("Deri", np.concatenate([tube(HEAD, 13, 24, 12), *face, ears, tube(NECK, 5, 18, 8), tube(TORSO, 18, 28, 14), mirror(tube(ARM, 18, 14, 7)), mirror(_hand()), mirror(tube(LEG, 24, 18, 8)), mirror(_foot())]), SKIN,
             "Vücudu dış etkenlerden korur, ısıyı dengeler")]


def muscles():
    j = np.concatenate
    head = j([mirror(fan((.045, .775, .05), (.052, .83, .045), (.066, .80, .02), 6)), mirror(fan((.05, .80, .05), (.03, .92, .055), (.068, .89, -.01), 9)), mirror(spindle((.02, .665, .045), (.055, .80, -.02), .013, 7)),
              mirror(spindle((.026, .845, .083), (.027, .846, .083), .012, 6, 5)), tube([(0, .785, .088, .024, .008), (0, .768, .09, .027, .009), (0, .752, .084, .02, .007)], 4, 12, 4)])
    chest = mirror(j([fan((.158, .545, .055), (.008, .61, .083), (.008, .455, .098), 13, 7, .022), fan((.155, .54, .05), (.02, .645, .055), (.09, .635, .05), 5, 5, .014)]))
    belly = [mirror(tube([(.03, y + .028, .076, .026, .014), (.03, y, .082, .028, .018), (.03, y - .028, .076, .026, .014)], 5, 10, 6)) for y in (.41, .345, .28, .205, .13)]
    side = mirror(j([_path([(.148 - .1 * t, .43 - .055 * k - .10 * t, .055 + .03 * math.sin(math.pi * t / 2)) for t in np.linspace(0, .85, 6)]) for k in range(6)] + [_path([(.145 - .02 * (k % 2), .43 - .055 * k, .05), (.132, .38 - .05 * k, -.03)]) for k in range(6)]))
    back = mirror(j([fan((.165, .60, -.03), (.004, .74, -.055), (.004, .42, -.088), 13, 6, .02), fan((.165, .53, -.03), (.01, .42, -.088), (.03, .15, -.082), 12, 7, .02), spindle((.025, .45, -.08), (.025, .12, -.08), .018, 7)]))
    shoulder = mirror(j([spindle((.150, .628, z), (.198, .47, z * .3), .026, 8, 9, .8, (.02, 0, 0)) for z in (-.032, 0, .032)]))
    arm = mirror(j([spindle((.180, .555, .02), (.205, .30, .022), .021, 9, 11), spindle((.183, .56, -.02), (.205, .30, -.024), .023, 9, 11), spindle((.196, .315, .018), (.219, .07, .026), .014, 7, 10), spindle((.215, .315, .0), (.223, .07, .012), .014, 7, 10),
                    spindle((.205, .31, -.02), (.222, .08, .006), .013, 7, 10), _hand(.8)]))
    hip = mirror(j([fan((.135, .0, -.035), (.015, .15, -.08), (.02, .01, -.085), 11, 6, .035), fan((.14, .04, 0), (.10, .17, .05), (.12, .17, -.04), 8, 5, .015)]))
    front = mirror(j([spindle((.088, .10, .055), (.079, -.37, .048), .027, 9, 13), spindle((.118, .03, .025), (.10, -.36, .035), .026, 8, 13), spindle((.055, -.04, .03), (.058, -.37, .035), .024, 8, 11), spindle((.10, .14, .06), (.045, -.38, .02), .007, 4, 12),
                      spindle((.03, .04, .01), (.055, -.24, .005), .022, 7, 10), spindle((.088, -.45, .03), (.078, -.86, .024), .014, 7, 12)]))
    rear = mirror(j([spindle((.06, .02, -.045), (.052, -.42, -.03), .026, 8, 12), spindle((.09, .02, -.045), (.105, -.42, -.028), .025, 8, 12), spindle((.062, -.40, -.03), (.075, -.82, -.03), .023, 8, 12, 1, (0, .05, -.012)), spindle((.094, -.40, -.03), (.076, -.82, -.03), .022, 8, 12, 1, (0, .05, -.012)),
                     _foot() * (.9, .9, .95) + (.0077, -.092, .002)]))
    return [("Baş ve boyun kasları", head, MUSCLE, "Çiğner, yüzü ve boynu oynatır"), ("Göğüs kasları", chest, FIBER, "Kolu öne ve içe çeker"), ("Karın kasları", j(belly + [side]), MUSCLE, "Gövdeyi büker, iç organları korur"),
            ("Sırt kasları", back, FIBER, "Omurgayı dik tutar, kolu geri çeker"), ("Omuz kasları", shoulder, FIBER, "Kolu yana ve yukarı kaldırır"), ("Kol kasları", arm, MUSCLE, "Pazı kolu büker, arka kol açar"), ("Kalça kasları", hip, FIBER, "Bacağı geriye iter, ayakta tutar"),
            ("Ön bacak kasları", front, MUSCLE, "Dizi düzleştirir, bacağı kaldırır"), ("Arka bacak ve baldır", rear, FIBER, "Dizi büker, parmak ucunda yükseltir")]


def _bone(a, b, r, knob=1.7):
    """Uzun kemik: ince gövde, iki şişkin uç."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ts = (0, .06, .16, .5, .84, .94, 1)
    ks = (.6, knob, 1.05, .85, 1.05, knob, .6)
    if r < .006:            # parmak kemikleri ekranda birkaç noktadır
        return tube([(*(a + (b - a) * t), r * k, r * k) for t, k in zip((0, .1, .5, .9, 1), (.5, knob, .8, knob, .5))], 5, 4, 4)
    return tube([(*(a + (b - a) * t), r * k, r * k) for t, k in zip(ts, ks)], 11, 8, 6)


def skeleton():
    j = np.concatenate
    skull = j([blob((0, .865, -.008), (.066, .075, .084), 7, 12, 24), mirror(blob((.026, .835, .068), (.017, .015, .008), 2, 5, 14)), _path([(-.009, .80, .080), (0, .825, .086), (.009, .80, .080), (-.009, .80, .080)]),
               tube([(0, .79, .03, .046, .05), (0, .765, .034, .042, .05), (0, .735, .036, .034, .046), (0, .722, .038, .024, .04)], 5, 18, 6), *[_path([(x, .776, .085 - abs(x) * .5), (x, .756, .085 - abs(x) * .5)]) for x in np.linspace(-.026, .026, 8)]])
    spine = [blob((0, y, -.045 + .02 * math.sin((y - .1) * 9)), (.013 + .010 * (.7 - y), .0095, .013 + .006 * (.7 - y)), 1, 4, 10) for y in np.linspace(.72, .13, 24)]
    spine += [_path([(0, y, -.058 + .02 * math.sin((y - .1) * 9)), (0, y - .010, -.082 + .02 * math.sin((y - .1) * 9))]) for y in np.linspace(.70, .15, 22)]
    ribs, a = [], np.linspace(-math.pi / 2, math.pi / 2 * .93, 14)
    for k in range(12):
        y, wide = .612 - k * .0262, (.070, .092, .108, .120, .128, .133, .136, .136, .132, .126, .112, .096)[k]
        reach = a if k < 7 else a[:14 - (k - 6) * (1 if k < 10 else 2)]
        for lift in (0, -.007):
            ribs.append(_path(np.stack([wide * np.cos(reach), y + lift - .030 * (np.sin(reach) + 1) + (.012 if k > 4 else 0) * (np.sin(reach) + 1), -.002 + .078 * np.sin(reach)], 1)))
    cage = j([mirror(j(ribs)), tube([(0, .605, .070, .018, .005), (0, .57, .078, .013, .005), (0, .47, .086, .015, .005), (0, .43, .084, .006, .003)], 8, 10, 4)])
    girdle = mirror(j([_path([(.012, .612, .068), (.06, .628, .058), (.11, .632, .03), (.155, .622, 0)]), _path([(.012, .604, .068), (.06, .619, .058), (.11, .623, .03), (.155, .613, 0)]), _path([(.05, .60, -.07), (.15, .605, -.03), (.145, .55, -.045), (.075, .45, -.078), (.05, .60, -.07)]), _path([(.055, .575, -.078), (.155, .612, -.035)])]))
    pelvis = mirror(j([_path([(.02, .13, -.055), (.07, .18, -.055), (.125, .175, -.01), (.135, .14, .03), (.105, .09, .045), (.075, .055, .035), (.015, .035, .05), (.012, .015, .045), (.04, -.005, .01), (.055, -.015, -.02), (.045, .04, -.045), (.02, .13, -.055)]),
                       *[_path([(.02 + .02 * k, .13 - .012 * k, -.055 + .012 * k), (.07 + .018 * k, .178, -.05 + .016 * k)]) for k in range(4)], blob((.092, .055, .0), (.024, .024, .02), 2, 6, 14), _path([(.06, .035, .04), (.035, .01, .03), (.05, .0, .01), (.075, .03, .02), (.06, .035, .04)]) ]))
    sacrum = tube([(0, .125, -.052, .034, .014), (0, .08, -.060, .022, .011), (0, .03, -.055, .008, .006)], 6, 10, 6)
    arms = [_bone((.168, .60, 0), (.203, .325, 0), .011), _bone((.197, .315, .004), (.215, .065, .018), .0072), _bone((.211, .315, -.006), (.225, .065, .014), .0072), blob((.167, .602, 0), (.019, .019, .019), 2, 6, 12)]
    arms += [blob((.220 + .003 * (k % 2), .05 - .010 * (k // 4), .004 + .010 * (k % 4)), (.005, .005, .005), 1, 3, 6) for k in range(8)]
    for z, long in ((.050, .055), (.034, .066), (.014, .070), (-.004, .058)):
        arms += [_bone((.222, .032, .020 + (z - .02) * .5), (.225, -.024, z - .003), .0035, 1.5), *[_bone((.225, -.03 - long * a0, z), (.224, -.03 - long * a1, z), .0028, 1.5) for a0, a1 in ((0, .42), (.47, .74), (.79, 1))]]
    arms += [_bone((.221, .035, .036), (.219, -.004, .058), .0036, 1.5), _bone((.218, -.008, .061), (.215, -.034, .072), .003, 1.5)]
    legs = [blob((.092, .055, 0), (.020, .020, .020), 2, 6, 12), _bone((.118, .035, 0), (.079, -.405, .005), .0145), _path([(.095, .055, 0), (.118, .035, 0)]), blob((.079, -.415, .040), (.015, .018, .008), 2, 6, 12), _bone((.074, -.435, .004), (.073, -.865, .004), .0125), _bone((.103, -.455, -.012), (.094, -.865, -.004), .006),
            blob((.076, -.915, -.022), (.018, .020, .030), 3, 6, 12), blob((.076, -.895, .018), (.020, .014, .022), 2, 6, 12)]
    for k in range(5):
        x = .056 + .0115 * k
        legs += [_bone((.066 + .006 * k, -.905, .035), (x, -.926, .088 - .005 * k), .0042, 1.5), _bone((x, -.929, .093 - .005 * k), (x, -.932, .120 - .008 * k), .0035, 1.5)]
    return [("Kafatası", skull, BONE, "Beyni ve gözleri korur"), ("Omurga", j([*spine, sacrum]), BONE, "Gövdeyi taşır, omuriliği korur"), ("Göğüs kafesi", cage, BONE, "Kalbi ve akciğerleri korur, 12 çift kaburga"),
            ("Köprücük ve kürek", girdle, BONE, "Kolu gövdeye bağlar"), ("Leğen kemiği", pelvis, BONE, "Gövdenin yükünü bacaklara aktarır"), ("Kol ve el kemikleri", mirror(j(arms)), BONE, "Pazı kemiği, ön kol, 27 el kemiği"), ("Bacak ve ayak kemikleri", mirror(j(legs)), BONE, "Uyluk kemiği vücudun en uzun kemiğidir")]


def organs():
    j = np.concatenate
    folds = [np.stack([(.058 - .012 * abs(t)) * np.cos(a) * math.sqrt(max(.05, 1 - t * t)), .872 + .052 * np.sin(a) * math.sqrt(max(.05, 1 - t * t)) + .004 * np.sin(a * 9 + t * 7), np.full(40, -.004 + .074 * t) + .004 * np.cos(a * 7)], 1) for t in np.linspace(-.9, .9, 11) for a in [np.linspace(-.35, math.pi + .35, 40)]]
    brain = j([*[_path(f) for f in folds], _path([(0, .872 + .055 * math.sin(a), .076 * math.cos(a)) for a in np.linspace(0, math.pi, 16)]), blob((0, .82, -.045), (.034, .018, .024), 5, 4, 16), tube([(0, .82, -.015, .012, .012), (0, .765, -.022, .008, .008)], 4, 8, 4)])
    lungs = [tube([(s * .040, .605, -.005, .014, .018), (s * .055, .56, 0, .034, .045), (s * .066, .49, 0, .046, .062), (s * .072, .43, -.002, .050, .066), (s * .075, .385, -.012, .044, .046)], 10, 18, 10) * (1 if s > 0 else 1, 1, 1) for s in (-1, 1)]
    airway = [_path([(0, .72, .012), (0, .565, .005)]), tube([(0, .72, .012, .010, .009), (0, .565, .005, .009, .008)], 14, 10, 0) ]
    for s in (-1, 1):
        airway.append(_path([(0, .565, .005), (s * .03, .535, .005), (s * .055, .50, .0), (s * .07, .45, -.005)]))
        airway += [_path([(s * x, y, 0), (s * (x + .024), y - .032, .018), (s * (x + .03), y - .055, .02)]) for x, y in ((.03, .535), (.045, .515), (.055, .495), (.062, .47))]
        airway += [_path([(s * x, y, 0), (s * (x - .004), y - .035, .02), (s * (x - .002), y - .06, .025)]) for x, y in ((.05, .505), (.063, .475))]
    heart = blob((0, 0, 0), (.036, .046, .032), 6, 9, 20)
    c, si = math.cos(.5), math.sin(.5)
    heart = heart @ np.array([[c, -si, 0], [si, c, 0], [0, 0, 1]]).T * (1, 1, 1) + (.016, .475, .046)
    heart = j([heart, tube([(.006, .515, .035, .010, .010), (.004, .548, .03, .010, .010)], 4, 10, 4)])
    liver = tube([(-.052, .385, .012, .055, .042), (-.050, .365, .016, .068, .052), (-.056, .335, .016, .060, .046), (-.074, .305, .010, .034, .030)], 9, 20, 10)
    stomach = tube([(.040, .388, .012, .020, .020), (.058, .365, .016, .034, .030), (.056, .335, .022, .033, .029), (.034, .310, .028, .026, .022), (.004, .305, .028, .012, .012)], 9, 16, 8)
    kidneys = mirror(blob((.052, .285, -.045), (.019, .034, .016), 4, 7, 16))
    colon = []
    way = _smooth([(-.082, .125, .03), (-.086, .20, .03), (-.080, .272, .034), (0, .262, .05), (.080, .275, .034), (.088, .20, .03), (.080, .125, .03), (.035, .10, .03), (0, .06, .0)], 58)
    for k, at in enumerate(way):
        turn = np.linspace(0, math.tau, 9)
        step = way[min(57, k + 1)] - way[max(0, k - 1)]
        step /= max(1e-6, np.linalg.norm(step))
        side = np.cross(step, (0, 0, 1.0))
        side /= max(1e-6, np.linalg.norm(side))
        r = .0155 + .002 * math.cos(k * 1.6)
        colon.append(_path(at + r * (np.cos(turn)[:, None] * side + np.sin(turn)[:, None] * (0, 0, 1))))
    t = np.linspace(0, 1, 260)
    small = _path(np.stack([.058 * np.sin(t * 46) * (1 - .3 * t), .245 - .13 * t + .010 * np.cos(t * 92), .032 + .020 * np.cos(t * 31)], 1))
    bladder = blob((0, .055, .038), (.026, .022, .022), 4, 7, 16)
    return [("Beyin", brain, "#e6a6ff", "Düşünür, hareketi ve duyuları yönetir"), ("Akciğerler", j(lungs), "#ff9fb2", "Kana oksijen verir, karbondioksiti atar"), ("Soluk borusu", j(airway), "#bfe9ff", "Havayı akciğerlere taşır"), ("Kalp", heart, "#ff3b4e", "Dakikada yaklaşık 70 kez kan pompalar"),
            ("Karaciğer", liver, "#d9694a", "Kanı temizler, enerji depolar"), ("Mide", stomach, "#ffb35c", "Besinleri asitle sindirir"), ("Böbrekler", kidneys, "#e2586b", "Kanı süzer, idrar yapar"), ("Kalın bağırsak", j(colon), "#ffa27a", "Suyu geri emer"), ("İnce bağırsak", small, "#ffd0a0", "Besinleri kana geçirir"), ("Mesane", bladder, "#ffe27a", "İdrarı biriktirir")]


def _branches(points, seed, count, reach):
    """Ana daldan ayrılan ince dallar."""
    rng, points, out = np.random.default_rng(seed), np.asarray(points, float), []
    for k in range(count):
        t = rng.uniform(.08, .97) * (len(points) - 1)
        a = points[int(t)] + (points[min(len(points) - 1, int(t) + 1)] - points[int(t)]) * (t % 1)
        way = np.array([rng.uniform(-1, 1), rng.uniform(-1.6, -.2), rng.uniform(-1, 1)]) * reach
        out.append(_path([a, a + way * (.5, .4, .5), a + way]))
    return np.concatenate(out)


def vessels():
    out = []
    for name, color, dx, dz, job, seed in (("Atardamarlar", ARTERY, .0, .006, "Temiz kanı kalpten vücuda taşır", 3), ("Toplardamarlar", VEIN, .012, -.008, "Kirli kanı kalbe geri getirir", 8)):
        o = np.array([dx, 0, dz])
        arm = _smooth(np.array([(.012, .55, .02), (.09, .60, .02), (.165, .585, .008), (.19, .45, .006), (.202, .31, .008), (.214, .18, .012), (.221, .04, .022)]) + o * (.6, 1, 1), 26)
        leg = _smooth(np.array([(.0, .16, -.02), (.045, .11, .01), (.078, .04, .03), (.076, -.15, .02), (.072, -.36, -.012), (.078, -.55, -.008), (.076, -.75, .0), (.076, -.89, .012), (.076, -.925, .08)]) + o * (.8, 1, 1), 34)
        neck = _smooth(np.array([(.01, .56, .02), (.024, .64, .014), (.032, .72, .012), (.040, .80, .02), (.050, .87, .02), (.03, .93, .0)]) + o * (.4, 1, 1), 16)
        thin = [_branches(arm[6:], seed, 30, .032), _branches(leg[5:], seed + 1, 52, .042), _branches(neck, seed + 2, 24, .036)]
        hand = [_path([arm[-1], (.224, -.03, z), (.224, -.085 + abs(z - .02) * .4, z)]) for z in (.05, .034, .014, -.002)]
        trunk = _smooth(np.array([(.012, .50, .03), (.008, .55, .012), (.004, .50, -.022), (.003, .33, -.026), (0, .16, -.02)]) + (o if dx else 0), 22)
        twigs = [_path([(dx, y, -.024 + dz), (.045, y - .008, -.01), (.085 + .02 * math.sin(y * 20), y - .03, .03 + dz)]) for y in np.linspace(.52, .19, 12)]
        thick = [_path(v + e) for v in (arm, leg, neck) for e in ((0, 0, 0), (.0025, 0, 0))]
        lines = np.concatenate([mirror(np.concatenate([*thick, *thin, *hand, *twigs])), _path(trunk), _path(trunk + (.004, 0, 0)), _path(trunk + (0, 0, .004))])
        out.append((name, lines, color, job))
    c, si = math.cos(.5), math.sin(.5)
    out.append(("Kalp ", blob((0, 0, 0), (.032, .042, .028), 5, 8, 18) @ np.array([[c, -si, 0], [si, c, 0], [0, 0, 1]]).T + (.016, .475, .040), "#ff7480", "Kanı damarlara pompalar"))
    return out


def nerves():
    j = np.concatenate
    cord = np.array([(0, y, -.045 + .02 * math.sin((y - .1) * 9)) for y in np.linspace(.80, .20, 26)])
    brain = j([_path([(.056 * math.cos(a) * w, .872 + .05 * math.sin(a), .072 * t) for a in np.linspace(-.3, math.pi + .3, 22)]) for t in np.linspace(-.9, .9, 9) for w in [math.sqrt(max(.05, 1 - t * t))]])
    fine = [_path([(0, y, cord[int((.80 - y) / .6 * 25)][2]), (.05, y - .02, -.05), (.11, y - .045, -.01), (.115 - .02 * (k % 2), y - .07, .05)]) for k, y in enumerate(np.linspace(.60, .24, 14))]
    arms = [_smooth([(0, .66 - .015 * k, -.04), (.08, .62 - .006 * k, -.02), (.165, .575, .0 + .008 * (k - 1)), (.196, .40, .01 * (k - 1)), (.206, .30, .012 * (k - 1)), (.22, .05, .02 + .012 * (k - 1)), (.225, -.08, .024 + .02 * (k - 1))], 28) for k in range(3)]
    legs = [_smooth([(0, .22 - .02 * k, -.04), (.05, .10, -.045), (.08, .0, -.045 + .05 * k), (.082, -.20, -.02 + .025 * k), (.078, -.42, -.025 + .02 * k), (.080, -.65, -.02 + .025 * k), (.076, -.90, -.01 + .02 * k), (.074, -.93, .09)], 34) for k in range(3)]
    face = [_path([(.045, .80, .0), (.06, .83, .05), (.02 + .01 * k, .77 + .035 * k, .088)]) for k in range(5)]
    return [("Beyin ve omurilik", j([brain, *[_path(cord + (dx, 0, 0)) for dx in (-.004, 0, .004)]]), "#fff0b0", "Bütün sinir sisteminin merkezi"),
            ("Çevre sinirler", mirror(j([*fine, *face, *map(_path, arms), *map(_path, legs), *[_branches(a[8:], 20 + k, 14, .028) for k, a in enumerate(arms)], *[_branches(a[5:], 30 + k, 22, .034) for k, a in enumerate(legs)]])), NERVE, "Beyinle vücut arasında haber taşır")]


def limb_axis(lines):
    """Çizginin ait olduğu uzvun ortası: kol, bacak ya da gövde. Uzvun önü ve arkası buna göre ayrılır."""
    m = lines.mean(1)
    arm, leg = (np.abs(m[:, 0]) > .150) & (m[:, 1] < .63), m[:, 1] < .04
    out = np.zeros_like(m)
    out[leg, 0] = .078
    out[arm, 0] = .205
    out[:, 0] *= np.sign(m[:, 0])
    return out


def human():
    from .hologram import Part
    faint = {"deri": .30, "kas": .34, "iskelet": .75, "organ": .85, "damar": .55, "sinir": .45}
    parts = []
    for (key, _, x), make in zip(LAYERS, (skin, muscles, skeleton, organs, vessels, nerves)):
        for name, lines, color, job in make():
            parts.append(Part(name, lines, pull=(x, 0, 0), tint=color, job=job, layer=key, fade=faint[key], core=limb_axis(lines)))
    return parts
