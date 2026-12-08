# Dropzone props remake (bpy headless). Keeps object names, origins, bounds and material names the game uses.
import bpy, bmesh, math, random, sys
from mathutils import Vector, Matrix, noise
OUT = sys.argv[-1]
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/claude/dropzone/assets/props.json')
SC = bpy.context.scene
KEEP = {'armL', 'armR'}
for o in list(bpy.data.objects):
    if o.name not in KEEP: bpy.data.objects.remove(o, do_unlink=True)

def mat(name, col=None, metal=None, rough=None, emit=None, es=None, alpha=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; b = m.node_tree.nodes.get('Principled BSDF')
    if col: b.inputs['Base Color'].default_value = (*col, 1)
    if metal is not None: b.inputs['Metallic'].default_value = metal
    if rough is not None: b.inputs['Roughness'].default_value = rough
    if emit: b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = es
    if alpha is not None: b.inputs['Alpha'].default_value = alpha
    return m
M = {
 'ChestWood': mat('ChestWood', (.32, .14, .05), 0, .7), 'ChestGold': mat('ChestGold', (.95, .62, .12), .9, .3),
 'ChestGlow': mat('ChestGlow', (1, .8, .3), 0, .4, (1, .75, .25), 3.),
 'AmmoBox': mat('AmmoBox', (.17, .22, .11), .2, .6), 'Ammo': mat('Ammo', (.75, .52, .16), .9, .3), 'Glove': mat('Glove', (.05, .05, .055), 0, .7),
 'White': mat('White', (.86, .87, .88), 0, .45), 'Red': mat('Red', (.8, .06, .06), 0, .4),
 'Glass': mat('Glass', (.6, .85, 1), 0, .05), 'ShieldGlow': mat('ShieldGlow', (.2, .6, 1), 0, .3, (.2, .6, 1), 2.5),
 'Leaf': mat('Leaf', (.16, .42, .12), 0, .8), 'Bark': mat('Bark', (.24, .15, .09), 0, .9), 'Rock': mat('Rock', (.45, .44, .42), 0, .9),
 'PickHandle': mat('PickHandle', (.3, .17, .08), 0, .7), 'PickGrip': mat('PickGrip', (.05, .05, .06), 0, .8),
 'PickAccent': mat('PickAccent', (.1, .45, .9), .2, .4), 'PickMetal': mat('PickMetal', (.6, .62, .66), .9, .25),
 'Canopy': mat('Canopy', (.9, .4, .15), 0, .6), 'Canopy2': mat('Canopy2', (.92, .92, .9), 0, .6), 'Rope': mat('Rope', (.1, .1, .1), 0, .8),
 'PadBase': mat('PadBase', (.08, .08, .09), .3, .5), 'PadAccent': mat('PadAccent', (.95, .7, .2), .5, .4),
 'PadGlow': mat('PadGlow', (.4, 1, .45), 0, .3, (.35, 1, .4), 2.5), 'Steel': mat('Steel', (.4, .41, .43), .9, .3),
}
P = []
def fin(o, m, bev=0., seg=2, smooth=False, ang=35):
    o.data.materials.append(M[m])
    if bev > 0:
        d = o.modifiers.new('b', 'BEVEL'); d.width = bev; d.segments = seg; d.limit_method = 'ANGLE'; d.angle_limit = math.radians(ang)
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='b')
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    P.append(o); return o
def bx(c, s, m, bev=.01, rot=(0, 0, 0), seg=2):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=[math.radians(a) for a in rot]); o = bpy.context.object
    o.scale = s; bpy.ops.object.transform_apply(scale=True); return fin(o, m, bev, seg)
def cyl(c, r, h, m, seg=16, rot=(0, 0, 0), r2=None, bev=0., smooth=True):
    if r2 is None: bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=h, location=c, rotation=[math.radians(a) for a in rot])
    else: bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=r2, depth=h, location=c, rotation=[math.radians(a) for a in rot])
    return fin(bpy.context.object, m, bev, 1, smooth)
def sph(c, r, m, seg=12, rings=8, scale=(1, 1, 1), smooth=True):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, radius=r, location=c); o = bpy.context.object
    o.scale = scale; bpy.ops.object.transform_apply(scale=True); return fin(o, m, 0, 1, smooth)
