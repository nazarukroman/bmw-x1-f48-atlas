import bpy
import os
import sys
from pathlib import Path

BASE=Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
for module in ['geometry','body','studio']:
    exec(compile((BASE/(module+'.py')).read_text(),str(BASE/(module+'.py')),'exec'))
draft='--draft' in sys.argv
hull()
if draft:
    collection('Wheel envelopes')
    for axle in AXLES:
        for side,tag in SIDES:
            lathe('Wheel envelope '+tag,[(-.105,.243),(-.1,.318),(-.078,HUB),(.078,HUB),(.1,.318),(.105,.243)],'Y',(axle,side*.782,HUB),rubber)
            lathe('Rim '+tag,[(side*.104,.003),(side*.105,.231)],'Y',(axle,side*.782,HUB),satin)
else:
    for module in ['detail','interior','rig']:
        exec(compile((BASE/(module+'.py')).read_text(),str(BASE/(module+'.py')),'exec'))
setup_studio()
pose('front-quarter')
if draft:
    SCENE.render.resolution_percentage=65
    SCENE.cycles.samples=4
    for view in list(views)[:5]:
        render(view,BASE/'renders'/('draft-'+view+'.png'))
else:
    exec(compile((BASE/'output.py').read_text(),str(BASE/'output.py'),'exec'))
