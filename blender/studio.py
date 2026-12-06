def setup_studio():
    collection('Studio')
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=1
    scene.render.engine='CYCLES'
    scene.cycles.samples=12
    scene.cycles.use_denoising=True
    scene.cycles.transparent_max_bounces=4
    scene.render.resolution_x=896
    scene.render.resolution_y=560
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.world=bpy.data.worlds.new('Softbox reflections')
    scene.world.use_nodes=True
    nodes=scene.world.node_tree.nodes
    env=nodes.new('ShaderNodeTexEnvironment')
    image=bpy.data.images.load(str(Path(bpy.utils.system_resource('DATAFILES'))/'studiolights/world/studio.exr'))
    image.pack()
    env.image=image
    bg=nodes.get('Background')
    scene.world.node_tree.links.new(env.outputs['Color'],bg.inputs[0])
    bg.inputs[1].default_value=.46
    backdrop=nodes.new('ShaderNodeBackground')
    backdrop.inputs[0].default_value=(.46,.47,.49,1)
    mix=nodes.new('ShaderNodeMixShader')
    path=nodes.new('ShaderNodeLightPath')
    scene.world.node_tree.links.new(path.outputs['Is Camera Ray'],mix.inputs[0])
    scene.world.node_tree.links.new(bg.outputs[0],mix.inputs[1])
    scene.world.node_tree.links.new(backdrop.outputs[0],mix.inputs[2])
    scene.world.node_tree.links.new(mix.outputs[0],nodes.get('World Output').inputs[0])
    box('Cyclorama',(0,0,-.061),(200,200,.12),material('Studio floor',(.36,.375,.40),0,.6),0)
    backdrop_profile=[(0,10)]+[(2-2*cos(a),10+2*sin(a)) for a in seq(.02,pi/2,30)]+[(8,12),(15,12)]
    lathe('Cyclorama cove',backdrop_profile,'Z',(0,0,0),bpy.data.materials['Studio floor'],120)
    for name,pos,size,power in [('Overhead',(-2,-3,5),4,520),('Side strip',(1,3,3.5),3.5,430),('Rim',(4,-2,2.8),2,290)]:
        data=bpy.data.lights.new(name,'AREA'); data.energy=power; data.shape='RECTANGLE'; data.size=size;data.size_y=size*.65
        o=bpy.data.objects.new(name,data);link(o,name);o.location=pos;o.rotation_euler=(-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    cam=link(bpy.data.objects.new('Inspection camera',bpy.data.cameras.new('Inspection lens')),'Inspection camera')
    scene.camera=cam
    return cam

views={
    'front':((-7.1,-1.48,1.26),(0,0,.78),66),
    'rear':((7.1,1.44,1.31),(.15,0,.77),66),
    'profile':((-.35,-8.7,1.53),(0,0,.78),60),
    'front-quarter':((-6.30,-5.0,1.32),(-.04,0,.78),60),
    'rear-quarter':((5.68,5.96,1.40),(.04,0,.78),58),
    'corner':((-3.25,-3.22,1.24),(-1.48,-.72,.56),66),
    'cockpit':((.64,-.18,1.31),(-.58,-.08,.92),24),
    'cargo':((3.06,-.20,1.38),(1.28,0,.69),30),
    'engine':((-2.94,-.36,2.05),(-1.45,0,.73),42),
    'underfloor':((2.4,-1.5,-3.35),(.15,0,.30),38),
    'wheel':((-1.44,-2.77,.52),(-1.355,-.80,.340),63),
    'lamp':((-2.86,-1.36,.956),(-2.074,-.69,.772),73),
    'tail':((2.87,1.39,1.03),(2.028,.68,.86),67),
    'exhaust':((3.38,1.82,1.07),(1.63,.10,.28),50)
}

def pose(name):
    loc,target,mm=views[name]
    cam=bpy.context.scene.camera
    cam.location=loc
    cam.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=mm

def render(name,path,groups=None):
    for c in bpy.data.collections:
        c.hide_render=groups is not None and c.name!='Studio' and c.name not in groups
    floor=bpy.data.objects['Cyclorama']
    floor.hide_render=name=='underfloor'
    pose(name)
    SCENE.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    floor.hide_render=False
    for c in bpy.data.collections: c.hide_render=False
