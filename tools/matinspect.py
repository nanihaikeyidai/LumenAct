import bpy
for m in bpy.data.materials:
 print(m.name, m.use_nodes)
 if m.node_tree:
  print([(n.type, getattr(n,'image',None).name if getattr(n,'image',None) else '') for n in m.node_tree.nodes])
