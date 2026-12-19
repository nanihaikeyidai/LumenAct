import bpy, math, os, sys
from mathutils import Vector

args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
outdir = args[0]
os.makedirs(outdir, exist_ok=True)
scene = bpy.context.scene
mesh = next(o for o in bpy.data.objects if o.type == 'MESH')
blocks = mesh.data.shape_keys.key_blocks
names = [k.name for k in blocks if k.name != 'Basis']

def aim(obj, point):
    obj.rotation_euler = (Vector(point)-obj.location).to_track_quat('-Z','Y').to_euler()

cam_data = bpy.data.cameras.new('PreviewCamera')
cam = bpy.data.objects.new('PreviewCamera', cam_data)
scene.collection.objects.link(cam)
cam.location = (0, -2.7, .795)
aim(cam, (0, -.02, .795))
cam.data.type = 'ORTHO'; cam.data.ortho_scale = .46; cam.data.lens = 60
scene.camera = cam
for name, loc, energy, size in [('Key',(0,-1.5,1.15),750,1.3),('Fill',(-1,-1.2,.8),360,1.5),('Rim',(0,.4,1.0),500,1.1)]:
    ld=bpy.data.lights.new(name,'AREA'); lo=bpy.data.objects.new(name,ld); scene.collection.objects.link(lo)
    lo.location=loc; ld.energy=energy; ld.shape='DISK'; ld.size=size; aim(lo,(0,-.04,.79))
scene.render.engine='BLENDER_EEVEE_NEXT'
scene.render.resolution_x=640; scene.render.resolution_y=640; scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.film_transparent=False
if scene.world is None:
    scene.world = bpy.data.worlds.new('PreviewWorld')
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get('Background') or scene.world.node_tree.nodes.new('ShaderNodeBackground')
bg.inputs['Color'].default_value=(.018,.024,.04,1)
scene.view_settings.view_transform='AgX'
scene.render.image_settings.color_mode='RGBA'
scene.render.filepath=os.path.join(outdir,'frame_')
scene.render.resolution_percentage=100
scene.render.fps=12
for b in blocks: b.value=0

# Render each channel with eased in/out; every segment ends in neutral.
frame=1
for name in names:
    for v in (0.0,.12,.35,.65,.88,1.0,1.0,.88,.65,.35,.12,0.0):
        for b in blocks: b.value=0
        blocks[name].value=v
        scene.frame_set(frame)
        scene.render.filepath=os.path.join(outdir,'frame_%04d.png'%frame)
        bpy.ops.render.render(write_still=True)
        frame+=1
    for b in blocks: b.value=0
    # two neutral frames ease the eye between channels
    for _ in range(2):
        scene.frame_set(frame)
        scene.render.filepath=os.path.join(outdir,'frame_%04d.png'%frame)
        bpy.ops.render.render(write_still=True)
        frame+=1
print('RENDERED', frame-1, 'frames', len(names), 'channels')
