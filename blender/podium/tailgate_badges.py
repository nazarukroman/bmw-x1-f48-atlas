import sys
from math import cos, exp, pi, sin
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

scene = bpy.data.scenes['BMW X1 | exterior and cabin']
bpy.context.window.scene = scene
bpy.context.view_layer.update()
panel = scene.objects['Body trim']


def finish(name, rgb, metal, roughness):
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.diffuse_color = (*rgb, 1)
    if not material.node_tree:
        material.use_nodes = True
    shader = material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*rgb, 1)
    shader.inputs['Metallic'].default_value = metal
    shader.inputs['Roughness'].default_value = roughness
    if not shader.inputs['Base Color'].is_linked:
        color = material.node_tree.nodes.new('ShaderNodeVertexColor')
        color.layer_name = 'Reflectance'
        color.location = (shader.location.x - 360, shader.location.y)
        material.node_tree.links.new(color.outputs['Color'], shader.inputs['Base Color'])
    return material


chrome = finish('Tailgate | cut chrome', (0.63, 0.66, 0.69), 0.99, 0.056)
enamel = finish('Tailgate | black enamel', (0.0035, 0.0042, 0.005), 0.08, 0.285)
satin = finish('Tailgate | satin script', (0.785, 0.81, 0.825), 0.78, 0.139)
seal = finish('Tailgate | mounting strip', (0.004, 0.0043, 0.0048), 0.01, 0.62)
return_edge = finish('Tailgate | chrome returns', (0.25, 0.27, 0.30), 0.97, 0.105)


def contact_material():
    name = 'Tailgate | contact'
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = finish(name, (0, 0, 0), 1, 1)
    mat.surface_render_method = 'BLENDED'
    mat.use_backface_culling = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    ramp = bpy.data.images.new(name, width=32, height=8, alpha=True)
    pixels = np.zeros((8, 32, 4), dtype='float32')
    pixels[:, :, 3] = np.linspace(0, 1, 32)
    ramp.pixels.foreach_set(pixels.ravel())
    ramp.pack()
    tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = ramp
    tex.location = (shader.location.x - 360, shader.location.y - 190)
    tex.extension = 'EXTEND'
    mat.node_tree.links.new(tex.outputs['Alpha'], shader.inputs['Alpha'])
    return mat


shadow = contact_material()
materials = [chrome, enamel, satin, seal, return_edge, shadow]


def reflectance(material_id, normal, depth):
    material = materials[material_id]
    rgb = material.diffuse_color[:3]
    if material == chrome or material == return_edge:
        slope = normal.y - 0.22
        visible = 0.185 + 0.815 / (1 + exp(-8 * (slope + 0.48)))
        visible *= 1 - 0.65 * max(0, normal.x) ** 2
        if material == return_edge:
            visible *= min(1, max(0.06, (depth - 0.34) / 2.5))
        return (*[c * visible for c in rgb], 1)
    return (*rgb, 1)


def samples(y, z):
    return [1, y, z, y * y, y * z, z * z, y**3, y * y * z, y * z * z, z**3]


def support(y, z, width, height):
    basis, depth = [], []
    for u in np.linspace(-width / 2, width / 2, 31):
        for v in np.linspace(-height / 2, height / 2, 12):
            hit, point, _, face = panel.ray_cast((2.4, (y + u) / 1000, (z + v) / 1000), (-1, 0, 0))
            if not hit or panel.data.materials[panel.data.polygons[face].material_index].name != 'CarPaint':
                raise ValueError('Missing painted panel under badge')
            basis.append(samples(u, v))
            depth.append(point.x * 1000)
    fit = np.linalg.lstsq(basis, depth, rcond=None)[0]
    if np.max(np.abs(np.dot(basis, fit) - depth)) > 0.32:
        raise ValueError('Check the position against the changed tailgate')
    return fit


def area(path):
    return sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(path, path[1:] + path[:1])) / 2


def rectangle(x, y, w, h, r=0, divisions=4):
    if not r:
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    points = []
    for i, (u, v) in enumerate(
        [(x + w - r, y + r), (x + w - r, y + h - r), (x + r, y + h - r), (x + r, y + r)]
    ):
        for j in range(divisions + 1):
            a = (i - 1 + j / divisions) * pi / 2
            points.append((u + r * cos(a), v + r * sin(a)))
    return points


