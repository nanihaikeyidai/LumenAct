import bpy
p=r'D:\HermesWorkspace\LumenAct-feat-voice-chat-emotion\assets\character\tripo\lumen-tripo-morph-batch.glb'
bpy.ops.import_scene.gltf(filepath=p)
meshes=[o for o in bpy.data.objects if o.type=='MESH']
print('GLB_MESHES',len(meshes))
for o in meshes:
 ks=o.data.shape_keys.key_blocks if o.data.shape_keys else []
 print('GLB_KEYS',len(ks)-1,[k.name for k in ks[1:]])
