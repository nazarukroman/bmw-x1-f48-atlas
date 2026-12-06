import bpy
import numpy as np
from mathutils import Vector

import geometry as g


def ramp(value, lo, hi):
    u = np.clip((value - lo) / (hi - lo), 0, 1)
    return u * u * (3 - 2 * u)


def radial_basis(points, centres):
    squared = ((points[:, None, :] - centres[None, :, :]) ** 2).sum(axis=2)
    return squared * np.log(np.maximum(squared, 1e-14))


def intake_field():
    anchors = np.array([
        (.587, .455, -.090, -.111, -.013), (.616, .548, -.080, -.060, -.072),
        (.664, .573, -.075, -.037, -.069), (.737, .593, -.055, -.007, -.034),
        (.797, .605, -.050, -.005, -.002), (.830, .592, -.065, .010, .002),
        (.838, .462, -.105, .007, .005), (.835, .320, -.110, -.008, -.003),
        (.792, .289, -.118, .004, .017), (.614, .305, -.101, .017, -.011),
        (.565, .346, -.091, -.009, -.005), (.567, .373, -.098, -.035, -.008),
        (.511, .480, -.024, -.063, -.038), (.501, .411, -.021, -.026, -.024),
        (.445, .343, -.010, .052, -.022), (.340, .286, -.007, .090, -.004),
        (.210, .275, 0, .055, -.004), (.485, .570, -.024, -.027, -.022),
    ])
    pinned = [(u, z, 0, 0, 0) for u in (.02, .25, .47, .62, .82, .91)
              for z in (.19, .695)]
    pinned += [(u, z, 0, 0, 0) for u in (.03, .926) for z in (.3, .43, .56)]
    anchors = np.vstack([anchors, pinned])
    centres = anchors[:, :2]
    affine = np.column_stack([np.ones(len(centres)), centres])
    system = np.block([[radial_basis(centres, centres), affine], [affine.T, np.zeros((3, 3))]])
    coefficients = np.linalg.solve(system, np.vstack([anchors[:, 2:], np.zeros((3, 3))]))
    return centres, coefficients


CENTRES, COEFFICIENTS = intake_field()


def fit_coordinates(points):
    result = points.copy()
    x, y, z = points.T
    u = abs(y)
    mask = (x < -1.72) & (z < .71) & (z > .18) & (u < .93)
    if np.any(mask):
        uv = np.column_stack([u[mask], z[mask]])
        basis = np.column_stack([radial_basis(uv, CENTRES), np.ones(len(uv)), uv])
        delta = basis @ COEFFICIENTS
        wrap = ramp(uv[:, 0], .745, .835)
        delta[:, 0] *= 1-.40*wrap
        delta[:, 1] -= .011*wrap*ramp(uv[:, 1],.22,.29)*(1-ramp(uv[:, 1],.60,.68))
        weight = (1 - ramp(x[mask], -1.91, -1.83)) * (1 - ramp(uv[:, 1], .675, .71))
        weight *= ramp(uv[:, 1], .18, .208) * (1 - ramp(uv[:, 0], .839, .884))
        delta[:, 1] *= np.sign(y[mask]) * ramp(uv[:, 0], .03, .22)
        result[mask] += delta * weight[:, None]
    rear_window = np.exp(-((x-1.57)/.29)**2 - ((z-1.302)/.143)**2) * ramp(u, .50, .64)
    result[:, 0] -= .027 * rear_window
    result[:, 2] -= .01039 * ramp(z, 1.37, 1.59)
    result[:, 0] -= .00645 * ramp(x, 1.68, 2.23)
    return result


def fit_surface(vertices, normals, loops):
    source = np.asarray(vertices, dtype=float)
    fitted = fit_coordinates(source)
    changed = np.flatnonzero(np.any(abs(fitted - source) > 1e-8, axis=1))
    if not len(changed):
        return vertices, normals
    subset = source[changed]
    step = .00003
    gradient = np.stack([(fit_coordinates(subset + delta) - fit_coordinates(subset - delta)) / (2 * step)
                         for delta in np.eye(3) * step], axis=2)
    transforms = np.linalg.inv(gradient).transpose(0, 2, 1)
    lookup = np.full(len(vertices), -1)
    lookup[changed] = np.arange(len(changed))
    indices = lookup[loops]
    affected = indices >= 0
    adjusted = np.array(normals)
    n = np.einsum('ijk,ik->ij', transforms[indices[affected]], adjusted[affected])
    adjusted[affected] = n / np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-12)
    return fitted, adjusted


