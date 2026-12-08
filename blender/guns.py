# Dropzone weapon remake — run with bpy (Blender 5 headless)
# Convention (matches the game): +Y = barrel forward, +Z = up, origin = firing hand grip.
import bpy, bmesh, math, sys, json
from mathutils import Vector, Matrix, Euler

OUT = sys.argv[-1] if sys.argv[-1].endswith(('.glb', '.gltf')) else '/tmp/bl/weapons_new.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
import bmesh

# ---------- materials (names are what the game keys on) ----------
def mat(name, col, metal=0., rough=.5, emit=None, es=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if emit: b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = es
    return m
M = {
 'Metal':   mat('Metal',   (.025, .03, .036), .75, .32),
 'Polymer': mat('Polymer', (.018, .019, .022), 0., .62),
 'Accent':  mat('Accent',  (1., .11, .25), .2, .45),
 'Wood':    mat('Wood',    (.28, .12, .045), 0., .62),
 'Lens':    mat('Lens',    (0., .02, .03), .2, .05, (.05, .79, 1.), 1.4),
 'Steel':   mat('Steel',   (.33, .34, .36), .9, .28),      # bright metal: bolts, pins, rings
 'Dark':    mat('Dark',    (.004, .004, .005), 0., .9),     # bores, ports, vents
 'Grip':    mat('Grip',    (.035, .036, .04), 0., .85),     # textured rubber
 'Brass':   mat('Brass',   (.62, .42, .12), .9, .3),
}

PARTS = []  # objects of the weapon being built

def _fin(o, m, bev=0., seg=2, smooth=False):
    o.data.materials.append(M[m])
    if bev > 0 and bev < .0035: seg = 1
    elif bev > 0: seg = min(seg, 2)
    if bev > 0:
        md = o.modifiers.new('b', 'BEVEL'); md.width = bev; md.segments = seg; md.limit_method = 'ANGLE'; md.angle_limit = math.radians(40)
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='b')
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    PARTS.append(o); return o

def bx(c, s, m='Polymer', bev=.003, rot=(0, 0, 0), seg=2):
    """box centred at c with full size s, optional euler rot (deg)"""
    bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=[math.radians(a) for a in rot])
    o = bpy.context.object; o.scale = s; bpy.ops.object.transform_apply(scale=True)
    return _fin(o, m, bev, seg)

def cyl(y0, y1, r, z=0., x=0., m='Metal', seg=20, bev=.0015, r2=None, axis='Y'):
    """cylinder between y0..y1 along axis (Y default), radius r (tapers to r2)"""
    L = abs(y1 - y0); seg = max(8, int(seg * .7))
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=L)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=r2, depth=L)
    o = bpy.context.object
    mid = (y0 + y1) / 2
    if axis == 'Y': o.rotation_euler = (math.radians(-90), 0, 0); o.location = (x, mid, z)
    elif axis == 'X': o.rotation_euler = (0, math.radians(90), 0); o.location = (mid, x, z)
    else: o.location = (x, z, mid)
    bpy.ops.object.transform_apply(location=True, rotation=True)
    return _fin(o, m, bev, 1, smooth=True)

def ring(y, r, w=.008, z=0., m='Steel', seg=20, x=0.):
    return cyl(y - w / 2, y + w / 2, r, z, x, m, seg, .001)

def bore(y, r, z):
    """dark disc to fake a hollow muzzle"""
    return cyl(y - .002, y + .0015, r, z, 0, 'Dark', 16, 0)

def rail(y0, y1, z, w=.022, m='Metal'):
    bx(((0), (y0 + y1) / 2, z + .004), (w, y1 - y0, .008), m, .0015)
    n = int((y1 - y0) / .011)
    for i in range(n):
        y = y0 + .006 + i * .011
        bx((0, y, z + .0105), (w + .004, .0055, .005), m, .0008)

def vents(y0, y1, z, x, n, h=.012, w=.014, side=1):
    for i in range(n):
        y = y0 + (i + .5) * (y1 - y0) / n
        bx((x * side, y, z), (.002, w, h), 'Dark', 0)

def pgrip(y, ztop, h=.11, rake=18, w=.03, d=.042, m='Grip'):
    """pistol grip below (y,ztop), raked backwards, with finger ridges"""
    a = math.radians(rake)
    cy_, cz = y - math.sin(a) * h / 2, ztop - math.cos(a) * h / 2
    bx((0, cy_, cz), (w, d, h), m, .009, rot=(-rake, 0, 0), seg=3)
    for i in range(3):
        t = .25 + i * .22
        bx((0, y - math.sin(a) * h * t + d * .5 * math.cos(a) + .001, ztop - math.cos(a) * h * t - .002), (w * .92, .006, .012), m, .002, rot=(-rake, 0, 0))
    bx((0, cy_ - math.sin(a) * h * .5 - .003, cz - math.cos(a) * h * .5 - .002), (w + .004, d + .006, .01), 'Polymer', .003, rot=(-rake, 0, 0))

