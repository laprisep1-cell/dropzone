# Dropzone soldier remake: new body on the existing 17-bone rig + 6 animations (forward = +Y, up = +Z)
import bpy, bmesh, math, sys
from mathutils import Vector, Matrix
OUT = sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/claude/dropzone/assets/soldier.json')
rig = bpy.data.objects['Rig']
OLD = bpy.data.objects['Soldier']
MATS = {m.name: m for m in OLD.data.materials}
for n in ('Soldier', 'Icosphere'): bpy.data.objects.remove(bpy.data.objects[n], do_unlink=True)
SC = bpy.context.scene
# rest pose for building
rig.data.pose_position = 'REST'
B = {b.name: (rig.matrix_world @ b.head_local, rig.matrix_world @ b.tail_local) for b in rig.data.bones}
PARENT = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
CHILD = {}
for b in rig.data.bones:
    if b.parent and b.parent.name not in CHILD: CHILD[b.parent.name] = b.name
PARTS = []

def weights(o, bone, blend=True):
    """rigid to `bone`, softly blended into parent/child near the bone's ends"""
    h, t = B[bone]; ax = t - h; L2 = ax.length_squared or 1
    vg = {}
    def g(n):
        if n not in vg: vg[n] = o.vertex_groups.new(name=n)
        return vg[n]
    par, ch = PARENT[bone], CHILD.get(bone)
    for v in o.data.vertices:
        s = (v.co - h).dot(ax) / L2
        w_self, other, w_o = 1., None, 0.
        if blend and par and s < .18 and bone not in ('hips',):
            w_o = .5 * (1 - max(s, 0) / .18); other = par
        elif blend and ch and s > .82 and bone not in ('head', 'hand.L', 'hand.R', 'foot.L', 'foot.R', 'neck'):
            w_o = .5 * (min(s, 1) - .82) / .18; other = ch
        g(bone).add([v.index], 1 - w_o, 'REPLACE')
        if other and w_o > 0: g(other).add([v.index], w_o, 'REPLACE')

def fin(o, m, bone, bev=0., seg=2, smooth=True, blend=True, sub=0):
    o.data.materials.append(MATS[m])
    if bev > 0:
        d = o.modifiers.new('b', 'BEVEL'); d.width = bev; d.segments = seg; d.limit_method = 'ANGLE'; d.angle_limit = math.radians(40)
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='b')
    if sub:
        d = o.modifiers.new('s', 'SUBSURF'); d.levels = sub; d.render_levels = sub
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='s')
    for p in o.data.polygons: p.use_smooth = smooth
    weights(o, bone, blend); PARTS.append(o); return o

def box(c, s, m, bone, bev=.02, rot=(0, 0, 0), sub=0, seg=3, blend=True):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=[math.radians(a) for a in rot]); o = bpy.context.object
    o.scale = s; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return fin(o, m, bone, bev, seg, True, blend, sub)

def limb(a, b, r1, r2, m, bone, seg=12, ext=0., blend=True, sq=(1, 1)):
    a, b = Vector(a), Vector(b); d = (b - a).normalized(); a2, b2 = a - d * ext, b + d * ext
    L = (b2 - a2).length
    bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r1, radius2=r2, depth=L, end_fill_type='NGON'); o = bpy.context.object
    o.scale = (sq[0], sq[1], 1); bpy.ops.object.transform_apply(scale=True)
    q = d.to_track_quat('Z', 'Y'); o.matrix_world = Matrix.Translation((a2 + b2) / 2) @ q.to_matrix().to_4x4()
    bpy.ops.object.transform_apply(location=True, rotation=True)
    bev = min(r1, r2) * .45
    return fin(o, m, bone, bev, 2, True, blend)

def ball(c, r, m, bone, scale=(1, 1, 1), seg=16, rings=10, blend=False):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, radius=r, location=c); o = bpy.context.object
    o.scale = scale; bpy.ops.object.transform_apply(location=True, scale=True)
    return fin(o, m, bone, 0, 1, True, blend)

def lerp(a, b, t): return Vector(a).lerp(Vector(b), t)