def intake_trim(shell, trim, polymer, shadow, finish):
    bright = finish('Fog lamp | prismatic lens', (.21, .24, .25), .40, .28, .40)
    def edge(u):
        return g.interp(u, [(.452, -2.178), (.56, -2.143), (.65, -2.108),
                            (.74, -2.073), (.80, -2.018), (.845, -1.984)])
    def lateral(u):
        return u-.011*ramp(u,.745,.835)
    for side in (-1, 1):
        sections = [(.463, .439, .442), (.492, .436, .445), (.57, .440, .453),
                    (.67, .442, .461), (.734, .444, .468), (.756, .445, .472),
                    (.775, .446, .484), (.808, .448, .521), (.832, .450, .548),
                    (.839, .452, .552)]
        rows = [[(edge(u) + dx, side*lateral(u), h) for dx, h in
                 [(.027, low), (.004, low), (0, low+.002), (.002, high-.001),
                  (.005, high), (.024, high-.002)]] for u, low, high in sections]
        blade = g.grid('xLine swept intake blade', rows, trim, side > 0)
        blade.parent = shell
        for level in (.338, .383):
            start = .646 if level < .35 else .603
            rows = [[(edge(u)+dx, side*lateral(u), level+.010*(u-.63)+dz)
                     for dx, dz in [(.070, -.010), (.030, -.002), (.029, .001), (.062, .008)]]
                    for u in g.seq(start, .833, 22)]
            g.grid('Lower side duct louvre', rows, polymer, side > 0).parent = shell
        rows = [[(edge(u)+dx, side*lateral(u), h) for dx, h in [(.008, .428), (.006, .433), (.006, .446)]]
                for u in g.seq(.706, .836, 24)]
        g.grid('Fog lamp lens', rows, bright, side > 0).parent = shell
        for u in g.seq(.713, .831, 11):
            rows = [[(edge(v)+.0055, side*lateral(v), h) for h in (.429, .444)] for v in (u, u+.0014)]
            g.grid('Fog lamp flute', rows, polymer, side > 0).parent = shell
        rows = [[(edge(u)+.105, side*u, z) for z in (.27, .62)] for u in g.seq(.45, .86, 24)]
        g.grid('Side duct backing', rows, shadow, side > 0).parent = shell