def guard(y, z, L=.07):
    """trigger guard + trigger, front edge at y"""
    bx((0, y - L / 2, z - .036), (.008, L, .006), 'Polymer', .002)
    bx((0, y - .003, z - .018), (.008, .006, .036), 'Polymer', .002)
    bx((0, y - L * .45, z - .016), (.005, .006, .026), 'Steel', .0015, rot=(-14, 0, 0))

def mag(y, ztop, h=.13, w=.026, d=.05, curve=0., rake=6, m='Polymer', accent_base=True):
    seg = 5 if curve else 1
    zc, yc, ang = ztop, y, math.radians(rake)
    for i in range(seg):
        hh = h / seg
        a = ang + curve * (i + .5) / seg
        cz = zc - math.cos(a) * hh / 2; cy_ = yc + math.sin(a) * hh / 2
        bx((0, cy_, cz), (w, d, hh + .002), m, .003, rot=(math.degrees(a), 0, 0))
        zc -= math.cos(a) * hh; yc += math.sin(a) * hh
    bx((0, yc, zc - .006), (w + .006, d + .008, .012), 'Accent' if accent_base else 'Polymer', .003, rot=(math.degrees(ang + curve), 0, 0))
    for i in range(2):  # ribs
        bx((w / 2 + .0008, y + math.sin(ang) * h * (.3 + i * .3), ztop - math.cos(ang) * h * (.3 + i * .3)), (.002, d * .7, .006), 'Dark', 0, rot=(math.degrees(ang), 0, 0))

def stock_ar(yb, yf, z, h=.075, w=.034, m='Polymer'):
    L = yf - yb
    bx((0, yb + L * .55, z), (w * .7, L * .9, h * .55), m, .006, seg=3)            # body
    bx((0, yb + L * .45, z - h * .28), (w * .62, L * .7, h * .35), m, .006, seg=3)  # lower web
    bx((0, yb + .008, z - h * .05), (w, .016, h * 1.15), 'Grip', .006, seg=3)       # butt pad
    bx((0, yb + L * .5, z + h * .32), (w * .55, L * .55, .014), m, .004)            # cheek rest
    cyl(yf - .02, yf + .03, .013, z + .005, 0, 'Metal', 14)                          # buffer tube

def stock_skel(yb, yf, z, h=.07):
    cyl(yb + .01, yf, .007, z + .015, .012, 'Metal', 10)
    cyl(yb + .01, yf, .007, z + .015, -.012, 'Metal', 10)
    cyl(yb + .03, yf, .006, z - .03, 0, 'Metal', 10)
    bx((0, yb + .01, z), (.034, .02, h), 'Grip', .006, seg=3)

def prof(pts, w, m='Polymer', bev=.004, x=0., seg=3):
    """extrude a side-view polygon (list of (y,z)) symmetrically in X — silhouettes like a real stock/frame"""
    me = bpy.data.meshes.new('p'); bm = bmesh.new()
    vs = [bm.verts.new((x - w / 2, y, z)) for y, z in pts]
    f = bm.faces.new(vs); bmesh.ops.recalc_face_normals(bm, faces=[f])
    r = bmesh.ops.extrude_face_region(bm, geom=[f]); nv = [e for e in r['geom'] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=nv, vec=(w, 0, 0)); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('p', me); SC.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    return _fin(o, m, bev, seg)

def stock_wood(yb, yf, ztop, h0=.05, h1=.105, w=.036):
    L = yf - yb
    pts = [(yf, ztop), (yf - L * .35, ztop - .008), (yb + .012, ztop + .004), (yb, ztop - .004), (yb, ztop - h1 - .01),
           (yb + .02, ztop - h1 - .018), (yf - L * .45, ztop - h0 - .012), (yf - L * .15, ztop - h0 - .006), (yf, ztop - h0 * .75)]
    prof(pts, w, 'Wood', .008, seg=4)
    prof([(yb + .013, ztop + .006), (yb, ztop - .002), (yb, ztop - h1 - .012), (yb + .016, ztop - h1 - .02)], w + .003, 'Grip', .004)

def irons(yr, yf, z, m='Metal'):
    bx((0, yr, z + .012), (.02, .012, .02), m, .002); bx((0, yr, z + .024), (.012, .004, .008), 'Steel', .001)
    bx((0, yf, z + .012), (.012, .01, .02), m, .002); bx((0, yf, z + .026), (.003, .003, .012), 'Steel', .0008)

