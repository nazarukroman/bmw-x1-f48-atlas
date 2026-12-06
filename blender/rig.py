def hinge(name, center, axis, objects):
    if not objects: raise ValueError('No geometry for '+name)
    global GROUP
    GROUP=objects[0].users_collection[0]
    control=pivot(name,center,objects)
    control['axis']=axis
    control['alignment']='Estimated from photographs; neutral pose is calibrated'
    return control

outer=list(bpy.data.collections['Exterior'].objects)
hood=hinge('Bonnet_Hinge',(-.83,0,1.014),'Blender +Y / glTF -Z',[o for o in outer if o.name=='Bonnet'])
for s,tag in SIDES:
    for front_door in [True,False]:
        label='Front' if front_door else 'Rear'
        chosen=[o for o in outer if o.name.startswith((label+' door '+tag,label+' lateral glass '+tag))]
        for o in outer:
            if o.name.startswith(('Handle recess '+tag,'Painted pull '+tag)) and (o.location.x<.5)==front_door:chosen.append(o)
            if front_door and o.name.startswith(('Mirror pedestal '+tag,'Mirror housing '+tag,'Mirror glazing '+tag,'Mirror repeater '+tag)):chosen.append(o)
        hinge('Door_'+label+tag,(-.787 if front_door else .304,s*.839,.801),'Blender Z / glTF Y',chosen)
tail_items=[o for o in outer if o.name.startswith(('Tailgate glass','Tailgate skin','Tail spoiler','Rear wiper','Hatch number plate','Hatch badge'))]
hinge('Tailgate_Hinge',(1.71,0,1.508),'Blender -Y / glTF +Z',tail_items)
cabin_objects=list(bpy.data.collections['Cabin'].objects)
steering=[o for o in cabin_objects if o.name.startswith(('Leather steering','Steering spoke','Airbag pad','Steering badge','Steering controls','Switch toggle'))]
control=hinge('Steering_Wheel',(-.231,-.402,.899),'Local X (column incline) / glTF X',steering)
worlds=[(o,o.matrix_world.copy()) for o in steering]
control.rotation_euler.y=-math.atan(.28)
bpy.context.view_layer.update()
for o,matrix in worlds:
    o.matrix_parent_inverse=control.matrix_world.inverted()
    o.matrix_basis=matrix