def shear(path, x, y, slope):
    return [(x + u + v * slope, y + v) for u, v in path]


def inset(path, margin):
    out = []
    for i, p in enumerate(path):
        v = Vector(p)
        a = (v - Vector(path[i - 1])).normalized()
        b = (Vector(path[(i + 1) % len(path)]) - v).normalized()
        out.append(tuple(v + Vector((-a.y - b.y, a.x + b.x)) * (margin / (1 + a.dot(b)))))
    return out


class Badge:
    def __init__(self, name, y, z, width, height):
        self.obj = scene.objects[name]
        self.y, self.z = y, z
        self.width, self.height = width, height
        self.coefficients = support(y, z, width + 2, height + 2)
        self.verts, self.faces, self.mat_ids = [], [], []
        self.normals, self.colors = [], []

    def solid(
        self, paths, base, height, front=chrome, edge=return_edge, radius=0.15, crown=None, inner=None, rise=0
    ):
        bm = bmesh.new()
        rings = [p if (area(p) > 0) == (i == 0) else p[::-1] for i, p in enumerate(paths)]

        def point(u, v, w):
            return bm.verts.new((u, v, w))

        def face(vertices, mat):
            f = bm.faces.new(vertices)
            f.material_index = materials.index(mat)
            return f

        def flat(loops, mat, reverse=False):
            vertices = [v for loop in loops for v in loop]
            polygons = [[Vector((v.co.x, v.co.y, 0)) for v in loop] for loop in loops]
            for triangle in tessellate_polygon(polygons):
                tri = [vertices[k] for k in triangle]
                face(tri[::-1] if reverse else tri, mat)

        def connect(low, high, mat):
            for i in range(len(low)):
                face([low[i - 1], low[i], high[i], high[i - 1]], mat)

        back = [[point(u, v, base) for u, v in path] for path in rings]
        top = [[point(u, v, height) for u, v in path] for path in rings]
        for low, high in zip(back, top):
            connect(low, high, edge)
        flat(back, edge, True)
        if crown:
            crown(top[0], point, lambda nodes: face(nodes, front))
        elif inner:
            upper = []
            for i, (low, path) in enumerate(zip(top, inner)):
                path = path if (area(path) > 0) == (i == 0) else path[::-1]
                high = [point(u, v, height + rise) for u, v in path]
                connect(low, high, front)
                upper.append(high)
            flat(upper, front)
        else:
            flat(top, front)
        bm.normal_update()
        if not all(e.is_manifold for e in bm.edges):
            raise ValueError(('Open shell', self.obj.name, paths[0][0]))
        bmesh.ops.dissolve_limit(
            bm, verts=bm.verts[:], edges=bm.edges[:], angle_limit=0.0002, delimit={'MATERIAL'}
        )
        bm.normal_update()
        if radius:
            edges = [
                e
                for e in bm.edges
                if e.calc_face_angle() > 0.095 and max(v.co.z for v in e.verts) > base + 0.001
            ]
            bmesh.ops.bevel(
                bm,
                geom=edges,
                offset=radius,
                segments=4 if crown else 3,
                profile=0.54,
                material=materials.index(front),
                affect='EDGES',
                clamp_overlap=True,
                loop_slide=True,
            )
        lo = min(p[0] for p in rings[0])
        hi = max(p[0] for p in rings[0])
        for u in np.arange(lo + 8.13, hi - 1.2, 8.13):
            bmesh.ops.bisect_plane(
                bm,
                geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                plane_co=(u, 0, 0),
                plane_no=(1, 0, 0),
                dist=0.0001,
            )
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.002)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.normal_update()
        if not all(e.is_manifold and e.is_contiguous for e in bm.edges):
            raise ValueError(('Open bevel', self.obj.name, paths[0][0]))
        bm.verts.index_update()
        offset = len(self.verts)
        for v in bm.verts:
            u, h, d = v.co
            dy, dz = u - self.width / 2, h - self.height / 2
            x = np.dot(samples(dy, dz), self.coefficients)
            self.verts.append(((x + d) / 1000, (self.y + dy) / 1000, (self.z + dz) / 1000))
            mean = Vector()
            for loop in v.link_loops:
                mean += loop.face.normal * (loop.calc_angle() * loop.face.calc_area() ** 0.37)
            n = v.normal.lerp(mean.normalized(), 0.74 if front == satin else 0.66).normalized()
            p = np.dot(samples(dy + 0.1, dz), self.coefficients)
            q = np.dot(samples(dy, dz + 0.1), self.coefficients)
            self.normals.append(
                tuple(Vector((n.z, n.x - (p - x) * 10 * n.z, n.y - (q - x) * 10 * n.z)).normalized())
            )
        for f in bm.faces:
            for v in f.verts:
                self.colors.append(reflectance(f.material_index, v.normal.lerp(f.normal, 0.58), v.co.z))
            self.faces.append([offset + v.index for v in f.verts])
            self.mat_ids.append(f.material_index)
        bm.free()

    def contact(self, path, inside, reach):
        path = path if (area(path) < 0) == inside else path[::-1]
        layers = [(0.004, 0.67), (0.14, 0.48), (0.33, 0.26), (0.62, 0.11), (1, 0)]

        def spread(p, q, r):
            a = (q - p).normalized()
            b = (r - q).normalized()
            if a.x * b.y > a.y * b.x and a.dot(b) < 0.41:
                normals = []
                for j in range(6):
                    tangent = a.lerp(b, j / 5).normalized()
                    normals.append(Vector((tangent.y, -tangent.x)))
            else:
                normals = [Vector((a.y + b.y, -a.x - b.x)) / (1 + a.dot(b))]
            for n in normals:
                n.y = n.y * 1.12 - 0.31
            return normals

        points = [Vector(p) for p in path]
        borders = [spread(points[i - 1], q, points[(i + 1) % len(path)]) for i, q in enumerate(points)]
        spans = []
        for i, q in enumerate(points):
            p = points[i - 1]
            n = max(1, round((q - p).length / 4))
            for j in range(n):
                spans.append((p.lerp(q, j / n), borders[i - 1][-1].lerp(borders[i][0], j / n)))
            spans.extend((q, d) for d in borders[i][:-1])

        last = []
        prior = 0
        for radius, alpha in layers:
            ring = []
            for p, normal in spans:
                u, v = p + radius * reach * normal
                y, z = (self.y + u - self.width / 2) / 1000, (self.z + v - self.height / 2) / 1000
                hit, point, surface, _ = panel.ray_cast((2.4, y, z), (-1, 0, 0))
                if not hit:
                    raise ValueError('Missing panel under contact')
                ring.append(len(self.verts))
                self.verts.append((point.x + 0.00023, y, z))
                self.normals.append(tuple(surface))
            if last:
                for i in range(len(ring)):
                    self.faces.append([last[i - 1], ring[i - 1], ring[i], last[i]])
                    self.mat_ids.append(materials.index(shadow))
                    self.colors.extend((0, 0, 0, a) for a in [prior, alpha, alpha, prior])
            last, prior = ring, alpha

    def backing(self, paths, reach=1.66, aperture=None):
        if len(paths) > 1 and aperture is None:
            raise ValueError('A shadow contour is required inside the counter')
        margin = 0.15 if self.height > 20 else 0.075
        flange = [
            shear(inset(p, -margin if i == 0 else margin), 0, -margin * 0.8, 0) for i, p in enumerate(paths)
        ]
        self.solid(flange, -0.43, 0.72, seal, seal, 0)
        for i, p in enumerate(flange):
            self.contact(aperture if i else p, i > 0, 3.3 if self.height > 20 else reach)

    def finish(self):
        previous = self.obj.data
        name = previous.name
        mesh = bpy.data.meshes.new('Tailgate lettering')
        mesh.from_pydata(self.verts, [], self.faces)
        for m in materials:
            mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index', np.array(self.mat_ids, dtype='int32'))
        mesh.polygons.foreach_set('use_smooth', np.ones(len(mesh.polygons), dtype=bool))
        mesh.color_attributes.new(name='Reflectance', type='FLOAT_COLOR', domain='CORNER')
        values = np.array(self.colors, dtype='float32')
        uv = mesh.uv_layers.new(name='Contact falloff')
        coords = np.full((len(self.colors), 2), 0.5, dtype='float32')
        coords[:, 0] = (values[:, 3] * 31 + 0.5) / 32
        uv.data.foreach_set('uv', coords.ravel())
        values[:, 3] = 1
        mesh.color_attributes['Reflectance'].data.foreach_set('color', values.ravel())
        mesh.update()
        mesh.normals_split_custom_set_from_vertices(self.normals)
        if mesh.validate():
            raise ValueError('Invalid badge geometry')
        if previous.users != 1:
            raise ValueError('Unexpected mesh instances')
        self.obj.data = mesh
        bpy.data.meshes.remove(previous)
        mesh.name = name
        print(self.obj.name, len(mesh.vertices), len(mesh.polygons), 'faces')