def reddot(y, z):
    bx((0, y, z + .008), (.03, .045, .01), 'Metal', .002)
    cyl(y - .022, y + .022, .018, z + .03, 0, 'Metal', 18)
    cyl(y + .021, y + .024, .015, z + .03, 0, 'Lens', 18, 0)
    cyl(y - .024, y - .021, .015, z + .03, 0, 'Lens', 18, 0)
    bx((.02, y, z + .03), (.008, .014, .012), 'Metal', .002)

def holo(y, z):
    bx((0, y, z + .01), (.036, .07, .014), 'Metal', .003)
    for sx in (-1, 1): bx((sx * .016, y + .012, z + .036), (.005, .04, .04), 'Metal', .002)
    bx((0, y + .012, z + .057), (.037, .04, .005), 'Metal', .002)
    bx((0, y + .012, z + .036), (.026, .002, .034), 'Lens', 0)
    bx((0, y - .02, z + .02), (.03, .03, .012), 'Polymer', .003)

def scope(y0, y1, z, r=.017, bell=.024, m='Metal'):
    L = y1 - y0
    cyl(y0 + L * .25, y1 - L * .28, r, z, 0, m, 22)
    cyl(y1 - L * .28, y1 - L * .08, r, z, 0, m, 22, r2=bell)
    cyl(y1 - L * .08, y1, bell, z, 0, m, 22)
    cyl(y0 + L * .1, y0 + L * .25, r * 1.25, z, 0, m, 22, r2=r)
    cyl(y0, y0 + L * .1, r * 1.25, z, 0, m, 22)
    cyl(y1 - .001, y1 + .0015, bell * .86, z, 0, 'Lens', 22, 0)
    cyl(y0 - .0015, y0 + .001, r * 1.08, z, 0, 'Lens', 22, 0)
    cyl(y0 + L * .45 - .012, y0 + L * .45 + .012, .009, z + r, 0, 'Metal', 12, axis='Z')   # turret
    cyl(y0 + L * .45 - .012, y0 + L * .45 + .012, .009, z, r, 'Metal', 12, axis='X')
    for t in (.32, .62):  # rings + mounts
        ring(y0 + L * t, r + .003, .012, z, 'Metal')
        bx((0, y0 + L * t, z - r - .008), (.016, .012, .02), 'Metal', .002)
    for t in (.3, .5): ring(y0 + L * t, r + .0008, .002, z, 'Accent')

def brake(y, zb, r=.011, L=.035):
    cyl(y, y + L, r, zb, 0, 'Metal', 16)
    for i in range(3):
        yy = y + .007 + i * .009
        for sx in (-1, 1): bx((sx * r * .95, yy, zb), (.004, .004, .012), 'Dark', 0)
    bore(y + L, r * .55, zb)

def suppressor(y, zb, r=.017, L=.17):
    cyl(y, y + .02, r * .7, zb, 0, 'Metal', 18, r2=r)
    cyl(y + .02, y + L, r, zb, 0, 'Metal', 22)
    for t in (.25, .55, .85): ring(y + .02 + (L - .02) * t, r + .0008, .004, zb, 'Polymer')
    bore(y + L, r * .4, zb)

def foregrip(y, z, h=.07):
    cyl(z - h, z, .012, y, 0, 'Grip', 14, axis='Z')
    for i in range(3): ring(0, 0, 0)[:0] if False else None
    bx((0, y, z - .004), (.022, .03, .008), 'Polymer', .002)

def bipod(y, zb):
    bx((0, y, zb - .02), (.03, .02, .016), 'Metal', .003)
    for sx in (-1, 1):
        cyl(y - .2, y, .005, zb - .03, sx * .01, 'Metal', 8)

def ejection(y, z, L=.05, h=.016, x=.0):
    bx((x + .0005, y, z), (.002, L, h), 'Dark', 0)
    bx((x + .002, y - L * .2, z), (.003, L * .25, h * .6), 'Brass', .0008)

def empty(name, loc, parent):
    e = bpy.data.objects.new(name, None); e.empty_display_size = .02; e.location = loc
    SC.collection.objects.link(e); e.parent = parent; return e

def finish(k, spec, extra_children=()):
    """join parts into one mesh called k, add muzzle/support empties at the spec positions"""
    bpy.ops.object.select_all(action='DESELECT')
    for o in PARTS: o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]
    bpy.ops.object.join()
    o = bpy.context.object; o.name = k; o.data.name = k
    # merge duplicate materials / weld nothing; sharp edges for crisp hard-surface shading
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    for c in extra_children: c.parent = o
    for cn, loc in spec.get('ch', {}).items(): empty(cn, loc, o)
    PARTS.clear(); return o

SPEC = json.load(open('/tmp/bl/weap_spec.json'))
BUILT = []

def gun(k, offx):
    def deco(f):
        f(); o = finish(k, SPEC[k], getattr(f, 'kids', ()))
        o.location.x = offx; BUILT.append(o); return f
    return deco