def cabin_vents(cabin, dashboard, finish):
    vent = finish('Cabin | vent louvres', (.031, .034, .036), .15, .41)
    recess = finish('Cabin | vent recess', (.006, .007, .008), 0, .78)
    recess.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.10
    frame = finish('Cabin | piano black trim', (.012, .014, .017), .21, .20, .55)
    silver = finish('Cabin | satin aluminium', (.43, .45, .47), .76, .30)
    signal = finish('Cabin | hazard marking', (.61, .012, .017), .04, .43)
    before = set(g.GROUP.objects)
    def surface(y, z, depth=0):
        point = Vector((-.409, y, z))
        hit, position, _, _ = dashboard.ray_cast(point, Vector((-1, 0, 0)))
        if not hit:
            raise ValueError(f'Dashboard surface missing at {y}, {z}')
        return (position.x + depth, y, z)
    def strip(name, lo, hi, low, high, material, offset, taper=0):
        rows = []
        for y in g.seq(lo, hi, 28):
            edge = (2*abs(y-(lo+hi)/2)/(hi-lo))**6
            rows.append([surface(y, low+taper*edge, offset), surface(y, high-taper*edge, offset)])
        return g.grid(name, rows, material)
    strip('Central vent bezel', -.156, .176, .949, .995, frame, .0025, .004)
    for lo, hi in [(-.147, -.014), (.025, .166)]:
        strip('Black air channel', lo, hi, .954, .991, recess, .004, .002)
        for i in range(4):
            z = .958 + .0093*i
            rows = [[surface(y,z-.0010,.006),surface(y,z+.0008,.007),surface(y,z+.0020,.0045)]
                    for y in g.seq(lo+.003,hi-.003,18)]
            g.grid('Adjustable air louvre',rows,vent)
        center=(lo+hi)/2
        strip('Air direction tab',center-.015,center+.015,.972,.977,silver,.008,.0012)
    strip('Hazard and lock switch',-.012,.023,.953,.992,vent,.007,.002)
    strip('Hazard button',-.005,.016,.975,.989,frame,.009,.001)
    strip('Lock button',-.005,.016,.955,.972,frame,.009,.001)
    triangle=[(.001,.980),(.0055,.9865),(.010,.980),(.001,.980)]
    g.line('Hazard triangle',[surface(y,z,.010) for y,z in triangle],.00075,signal)
    strip('Central vent lower trim',-.15,.17,.948,.951,silver,.004,.0005)
    for name, offset, material in [('Passenger fascia trim', .0025, frame), ('Passenger fascia edge', .003, silver)]:
        rows=[]
        for y in g.seq(.170,.525,36):
            t=(y-.17)/.355
            low=.949+.017*t*t
            top=.994+.013*t*t
            span=(low,top) if name=='Passenger fascia trim' else (low-.0013,low+.0015)
            rows.append([surface(y,z,offset) for z in span])
        g.grid(name,rows,material)
    def console(y, z, depth=0):
        hit, pos, _, _ = dashboard.ray_cast(Vector((.40, y, z)), Vector((-1, 0, 0)))
        if not hit or pos.x < .20:
            raise ValueError(f'Rear console surface missing at {y}, {z}')
        return (pos.x + depth, y, z)
    def rear_strip(name, lo, hi, low, high, material, depth):
        rows = []
        for y in g.seq(lo, hi, 20):
            rounding = .002*(2*abs(y-(lo+hi)/2)/(hi-lo))**6
            rows.append([console(y, low+rounding, depth), console(y, high-rounding, depth)])
        g.grid(name, rows, material)
    cy,cz=.0001,.5545
    outer=g.rounded([(-.075,.514),(.075,.514),(.075,.595),(-.075,.595)],.14,7)
    rows=[]
    for y,z in outer+[outer[0]]:
        rows.append([console(cy+(y-cy)*sy,cz+(z-cz)*sz,depth) for sy,sz,depth in
                    [(1,1,.001),(.992,.982,.0045),(.968,.934,.006),(.946,.900,.005),
                     (.933,.880,.0028)]])
    g.grid('Rear vent rolled bezel',rows,vent)
    rear_strip('Rear charging panel',-.056,.056,.466,.512,vent,.002)
    for side in (-1, 1):
        lo, hi = sorted((side*.008, side*.0685))
        rear_strip('Rear vent throat', lo, hi, .519, .590, recess, .002)
        for z in g.seq(.525,.586,6):
            rows = [[console(y,z-.001,.005),console(y,z+.0003,.008),console(y,z+.002,.005)]
                    for y in g.seq(lo+.0015,hi-.0015,18)]
            g.grid('Rear air louvre', rows, vent)
        center=(lo+hi)/2
        rear_strip('Rear airflow tab', center-.0125, center+.0125, .552, .5565, silver, .009)
        for name, width, marker, depth in [('USB-C connector lip', .005, silver, .0035),
                                            ('USB-C connector opening', .0039, recess, .004)]:
            u=.0125*side
            rows=[]
            for y in g.seq(u-width,u+width,16):
                dy=max(0,abs(y-u)-width*.64)
                h=max(.0001, max(0., (width*.36)**2-dy**2)**.5)
                rows.append([console(y,.496-h,depth),console(y,.496+h,depth)])
            g.grid(name,rows,marker)
    rear_strip('Rear vent divider',-.008,.008,.520,.590,vent,.0035)
    rear_strip('Rear air volume wheel',-.0027,.0027,.543,.572,frame,.009)
    rear_strip('Volume wheel index',-.0012,.0012,.555,.562,silver,.010)
    parts = list(set(g.GROUP.objects)-before)
    bpy.ops.object.select_all(action='DESELECT')
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = next(o for o in parts if o.type == 'MESH')
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()
    assembly = bpy.context.object
    assembly.name = 'Cabin air vents'
    assembly.parent = cabin