def crossing(badge, small=False):
    w, h = (42.5, 17.6) if small else (78.6, 31.8)
    scale = w / 78.6
    contour = [
        (0, 0),
        (19.7, 0),
        (37.0, 10.75),
        (49.5, 0),
        (70.4, 0),
        (50.6, 16.25),
        (78.6, 31.8),
        (57.9, 31.8),
        (41.6, 23.05),
        (31.4, 31.8),
        (11.6, 31.8),
        (28.4, 17.0),
    ]
    path = [(u * scale, v * h / 31.8) for u, v in contour]

    def crown(rim, point, face):
        peak = point(39.85 * scale, 16.55 * scale, 4.24 if small else 5.77)
        for i, (u, v) in enumerate([(12.8, 0.74), (57.1, 0.74), (65.5, 31.06), (24.5, 31.06)]):
            tip = point(u * scale, v * scale, 4.1 if small else 5.48)
            a, b, c, d = [rim[(i * 3 + j) % 12] for j in (-1, 0, 1, 2)]
            face([b, c, tip])
            face([a, b, tip])
            face([a, tip, peak])
            face([tip, c, d])
            face([peak, tip, d])

    badge.backing([path])
    badge.solid([path], 0.54, 2.56 if small else 2.38, radius=0.235 if small else 0.48, crown=crown)