ZB = .064  # default bore height

# ---------------- handguns ----------------
@gun('pistol', 0)
def _():
    zb = .06
    bx((0, .06, zb + .006), (.03, .21, .036), 'Metal', .004, seg=3)          # slide
    for i in range(6): bx((.0155, -.02 + i * .006, zb + .006), (.002, .0025, .028), 'Dark', 0)  # serrations
    ejection(.075, zb + .012, .03, .012, .015)
    bx((0, .07, zb - .02), (.028, .17, .02), 'Polymer', .004)               # frame
    rail(.09, .15, zb - .036, .02, 'Polymer')
    cyl(.165, .17, .007, zb + .002, 0, 'Dark', 14, 0)
    irons(-.035, .155, zb + .012)
    pgrip(.0, zb - .03, .1, 14, .03, .045)
    guard(.075, zb - .01, .06)
    bx((0, -.02, zb - .12), (.024, .03, .01), 'Accent', .002)               # mag base
    bx((0, .04, zb - .01), (.031, .03, .004), 'Accent', .001)

@gun('handcannon', .45)
def _():
    zb = .072
    bx((0, .02, zb), (.034, .09, .07), 'Metal', .006, seg=3)                # frame
    cyl(-.015, .055, .026, zb - .004, 0, 'Steel', 6, .002)                  # cylinder (hex = flutes)
    for i in range(6):
        a = i / 6 * 6.283; cyl(.054, .057, .006, zb - .004 + math.sin(a) * .016, math.cos(a) * .016, 'Dark', 10, 0)
    cyl(.05, .3, .013, zb, 0, 'Metal', 18)                                  # barrel
    bx((0, .18, zb + .016), (.016, .24, .012), 'Metal', .003)               # vent rib
    for i in range(8): bx((0, .07 + i * .028, zb + .023), (.012, .012, .003), 'Dark', 0)
    bx((0, .22, zb - .016), (.02, .17, .01), 'Metal', .003)                 # ejector shroud
    bore(.3, .007, zb)
    bx((0, .29, zb + .03), (.003, .008, .012), 'Accent', .001)
    bx((0, -.035, zb + .03), (.012, .016, .014), 'Steel', .002, rot=(-30, 0, 0))  # hammer
    pgrip(-.01, zb - .03, .1, 22, .032, .046, 'Wood')
    guard(.04, zb - .02, .05)
    bx((.018, .02, zb + .005), (.004, .05, .02), 'Accent', .001)

@gun('mpistol', .9)
def _():
    zb = .06
    bx((0, .07, zb + .004), (.032, .19, .04), 'Metal', .004, seg=3)
    for i in range(8): bx((.0165, -.01 + i * .006, zb + .004), (.002, .0025, .03), 'Dark', 0)
    bx((0, .075, zb - .022), (.03, .17, .02), 'Polymer', .004)
    cyl(.165, .205, .009, zb, 0, 'Metal', 14); bore(.205, .005, zb)
    pgrip(.005, zb - .03, .09, 12, .03, .044)
    guard(.075, zb - .012, .05)
    bx((0, .14, zb - .05), (.022, .03, .04), 'Grip', .006)                  # front vertical grip stub
    mag(.0, zb - .1, .12, .022, .034, 0, 12, 'Polymer')
    bx((.017, .07, zb + .004), (.003, .1, .008), 'Accent', .001)
    irons(.0, .15, zb + .02)

# ---------------- SMGs ----------------
@gun('smg', 1.35)
def _():
    zb = .065
    bx((0, .07, zb), (.044, .26, .06), 'Metal', .006, seg=3)                # receiver
    bx((0, .1, zb - .036), (.04, .2, .02), 'Polymer', .005)
    ejection(.05, zb + .01, .045, .016, .022)
    vents(.14, .2, zb, .0225, 5, .03, .006)
    cyl(.2, .34, .016, zb, 0, 'Polymer', 18)                                # shroud
    for i in range(6): cyl(.21 + i * .02, .22 + i * .02, .0165, zb, 0, 'Dark', 18, 0)
    brake(.34, zb, .01, .04)
    rail(-.05, .19, zb + .03)
    reddot(.05, zb + .038)
    pgrip(-.01, zb - .045, .1, 15)
    guard(.07, zb - .045, .06)
    mag(.06, zb - .045, .13, .024, .04, .25, 0, 'Polymer')
    stock_skel(-.21, -.06, zb)
    bx((.0226, .09, zb - .014), (.002, .14, .012), 'Accent', 0)

