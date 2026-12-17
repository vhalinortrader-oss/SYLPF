# Blender scene generator - tropical elf beach reference
# Open the user's Untitled.blend in Blender, then run this script from
# the Scripting workspace (Text > Open > this file > Run Script).
# It replaces the basic scene with a more detailed composition inspired by
# the supplied tropical-elf beach reference and saves a separate .blend.

import bpy, math, os
from mathutils import Vector

# ---------- reset ----------
for _obj in list(bpy.data.objects):
    bpy.data.objects.remove(_obj, do_unlink=True)

def mat(name, color, rough=0.55, metallic=0.0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*color,1)
    bs.inputs["Roughness"].default_value=rough
    bs.inputs["Metallic"].default_value=metallic
    return m

skin=mat("Warm bronze skin",(0.48,0.22,0.13),.42)
skin_hi=mat("Skin highlights",(0.63,0.33,0.22),.4)
hair=mat("Deep midnight blue hair",(0.012,0.035,0.16),.3)
hair_hi=mat("Electric blue strands",(0.025,0.22,0.58),.28,.12)
hair_light=mat("Cyan hair glints",(0.12,0.48,0.78),.3)
flower1=mat("Bikini - tropical blue",(0.015,0.09,0.48),.38)
flower2=mat("Flower - coral",(1.0,.16,.10),.45)
flower3=mat("Flower - golden",(1.0,.68,.04),.42)
leaf=mat("Palm leaves",(0.06,.25,.09),.72)
leaf2=mat("Bright tropical foliage",(.18,.39,.10),.75)
sand=mat("Warm ivory sand",(.82,.69,.48),.9)
rock=mat("Island limestone",(.19,.24,.25),.9)
rockgreen=mat("Island vegetation",(.07,.20,.09),.95)
sea=mat("Lagoon turquoise",(.015,.34,.48),.24,.05)
sky=mat("Sky blue",(.22,.52,.85),.8)
white=mat("Cloud white",(.92,.95,1),.9)
black=mat("Dark lashes and brows",(.025,.012,.018),.5)

def uv(name, loc, scale, material, seg=24, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; o.data.materials.append(material)
    bpy.ops.object.shade_smooth(); return o

def cyl(name, a, b, radius, material, vertices=16, r2=None):
    mid=(Vector(a)+Vector(b))/2; d=Vector(b)-Vector(a)
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius, radius2=(radius if r2 is None else r2),
                                    depth=d.length, location=mid)
    o=bpy.context.object; o.name=name; o.data.materials.append(material); o.rotation_mode='QUATERNION'
    o.rotation_quaternion=d.to_track_quat('Z','Y'); bpy.ops.object.shade_smooth(); return o

def curve_tube(name, points, radius, material, resolution=12):
    cu=bpy.data.curves.new(name,'CURVE'); cu.dimensions='3D'; cu.resolution_u=16; cu.bevel_depth=radius; cu.bevel_resolution=3
    sp=cu.splines.new('BEZIER'); sp.bezier_points.add(len(points)-1)
    for p,co in zip(sp.bezier_points,points):
        p.co=co; p.handle_left_type='AUTO'; p.handle_right_type='AUTO'
    ob=bpy.data.objects.new(name,cu); bpy.context.collection.objects.link(ob); ob.data.materials.append(material); return ob

def palm(x,y,z=0, size=1):
    top=(x,y,z+4.4*size)
    cyl("Palm trunk",(x,y,z),(x+.22*size,y,z+4.4*size),.24*size,mat("Palm bark",(.24,.12,.045),.9),12,.13*size)
    for i in range(9):
        ang=2*math.pi*i/9
        end=(x+math.cos(ang)*2.4*size,y+math.sin(ang)*2.4*size,z+4.0*size+math.sin(ang*2)*.4*size)
        curve_tube("Arching palm frond",[top,(x+math.cos(ang)*1.0*size,y+math.sin(ang)*1.0*size,z+4.9*size),end],.035*size,leaf)
        for j in range(1,9):
            t=j/10
            px=x+math.cos(ang)*2.4*size*t; py=y+math.sin(ang)*2.4*size*t
            pz=z+4.0*size+math.sin(ang*2)*.4*size*t
            for side in (-1,1):
                ex=px+math.cos(ang+side*.72)*.42*size
                ey=py+math.sin(ang+side*.72)*.42*size
                ez=pz-.16*size
                curve_tube("Palm leaflet",[(px,py,pz),(ex,ey,ez)],.018*size,leaf2)

