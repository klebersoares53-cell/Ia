"""Motor paramétrico conceitual Atlas 3D. Python padrão; sem rede ou dados reais."""
import math
import re
import unicodedata

SIDES = ('frente', 'direita', 'fundo', 'esquerda')
ITEMS = {
    'piso': 'Piso', 'paredes': 'Paredes', 'testeira': 'Testeira', 'balcao': 'Balcão',
    'deposito': 'Depósito', 'mesas': 'Mesa', 'cadeiras': 'Cadeira',
    'tv': 'TV', 'led': 'Painel LED', 'expositor': 'Expositor', 'jardim': 'Jardim vertical',
}
ALIASES = {'parede':'paredes','mesa':'mesas','cadeira':'cadeiras','tela':'tv',
           'painel led':'led','painel de led':'led','jardim vertical':'jardim'}
COLORS = {'principal':'#164D96','secundaria':'#F5F5F5','contraste':'#17202A',
          'vidro':'#434D59','verde':'#47794B','luz':'#E4F5FF','tela':'#111827',
          'madeira':'#A67852'}
# Largura local, profundidade, altura lí­quida, profundidade operacional diante do item.
SIZES = {'deposito':(1.25,1.0,2.12,.90),'balcao':(1.16,.56,1.02,.90),
         'mesas':(.74,.66,.76,.80),'cadeiras':(.40,.42,.82,.55),
         'expositor':(.76,.38,1.52,.85),'tv':(.92,.37,1.58,.65),
         'led':(1.06,.40,1.72,.75),'jardim':(.70,.36,1.50,.50)}
EPS = 1e-7

def normalized(v):
    return ''.join(c for c in unicodedata.normalize('NFD',v.strip().lower()) if unicodedata.category(c)!='Mn')

def overlap(a,b,gap=0):
    """Compara retângulos encostados sem chamar a tangência de sobreposição."""
    return a[0]<b[2]+gap-EPS and b[0]<a[2]+gap-EPS and a[1]<b[3]+gap-EPS and b[1]<a[3]+gap-EPS

def inset_rect(r, amount):
    return [r[0]+amount,r[1]+amount,r[2]-amount,r[3]-amount]

def inside(r, bounds):
    return r[0]>=bounds[0]-EPS and r[1]>=bounds[1]-EPS and r[2]<=bounds[2]+EPS and r[3]<=bounds[3]+EPS

def coord_grid(low, high, n):
    if high < low-EPS: return []
    if abs(high-low)<EPS: return [low]
    return sorted({low, high, (low+high)/2,*[low+i*(high-low)/n for i in range(1,n)]})

def _label(v):
    return normalized(v)[:100]