@gun('tacsmg', 1.8)
def _():
    zb = .075
    bx((0, .06, zb), (.044, .22, .065), 'Polymer', .008, seg=3)
    bx((0, .06, zb + .024), (.046, .18, .016), 'Metal', .004)
    ejection(.04, zb + .006, .04, .016, .022)
    cyl(.17, .28, .017, zb, 0, 'Polymer', 18)
    vents(.18, .27, zb, .017, 6, .012, .008)
    cyl(.28, .31, .011, zb, 0, 'Metal', 16); bore(.31, .006, zb)
    rail(-.05, .16, zb + .032); holo(.04, zb + .04)
    pgrip(-.02, zb - .03, .1, 16)
    guard(.05, zb - .03, .06)
    mag(.07, zb - .032, .12, .024, .038, .12, 4)
    foregrip(.22, zb - .018, .07)
    stock_ar(-.26, -.07, zb - .01, .07, .032)
    bx((.0232, .06, zb - .01), (.002, .16, .01), 'Accent', 0)

# ---------------- rifles ----------------
def ar_body(zb, yb, yf, hg_end, accent=True, upper='Metal'):
    bx((0, (yb + yf) / 2, zb + .008), (.042, yf - yb, .044), upper, .005, seg=3)       # upper
    bx((0, (yb + yf) / 2 - .02, zb - .03), (.04, yf - yb - .05, .036), 'Polymer', .005, seg=3)  # lower
    ejection((yb + yf) / 2 + .01, zb + .01, .05, .018, .021)
    bx((.024, yb + .03, zb + .015), (.008, .014, .014), 'Steel', .002)                 # charging handle
    bx((0, (yf + hg_end) / 2, zb), (.046, hg_end - yf, .05), 'Polymer', .007, seg=3)   # handguard
    vents(yf + .02, hg_end - .02, zb, .0235, 6, .022, .012)
    vents(yf + .02, hg_end - .02, zb, .0235, 6, .022, .012, -1)
    if accent: bx((.0236, (yf + hg_end) / 2, zb - .02), (.002, (hg_end - yf) * .8, .006), 'Accent', 0)

@gun('rifle', 2.4)
def _():
    zb = .064
    ar_body(zb, -.1, .14, .48)
    rail(-.1, .46, zb + .03)
    cyl(.48, .7, .009, zb, 0, 'Metal', 14)
    bx((0, .62, zb + .03), (.012, .02, .04), 'Metal', .002)                 # front sight post
    brake(.7, zb, .012, .075)
    holo(.02, zb + .038)
    pgrip(-.03, zb - .045, .11, 18)
    guard(.05, zb - .045, .07)
    mag(.06, zb - .048, .15, .026, .052, .32, 4)
    stock_ar(-.345, -.1, zb - .005)

@gun('burst', 2.95)
def _():
    zb = .06
    # bullpup-ish burst rifle with integrated carry handle optic
    bx((0, .08, zb + .005), (.046, .38, .07), 'Polymer', .01, seg=3)
    bx((0, .1, zb + .045), (.03, .2, .012), 'Metal', .003)
    for sx in (-1, 1): bx((sx * .012, .03, zb + .065), (.006, .02, .03), 'Metal', .002)
    for sx in (-1, 1): bx((sx * .012, .17, zb + .065), (.006, .02, .03), 'Metal', .002)
    bx((0, .1, zb + .082), (.03, .17, .012), 'Metal', .003)
    cyl(.18, .19, .012, zb + .07, 0, 'Lens', 16, 0); cyl(.02, .025, .01, zb + .07, 0, 'Lens', 16, 0)
    ejection(-.08, zb, .04, .018, .023)
    vents(.15, .26, zb - .01, .0235, 5, .02, .01); vents(.15, .26, zb - .01, .0235, 5, .02, .01, -1)
    cyl(.27, .44, .01, zb, 0, 'Metal', 14); brake(.44, zb, .012, .045)
    pgrip(.04, zb - .03, .1, 14)
    guard(.11, zb - .03, .07)
    mag(-.07, zb - .03, .13, .026, .05, .2, 2)
    bx((0, -.2, zb - .01), (.04, .07, .09), 'Grip', .008, seg=3)
    bx((.0236, .06, zb - .02), (.002, .28, .008), 'Accent', 0)

@gun('silencedar', 3.5)
def _():
    zb = .064
    ar_body(zb, -.09, .13, .46)
    rail(-.09, .44, zb + .03)
    cyl(.46, .5, .009, zb, 0, 'Metal', 14)
    suppressor(.5, zb, .019, .38)
    reddot(.03, zb + .038)
    pgrip(-.02, zb - .045, .11, 18)
    guard(.05, zb - .045, .07)
    mag(.06, zb - .048, .14, .026, .05, .25, 4)
    stock_ar(-.33, -.09, zb - .005, .07, .032)