# ---------- environment ----------
# beach
bpy.ops.mesh.primitive_plane_add(size=200, location=(0,-25,-.15))
ground=bpy.context.object; ground.name="Sandy beach"; ground.scale=(1,.30,1); ground.data.materials.append(sand)
# water sheet beyond shoreline
bpy.ops.mesh.primitive_plane_add(size=200, location=(0,50,-.08))
water=bpy.context.object; water.name="Clear turquoise sea"; water.scale=(1,.45,1); water.data.materials.append(sea)
# shallow lagoon band
uv("Foam edge",(0,5,-.04),(13,.20,.035),white,32,12)
# distant island mound
uv("Island base",(7,20,2.2),(3.4,2.2,4.8),rock,32,20)
for i in range(28):
    x=7+math.sin(i*2.4)*2.5; y=20+math.cos(i*1.7)*1.5; z=4.4+(i%5)*.55
    uv("Island green canopy",(x,y,z),(1.0,.85,1.25),rockgreen,16,12)
# rocky shore scatter
for i in range(16):
    x=-6+(i%6)*2.1; y=2+(i//6)*1.3
    uv("Beach rock",(x,y,.05),(.45+(i%3)*.18,.35,.28),rock,16,10)
# palms left
palm(-7,-1,0,1.25); palm(-5,3,0,.8); palm(-8,6,0,.65)

# cloud puffs
for x,y,z,s in [(-5,20,12,1.1),(0,23,13,1.3),(4,25,12,.9),(10,26,13,1.0)]:
    for dx,dy,dz,ss in [(0,0,0,1),(.7,0,.2,.75),(-.6,.1,.1,.7)]:
        uv("Soft cloud",(x+dx*s,y+dy*s,z+dz*s),(s*ss,s*.55*ss,s*.42*ss),white,20,12)

# ---------- characters ----------
def character(cx, cy, back=False, scale=1):
    # character centered around x, on beach, standing upright
    def P(x,y,z): return (cx+x*scale,cy+y*scale,z*scale)
    # legs and feet
    for side in (-1,1):
        hipx=side*.34
        uv("Thigh",P(hipx,0,2.45),(.34*scale,.38*scale,.82*scale),skin)
        cyl("Lower leg",P(hipx,0,1.85),P(hipx+side*.04,.02,.38),.19*scale,skin,20,.12*scale)
        uv("Foot",P(hipx+side*.06,.25,.18),(.18*scale,.42*scale,.13*scale),skin)
    # torso, waist, shoulders
    uv("Pelvis",P(0,0,3.0),(.60*scale,.34*scale,.48*scale),skin)
    uv("Waist",P(0,0,3.65),(.40*scale,.29*scale,.55*scale),skin)
    uv("Ribcage",P(0,0,4.25),(.62*scale,.34*scale,.55*scale),skin)
    uv("Neck",P(0,0,4.88),(.17*scale,.17*scale,.30*scale),skin)
    # arms
    for side in (-1,1):
        shoulder=P(side*.58,0,4.55); elbow=P(side*.76,.02,3.85); wrist=P(side*.72,.06,3.15)
        uv("Shoulder",shoulder,(.22*scale,.22*scale,.24*scale),skin)
        cyl("Upper arm",shoulder,elbow,.16*scale,skin,16,.13*scale)
        uv("Elbow",elbow,(.14*scale,.14*scale,.14*scale),skin)
        cyl("Forearm",elbow,wrist,.13*scale,skin,16,.085*scale)
        uv("Hand",P(side*.72,.10,3.0),(.12*scale,.10*scale,.22*scale),skin)
    # head and ears
    uv("Elf head",P(0,0,5.35),(.43*scale,.36*scale,.58*scale),skin_hi,32,24)
    for side in (-1,1):
        ear=cyl("Pointed elf ear",P(side*.34,0,5.42),P(side*.83,0,5.55),.15*scale,skin_hi,16,.012*scale)
    # face details on front-facing character (front is -Y)
    if not back:
        for side in (-1,1):
            uv("Eye",P(side*.17,-.335,5.43),(.075*scale,.035*scale,.045*scale),black,16,10)
            curve_tube("Eyebrow",[P(side*.27,-.34,5.55),P(side*.16,-.37,5.59),P(side*.06,-.36,5.57)],.018*scale,black)
        uv("Nose",P(0,-.37,5.30),(.055*scale,.07*scale,.10*scale),skin,16,10)
        curve_tube("Smile", [P(-.10,-.345,5.12),P(0,-.37,5.09),P(.10,-.345,5.12)],.012*scale,flower2)
    # long hair cap and flowing locks
    uv("Hair cap",P(0,.02,5.70),(.49*scale,.40*scale,.34*scale),hair,24,16)
    for side in (-1,1):
        for j in range(5):
            xx=side*(.25+j*.035)
            curve_tube("Long blue hair lock",[P(xx,.16,5.72),P(side*(.46+j*.025),.12,5.25),P(side*(.43+j*.02),.18,4.55),P(side*(.30+j*.03),.16,3.95)],.045*scale,hair if j%2 else hair_hi)
    for j in range(7):
        xx=-.36+j*.12
        curve_tube("Blue hair highlight",[P(xx,-.28,5.82),P(xx*.9,-.33,5.52),P(xx*.8,-.25,5.25)],.018*scale,hair_light)
    # bikini top triangles
    for side in (-1,1):
        uv("Floral bikini cup",P(side*.27,-.34,4.20),(.27*scale,.11*scale,.23*scale),flower1)
        # flower motif
        for k in range(5):
            a=2*math.pi*k/5
            uv("Bikini flower petal",P(side*.27+math.cos(a)*.10,-.455,4.20+math.sin(a)*.09),(.065*scale,.025*scale,.065*scale),flower2,12,8)
        uv("Flower center",P(side*.27,-.48,4.20),(.04*scale,.02*scale,.04*scale),flower3,12,8)
    curve_tube("Bikini neck tie",[P(-.27,-.32,4.32),P(0,-.37,4.95),P(.27,-.32,4.32)],.018*scale,flower2)
    # bikini bottom
    uv("Floral bikini bottom",P(0,-.30,3.03),(.48*scale,.12*scale,.22*scale),flower1)
    for side in (-1,1):
        for k in range(3):
            uv("Bottom flower",(cx+side*.20*scale,cy-.425*scale,(3.02+k*.07)*scale),(.045*scale,.02*scale,.045*scale),flower3,12,8)
        curve_tube("Bikini side tie",[P(side*.43,-.25,3.14),P(side*.60,-.28,3.30),P(side*.48,-.26,3.42)],.018*scale,flower2)
    return

# Left/front figure and right/back figure; staged like reference
character(-1.15,0.0,False,1.0)
character(1.15,.20,True,1.0)

# ---------- lighting / camera ----------
world=bpy.context.scene.world
world.color=(.22,.22,.22)
world.use_nodes=True
world.node_tree.nodes["Background"].inputs[0].default_value=(.22,.38,.62,1)
world.node_tree.nodes["Background"].inputs[1].default_value=.65

bpy.ops.object.light_add(type='AREA', location=(-5,-8,11))
key=bpy.context.object; key.name="Large soft tropical sun"; key.data.energy=1600; key.data.shape='DISK'; key.data.size=8
key.rotation_euler=(math.radians(25),0,math.radians(-25))
bpy.ops.object.light_add(type='AREA', location=(5,2,8))
fill=bpy.context.object; fill.name="Ocean fill"; fill.data.energy=900; fill.data.size=7
fill.rotation_euler=(math.radians(20),0,math.radians(150))

bpy.ops.object.camera_add(location=(0,-13,6.7))
cam=bpy.context.object; cam.name="Portrait composition camera"
target=Vector((0,2.0,3.3)); cam.rotation_euler=(target-Vector(cam.location)).to_track_quat('-Z','Y').to_euler()
cam.data.lens=35; bpy.context.scene.camera=cam

scene=bpy.context.scene
scene.render.engine='BLENDER_EEVEE'
if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
    scene.eevee.taa_render_samples=64
scene.render.resolution_x=1024; scene.render.resolution_y=1400; scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.film_transparent=False
scene.view_settings.view_transform='AgX'
scene.render.filepath="//tropical_elf_beach.png"
# Select camera for convenient opening
bpy.ops.object.select_all(action='DESELECT')
cam.select_set(True); bpy.context.view_layer.objects.active=cam

# Pack any externally loaded image if user later adds one.
# Save blend next to this script.
out=os.path.join(os.path.dirname(os.path.abspath(__file__)), "Untitled_semelhante_foto.blend")
bpy.ops.wm.save_as_mainfile(filepath=out)
print("Saved:", out)