# ---------------- head ----------------
hc = Vector((0, .01, 1.84))
ball(hc, .118, 'Skin', 'head', (1, 1.02, 1.08), 20, 12)
ball(hc + Vector((0, .105, -.03)), .03, 'Skin', 'head', (1, .8, 1.1), 10, 6)                # nose
# helmet: dome + rim + side ear cups
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=.142, location=hc + Vector((0, -.008, .012)))
o = bpy.context.object; o.scale = (1.04, 1.1, 1.0); bpy.ops.object.transform_apply(location=True, scale=True)
bm = bmesh.new(); bm.from_mesh(o.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < hc.z - .045 + (.07 if v.co.y > hc.y + .05 else 0)], context='VERTS')
bm.to_mesh(o.data); bm.free()
sol = o.modifiers.new('so', 'SOLIDIFY'); sol.thickness = .012; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='so')
fin(o, 'Vest', 'head', 0, 1, True, False)
limb(hc + Vector((-.15, -.01, -.035)), hc + Vector((.15, -.01, -.035)), .012, .012, 'Gear', 'head', 8, blend=False)  # helmet rim strap
for sx in (-1, 1):
    ball(hc + Vector((sx * .128, -.01, -.03)), .03, 'Gear', 'head', (.5, 1, 1.1), 10, 8)
box(hc + Vector((0, .1, .095)), (.07, .04, .03), 'Gear', 'head', .008, blend=False)          # NVG mount
# visor: wraparound band
bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=.126, depth=.05, location=hc + Vector((0, .006, .03)))
o = bpy.context.object; bm = bmesh.new(); bm.from_mesh(o.data)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().y < hc.y + .03 or abs(f.normal.z) > .5], context='FACES')
bm.to_mesh(o.data); bm.free()
sol = o.modifiers.new('so', 'SOLIDIFY'); sol.thickness = .012; sol.offset = 1; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='so')
fin(o, 'Visor', 'head', 0, 1, True, False)

# ---------------- neck & torso ----------------
limb((0, 0, 1.62), (0, .005, 1.76), .062, .056, 'Skin', 'neck', 12)
box((0, 0, 1.47), (.38, .24, .34), 'Shirt', 'chest', .08, sub=0, seg=4)                       # chest
box((0, 0, 1.24), (.33, .21, .24), 'Shirt', 'spine', .07, seg=4)                               # abdomen
box((0, .0, 1.46), (.42, .275, .3), 'Vest', 'chest', .05, seg=3)                               # plate carrier
box((0, .142, 1.47), (.26, .015, .2), 'Gear', 'chest', .01)                                    # front plate
for i, x in enumerate((-.12, 0, .12)):                                                         # mag pouches
    box((x, .155, 1.36), (.085, .05, .1), 'Vest', 'chest', .014)
    box((x, .158, 1.415), (.087, .055, .022), 'Gear', 'chest', .006)
for sx in (-1, 1):
    box((sx * .155, 0, 1.6), (.08, .27, .045), 'Vest', 'chest', .015)                         # shoulder straps
    box((sx * .2, .05, 1.3), (.06, .12, .1), 'Vest', 'spine', .014)                            # side pouches
