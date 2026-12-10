"""Five consistent, architectural study renders from a single Atlas scene."""
import bpy
import sys,json,math
from pathlib import Path
from mathutils import Vector

def aim(obj,t):
    obj.rotation_euler=(Vector(t)-obj.location).to_track_quat('-Z','Y').to_euler()

def main():
    args=sys.argv[sys.argv.index('--')+1:]
    if len(args)!=2: raise SystemExit('blender -b --python atlas_render.py -- scene.json new_output_dir')
    source,out=map(Path,args); out=out.resolve()
    files=['vista_01.png','vista_02.png','vista_03.png','vista_04.png','encerramento.png']
    out.mkdir(exist_ok=True,parents=True)
    if any((out/n).exists() for n in [*files,'atlas_scene.blend']): raise ValueError('Pasta já contém uma renderização.')
    s=json.loads(source.read_text(encoding='utf-8')); w,d,h=s['volume']; u=max(w,d,h)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.length_unit='METERS'
    def material(name, color, rough=.40, strength=0):
        def linear(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
        col=[linear(int(color[i:i+2],16)/255) for i in [1,3,5]]+[1]
        mat=bpy.data.materials.new(name); mat.diffuse_color=col; mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=col;bs.inputs['Roughness'].default_value=rough
        bs.inputs['Emission Color'].default_value=col;bs.inputs['Emission Strength'].default_value=strength
        return mat
    mats={k:material(k,v,.36,2 if k in ('luz','led') else 0) for k,v in s['materiais'].items()}
    ground=material('Fundo de estúdio','#CBD5DC',.85)
    cgroups={}
    def collection(name):
        if name not in cgroups:
            cgroups[name]=bpy.data.collections.new(name);sc.collection.children.link(cgroups[name])
        return cgroups[name]
    def move(obj,c):
        for src in list(obj.users_collection):src.objects.unlink(obj)
        c.objects.link(obj)
    for a in s['objetos']:
        shape=a['forma']; pos=a['centro']
        if shape=='cylinder':bpy.ops.mesh.primitive_cylinder_add(vertices=48,location=pos)
        else:bpy.ops.mesh.primitive_cube_add(location=pos)
        ob=bpy.context.object;ob.name=a['nome'];ob.dimensions=a['dimensoes']
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        ob.data.materials.append(mats[a['material']]);move(ob,collection(a['colecao']))
        if min(ob.dimensions)>.025:
            bevel=ob.modifiers.new('Acabamento de bordas','BEVEL');bevel.width=min(.012,min(ob.dimensions)*.07);bevel.segments=3
            ob.modifiers.new('Normais ponderadas','WEIGHTED_NORMAL')
    studio=collection('Estúdio — não faz parte do estande')
    bpy.ops.mesh.primitive_plane_add(size=u*26,location=(w/2,d/2,-.02))
    ob=bpy.context.object;ob.name='Fundo de apresentação';ob.data.materials.append(ground);move(ob,studio)
    for name,pos,power,size in [
        ('Luz principal',(w+u*.8,-u*.75,h+u),145,1.2),
        ('Preenchimento',(-u*.8,d*.63,h+u*.65),85,1.35),
        ('Contraluz',(w*.55,d+u*.8,h+u),100,1.0),
        ('Frontal',(w*.4,-u*1.2,h+u*.2),46,1.15)]:
        bpy.ops.object.light_add(type='AREA',location=pos); ob=bpy.context.object;ob.name=name
        ob.data.energy=power*u*u;ob.data.size=u*size;aim(ob,(w/2,d/2,h*.4));move(ob,studio)
    sc.world=bpy.data.worlds.new('Luz ambiente');sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background');bg.inputs['Color'].default_value=(.75,.82,.95,1);bg.inputs['Strength'].default_value=.43
    sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=32;sc.cycles.use_denoising=False;sc.cycles.max_bounces=5
    sc.render.threads_mode='FIXED';sc.render.threads=4
    sc.render.resolution_x=1600;sc.render.resolution_y=900;sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGB'
    sc.view_settings.view_transform='AgX'
    t=(w/2,d/2,h*.40)
    face_angles={'frente':0,'direita':90,'fundo':180,'esquerda':270}
    faces=s['briefing'].get('faces_abertas',['frente','direita'])
    primary='frente' if 'frente' in faces else faces[0]
    angle=face_angles[primary]; delta=1
    for off,n in ((90,1),(-90,-1)):
        if any(face_angles.get(f)==(angle+off)%360 for f in faces):
            delta=n;break
    a2=angle+delta*90
    specs=[
      ('Perspectiva principal',angle+delta*26,.78,1.69,.40,False),
      ('Perspectiva elevada',angle+delta*56,1.49,1.69,.38,False),
      ('Vista da entrada',angle,.36,1.51,.43,False),
      ('Vista lateral',a2,.43,1.56,.42,False),
      ('Detalhe de encerramento',angle+delta*43,.46,1.15,.42,True),
    ]
    corners=[Vector((x,y,z)) for a in s['objetos']
             for x in (a['centro'][0]-a['dimensoes'][0]/2,a['centro'][0]+a['dimensoes'][0]/2)
             for y in (a['centro'][1]-a['dimensoes'][1]/2,a['centro'][1]+a['dimensoes'][1]/2)
             for z in (a['centro'][2]-a['dimensoes'][2]/2,a['centro'][2]+a['dimensoes'][2]/2)]
    if not corners: raise ValueError('Cena sem elementos para renderizar.')
    cameras=[]
    for name,deg,z,scale,tz,detail in specs:
        r=math.radians(deg)
        target=(w/2,d/2,h*tz)
        if detail:
            preferred=('balcao','expositor','mesas','jardim')
            dt=next((o for n in preferred for o in s['objetos'] if o['colecao'].lower()==n),None)
            if dt: target=tuple(dt['centro'])
        loc=(target[0]+math.sin(r)*2.6*u,target[1]-math.cos(r)*2.6*u,target[2]+z*u)
        bpy.ops.object.camera_add(location=loc);ca=bpy.context.object;ca.name=name;move(ca,studio);aim(ca,target)
        ca.data.type='ORTHO'
        if detail:
            ca.data.ortho_scale=u*scale
        else:
            rot=ca.rotation_euler.to_quaternion(); inv=rot.inverted()
            projected=[inv@(p-ca.location) for p in corners]
            x0,x1=min(p.x for p in projected),max(p.x for p in projected)
            y0,y1=min(p.y for p in projected),max(p.y for p in projected)
            ca.location+=rot@Vector(((x0+x1)/2,(y0+y1)/2,0))
            ca.data.ortho_scale=1.17*max(x1-x0,(y1-y0)*1600/900)
        ca.data.clip_end=max(3000,u*30);cameras.append(ca)
    sc.camera=cameras[0];sc.render.filepath=str(out/files[0])
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'atlas_scene.blend'))
    bpy.ops.object.select_all(action='DESELECT')
    for obj in sc.objects:
        if obj.type=='MESH' and studio not in obj.users_collection: obj.select_set(True)
    try:
        bpy.ops.export_scene.gltf(filepath=str(out/'atlas_scene.glb'), export_format='GLB', use_selection=True)
    except (AttributeError, RuntimeError) as exc:
        print('Exportação GLB indisponível:', exc, file=sys.stderr)
    for ca,f in zip(cameras,files):
        sc.camera=ca;sc.render.filepath=str(out/f)
        bpy.ops.render.render(write_still=True)
        if not (out/f).is_file():raise RuntimeError('Render não gravado: '+f)

if __name__=='__main__': main()
