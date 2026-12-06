import bmesh
import bpy
from math import exp, sqrt

from rear import curve


SHOULDER_SECTIONS = (
    (0, -.202, -.162), (.20, -.197, -.154), (.36, -.184, -.140),
    (.46, -.171, -.114), (.57, -.148, -.074), (.68, -.112, -.021),
    (.77, -.073, .023), (.81, -.044, .052), (.84, .000, .089), (.87, .090, .162),
)


def fade(x, lo, hi):
    t = max(0., min(1., (x-lo)/(hi-lo)))
    return t*t*(3-2*t)


def rounded_fold(height):
    return .5*(height+sqrt(height*height+.021**2))


def fair_face(mesh):
    lower_profile = [(width, lower) for width, lower, upper in SHOULDER_SECTIONS]
    upper_profile = [(width, upper) for width, lower, upper in SHOULDER_SECTIONS]
    for vertex in mesh.vertices:
        x, y, z = vertex.co
        u = abs(y)
        corner = exp(-((u-.814)/.135)**2 - ((z-.308)/.094)**2)
        corner *= 1-fade(x, -1.97, -1.73)
        vertex.co.x -= .055*corner
        vertex.co.y -= (.004 if y>0 else -.004)*corner
        weight = fade(u, .24, .44)*(1-fade(u, .805, .867))
        weight *= fade(z, .385, .478)*(1-fade(z, .643, .714))
        if weight:
            lower = curve(u, lower_profile)
            lip = .556 + .052*fade(u,.39,.84)
            upper = curve(u, upper_profile)
            amount = (rounded_fold(z-lip)-rounded_fold(.49-lip))/(rounded_fold(.68-lip)-rounded_fold(.49-lip))
            depth = -2 + lower + (upper-lower)*amount
            delta = depth-x
            weight *= 1-fade(abs(delta), .035, .082)
            vertex.co.x += weight*delta
    mesh.update()


def form_bumper(body, islands):
    source = body.data
    cover = []
    for faces in islands(source):
        if source.materials[faces[0].material_index].name != 'CarPaint':
            continue
        points = [source.vertices[i].co for i in {i for face in faces for i in face.vertices}]
        if max(v.x for v in points) < -1.40 and min(v.x for v in points) < -2.12 and min(v.z for v in points) < .26 and max(v.z for v in points) > .78:
            cover.append(faces)
    if len(cover) != 1:
        raise ValueError('Expected one painted front bumper cover')
    faces = cover[0]
    vertices = {}
    polygons = []
    for face in faces:
        indices = []
        for i in face.vertices:
            key = tuple(round(v, 5) for v in source.vertices[i].co)
            indices.append(vertices.setdefault(key, len(vertices)))
        if len(set(indices)) == len(indices):
            polygons.append(indices)
    skin = bpy.data.meshes.new('Front bumper skin')
    skin.from_pydata(list(vertices), [], polygons)
    skin.materials.append(bpy.data.materials['CarPaint'])
    topology = bmesh.new()
    topology.from_mesh(skin)
    bmesh.ops.symmetrize(topology, input=list(topology.verts)+list(topology.edges)+list(topology.faces),
                         direction='-Y', dist=.0002)
    bmesh.ops.join_triangles(topology, faces=list(topology.faces), angle_face_threshold=.47,
                             angle_shape_threshold=1.15)
    creases = topology.edges.layers.float.new('crease_edge')
    for edge in topology.edges:
        a,b = [v.co for v in edge.verts]
        if edge.is_boundary and (min(a.z,b.z)>.69 or min(a.x,b.x)>-1.70):
            edge[creases] = 1
    topology.to_mesh(skin)
    topology.free()
    for face in skin.polygons:
        face.use_smooth = True
    skin.update()
    panel = bpy.data.objects.new('Front bumper cover', skin)
    for collection in body.users_collection:
        collection.objects.link(panel)
    panel.parent = body.parent
    panel.matrix_world = body.matrix_world.copy()
    modifier = panel.modifiers.new('Moulded cover', 'SUBSURF')
    modifier.levels = modifier.render_levels = 2
    bpy.context.view_layer.update()
    evaluated = panel.evaluated_get(bpy.context.evaluated_depsgraph_get())
    formed = bpy.data.meshes.new_from_object(evaluated)
    panel.modifiers.clear()
    panel.data = formed
    bpy.data.meshes.remove(skin)
    fair_face(formed)
    remove = {f.index for f in faces}
    for other in islands(source):
        if source.materials[other[0].material_index].name != 'CarPaint':
            continue
        points = [source.vertices[i].co for f in other for i in f.vertices]
        if all(-2.19 < v.x < -2.14 and .411 < v.y < .465 and .437 < v.z < .55 for v in points):
            remove.update(f.index for f in other)
    topology = bmesh.new()
    topology.from_mesh(source)
    bmesh.ops.delete(topology, geom=[f for f in topology.faces if f.index in remove], context='FACES')
    topology.to_mesh(source)
    topology.free()
    return panel


def seat_guard(panel, guard):
    keys = []
    for u in (0, .075, .15, .225, .30, .36, .415, .455, .482):
        hits = [panel.ray_cast((-3,u,z/1000),(1,0,0)) for z in range(245,277)]
        surface = min(p.x for ok,p,n,i in hits if ok)
        keys.append((u, min(surface-.006, -2.202+.043*(u/.481)**2)))
    for v in guard.data.vertices:
        x,y,z = v.co
        t = abs(y)/.481
        front = -2.202+.043*t*t
        v.co.x += curve(abs(y),keys)-front
        v.co.z += .002
    guard.data.update()
