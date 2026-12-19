import bpy
print('GLTF', [(p.identifier,p.default) for p in bpy.ops.export_scene.gltf.get_rna_type().properties if 'morph' in p.identifier or p.identifier in ('filepath','export_format','use_selection')])
print('VRM', [(p.identifier,p.default) for p in bpy.ops.export_scene.vrm.get_rna_type().properties if p.identifier in ('filepath','export_invisibles','export_only_selections')])