def ico(c, r, m, sub=1, scale=(1, 1, 1), jit=.18, seed=0, smooth=False):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=r, location=(0, 0, 0)); o = bpy.context.object
    rnd = random.Random(seed)
    for v in o.data.vertices:
        n = v.co.normalized(); v.co += n * r * (rnd.random() - .5) * jit * 2
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    o.location = c; bpy.ops.object.transform_apply(location=True); return fin(o, m, 0, 1, smooth)
def join(name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in P: o.select_set(True)
    bpy.context.view_layer.objects.active = P[0]; bpy.ops.object.join()
    o = bpy.context.object; o.name = name; o.data.name = name; P.clear()
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40)); return o

# ---------- chest (golden-trim loot chest) ----------
W, D, H = 1.06, .68, .6
bx((0, 0, .03), (W, D, .06), 'ChestGold', .012)
bx((0, 0, .32), (W - .06, D - .06, .54), 'ChestWood', .012)
for i in range(4): bx((0, -D / 2 + .012, .1 + i * .12), (W - .1, .01, .008), 'Glove', 0)  # plank grooves
for i in range(4): bx((0, D / 2 - .012, .1 + i * .12), (W - .1, .01, .008), 'Glove', 0)
for sx in (-1, 1):
    bx((sx * (W / 2 - .03), 0, .3), (.06, D + .004, .6), 'ChestGold', .01)       # corner bands
    for sy in (-1, 1): bx((sx * (W / 2 - .02), sy * (D / 2 - .02), .3), (.07, .07, .6), 'ChestGold', .015)
    for z in (.15, .45): sph((sx * (W / 2 + .002), -D / 2 + .05, z), .014, 'ChestGold', 8, 6)
bx((0, -D / 2 - .005, .55), (W - .02, .02, .05), 'ChestGold', .006)
bx((0, -D / 2 - .02, .5), (.14, .03, .16), 'ChestGold', .01)                    # lock plate
bx((0, -D / 2 - .036, .5), (.05, .01, .06), 'ChestGlow', .004)
bx((0, 0, .595), (W - .1, D - .1, .01), 'ChestGlow', 0)                          # glow seam
join('chest')

# ---------- chest lid (hinge at origin, extends +Y) ----------
LW = 1.02
prof = []
for i in range(9):
    a = math.pi * i / 8; prof.append((.33 - math.cos(a) * .33, math.sin(a) * .2 + .04))
me = bpy.data.meshes.new('lid'); bm = bmesh.new()
ring_ = lambda x: [bm.verts.new((x, y - .02, z)) for y, z in prof]
a_, b_ = ring_(-LW / 2 + .03), ring_(LW / 2 - .03)
for i in range(len(prof) - 1): bm.faces.new((a_[i], a_[i + 1], b_[i + 1], b_[i]))
bm.faces.new(a_[::-1]); bm.faces.new(b_)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free()
o = bpy.data.objects.new('l', me); SC.collection.objects.link(o); fin(o, 'ChestWood', .008)
for x in (-LW / 2 + .03, -.17, .17, LW / 2 - .03):  # gold straps over the curve
    for i in range(8):
        a0, a1 = math.pi * i / 8, math.pi * (i + 1) / 8
        y0, z0 = .33 - math.cos(a0) * .345, math.sin(a0) * .215 + .04; y1, z1 = .33 - math.cos(a1) * .345, math.sin(a1) * .215 + .04
        L = math.hypot(y1 - y0, z1 - z0)
        bx((x, (y0 + y1) / 2 - .02, (z0 + z1) / 2), (.05 if abs(x) > .3 else .035, L + .01, .022), 'ChestGold', .004, rot=(math.degrees(math.atan2(z1 - z0, y1 - y0)), 0, 0))
bx((0, .648, .1), (.13, .02, .12), 'ChestGold', .008)
bx((0, .3, .002), (LW, .66, .02), 'ChestGold', .006)
join('chestlid')

# ---------- ammo box ----------
bx((0, 0, 0), (.44, .28, .26), 'AmmoBox', .02, seg=3)
bx((0, 0, .14), (.46, .3, .03), 'AmmoBox', .012)
for sx in (-1, 1): bx((sx * .225, 0, 0), (.012, .14, .1), 'Glove', .004)
cyl((0, 0, .17), .02, .3, 'Glove', 8, rot=(0, 90, 0)); bx((0, 0, .175), (.18, .04, .025), 'Glove', .008)
bx((0, -.142, -.02), (.2, .006, .08), 'Ammo', .002)
for i in range(5):
    x = -.14 + i * .07
    cyl((x, .04, .2), .022, .07, 'Ammo', 10); cyl((x, .04, .25), .022, .035, 'Ammo', 10, r2=.006)
join('ammo')