def generate(original):
    """Retorna cena compatível com os scripts Atlas existentes. Não inventa itens."""
    if not isinstance(original,dict): raise ValueError('O briefing precisa ser um objeto JSON.')
    b = dict(original)
    for k in ('nome','cliente','evento'):
        if not isinstance(b.get(k),str) or not b[k].strip(): raise ValueError('Informe '+k+'.')
        b[k]=b[k].strip()
    for k in ('largura','profundidade','altura'):
        value=b.get(k)
        if type(value) not in (int,float) or not math.isfinite(value) or not 0.1<=value<=100:
            raise ValueError(f'Informe {k} entre 0,10 e 100 m.')
        b[k]=float(value)
    w,d,h=(b[k] for k in ('largura','profundidade','altura'))
    area=w*d
    if 'area' in b and (type(b['area']) not in (int,float) or not math.isfinite(b['area']) or abs(b['area']-area)>.01):
        raise ValueError('Área informada incompatível com largura × profundidade.')
    b['area']=round(area,4)
    raw_faces=b.get('faces_abertas')
    if not isinstance(raw_faces,list) or not raw_faces or not all(isinstance(f,str) and _label(f) in SIDES for f in raw_faces):
        raise ValueError('Informe as faces abertas: frente, direita, fundo e/ou esquerda.')
    face_labels=[_label(f) for f in raw_faces]
    if len(face_labels)!=len(set(face_labels)): raise ValueError('A lista de faces abertas contém duplicatas.')
    faces=[f for f in SIDES if f in face_labels]
    b['faces_abertas']=faces
    closed=[f for f in SIDES if f not in faces]
    raw_items=b.get('itens')
    if not isinstance(raw_items,list) or not all(isinstance(i,str) and i.strip() for i in raw_items):
        raise ValueError('Informe itens como lista de nomes, mesmo que vazia.')
    if len(raw_items)>80: raise ValueError('Use até 80 tipos de itens no briefing.')
    requested={}
    unsupported={}
    for item in raw_items:
        k=_label(item); k=ALIASES.get(k,k)
        if k in ITEMS: requested.setdefault(k,1)
        else: unsupported.setdefault(k,item.strip())
    qty=b.get('quantidades',{})
    if not isinstance(qty,dict): raise ValueError('Quantidades deve ser um objeto item: quantidade.')
    quantity_limited=[]
    for raw_k,v in qty.items():
        if not isinstance(raw_k,str) or type(v) is not int or not 1<=v<=30:
            raise ValueError('As quantidades devem ser números inteiros de 1 a 30.')
        k=_label(raw_k);k=ALIASES.get(k,k)
        if k not in ITEMS: unsupported.setdefault(k,raw_k.strip()); continue
        if k not in SIZES and v!=1:
            quantity_limited.append(k)
            requested[k]=1
        else: requested[k]=v
    if sum(requested[k] for k in requested if k in SIZES)>60:
        raise ValueError('Modele até 60 módulos móveis por estudo.')
    b['itens_solicitados']=list(raw_items)
    b['itens']=list(requested)
    b['quantidades']=dict(requested)
    colors=dict(COLORS)
    overrides=b.get('cores',{})
    if not isinstance(overrides,dict) or not all(isinstance(k,str) and isinstance(v,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',v) for k,v in overrides.items()):
        raise ValueError('Use cores hexadecimais no formato #RRGGBB.')
    colors.update(overrides)

    objects=[]; elements=[]; rotas=[]; approaches=[]; occupied=[]
    not_modeled=[{'item':i,'motivo':'Tipo ainda não tem geometria automática.'} for i in unsupported.values()]
    for k in quantity_limited: not_modeled.append({'item':ITEMS[k],'motivo':'Quantidade explícita desse item estrutural não é parametrizada.'})
    warnings=[
      'Estudo conceitual, não executivo: validar circulação, acessibilidade, estrutura, ancoragem, elétrica e o manual da feira.',
      'A reserva geométrica não comprova conformidade normativa, lotação ou percurso acessível.',
      'Mobiliário aproximado; cores não substituem especificação de acabamento, marcas ou logos.',
      'Cada tipo sem quantidade confirmada é representado por uma unidade, quando couber.',
    ]
    volume=[w,d,h]; bounds=[0.,0.,w,d]
    base=min(.045,h*.055) if 'piso' in requested else 0.
    reserve=min(1.20,.84*min(w,d))
    if reserve<1.20-EPS: warnings.append(f'Espaço estreito: reserva interna reduzida para {reserve:.2f} m; revisar.')
    cx,cy=w/2,d/2
    r=reserve/2
    extents={'frente':[cx-r,0.,cx+r,cy+r],'direita':[cx-r,cy-r,w,cy+r],
             'fundo':[cx-r,cy-r,cx+r,d],'esquerda':[0.,cy-r,cx+r,cy+r]}
    for face in faces:
        rotas.append({'face':face,'retangulo':[round(n,6) for n in extents[face]]})
    route_rects=[extents[f] for f in faces]
    route_width_rounded=round(reserve,6)
    modeled={k:0 for k in ITEMS}

    def put(n,g,rect,z0,z1,mat,shape='box'):
        if not inside(rect,bounds) or z0<-EPS or z1>h+EPS or z1-z0<=EPS or min(rect[2]-rect[0],rect[3]-rect[1])<=EPS:
            raise ValueError('Elemento fora do volume: '+n)
        x0,y0,x1,y1=rect
        objects.append({'nome':n,'colecao':g,'centro':[(x0+x1)/2,(y0+y1)/2,(z0+z1)/2],
                        'dimensoes':[x1-x0,y1-y0,z1-z0],'material':mat,'forma':shape})
    def element(k,n,rct):
        elements.append({'item':k,'nome':n,'retangulo':[round(a,6) for a in rct]})
    if base:
        put('Piso','01 Piso',bounds,0,base,'secundaria')
        element('piso','Piso',bounds); modeled['piso']=1
    wall_h=min(2.6,h-base); wall_t=min(.09,w*.04,d*.04)
    if 'paredes' in requested and not closed:
        not_modeled.append({'item':'Paredes perimetrais','motivo':'Todas as faces foram declaradas abertas; não fechamos acessos.'})
    walls=[]
    if 'paredes' in requested and closed:
        specs={'frente':[0,0,w,wall_t],'fundo':[0,d-wall_t,w,d],
               'esquerda':[0,wall_t if 'frente' in closed else 0,wall_t,d-wall_t if 'fundo' in closed else d],
               'direita':[w-wall_t,wall_t if 'frente' in closed else 0,w,d-wall_t if 'fundo' in closed else d]}
        for side in closed:
            rect=specs[side]; n='Parede '+side
            put(n,'02 Estrutura',rect,base,base+wall_h,'secundaria')
            element('paredes',n,rect); walls.append(rect)
        modeled['paredes']=len(walls)
    # Uma testeira plausível e somente conceitual. A posição não fecha uma abertura.
    if 'testeira' in requested:
        face=faces[0]; span=w if face in ('frente','fundo') else d
        if h-base<2.5 or span<2.1:
            not_modeled.append({'item':'Testeira','motivo':'Altura ou vão insuficiente para a solução conceitual parametrizada.'})
        else:
            t=.12; inside_gap=.07
            # Postes passam ao lado das paredes vizinhas nos cantos, não dentro delas.
            def gap(side): return wall_t+.018 if 'paredes' in requested and side in closed else inside_gap
            a,bb,c,e=gap('esquerda'),w-gap('direita')-t,gap('frente'),d-gap('fundo')-t
            points={'frente':[(a,c),(bb,c)],'fundo':[(a,e),(bb,e)],
                    'esquerda':[(a,c),(a,e)],'direita':[(bb,c),(bb,e)]}[face]
            posts=[[x,y,x+t,y+t] for x,y in points]
            if any(overlap(p,q,.005) for p in posts for q in route_rects+walls):
                not_modeled.append({'item':'Testeira','motivo':'Pilares interfeririam na circulação ou em parede existente.'})
            else:
                head=min(.38,(h-base)*.14)
                x0=min(p[0] for p in posts); y0=min(p[1] for p in posts)
                x1=max(p[2] for p in posts); y1=max(p[3] for p in posts)
                for i,p in enumerate(posts,1):
                    put(f'Pilar {i} da testeira','02 Estrutura',p,base,h-head,'contraste')
                    element('pilar',f'Pilar {i}',p); occupied.append(p)
                put(f'Testeira {face}','03 Comunicação',[x0,y0,x1,y1],h-head,h,'principal')
                modeled['testeira']=1

    usable=inset_rect(bounds,min(.025,w*.03,d*.03))
    def nearing(c,rt):
        return min(math.dist(c,((q[0]+q[2])/2,(q[1]+q[3])/2)) for q in rt)
    def choose(sx,sy,approach,prefer_wall):
        best=None; bestscore=None
        step=max(.08,min(.5,max(w,d)/75))
        for turn in (0,1,2,3):
            a,bx=(sx,sy) if turn%2==0 else (sy,sx)
            ox=coord_grid(usable[0],usable[2]-a,max(1,math.ceil(max(0,w-a)/step)))
            oy=coord_grid(usable[1],usable[3]-bx,max(1,math.ceil(max(0,d-bx)/step)))
            for x in ox:
                for y in oy:
                    rect=[x,y,x+a,y+bx]
                    if any(overlap(rect,q,.018) for q in walls+occupied+approaches): continue
                    if any(overlap(rect,q) for q in route_rects): continue
                    if turn==0: face=[x,y-approach,x+a,y]
                    elif turn==1: face=[x+a,y,x+a+approach,y+bx]
                    elif turn==2: face=[x,y+bx,x+a,y+bx+approach]
                    else: face=[x-approach,y,x,y+bx]
                    if not inside(face,bounds) or any(overlap(face,q,.001) for q in walls+occupied): continue
                    fc=((face[0]+face[2])/2,(face[1]+face[3])/2)
                    wall_dist={'frente':y,'fundo':d-y-bx,'esquerda':x,'direita':w-x-a}
                    alignment=(('fundo','esquerda','frente','direita')[turn])
                    wall_bonus=(wall_dist[alignment] if alignment in closed else .45+min(wall_dist.values()))
                    linked=any(overlap(face,q) for q in route_rects)
                    score=(0 if linked else 1, round((wall_bonus*1.7 if prefer_wall else 0)+nearing(fc,route_rects)/max(w,d),6),turn,x,y)
                    if bestscore is None or score<bestscore: bestscore=score;best=(rect,face,turn,linked)
        return best

    def transform(rect,turn,sx,sy,x0,y0,x1,y1):
        # Orienta o mobiliário e sua frente como um só conjunto.
        if turn==0: coords=(x0,y0,x1,y1)
        elif turn==1: coords=(sy-y1,x0,sy-y0,x1)
        elif turn==2: coords=(sx-x1,sy-y1,sx-x0,sy-y0)
        else: coords=(y0,sx-x1,y1,sx-x0)
        return [coords[i]+rect[i%2] for i in range(4)]

    def fixture(k, n, rect, turn, sx, sy, ht):
        def q(suff,local,z0,z1,mat,group,shape='box'):
            put(n+suff,group,transform(rect,turn,sx,sy,*local),base+z0,base+z1,mat,shape)
        if k=='balcao':
            q(' corpo',(.02,.02,sx-.02,sy-.02),0,ht-.06,'principal','06 Atendimento')
            q(' tampo',(0,0,sx,sy),ht-.06,ht,'madeira','06 Atendimento')
        elif k=='deposito':
            t=.06; e=(sx-.78)/2
            for txt,rc in [('esq',(0,0,t,sy)),('dir',(sx-t,0,sx,sy)),('fundo',(t,sy-t,sx-t,sy)),
                           ('frente E',(t,0,e,t)),('frente D',(sx-e,0,sx-t,t))]:
                q(' '+txt,rc,0,ht,'contraste','05 Depósito')
            warnings.append(f'{n}: abertura nominal de 0,78 m representada sem porta; revisar acesso e uso.')
        elif k=='mesas':
            q(' pé',(.29,.23,.45,.43),0,ht-.05,'contraste','07 Reunião')
            q(' tampo',(0,0,sx,sy),ht-.052,ht,'madeira','07 Reunião')
        elif k=='cadeiras':
            q(' base',(.12,.13,.28,.29),0,.40,'contraste','07 Reunião')
            q(' assento',(0,0,sx,sy),.40,.46,'secundaria','07 Reunião')
            q(' encosto',(0,sy-.07,sx,sy),.46,ht,'secundaria','07 Reunião')
        elif k=='expositor':
            q(' base',(0,0,sx,sy),0,.09,'principal','08 Exposição')
            q(' estrutura',(0,sy-.065,sx,sy),.09,ht,'contraste','08 Exposição')
            for i in range(3): q(f' prateleira {i+1}',(.03,.03,sx-.03,sy-.065),.28+i*.38,.33+i*.38,'madeira','08 Exposição')
        elif k in ('tv','led'):
            q(' base',(0,0,sx,sy),0,.065,'contraste','03 Comunicação')
            q(' suporte',(sx/2-.06,sy/2-.045,sx/2+.06,sy/2+.045),.065,ht-.12,'contraste','03 Comunicação')
            q(' tela',(0,sy/2-.105,sx,sy/2-.045),ht-(.53 if k=='tv' else .68),ht,'tela','03 Comunicação')
        else:
            q(' base',(0,0,sx,sy),0,.065,'madeira','08 Exposição')
            q(' suporte',(.045,sy-.10,sx-.045,sy),.065,ht,'contraste','08 Exposição')
            q(' vegetação',(.05,sy-.16,sx-.05,sy-.10),.23,ht,'verde','08 Exposição')

    for k,(sx,sy,ht,op) in SIZES.items():
        for j in range(1,requested.get(k,0)+1):
            n=ITEMS[k]+(f' {j}' if requested[k]>1 else '')
            if base+ht>h+EPS:
                not_modeled.append({'item':n,'motivo':'Altura do módulo maior que o pé-direito informado.'});continue
            loc=choose(sx,sy,op,k in ('deposito','expositor','tv','led','jardim'))
            if not loc:
                not_modeled.append({'item':n,'motivo':'Não coube junto com a reserva de circulação e os módulos já posicionados.'});continue
            rect,access,turn,linked=loc
            fixture(k,n,rect,turn,sx,sy,ht); occupied.append(rect);approaches.append(access)
            element(k,n,rect); elements[-1]['aproximacao']=[round(x,6) for x in access]
            elements[-1]['aproximacao_intersecta_rota']=linked
            modeled[k]+=1
    if any(el.get('aproximacao_intersecta_rota') is False for el in elements):
        warnings.append('Alguns módulos têm área frontal livre, mas sem ligação geométrica direta com a reserva principal; validar o trajeto.')
    if not closed: warnings.append('Ilha: nenhuma parede perimetral foi criada nas faces abertas.')
    if h<2.1: warnings.append('Pé-direito baixo; a geometria não valida acesso por pessoas.')
    if not_modeled: warnings.append('Há itens não modelados. Não use as imagens como confirmação de escopo.')
    useful_walls=sum((r[2]-r[0]+r[3]-r[1]-wall_t)*wall_h for r in walls)
    return {'versao':'0.5.0-piloto','unidades':'metros','briefing':b,'volume':volume,'materiais':colors,
            'objetos':objects,'quantitativos':{'area_bruta_m2':round(area,4),'piso_m2':round(area,4) if base else 0,
                         'paredes_perimetrais_face_m2':round(useful_walls,3),'mesas':modeled['mesas'],
                         'cadeiras':modeled['cadeiras'],'componentes_geometricos':len(objects),
                         'unidades_modeladas':{k:v for k,v in modeled.items() if v}},
            'avisos':warnings,'implantacao':{'origem':'canto frontal esquerdo; frente em y=0','faces_fechadas':closed,
                            'largura_reserva_m':route_width_rounded,'elementos':elements,'rotas':rotas,
                            'nao_modelados':not_modeled}}

def memorial(scene):
    b=scene['briefing']; q=scene['quantitativos']; impl=scene['implantacao']
    modeled=q['unidades_modeladas']
    lines=[f"# {b['nome']} — estudo Atlas 3D AI",f"Cliente: {b['cliente']} | Evento: {b['evento']}",
           f"Dimensões: {b['largura']:g} × {b['profundidade']:g} m; altura {b['altura']:g} m; área {b['area']:g} m².",
           'Faces abertas: '+', '.join(b['faces_abertas'])+'.',
           f"Reserva geométrica central: {impl['largura_reserva_m']:.2f} m; verificar a circulação no projeto executivo.",
           '', '## Módulos modelados']
    lines.extend(f'- {ITEMS[k]}: {v}' for k,v in modeled.items())
    if not modeled: lines.append('- Nenhum módulo modelado.')
    lines+=['','## Itens não modelados']
    lines.extend(f"- {r['item']}: {r['motivo']}" for r in impl['nao_modelados'])
    if not impl['nao_modelados']: lines.append('- Nenhuma omissão automática identificada nos itens declarados; revisar demais requisitos do briefing.')
    lines+=['','## Materiais e requisitos']
    materials=b.get('materiais',[])
    lines.append(', '.join(str(i) for i in materials) if isinstance(materials,(list,tuple)) and materials else 'Materiais não especificados.')
    lines.extend(str(b[k]) for k in ('iluminacao','observacoes') if b.get(k))
    lines+=['','## Cuidados técnicos']+['- '+w for w in scene['avisos']]
    return '\n'.join(lines)+'\n'

if __name__=='__main__':
    import argparse
    import json
    from pathlib import Path
    parser=argparse.ArgumentParser()
    parser.add_argument('briefing',type=Path)
    parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    out=generate(json.loads(args.briefing.read_text(encoding='utf-8')))
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/'scene.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    (args.out/'memorial.md').write_text(memorial(out),encoding='utf-8')
