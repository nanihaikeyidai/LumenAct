import bpy
obj=next(o for o in bpy.data.objects if o.type=='MESH')
print('OBJS',[(o.name,o.type) for o in bpy.data.objects])
print('MATS',[(m.name, len(m.texture_paint_images)) for m in bpy.data.materials if m])
print('SCENE', bpy.context.scene.render.engine, bpy.context.scene.render.resolution_x,bpy.context.scene.render.resolution_y, 'camera', bpy.context.scene.camera)