@gun('heavyar', 4.05)
def _():
    zb = .07
    ar_body(zb, -.1, .16, .52, upper='Metal')
    bx((0, .34, zb + .02), (.05, .34, .03), 'Polymer', .006)
    rail(-.1, .5, zb + .034)
    cyl(.52, .7, .012, zb, 0, 'Metal', 16)
    brake(.7, zb, .016, .1)
    scope(-.06, .16, zb + .075, .015, .02)
    pgrip(-.03, zb - .05, .11, 18)
    guard(.05, zb - .05, .07)
    mag(.07, zb - .05, .13, .03, .062, .1, 3)
    stock_ar(-.35, -.1, zb - .01, .085, .038)
    foregrip(.42, zb - .026, .07)

@gun('dmr', 4.6)
def _():
    zb = .064
    ar_body(zb, -.08, .14, .52)
    rail(-.08, .5, zb + .03)
    cyl(.52, .84, .0095, zb, 0, 'Metal', 14)
    brake(.84, zb, .012, .07)
    scope(-.07, .25, zb + .085, .017, .026)
    pgrip(-.02, zb - .045, .11, 18)
    guard(.05, zb - .045, .07)
    mag(.07, zb - .048, .09, .026, .05, .05, 2)
    stock_ar(-.37, -.08, zb - .01, .08, .034)
    bipod(.5, zb)

@gun('lmg', 5.2)
def _():
    zb = .07
    bx((0, .04, zb + .008), (.06, .32, .07), 'Metal', .007, seg=3)
    bx((0, .06, zb + .046), (.05, .18, .012), 'Polymer', .004)              # feed cover
    bx((0, .3, zb), (.05, .22, .056), 'Polymer', .008, seg=3)
    vents(.21, .39, zb, .0255, 8, .03, .01); vents(.21, .39, zb, .0255, 8, .03, .01, -1)
    cyl(.41, .82, .013, zb, 0, 'Metal', 16)
    for i in range(10): ring(.43 + i * .03, .0145, .006, zb, 'Metal')    # cooling fins
    brake(.82, zb, .016, .075)
    bx((0, .5, zb + .03), (.04, .03, .03), 'Polymer', .004)                 # carry handle
    cyl(.47, .53, .008, zb + .05, 0, 'Polymer', 10)
    cyl(-.06, .06, .055, zb - .06, .055, 'Metal', 24, .004, axis='X')       # drum mag (side)
    cyl(-.06, .06, .056, zb - .06, .057, 'Accent', 24, 0, axis='X') if False else ring(0, 0, 0)[:0] if False else None
    bx((.055, .0, zb - .06), (.004, .07, .07), 'Accent', .002)
    rail(-.1, .18, zb + .052); reddot(.0, zb + .06)
    pgrip(-.08, zb - .03, .11, 18)
    guard(-.02, zb - .03, .07)
    bipod(.55, zb)
    stock_ar(-.35, -.12, zb - .01, .085, .04)

@gun('minigun', 6.0)
def _():
    zb = .06
    bx((0, .0, zb), (.13, .2, .13), 'Metal', .012, seg=3)                   # motor housing
    for i in range(5): bx((0, -.08 + i * .04, zb + .067), (.1, .012, .006), 'Dark', 0)
    bx((.08, -.03, zb - .02), (.05, .16, .07), 'Polymer', .01, seg=3)       # battery
    bx((.106, -.03, zb - .02), (.002, .1, .03), 'Accent', 0)
    cyl(.1, .2, .05, zb, 0, 'Metal', 24)                                    # front collar
    ring(.2, .055, .015, zb, 'Steel', 24)
    cyl(-.1, .02, .016, zb + .11, 0, 'Polymer', 12)                         # top handle
    for sy in (-.09, .01): bx((0, sy, zb + .085), (.016, .012, .05), 'Metal', .003)
    pgrip(-.05, zb - .065, .1, 10)
    guard(.0, zb - .065, .06)
    bx((-.06, .0, zb - .02), (.012, .1, .1), 'Accent', .003)                # ammo feed
    # barrels: separate child spinning around its own Y axis at the bore
    body = list(PARTS); PARTS.clear()
    for i in range(6):
        a = i / 6 * 6.283
        cyl(-.29, .31, .0105, math.sin(a) * .033, math.cos(a) * .033, 'Metal', 12)
        bore(.31, .006, math.sin(a) * .033) if False else cyl(.308, .312, .006, math.sin(a) * .033, math.cos(a) * .033, 'Dark', 10, 0)
    for y in (-.2, .05, .27): cyl(y - .008, y + .008, .05, 0, 0, 'Steel', 24)
    cyl(-.29, .31, .009, 0, 0, 'Metal', 12)
    bpy.ops.object.select_all(action='DESELECT')
    for o in PARTS: o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]; bpy.ops.object.join()
    b = bpy.context.object; b.name = 'minigun_barrels'; b.data.name = 'minigun_barrels'
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    b.location = (0, .5, zb)
    PARTS.clear(); PARTS.extend(body)
    _.kids = (b,)