# ---------- med kit ----------
bx((0, 0, .035), (.5, .34, .25), 'White', .04, seg=3)
bx((0, 0, .17), (.5, .35, .02), 'Red', .008)
bx((0, -.172, .05), (.2, .006, .06), 'Red', 0); bx((0, -.172, .05), (.06, .006, .2), 'Red', 0)
bx((0, .172, .05), (.2, .006, .06), 'Red', 0); bx((0, .172, .05), (.06, .006, .2), 'Red', 0)
for sx in (-1, 1): bx((sx * .07, 0, .19), (.03, .04, .04), 'Glove', .008)
bx((0, 0, .215), (.18, .035, .02), 'Glove', .008)
for sx in (-1, 1): bx((sx * .25, -.1, .03), (.01, .03, .06), 'Steel', .004)
join('med')

# ---------- shield potion ----------
cyl((0, 0, -.02), .155, .3, 'Glass', 20, bev=.0)
cyl((0, 0, -.02), .135, .26, 'ShieldGlow', 18)
sph((0, 0, .13), .155, 'Glass', 20, 8, (1, 1, .55))
cyl((0, 0, .2), .055, .08, 'Glass', 16)
cyl((0, 0, .265), .065, .07, 'Glove', 16, bev=.008)
for z in (-.13, .1): cyl((0, 0, z), .158, .015, 'Steel', 20)
join('armor')

# ---------- jump pad ----------
cyl((0, 0, .03), .92, .1, 'PadBase', 32, r2=.86, bev=.01)
cyl((0, 0, .1), .78, .06, 'PadAccent', 32, bev=.008)
cyl((0, 0, .14), .66, .04, 'PadGlow', 32)
for i in range(3):  # chevrons
    for sx in (-1, 1):
        bx((sx * .1, -.3 + i * .25, .165), (.3, .06, .02), 'PadBase', .004, rot=(0, 0, sx * 35))
for i in range(8):
    a = i / 8 * 6.283; bx((math.cos(a) * .85, math.sin(a) * .85, .09), (.08, .08, .07), 'PadAccent', .01, rot=(0, 0, math.degrees(a)))
for i in range(4):
    a = i / 4 * 6.283 + .4; cyl((math.cos(a) * .72, math.sin(a) * .72, .18), .05, .1, 'Steel', 10, r2=.04)
join('jumppad')

# ---------- pickaxe (handle along +Z, head at top) ----------
cyl((0, 0, .2), .022, .9, 'PickHandle', 10, bev=.0)
for i in range(6): cyl((0, 0, -.15 + i * .035), .026, .028, 'PickGrip', 10)
cyl((0, 0, -.25), .03, .04, 'PickAccent', 10)
bx((0, 0, .6), (.07, .08, .12), 'PickAccent', .012)
me = bpy.data.meshes.new('ph'); bm = bmesh.new()
pts = [(-.02, .02), (.33, .0), (.35, -.03), (.0, -.05), (-.26, -.06), (-.28, -.035), (-.02, .045)]
for side in (-.02, .02):
    pass
vs0 = [bm.verts.new((-.022, y, .62 + z)) for y, z in pts]; vs1 = [bm.verts.new((.022, y, .62 + z)) for y, z in pts]
for i in range(len(pts)):
    j = (i + 1) % len(pts); bm.faces.new((vs0[i], vs0[j], vs1[j], vs1[i]))
bm.faces.new(vs0[::-1]); bm.faces.new(vs1); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free()
o = bpy.data.objects.new('h', me); SC.collection.objects.link(o); fin(o, 'PickMetal', .006)
bx((0, .12, .655), (.05, .1, .02), 'PickAccent', .004)
join('pickaxe')

# ---------- glider ----------
segs, rows = 12, 4
me = bpy.data.meshes.new('gl'); bm = bmesh.new(); grid = []
for r in range(rows + 1):
    row = []
    for s in range(segs + 1):
        u = s / segs - .5; v = r / rows - .5
        x = u * 4.4; y = v * 2.3; z = 3.35 - (u * u) * 2.6 - (v * v) * .5
        row.append(bm.verts.new((x, y, z)))
    grid.append(row)
faces = []
for r in range(rows):
    for s in range(segs):
        f = bm.faces.new((grid[r][s], grid[r][s + 1], grid[r + 1][s + 1], grid[r + 1][s])); f.material_index = s % 2; faces.append(f)
bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.04)
bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('c', me); SC.collection.objects.link(o)
o.data.materials.append(M['Canopy']); o.data.materials.append(M['Canopy2'])
for p in o.data.polygons: p.use_smooth = True
P.append(o)
for s in range(0, segs + 1, 3):  # ropes from canopy edge down to harness
    u = s / segs - .5
    for vy in (-.5, .5):
        a = Vector((u * 4.4, vy * 2.3 * .9, 3.35 - u * u * 2.6 - .12)); b = Vector((0, vy * .2, 1.5))
        d = b - a; L = d.length
        bpy.ops.mesh.primitive_cylinder_add(vertices=4, radius=.008, depth=L, location=(a + b) / 2)
        c = bpy.context.object; c.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); bpy.ops.object.transform_apply(rotation=True)
        fin(c, 'Rope')
bx((0, 0, 1.52), (.5, .25, .04), 'Rope', .01)
join('glider')

# ---------- foliage & rocks (instanced thousands of times: shape over polycount) ----------
def leaf_clump(c, r, seed, sub=2, sq=(1, 1, .85)):
    return ico(c, r, 'Leaf', sub, sq, .16, seed, smooth=False)
# oak: twisted trunk + branches + 6 leaf clumps
cyl((0, 0, 1.2), .2, 2.4, 'Bark', 7, r2=.13)
cyl((0, 0, .1), .32, .2, 'Bark', 7, r2=.2)
for a, l, tilt in ((0, 1.3, 40), (2.2, 1.1, 45), (4.2, 1.2, 38)):
    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=.09, radius2=.04, depth=l); b = bpy.context.object
    b.rotation_euler = (math.radians(tilt), 0, a); b.location = (math.sin(a) * -.25 * -1, 0, 0)
    b.location = Vector((0, 0, 2.2)) + Vector((-math.sin(a) * math.sin(math.radians(tilt)), math.cos(a) * math.sin(math.radians(tilt)), math.cos(math.radians(tilt)))) * l / 2
    bpy.ops.object.transform_apply(location=True, rotation=True); fin(b, 'Bark', 0, 1, True)
for i, (x, y, z, r) in enumerate(((0, 0, 3.9, 1.35), (1.0, .3, 3.3, 1.0), (-.9, .5, 3.4, 1.05), (.2, -1.0, 3.3, 1.0), (-.3, -.2, 4.6, .95), (.6, .9, 4.1, .9))):
    leaf_clump((x, y, z), r, 11 + i)
join('oak')
# pine: trunk + 5 stacked drooping cones with jagged rims
cyl((0, 0, 1.2), .16, 2.4, 'Bark', 6, r2=.08)
for i in range(5):
    t = i / 4; r = 2.35 - t * 1.75; h = 1.9 - t * .6; z = 1.25 + i * 1.08
    bpy.ops.mesh.primitive_cone_add(vertices=9, radius1=r, radius2=0, depth=h, location=(0, 0, z + h / 2)); c = bpy.context.object
    rnd = random.Random(30 + i)
    for v in c.data.vertices:
        if v.co.z < 0:  # rim: alternate drooping tips
            k = 1 if (round(math.atan2(v.co.y, v.co.x) / (6.283 / 9)) % 2 == 0) else .82
            v.co.x *= k; v.co.y *= k; v.co.z -= (1.2 - k) * .9 + rnd.random() * .08
    c.rotation_euler.z = i * .35; bpy.ops.object.transform_apply(rotation=True); fin(c, 'Leaf', 0, 1, False)
join('pine')
# bush: 4 clumps
for i, (x, y, z, r) in enumerate(((0, 0, .45, .72), (.55, .1, .35, .55), (-.5, .15, .35, .55), (.05, -.45, .32, .5))):
    leaf_clump((x, y, z), r, 50 + i, 2, (1, 1, .8))
join('bush')
# rocks: displaced icospheres with flattened base and strata
for name, seed, sc in (('rock0', 3, (1.35, 1.1, .9)), ('rock1', 8, (1.3, 1.05, .8))):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1); o = bpy.context.object; rnd = random.Random(seed)
    off = Vector((rnd.random() * 10, rnd.random() * 10, rnd.random() * 10))
    for v in o.data.vertices:
        n = v.co.normalized(); d = noise.noise(n * 1.6 + off) * .28 + noise.noise(n * 4 + off) * .08
        v.co = n * (1 + d); v.co.x *= sc[0]; v.co.y *= sc[1]; v.co.z *= sc[2]
        if v.co.z < -.25: v.co.z = -.25 + (v.co.z + .25) * .15
        v.co.z += .45
    fin(o, 'Rock', 0, 1, False)
    join(name)

print('objects', [o.name for o in bpy.data.objects if o.parent is None])
for o in bpy.data.objects:
    if o.type == 'MESH': print(o.name, len(o.data.polygons))
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_apply=True, export_yup=True, export_texcoords=False)
