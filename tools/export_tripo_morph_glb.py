import bpy, os
src=bpy.data.filepath
out=os.path.join(os.path.dirname(src),'lumen-tripo-morph-batch.glb')
obj=next(o for o in bpy.data.objects if o.type=='MESH')
expected=['eyebrow_up_L','eyebrow_up_R','eye_close','mouth_smile_1','mouth_a','mouth_i','mouth_u','mouth_e','mouth_o','vrc.v_sil','vrc.v_aa','vrc.v_ou','vrc.v_ih','vrc.v_e','vrc.v_th','vrc.v_nn','vrc.v_dd','vrc.v_kk','vrc.v_ff','vrc.v_ch','vrc.v_rr','vrc.v_ss','eye_wink_1_L','eye_wink_1_R','sp_cheek','sp_tear_default','sp_tear_cool','eye_star','eye_heart']
missing=[n for n in expected if obj.data.shape_keys.key_blocks.get(n) is None]
if missing: raise RuntimeError('Missing shape keys: '+str(missing))
for kb in obj.data.shape_keys.key_blocks: kb.value=0
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_morph=True, export_morph_normal=False, export_morph_animation=False)
print('EXPORTED',out,'KEY_COUNT',len(obj.data.shape_keys.key_blocks)-1,'BYTES',os.path.getsize(out))
