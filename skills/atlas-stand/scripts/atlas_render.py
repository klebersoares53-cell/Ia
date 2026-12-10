"""Five consistent, architectural study renders from a single Atlas scene."""
import bpy
import sys,json,math
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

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
    def material(name, color, rough=.40, strength=0, texture=None, metallic=0):
        def linear(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
        col=[linear(int(color[i:i+2],16)/255) for i in [1,3,5]]+[1]
        mat=bpy.data.materials.new(name); mat.diffuse_color=col; mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=col;bs.inputs['Roughness'].default_value=rough
        bs.inputs['Emission Color'].default_value=col;bs.inputs['Emission Strength'].default_value=strength
        bs.inputs['Metallic'].default_value=metallic
        if texture:
            nodes=mat.node_tree.nodes; links=mat.node_tree.links
            uv=nodes.new('ShaderNodeTexCoord'); mapv=nodes.new('ShaderNodeVectorMath');mapv.operation='MULTIPLY'
            mapv.inputs[1].default_value=(2.4,37,26) if texture=='wood' else (9,9,9)
            links.new(uv.outputs['Object'],mapv.inputs[0])
            grain=nodes.new('ShaderNodeTexNoise');grain.inputs['Scale'].default_value=4 if texture=='wood' else 15
            grain.inputs['Detail'].default_value=3; links.new(mapv.outputs[0],grain.inputs['Vector'])
            ramp=nodes.new('ShaderNodeValToRGB')
            gain=(.59,1.27) if texture=='wood' else (.83,1.12)
            for a,k in zip(ramp.color_ramp.elements,gain):
                a.color=tuple(min(1,v*k) for v in col[:3])+(1,)
            links.new(grain.outputs['Fac'],ramp.inputs['Fac']);links.new(ramp.outputs['Color'],bs.inputs['Base Color'])
            bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.23
            bump.inputs['Distance'].default_value=.002 if texture=='wood' else .001
            links.new(grain.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs['Normal'],bs.inputs['Normal'])
        return mat
    mats={k:material(k,v,.32 if k in ('madeira','principal','contraste') else .48,
                       2 if k in ('luz','led') else .15 if k=='tela' else 0,
                       'wood' if k=='madeira' else 'fine' if k in ('principal','secundaria') else None,
                       .31 if k=='contraste' else .02) for k,v in s['materiais'].items()}
    ground=material('Concreto polido do pavilhão','#7D8790',.44,texture='fine')
    hall=material('Fechamento metálico do pavilhão','#323D49',.58,texture='fine',metallic=.20)
    metal=material('Estrutura do pavilhão','#202832',.43,metallic=.33)
    hall_lamp=material('Difusor luminoso do pavilhão','#F2F6FB',.42,strength=4.0)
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
    # Contexto fictício de exposição, separado da geometria do estande e do GLB.
    # As quatro fachadas cenográficas ficam fora da área, e não entram na planta.
    def hall_box(name,center,dim,mat):
        bpy.ops.mesh.primitive_cube_add(location=center);ob=bpy.context.object;ob.name=name
        ob.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        ob.data.materials.append(mat);move(ob,studio)
    margin=max(5.0,1.55*u); H=max(6.3,h+3.2)
    x0,x1=-margin,w+margin;y0,y1=-margin,d+margin
    if u<=24:  # evita cenário desproporcional para pavilhões grandes
        for yy in (y0,y1):
            hall_box('Parede distante do pavilhão',(w/2,yy,H/2),(x1-x0,.18,H),hall)
            for k in range(7):
                xx=x0+(x1-x0)*k/6
                hall_box('Montante distante',(xx,yy-.08,H/2),(.15,.28,H),metal)
        for xx in (x0,x1):
            hall_box('Parede lateral distante',(xx,d/2,H/2),(.18,y1-y0,H),hall)
        for k in (0,1,2,3,4):
            yy=y0+(y1-y0)*(k+.5)/5
            hall_box('Viga superior do pavilhão',(w/2,yy,H),(x1-x0,.20,.24),metal)
            for xx in (x0+.25*(x1-x0),x0+.75*(x1-x0)):
                hall_box('Luminária suspensa',(xx,yy,H-.18),(max(1.5,u*.34),.12,.06),hall_lamp)
        for yy in (y0+.45,y1-.45):
            hall_box('Faixa linear difusa distante',(w/2,yy,H*.75),(x1-x0-.8,.035,.03),hall_lamp)
    for name,pos,power,size in [
        ('Luz principal',(w+u*.8,-u*.75,h+u),110,1.15),
        ('Preenchimento',(-u*.8,d*.63,h+u*.65),62,1.35),
        ('Contraluz',(w*.55,d+u*.8,h+u),115,1.08),
        ('Frontal',(w*.4,-u*1.2,h+u*.2),44,1.15)]:
        bpy.ops.object.light_add(type='AREA',location=pos); ob=bpy.context.object;ob.name=name
        ob.data.energy=power*u*u;ob.data.size=u*size;aim(ob,(w/2,d/2,h*.4));move(ob,studio)
    sc.world=bpy.data.worlds.new('Luz ambiente');sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background');bg.inputs['Color'].default_value=(.75,.82,.95,1);bg.inputs['Strength'].default_value=.23
    sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=40;sc.cycles.use_denoising=False;sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.05;sc.cycles.max_bounces=5
    sc.render.threads_mode='FIXED';sc.render.threads=6
    sc.render.resolution_x=1920;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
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
      ('Detalhe de encerramento',angle+delta*43,.44,1.15,.42,True),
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
        dist=1.44*u if not detail else 1.22*u
        loc=(target[0]+math.sin(r)*dist,target[1]-math.cos(r)*dist,target[2]+z*u*.76)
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
            ca.data.ortho_scale=1.17*max(x1-x0,(y1-y0)*1920/1080)
        ortho=ca.data.ortho_scale
        ca.data.type='PERSP'
        ca.data.lens=max(20,min(60,36*(Vector(target)-ca.location).length/ortho))
        if not detail:
            sc.camera=ca
            bpy.context.view_layer.update()
            for _ in range(24):
                frame=[world_to_camera_view(sc,ca,p) for p in corners]
                if all(p.z>0 and .06<=p.x<=.94 and .06<=p.y<=.94 for p in frame):break
                ca.data.lens*=.96
                bpy.context.view_layer.update()
            else: raise ValueError('Não foi possível enquadrar a vista '+name)
        else:
            ca.data.dof.use_dof=True
            ca.data.dof.focus_distance=(Vector(target)-ca.location).length
            ca.data.dof.aperture_fstop=5.6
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