# ---------------- shotguns ----------------
@gun('shotgun', 6.6)
def _():
    zb = .07
    bx((0, .05, zb - .005), (.04, .17, .056), 'Metal', .006, seg=3)         # receiver
    ejection(.06, zb, .06, .02, .02)
    cyl(.13, .74, .012, zb + .014, 0, 'Metal', 18)                          # barrel
    cyl(.13, .66, .011, zb - .014, 0, 'Metal', 16)                          # mag tube
    bx((0, .42, zb - .014), (.034, .16, .034), 'Wood', .008, seg=3)         # pump
    for i in range(7): bx((0, .35 + i * .022, zb - .031), (.035, .008, .004), 'Dark', 0)
    cyl(.66, .67, .012, zb - .014, 0, 'Steel', 16)
    bore(.74, .008, zb + .014)
    bx((0, .73, zb + .03), (.005, .006, .008), 'Accent', .001)
    bx((.0205, .05, zb - .005), (.002, .1, .01), 'Accent', 0)
    stock_wood(-.406, -.03, zb + .02, .05, .1)
    guard(.04, zb - .032, .07)

@gun('tacshotgun', 7.2)
def _():
    zb = .075
    bx((0, .06, zb - .005), (.044, .2, .062), 'Polymer', .008, seg=3)
    bx((0, .06, zb + .028), (.03, .16, .01), 'Metal', .003)
    ejection(.07, zb + .005, .06, .02, .022)
    cyl(.16, .57, .013, zb + .012, 0, 'Metal', 18)
    cyl(.16, .5, .012, zb - .018, 0, 'Polymer', 16)
    bx((0, .36, zb - .015), (.04, .14, .04), 'Polymer', .008, seg=3)
    vents(.31, .41, zb - .015, .0205, 4, .025, .012); vents(.31, .41, zb - .015, .0205, 4, .025, .012, -1)
    brake(.57, zb + .012, .016, .035)
    rail(-.02, .14, zb + .033); reddot(.04, zb + .041)
    mag(.09, zb - .036, .08, .03, .05, 0, 6)
    pgrip(-.02, zb - .035, .1, 16)
    guard(.04, zb - .035, .06)
    stock_skel(-.33, -.06, zb - .005)
    bx((.0225, .36, zb - .015), (.002, .1, .006), 'Accent', 0)

@gun('doublebarrel', 7.8)
def _():
    zb = .07
    bx((0, .02, zb - .01), (.05, .1, .05), 'Steel', .006, seg=3)            # action
    for sx in (-1, 1):
        cyl(.07, .65, .0135, zb, sx * .0135, 'Metal', 20); bore(.65, .009, zb) if False else cyl(.648, .652, .009, zb, sx * .0135, 'Dark', 14, 0)
    bx((0, .36, zb + .014), (.012, .58, .006), 'Metal', .002)               # rib
    bx((0, .22, zb - .018), (.044, .22, .03), 'Wood', .008, seg=3)          # forend
    for sx in (-1, 1): bx((sx * .012, -.025, zb + .024), (.008, .02, .016), 'Steel', .002, rot=(-25, 0, 0))  # hammers
    bx((0, .64, zb + .02), (.004, .006, .006), 'Accent', .001)
    bx((.0255, .02, zb - .01), (.002, .06, .02), 'Accent', 0)
    stock_wood(-.364, -.03, zb + .01, .055, .1, .04)
    guard(.03, zb - .035, .06)

# ---------------- snipers ----------------
@gun('hunting', 8.4)
def _():
    zb = .07
    bx((0, .04, zb), (.032, .2, .036), 'Metal', .005, seg=3)                # receiver
    cyl(.14, .88, .0105, zb, 0, 'Metal', 16, r2=.0085)
    bx((0, .25, zb - .02), (.04, .32, .036), 'Wood', .008, seg=3)           # forend
    bx((.03, -.01, zb + .005), (.03, .008, .008), 'Steel', .002)            # bolt handle
    cyl(.026, .036, .0075, zb + .005, .046, 'Steel', 12, axis='X') if False else bx((.046, -.01, zb + .005), (.012, .012, .012), 'Steel', .004)
    bore(.88, .006, zb)
    irons(.05, .86, zb)
    bx((0, .86, zb + .03), (.004, .006, .006), 'Accent', .001)
    stock_wood(-.422, -.06, zb + .01, .055, .1)
    guard(.03, zb - .02, .07)
    bx((.0205, .25, zb - .02), (.002, .2, .006), 'Accent', 0)