def model_badge():
    badge = Badge('Tailgate X1', -487, 721, 114, 31.8)
    crossing(badge)
    one = [(89.8, 0), (104.1, 0), (114, 31.8), (102, 31.8), (86.9, 28.15), (85.9, 22.35), (96.4, 22.35)]

    def crown(rim, point, face):
        a, b, c, d, e, f, g = rim
        foot = point(99, 0.78, 5.26)
        ridge = point(106.25, 26.15, 5.58)
        nose = point(87.2, 25.12, 4.0)
        face([a, b, foot])
        face([b, c, ridge])
        face([b, ridge, foot])
        face([c, d, ridge])
        face([d, e, ridge])
        face([e, nose, ridge])
        face([e, f, nose])
        face([f, g, nose])
        face([nose, g, ridge])
        face([g, a, foot])
        face([g, foot, ridge])

    badge.backing([one])
    badge.solid([one], 0.54, 2.38, radius=0.43, crown=crown)
    badge.finish()


def drive_script(badge):
    script = [(24.7, 8.9), (33.85, 0.98), (100.55, 0.98), (105.9, 16.45), (36.2, 16.45)]
    line = [(25.3, 8.9), (34.0, 1.85), (100.07, 1.85), (104.93, 15.72), (36.55, 15.72)]
    badge.backing([script])
    badge.solid([script], 0.52, 2.10, chrome, return_edge, 0.19)
    badge.solid([line], 1.87, 2.24, enamel, enamel, 0.12)

    def text(x, y, paths):
        loops = [shear(p, x, y, 0.32) for p in paths]
        trim = [inset(p, 0.165 if i == 0 else -0.165) for i, p in enumerate(loops)]
        badge.solid(loops, 2.13, 2.62, satin, return_edge, 0, inner=trim, rise=0.18)

    def d_path(width, height, r):
        path = [(0, 0)]
        for i in range(18):
            a = (i / 17 - 0.5) * pi
            path.append((width - r + r * cos(a), height * (1 + sin(a)) / 2))
        return path + [(0, height)]

    text(39.9, 4.08, [d_path(15.9, 9.26, 4.2), shear(d_path(10.45, 5.93, 2.56), 2.87, 1.655, 0)])
    text(
        58,
        4.28,
        [
            [
                (0, 0),
                (2.66, 0),
                (2.66, 4.58),
                (8.15, 4.58),
                (8.15, 6.03),
                (1.0, 6.03),
                (0.45, 5.94),
                (0.13, 5.65),
                (0, 5.12),
            ]
        ],
    )
    text(67.24, 4.28, [rectangle(0, 0, 2.6, 6.03, 0.38, 3)])
    text(69.53, 11.68, [rectangle(0, 0, 2.61, 1.65, 0.36, 3)])
    text(
        72.18,
        4.28,
        [
            [
                (0, 6.03),
                (2.8, 6.03),
                (6.02, 1.13),
                (6.6, 1.13),
                (9.91, 6.03),
                (12.61, 6.03),
                (8.21, 0),
                (4.28, 0),
            ]
        ],
    )
    e = [
        (1.14, 0),
        (12.18, 0),
        (12.18, 1.21),
        (2.98, 1.21),
        (2.62, 1.36),
        (2.55, 1.6),
        (2.55, 2.43),
        (12.12, 2.43),
        (12.12, 5.1),
        (12.01, 5.58),
        (11.61, 5.91),
        (10.98, 6.03),
        (1.07, 6.03),
        (0.49, 5.91),
        (0.13, 5.57),
        (0, 5.08),
        (0, 0.94),
        (0.14, 0.44),
        (0.53, 0.1),
    ]
    text(86.07, 4.28, [e, rectangle(2.56, 3.54, 7.01, 1.3, 0.27, 3)])