box((0, .02, 1.63), (.22, .2, .05), 'Vest', 'chest', .02)                                      # collar
# backpack
box((0, -.2, 1.42), (.3, .13, .34), 'Vest', 'chest', .05, seg=3)
box((0, -.27, 1.38), (.24, .03, .2), 'Gear', 'chest', .012)
for sx in (-1, 1): limb((sx * .1, -.2, 1.25), (sx * .1, -.2, 1.6), .02, .02, 'Gear', 'chest', 8, blend=False)
limb((-.13, -.26, 1.6), (.13, -.26, 1.6), .035, .035, 'Pants', 'chest', 12, blend=False)        # bedroll
# belt & hips
box((0, 0, 1.08), (.36, .23, .07), 'Gear', 'hips', .025, seg=3)
box((0, .118, 1.08), (.07, .01, .05), 'Visor', 'hips', .004)                                   # glowing buckle
for sx in (-1, 1): box((sx * .16, .06, 1.05), (.05, .07, .08), 'Vest', 'hips', .012)
box((0, 0, .96), (.34, .22, .2), 'Pants', 'hips', .07, seg=4)
# ---------------- legs ----------------
for s, side in ((-1, 'L'), (1, 'R')):
    th, sh, ft = B['thigh.' + side], B['shin.' + side], B['foot.' + side]
    limb(th[0] + Vector((0, 0, .03)), th[1], .1, .076, 'Pants', 'thigh.' + side, 14, ext=.02)
    box(th[0] + Vector((s * .065, .02, -.18)), (.04, .1, .12), 'Vest', 'thigh.' + side, .015)   # thigh pocket
    limb(sh[0], sh[1] + Vector((0, 0, .06)), .074, .06, 'Pants', 'shin.' + side, 14, ext=.03)
    ball(sh[0] + Vector((0, .055, .0)), .055, 'Gear', 'shin.' + side, (1, .7, 1.15), 12, 8)     # knee pad
    # boot: shaft + foot + sole + toe cap
    limb(sh[1] + Vector((0, 0, .17)), sh[1] + Vector((0, 0, -.02)), .066, .07, 'Boot', 'shin.' + side, 14, blend=False)
    fh, ftl = ft
    box(((fh.x), fh.y + .1, .055), (.11, .27, .1), 'Boot', 'foot.' + side, .035, seg=3, blend=False)
    box(((fh.x), fh.y + .1, .008), (.12, .29, .022), 'Gear', 'foot.' + side, .008, blend=False)
    ball(Vector((fh.x, fh.y + .2, .06)), .058, 'Boot', 'foot.' + side, (1, 1.1, .75), 12, 8)
    for i in range(3): box((fh.x, fh.y + .02 + i * .045, .11), (.09, .012, .012), 'Gear', 'foot.' + side, .003, blend=False)  # laces
# ---------------- arms ----------------
for s, side in ((-1, 'L'), (1, 'R')):
    ua, fa, hd = B['upperarm.' + side], B['forearm.' + side], B['hand.' + side]
    ball(ua[0] + Vector((s * .01, 0, .005)), .072, 'Shirt', 'upperarm.' + side, (1, 1, 1), 14, 10, blend=True)   # shoulder
    ball(ua[0] + Vector((s * .03, 0, .02)), .07, 'Vest', 'chest', (1, 1.1, .6), 14, 8)                          # shoulder pad
    limb(ua[0], ua[1], .068, .058, 'Shirt', 'upperarm.' + side, 14, ext=.02)
    ball(ua[1], .052, 'Shirt', 'forearm.' + side, (1, 1, 1), 12, 8, blend=True)                                  # elbow
    limb(fa[0], fa[1], .056, .048, 'Shirt', 'forearm.' + side, 14, ext=.01)
    limb(lerp(fa[0], fa[1], .62), fa[1], .052, .05, 'Gear', 'forearm.' + side, 14)                               # glove cuff
    # hand: palm + thumb + finger block, gloved
    h0, h1 = hd; d = (h1 - h0).normalized()
    pc = h0 + d * .06
    limb(h0 - d * .01, h0 + d * .11, .042, .036, 'Gear', 'hand.' + side, 10, blend=False, sq=(1.15, .75))
    limb(h0 + d * .03, h0 + d * .09, .02, .016, 'Gear', 'hand.' + side, 8, blend=False)
    limb(pc + Vector((-s * .03, 0, .02)), pc + Vector((-s * .03, .0, .02)) + d * .05, .016, .014, 'Gear', 'hand.' + side, 8, blend=False)

# ---------------- join, skin to rig ----------------
bpy.ops.object.select_all(action='DESELECT')
for o in PARTS: o.select_set(True)
bpy.context.view_layer.objects.active = PARTS[0]; bpy.ops.object.join()
body = bpy.context.object; body.name = 'Soldier'; body.data.name = 'Soldier'
bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50))
body.parent = rig; body.matrix_parent_inverse = rig.matrix_world.inverted()
am = body.modifiers.new('Armature', 'ARMATURE'); am.object = rig
# keep every bone group present even if empty
for b in rig.data.bones:
    if b.name not in body.vertex_groups: body.vertex_groups.new(name=b.name)
rig.data.pose_position = 'POSE'
print('tris', sum(len(p.vertices) - 2 for p in body.data.polygons), 'actions', [a.name for a in bpy.data.actions])
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_texcoords=False, export_animations=True,
                          export_animation_mode='ACTIONS', export_skins=True, export_yup=True)
print('exported')
