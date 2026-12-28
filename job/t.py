import bpy, os, time
S = bpy.context.scene; S.render.engine = 'BLENDER_WORKBENCH'; S.render.resolution_x, S.render.resolution_y = 540, 960; d = S.display.shading; d.light = 'STUDIO'; d.color_type = 'MATERIAL'; d.show_shadows = True; d.show_cavity = True
o = bpy.data.objects['Cube']; m = bpy.data.materials.new('a'); o.data.materials.clear(); o.data.materials.append(m); s = o.modifiers.new('s', 'SUBSURF'); s.render_levels = 6; print('backend', bpy.context.preferences.system.gpu_backend)
for f in map(int, os.environ['FRAMES'].split(',')):
    t = time.time(); m.diffuse_color = (1, f / 20, 0, 1); o.rotation_euler[2] = f * .1; S.render.filepath = '%s/%04d.png' % (os.environ['OUT'], f); bpy.ops.render.render(write_still=True); print('frame', f, round(time.time() - t, 1), 's', flush=True)