@gun('sniper', 9.0)
def _():
    zb = .065
    bx((0, .03, zb + .005), (.044, .26, .048), 'Metal', .006, seg=3)
    bx((0, .3, zb - .01), (.048, .3, .046), 'Polymer', .008, seg=3)
    vents(.2, .42, zb - .01, .0245, 6, .02, .01); vents(.2, .42, zb - .01, .0245, 6, .02, .01, -1)
    cyl(.45, .96, .012, zb, 0, 'Metal', 18, r2=.01)
    brake(.96, zb, .016, .075)
    bx((.035, -.06, zb + .01), (.035, .01, .01), 'Steel', .002)
    bx((.055, -.06, zb + .01), (.016, .016, .016), 'Steel', .006)
    rail(-.08, .3, zb + .03)
    scope(-.06, .32, zb + .1, .02, .032)
    mag(.06, zb - .035, .06, .03, .06, 0, 0)
    pgrip(-.04, zb - .03, .11, 14, .032, .046, 'Wood')
    guard(.03, zb - .03, .07)
    stock_ar(-.438, -.1, zb - .005, .09, .04, 'Wood')
    bipod(.42, zb)

# ---------------- explosives ----------------
@gun('rocket', 9.8)
def _():
    zb = .1
    cyl(-.5, .78, .055, zb, 0, 'Polymer', 28)                               # tube
    cyl(.7, .805, .055, zb, 0, 'Metal', 28, r2=.068)                        # front flare
    cyl(-.51, -.42, .066, zb, 0, 'Metal', 28, r2=.055)                      # rear flare
    cyl(.803, .806, .052, zb, 0, 'Dark', 28, 0); cyl(-.513, -.509, .06, zb, 0, 'Dark', 28, 0)
    for y in (-.3, .1, .5): ring(y, .057, .03, zb, 'Accent', 28)
    bx((0, .1, zb + .07), (.03, .14, .03), 'Metal', .004)                   # sight box
    cyl(.17, .175, .011, zb + .07, 0, 'Lens', 14, 0)
    pgrip(.0, zb - .05, .1, 12)
    guard(.07, zb - .05, .06)
    bx((0, .3, zb - .07), (.03, .05, .05), 'Grip', .007)
    bx((-.07, -.1, zb), (.03, .12, .05), 'Metal', .006)                     # side box

@gun('grenadel', 10.6)
def _():
    zb = .07
    bx((0, .0, zb), (.05, .2, .06), 'Metal', .008, seg=3)
    cyl(.04, .14, .062, zb - .01, 0, 'Polymer', 6, .004)                    # revolving drum
    for i in range(6):
        a = i / 6 * 6.283 + .5; cyl(.139, .142, .016, zb - .01 + math.sin(a) * .038, math.cos(a) * .038, 'Accent', 12, 0)
    cyl(.14, .58, .022, zb, 0, 'Metal', 20)
    for i in range(4): ring(.2 + i * .1, .024, .01, zb, 'Polymer')
    bore(.58, .016, zb)
    rail(-.1, .1, zb + .03); reddot(-.02, zb + .038)
    pgrip(-.03, zb - .03, .1, 16)
    guard(.03, zb - .03, .06)
    foregrip(.35, zb - .022, .07)
    stock_skel(-.29, -.1, zb)

@gun('grenadeproj', 11.2)
def _():
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=.055)
    o = bpy.context.object; o.scale = (1, 1.15, 1); bpy.ops.object.transform_apply(scale=True); _fin(o, 'Accent', 0, smooth=True)
    for i in range(5): ring(-.04 + i * .02, .056 * math.sqrt(max(.05, 1 - ((-.04 + i * .02) / .063) ** 2)), .004, 0, 'Dark', 20)
    cyl(-.085, -.055, .022, 0, 0, 'Metal', 16)

@gun('rocketproj', 11.8)
def _():
    cyl(-.16, .2, .045, 0, 0, 'Polymer', 20)
    cyl(.2, .3, .045, 0, 0, 'Accent', 20, r2=.004)
    ring(.19, .047, .012, 0, 'Metal', 20)
    for i in range(4):
        a = i * 90; bx((math.cos(math.radians(a)) * .05, -.15, math.sin(math.radians(a)) * .05), (.004 if i % 2 == 0 else .03, .06, .03 if i % 2 == 0 else .004), 'Metal', .002)
    cyl(-.19, -.16, .03, 0, 0, 'Metal', 16, r2=.04)

print('built', len(BUILT))
tri = 0
for o in BUILT:
    for c in [o] + list(o.children):
        if c.type == 'MESH': tri += sum(len(p.vertices) - 2 for p in c.data.polygons)
print('total tris', tri)
for o in BUILT: o.location.x = 0
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_apply=True, export_yup=True, export_extras=False, export_texcoords=False, export_normals=True)
print('exported', OUT)