def power_badge():
    badge = Badge('Tailgate xDrive20i', 442, 716, 186, 17.6)
    drive_script(badge)
    crossing(badge, True)

    def numeral(x, paths, margin, reach, counter=None, slope=0.32):
        outlines = [shear(p, x, 0.68, slope) for p in paths]
        inside = [shear(inset(p, margin if i == 0 else -margin), x, 0.68, slope) for i, p in enumerate(paths)]
        aperture = shear(rectangle(*counter), x, 0.68, slope) if counter else None
        badge.backing(outlines, reach, aperture)
        badge.solid(outlines, 0.53, 2.06, radius=0.18, inner=inside, rise=1.18)

    two = [
        (0, 0),
        (24.65, 0),
        (24.65, 3.77),
        (5.26, 3.77),
        (5.26, 6.38),
        (23.45, 6.38),
        (24.05, 6.56),
        (24.51, 7.03),
        (24.68, 7.62),
        (24.68, 14.62),
        (24.49, 15.36),
        (24.01, 15.88),
        (23.31, 16.1),
        (1.45, 16.1),
        (0.69, 15.91),
        (0.2, 15.39),
        (0, 14.72),
        (0, 11.53),
        (5.18, 11.53),
        (5.18, 12.46),
        (19.45, 12.46),
        (19.45, 9.88),
        (1.18, 9.88),
        (0.55, 9.68),
        (0.16, 9.23),
        (0, 8.68),
    ]
    numeral(109.35, [two], 1.07, 0.61)
    counter = (4.94, 3.77, 13.22, 8.56)
    zero = [rectangle(0, 0, 23.1, 16.1, 1.64, 4), rectangle(*counter, 0.61, 4)]
    numeral(141.3, zero, 1.43, 1.44, counter)
    lower_i = shear(rectangle(0, 0, 5.85, 12.32), 175, 0.75, 0.305)
    dot = shear(rectangle(0, 0, 5.85, 3.33), 175 + 12.8 * 0.305, 13.55, 0.305)
    for part, margin in [(lower_i, 1.55), (dot, 1.1)]:
        badge.backing([part])
        badge.solid([part], 0.53, 2.06, radius=0.12, inner=[inset(part, margin)], rise=1.02)
    badge.finish()


model_badge()
power_badge()
bpy.context.view_layer.update()
target = Path(sys.argv[sys.argv.index('--') + 1])
bpy.context.preferences.filepaths.save_version = 0
outcome = bpy.ops.wm.save_as_mainfile(filepath=str(target.resolve()), compress=True, relative_remap=False)
if 'FINISHED' not in outcome:
    raise RuntimeError('Could not save the Blender master')
