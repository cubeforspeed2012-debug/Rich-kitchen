"""Новогодняя гирлянда: 3D-рендер в Blender (модуль bpy).

Еловые ветки, стеклянные шары, лампочки и образцы фасадов на шнурках.
Запуск:  python ny-render.py <swag|mobile|branch> <куда.png> [доля размера] [сэмплы]
"""
import json
import math
import random
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

kind, out = sys.argv[1], sys.argv[2]
scale = float(sys.argv[3]) if len(sys.argv) > 3 else 1
samples = int(sys.argv[4]) if len(sys.argv) > 4 else 96
R = random.Random(27)
GLOW = []

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
C = S.collection


def lin(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v] + [1]


def mat(name, color, rough=.5, metal=0, coat=0, emit=0, sheen=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = .03
    if emit:
        b.inputs["Emission Color"].default_value = color
        b.inputs["Emission Strength"].default_value = emit
    return m


# хвоя: у каждой иголки свой оттенок
needle = mat("needle", lin("#2F5B45"), .42)
nt = needle.node_tree
geo, ramp = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].color = lin("#1C4334")
ramp.color_ramp.elements[1].color = lin("#7FA38C")
e = ramp.color_ramp.elements.new(.62)
e.color = lin("#3B6B50")
nt.links.new(geo.outputs["Random Per Island"], ramp.inputs[0])
nt.links.new(ramp.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
bark = mat("bark", lin("#5A4030"), .8)
cap = mat("cap", lin("#D9C08A"), .22, 1)
cord = mat("cord", lin("#E9E2D2"), .8)
bulb = mat("bulb", lin("#FF8E24"), .3, 0, 0, 5)
wire = mat("wire", lin("#20382E"), .5)
BALLS = [mat("navy", lin("#1C3C7C"), .1, .55, 1), mat("blue", lin("#5E8FDB"), .3, .6, .4),
         mat("champ", lin("#E3C79B"), .16, .9, .3), mat("pearl", lin("#F1EEE8"), .22, .1, 1)]
CHIPS = [mat("c%d" % i, lin(c), .45) for i, c in enumerate(
    ["#C5BAA8", "#DBCDB8", "#BB9A78", "#A9886F", "#8C857A", "#6B5142"])]


def cone(vs, fs, a, b, r, n=3):
    d = (b - a).normalized()
    u = d.orthogonal().normalized()
    w = d.cross(u)
    k = len(vs)
    for i in range(n):
        q = 2 * math.pi * i / n
        vs.append(a + (u * math.cos(q) + w * math.sin(q)) * r)
    for i in range(n):
        q = 2 * math.pi * i / n
        vs.append(a.lerp(b, .7) + (u * math.cos(q) + w * math.sin(q)) * r * .8)
    vs.append(b)
    for i in range(n):
        j = (i + 1) % n
        fs.append((k + i, k + j, k + n + j, k + n + i))
        fs.append((k + n + i, k + n + j, k + 2 * n))


def twig(seed):
    r = random.Random(seed)
    vs, fs, bv, bf = [], [], [], []

    def shoot(p, d, L):
        side = d.orthogonal().normalized()
        cone(bv, bf, p, p + d * L, .011, 5)
        n = int(L * 210)
        for i in range(n):
            s = (i + .5) / n
            q = r.uniform(0, 2 * math.pi)
            rad = Quaternion(d, q) @ side
            lean = r.uniform(.55, .85)
            v = (d * lean + rad * (1.05 - lean * .3)).normalized()
            l = r.uniform(.13, .19) * (1 - .45 * s ** 4)
            a = p + d * (L * s)
            cone(vs, fs, a, a + v * l + Vector((0, 0, -.012)), .0058)

    L = r.uniform(.8, 1.0)
    shoot(Vector(), Vector((1, 0, 0)), L)
    for i, x in enumerate((.12, .22, .36, .48, .6)):
        sg = 1 if i % 2 else -1
        ang = r.uniform(.65, .85)
        shoot(Vector((x, 0, 0)), Vector((math.cos(ang), sg * math.sin(ang), r.uniform(-.15, .15))).normalized(), (1 - x) * r.uniform(.5, .62))
    out = []
    for v, f, m, nme in ((vs, fs, needle, "n"), (bv, bf, bark, "b")):
        me = bpy.data.meshes.new(nme)
        me.from_pydata(v, [], f)
        me.materials.append(m)
        out.append(me)
    return out


TW = [twig(i) for i in range(5)]


def put(me, mx):
    o = bpy.data.objects.new(me.name, me)
    o.matrix_world = mx
    C.objects.link(o)
    return o


def add_twig(p, d, s):
    d = d.normalized()
    x = d
    up = Vector((0, -1, 0)) + Vector((R.uniform(-.6, .6), 0, R.uniform(-.6, .6)))
    y = up.cross(x).normalized()
    z = x.cross(y)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m = Matrix.Translation(p) @ m @ Matrix.Diagonal((s, s, s, 1))
    for me in R.choice(TW):
        put(me, m)


def tube(pts, r, m):
    c = bpy.data.curves.new("t", "CURVE")
    c.dimensions = "3D"
    c.bevel_depth = r
    c.bevel_resolution = 2
    s = c.splines.new("POLY")
    s.points.add(len(pts) - 1)
    for q, p in zip(s.points, pts):
        q.co = (*p, 1)
    c.materials.append(m)
    o = bpy.data.objects.new("t", c)
    C.objects.link(o)


def sphere(r, seg=48):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=seg, ring_count=seg // 2)
    o = bpy.context.object
    bpy.ops.object.shade_smooth()
    return o


def ball(x, z0, z, r, m, y=-.42):
    o = sphere(r, 72)
    o.location = (x, y, z)
    o.data.materials.append(m)
    bpy.ops.mesh.primitive_cylinder_add(radius=r * .2, depth=r * .24, location=(x, y, z + r * 1.06), vertices=32)
    bpy.context.object.data.materials.append(cap)
    bpy.ops.object.modifier_add(type="BEVEL")
    bpy.context.object.modifiers[0].width = r * .03
    bpy.ops.mesh.primitive_torus_add(major_radius=r * .1, minor_radius=r * .022, location=(x, y, z + r * 1.26), rotation=(math.pi / 2, 0, 0))
    bpy.context.object.data.materials.append(cap)
    tube([Vector((x, y + .15, z0)), Vector((x, y, z + r * 1.34))], .009, cord)


def chip(x, z0, z, h, m, tilt=0, y=-.5):
    """образец фасада: скруглённая плашка с отверстием; z — верх плашки"""
    w = h * 52 / 68
    c = bpy.data.curves.new("chip", "CURVE")
    c.dimensions = "2D"
    c.fill_mode = "BOTH"
    c.extrude = h * .045
    c.bevel_depth = h * .012
    c.bevel_resolution = 3

    def poly(pts):
        s = c.splines.new("POLY")
        s.points.add(len(pts) - 1)
        for q, p in zip(s.points, pts):
            q.co = (*p, 0, 1)
        s.use_cyclic_u = True

    r, hole = h * .09, h * .058
    top = h * .14
    pts = []
    for cx, cy, a0 in ((w / 2 - r, top - r, 0), (-w / 2 + r, top - r, 90), (-w / 2 + r, top - h + r, 180), (w / 2 - r, top - h + r, 270)):
        for k in range(9):
            a = math.radians(a0 + k * 11.25)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    poly(pts)
    poly([(hole * math.cos(-k * math.pi / 16), hole * math.sin(-k * math.pi / 16)) for k in range(32)])
    c.materials.append(m)
    o = bpy.data.objects.new("chip", c)
    o.location = (x, y, z)
    o.rotation_euler = (math.pi / 2 + .05, tilt, R.uniform(-.28, .28))
    C.objects.link(o)
    tube([Vector((x - .012, y + .2, z0)), Vector((x - .008, y - h * .07, z + hole * .3)), Vector((x, y - h * .02, z + hole * .8)),
          Vector((x + .008, y + h * .08, z + hole * .3)), Vector((x + .012, y + .2, z0))], .009, cord)


def strand(fn, n, size, spread=1.0, lights=0):
    """ветки вдоль линии fn(0..1)"""
    for i in range(n):
        s = (i + R.random()) / n
        p, q = fn(s), fn(min(s + .01, 1.01))
        d = (q - p).normalized() * R.choice((1, 1, -1))
        a = R.uniform(0, 2 * math.pi)
        side = Vector((0, -abs(math.cos(a)) * .5, math.sin(a)))
        add_twig(p + Vector((0, R.uniform(-.12, .12), R.uniform(-.05, .05))), d + side * R.uniform(.25, .8) * spread, size * R.uniform(.7, 1.1))
    if lights:
        path = []
        for i in range(lights * 8 + 1):
            s = i / (lights * 8)
            p = fn(s)
            path.append(p + Vector((0, -.34 + .1 * math.cos(s * lights * 2.1), .17 * math.sin(s * lights * 2.4))))
        tube(path, .008, wire)
        for i in range(lights):
            p = path[i * 8 + 4]
            o = sphere(.036, 20)
            o.scale = (1, 1, 1.35)
            o.location = p + Vector((0, -.03, -.02))
            o.data.materials.append(bulb)
            GLOW.append((o.location.x, o.location.z))


def scallop(x0, x1, z, drop):
    return lambda s: Vector((x0 + (x1 - x0) * s, 0, z - drop * (1 - (2 * s - 1) ** 2)))


if kind == "swag":          # шире экрана, стык на границе синего поля и фото
    W, H, res = 14.4, 3.3, (2880, 660)
    top = H / 2
    split = -W / 2 + W * 5 / 12
    strand(scallop(-7.6, split, top - .12, .42), 74, .74, 1, 20)
    strand(scallop(split, 7.6, top - .12, .5), 100, .74, 1, 27)
    for i in range(24):
        a = R.uniform(math.pi * .95, math.pi * 2.05)
        add_twig(Vector((split + R.uniform(-.25, .25), R.uniform(-.2, .1), top - .2)), Vector((math.cos(a) * 1.3, -.35, math.sin(a) * .75)), R.uniform(.75, 1.05))
    z0 = top - .3
    ball(split - .08, z0, top - 1.62, .36, BALLS[0])
    chip(split + .62, z0, top - 1.0, .92, CHIPS[2], .07)
    chip(split - .78, z0, top - .92, .8, CHIPS[1], -.06)
    ball(split + 1.28, z0 - .1, top - 1.02, .22, BALLS[2])
    ball(split - 1.42, z0 - .1, top - 1.0, .2, BALLS[3])
    for x, k, f in ((-6.1, 1, 0), (-4.3, 2, 0), (2.7, 3, 0), (3.95, 0, 1), (5.15, 1, 0), (6.3, 5, 1)):
        hang = top - (.5 if x < 0 else .72) - R.uniform(.1, .3)
        if f:
            chip(x, top - .4, hang, .66, CHIPS[k], R.uniform(-.07, .07))
        else:
            ball(x, top - .4, hang - .16, R.uniform(.19, .25), BALLS[k % 4])
elif kind == "mobile":      # телефон: рамка по бокам, середина кадра свободна
    W, H, res = 3.9, 2.6, (1170, 780)
    top = H / 2
    strand(scallop(-2.4, 2.4, top - .5, -.42), 58, .66, 1, 11)
    for sx in (-1, 1):
        for i in range(15):
            a = R.uniform(math.pi * 1.05, math.pi * 1.95)
            add_twig(Vector((sx * R.uniform(1.55, 2.05), R.uniform(-.2, .1), top - R.uniform(.05, .35))),
                     Vector((math.cos(a) * .8 - sx * .15, -.35, math.sin(a))), R.uniform(.62, .85))
    chip(-1.6, top - .4, top - .98, .72, CHIPS[2], .06)
    ball(-1.32, top - .4, top - 1.9, .26, BALLS[0], -.7)
    ball(-1.0, top - .4, top - .98, .13, BALLS[3])
    ball(1.08, top - .4, top - 1.06, .16, BALLS[2])
    chip(1.55, top - .4, top - 1.16, .82, CHIPS[1], -.05)
    ball(1.24, top - .4, top - 1.72, .17, BALLS[1], -.72)
else:                       # большая ветка для поздравления, растёт из правого верхнего угла
    W, H, res = 8, 6, (1600, 1200)

    def main(s):
        return Vector((4.6 - 7.4 * s, 0, 3.2 - 1.9 * s - 1.1 * s * s))

    strand(main, 60, 1.05, .7, 0)
    for s0, L, a in ((.12, 3.4, -1.95), (.3, 2.9, -2.1), (.5, 2.1, -2.2), (.22, 2.6, 2.9), (.45, 2.0, 2.75), (.02, 3.2, -1.75)):
        p0 = main(s0)
        strand(lambda s, p0=p0, L=L, a=a: p0 + Vector((math.cos(a) * L * s, -.25 * s, math.sin(a) * L * s - .3 * s * s)), int(L * 11), .95, .6, 0)

    def lights(s):
        return main(s) + Vector((0, -.25, -.1 + .3 * math.sin(s * 14)))
    path = [lights(i / 160) for i in range(161)]
    tube(path, .009, wire)
    for i in range(20):
        o = sphere(.048, 20)
        o.scale = (1, 1, 1.35)
        o.location = path[i * 8 + 4] + Vector((0, -.06, 0))
        o.data.materials.append(bulb)
        GLOW.append((o.location.x, o.location.z))
    ball(-1.75, .8, -.35, .32, BALLS[2], -.7)
    chip(-.72, 1.2, .1, 1.1, CHIPS[5], -.06, -.75)
    ball(.36, 1.7, -.8, .6, BALLS[0], -.8)
    ball(2.05, 2.3, -1.7, .3, BALLS[3], -.6)
    chip(1.5, 2.1, .6, 1.45, CHIPS[2], .06, -.95)
    ball(2.74, 2.6, .25, .44, BALLS[1], -.9)
    chip(3.2, 2.8, -.7, 1.25, CHIPS[1], -.05, -.85)

# свет: большое мягкое окно слева, тёплый контровой справа
w = bpy.data.worlds.new("w")
S.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = lin("#B9CBEA")
w.node_tree.nodes["Background"].inputs[1].default_value = .5


def area(loc, size, power, col):
    l = bpy.data.lights.new("a", "AREA")
    l.shape = "RECTANGLE"
    l.size, l.size_y = size
    l.energy = power
    l.color = lin(col)[:3]
    o = bpy.data.objects.new("a", l)
    o.location = loc
    o.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    C.objects.link(o)


k = W / 8
area((-5 * k, -7, 5), (5 * k, 4), 900 * k * k, "#FFF6E8")
area((6 * k, -5, 1), (1.5 * k, 5), 320 * k * k, "#FFD9A8")
area((0, 4, 5), (8 * k, 2), 350 * k * k, "#CFE0FF")

cam = bpy.data.cameras.new("c")
cam.type = "ORTHO"
cam.ortho_scale = W
co = bpy.data.objects.new("c", cam)
co.location = (0, -20, 0)
co.rotation_euler = (math.pi / 2, 0, 0)
C.objects.link(co)
S.camera = co
S.render.engine = "CYCLES"
S.cycles.device = "CPU"
S.cycles.samples = samples
S.cycles.use_denoising = True
S.cycles.max_bounces = 6
S.render.film_transparent = True
S.render.resolution_x, S.render.resolution_y = res
S.render.resolution_percentage = int(100 * scale)
S.view_settings.view_transform = "AgX"
S.view_settings.look = "AgX - Medium High Contrast"
S.view_settings.exposure = .35
S.render.image_settings.file_format = "PNG"
S.render.image_settings.color_mode = "RGBA"
S.render.filepath = out
bpy.ops.render.render(write_still=True)
# где лампочки: по этим точкам ny-pack.py добавляет свечение
json.dump([[(x / W + .5), (.5 - z / H)] for x, z in GLOW], open(out + ".json", "w"))
