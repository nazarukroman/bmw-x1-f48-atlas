import numpy as np

def fabric_texture(mat,name,base,factor,scale):
    rng=np.random.default_rng(4219)
    n=256
    noise=rng.normal(0,1,(n,n))
    y,x=np.mgrid[0:n,0:n]
    grain=noise*.36+np.roll(noise,1,axis=0)*.20+np.roll(noise,1,axis=1)*.22
    grain+=.18*np.sin(x*.76+np.sin(y*.08)*3)+.18*np.sin(y*.65+np.cos(x*.12)*3)
    rgb=np.maximum(.001,np.array(base)[None,None,:]*(1+factor*grain[:,:,None]))
    pixels=np.ones((n,n,4),dtype=np.float32)
    pixels[:,:,:3]=rgb
    image=bpy.data.images.new(name,width=n,height=n,alpha=False,float_buffer=False)
    image.pixels.foreach_set(pixels.ravel())
    image.filepath_raw=str(BASE/'textures'/(name+'.png'))
    image.file_format='PNG'
    image.save()
    image.pack()
    image.filepath='//textures/'+name+'.png'
    nodes=mat.node_tree.nodes
    node=nodes.new('ShaderNodeTexImage');node.image=image
    mat.node_tree.links.new(node.outputs['Color'],nodes.get('Principled BSDF').inputs['Base Color'])
    for o in bpy.data.objects:
        if o.type!='MESH' or mat.name not in o.data.materials: continue
        uv=o.data.uv_layers.active or o.data.uv_layers.new(name='UVMap')
        for face in o.data.polygons:
            axes=sorted(range(3),key=lambda a:abs(face.normal[a]))[:2]
            axes.sort()
            for i in face.loop_indices:
                p=o.data.vertices[o.data.loops[i].vertex_index].co
                uv.data[i].uv=(p[axes[0]]*scale,p[axes[1]]*scale)
fabric_texture(leather,'leather-grain',(.178,.176,.185),.21,6)
fabric_texture(rubber,'rubber-grain',(.133,.137,.143),.15,7)
fabric_texture(carpet,'cargo-pile',(.184,.185,.194),.34,6)
for mat in [glass,lens]:
    mat.surface_render_method='BLENDED'
pose('front-quarter')
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_distance=6.0
            space.region_3d.view_location=(0,0,.78)
            space.region_3d.view_rotation=SCENE.camera.rotation_euler.to_quaternion()
            space.overlay.show_overlays=False
            space.shading.color_type='MATERIAL'
bpy.ops.object.select_all(action='DESELECT')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(BASE/'BMW-X1-F48-LCI.blend'),compress=True)
if '--renders-only' not in sys.argv:
    bpy.ops.wm.open_mainfile(filepath=str(BASE/'BMW-X1-F48-LCI.blend'))
    SCENE=bpy.context.scene
    exec(compile((BASE/'export_modes.py').read_text(),str(BASE/'export_modes.py'),'exec'))
for view in list(views)[:5]:
    render(view,BASE/'renders'/(view+'.png'))
for view,groups in [('corner',['Front corner L']),('cockpit',['Cabin']),('engine',['Engine bay']),('cargo',['Cargo','Cabin']),('exhaust',['Exhaust']),('underfloor',['Underfloor','Exhaust'])]:
    render(view,BASE/'renders'/(view+'.png'),groups)
for view in ['wheel','lamp','tail']:
    render(view,BASE/'renders'/(view+'.png'))
render('corner',BASE/'renders'/'corner-installed.png')
bg=SCENE.world.node_tree.nodes.get('Background')
bg.inputs[1].default_value=.25
key=bpy.data.lights['Overhead'];key.size=1.1;key.size_y=.6;key.energy=680;key.color=(1,.84,.68)
bpy.data.lights['Side strip'].energy=180
bpy.data.lights['Rim'].energy=510
render('corner',BASE/'renders'/'corner-raking.png',['Front corner L'])
