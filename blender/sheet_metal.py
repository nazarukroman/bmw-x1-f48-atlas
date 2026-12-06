from bisect import bisect_right
from math import ceil, dist, sqrt
from mathutils import Vector, geometry
import geometry as model


class Profile:
    def __init__(self, keys):
        self.keys = [x for x, _ in keys]
        self.values = [v for _, v in keys]
        widths = [b - a for a, b in zip(self.keys, self.keys[1:])]
        slopes = [(b - a) / w for a, b, w in zip(self.values, self.values[1:], widths)]
        self.slopes = [slopes[0]]
        for i in range(1, len(slopes)):
            a, b = slopes[i-1:i+1]
            wa, wb = 2 * widths[i] + widths[i-1], widths[i] + 2 * widths[i-1]
            self.slopes.append((wa + wb) / (wa/a + wb/b) if a*b > 0 else 0)
        self.slopes.append(slopes[-1])

    def __call__(self, x):
        if x <= self.keys[0]:
            return self.values[0]
        if x >= self.keys[-1]:
            return self.values[-1]
        i = bisect_right(self.keys, x) - 1
        w = self.keys[i+1] - self.keys[i]
        t = (x - self.keys[i]) / w
        return ((1+2*t)*self.values[i] + t*w*self.slopes[i])*(1-t)**2 + (
            (3-2*t)*self.values[i+1] + (t-1)*w*self.slopes[i+1])*t*t


def dense_path(path, step=.025, closed=False):
    result = []
    for a, b in zip(path, path[1:] + ([path[0]] if closed else [])):
        count = max(1, ceil(dist(a, b) / step))
        result.extend(tuple(x + (y-x)*i/count for x, y in zip(a,b)) for i in range(count))
    if not closed:
        result.append(path[-1])
    return result


def contour(points, radius=.15, spacing=.018):
    return dense_path(model.rounded(points, radius, 5), spacing, True)


def contains(point, polygon):
    x, y = point
    inside = False
    for (a, b), (c, d) in zip(polygon, polygon[1:] + polygon[:1]):
        if (b > y) != (d > y) and x < a + (c-a)*(y-b)/(d-b):
            inside = not inside
    return inside


def skin(name, perimeter, openings, mapping, material, spacing=.048, reverse=False, regions=(), guides=()):
    def counterclockwise(path):
        area = sum(x*v-u*y for (x,y),(u,v) in zip(path,path[1:]+path[:1]))
        return path if area>0 else path[::-1]
    paths = [counterclockwise(path) for path in [perimeter] + openings + [r[0] for r in regions]]
    points, edges = [], []
    for path in paths:
        start = len(points)
        points.extend(path)
        edges.extend((start+i, start+(i+1)%len(path)) for i in range(len(path)))
    for guide in guides:
        start=len(points)
        points.extend(guide)
        edges.extend((start+i,start+i+1) for i in range(len(guide)-1))
    xs, ys = zip(*perimeter)
    nx = ceil((max(xs)-min(xs))/spacing)
    ny = ceil((max(ys)-min(ys))/spacing)
    for j in range(1, ny):
        y = min(ys) + (max(ys)-min(ys))*j/ny
        for i in range(nx):
            x = min(xs) + (max(xs)-min(xs))*(i+.25+.5*(j%2))/nx
            if contains((x,y), perimeter) and all(not contains((x,y), h) for h in openings):
                points.append((x,y))
    loops = []
    start = 0
    for path in paths:
        loops.append(list(range(start, start + len(path))))
        start += len(path)
    vertices, _, faces, _, _, origins = geometry.delaunay_2d_cdt(
        [Vector(p) for p in points], edges, loops, 1, .000001, True)
    groups = [[] for _ in range(len(regions)+1)]
    for face, ids in zip(faces, origins):
        if 0 not in ids or any(i in ids for i in range(1,len(openings)+1)):
            continue
        region = next((k+1 for k in range(len(regions)) if k+1+len(openings) in ids),0)
        groups[region].append(face[::-1] if reverse else face)
    collection = model.GROUP
    objects = []
    for index, triangles in enumerate(groups):
        if not triangles:
            raise ValueError('Empty surface in ' + name + ' patch ' + str(index))
        part, finish = name, material
        if index:
            _,part,finish,model.GROUP = regions[index-1]
        used = sorted({i for f in triangles for i in f})
        local = {j:i for i,j in enumerate(used)}
        patch=model.mesh(part,[mapping(*vertices[i]) for i in used],
                         [tuple(local[i] for i in f) for f in triangles],finish)
        normals=[]
        for i in used:
            x,y=vertices[i]
            du=Vector(mapping(x+.0001,y))-Vector(mapping(x-.0001,y))
            dv=Vector(mapping(x,y+.0001))-Vector(mapping(x,y-.0001))
            n=du.cross(dv).normalized()
            normals.append(-n if reverse else n)
        patch.data.normals_split_custom_set_from_vertices(normals)
        objects.append(patch)
        model.GROUP = collection
    return objects[0]


def pressed_edge(name, path, mapping, sections, material, center=None):
    if center is None:
        center = tuple(sum(p[i] for p in path) / len(path) for i in (0,1))
    rows = []
    for u, depth in sections:
        rows.append([mapping(center[0]+(a-center[0])*u, center[1]+(b-center[1])*u, depth)
                     for a,b in path + path[:1]])
    return model.grid(name, rows, material)
