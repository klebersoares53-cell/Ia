"""Atlas: planta vetorial e apresentação conceitual; requer reportlab e Pillow."""
from __future__ import annotations
import argparse
import hashlib
import html
import json
import math
import re
from collections import Counter
from pathlib import Path

from io import BytesIO
from PIL import Image, ImageOps
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

W, H, G = 960, 540, 43
INK, MUTED, PALE = "#0E2030", "#465A6C", "#E8EFF3"
DEFAULT = "#167C80"
FACES = ("frente", "direita", "fundo", "esquerda")
VIEWS = ("Perspectiva principal", "Vista de esquina", "Elevação em perspectiva frontal", "Perspectiva lateral", "Detalhe de encerramento")
CAPTIONS = (
    "Leitura geral do volume e da implantação.",
    "Relação entre as faces e os elementos da exposição.",
    "Composição do estande observada a partir da frente da planta.",
    "Leitura da profundidade da mesma cena.",
    "Detalhe exclusivo da mesma cena conceitual.",
)

def _palette(accent):
    if not isinstance(accent, str) or not re.fullmatch(r"#[\da-fA-F]{6}", accent):
        raise ValueError("Use uma cor no formato #RRGGBB.")
    rgb = tuple(int(accent[i:i+2],16)/255 for i in (1,3,5))
    light = .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]
    dark = "#"+''.join(f"{int(255*v*(.48 if light>.38 else 1)):02x}" for v in rgb)
    return dark

def _scene(scene):
    s = scene if isinstance(scene, dict) else json.loads(Path(scene).read_text(encoding="utf-8"))
    w,d,h=s["volume"]
    if not all(type(x) in (int,float) and math.isfinite(x) and 0<x<=100 for x in (w,d,h)):
        raise ValueError("Volume inválido para a planta.")
    faces = s["briefing"]["faces_abertas"]
    if not isinstance(faces, list) or len(set(faces))!=len(faces) or any(x not in FACES for x in faces):
        raise ValueError("Faces abertas inválidas.")
    for o in s["objetos"]:
        x,y,z=o["centro"]; a,b,c=o["dimensoes"]
        if not all(type(v) in (float,int) and math.isfinite(v) for v in (x,y,z,a,b,c)) or min(a,b,c)<=0:
            raise ValueError("Um elemento não tem dimensões geométricas válidas.")
        if min(x-a/2,y-b/2,z-c/2)<-.001 or x+a/2>w+.001 or y+b/2>d+.001 or z+c/2>h+.001:
            raise ValueError("Um elemento excede o volume indicado na planta.")
    return s

def _fmt(n):
    if isinstance(n,bool) or not isinstance(n,(float,int)): return str(n)
    return f"{n:.2f}".rstrip("0").rstrip(".").replace(".",",")

def _label(c, text, x, y, size=12, color=INK, bold=False, align="left"):
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    c.setFillColor(HexColor(color))
    {"left":c.drawString,"center":c.drawCentredString,"right":c.drawRightString}[align](x,y,str(text))

def _wrap(text, width, size=12, bold=False):
    font="Helvetica-Bold" if bold else "Helvetica"
    out=[]
    for para in str(text).splitlines() or [""]:
        cur=""
        for word in para.split():
            while stringWidth(word,font,size)>width:
                if cur: out.append(cur); cur=""
                j=1
                while j<len(word) and stringWidth(word[:j+1],font,size)<=width: j+=1
                out.append(word[:j]); word=word[j:]
            combo=(cur+" "+word).strip()
            if cur and stringWidth(combo,font,size)>width: out.append(cur); cur=word
            else: cur=combo
        out.append(cur)
    return out

def _pill(c, x, y, label, accent, dark=False):
    bg = accent if dark else PALE
    c.setFillColor(HexColor(bg)); c.roundRect(x,y, max(128,stringWidth(label,"Helvetica-Bold",9)+25),22,9,stroke=0,fill=1)
    _label(c,label,x+12,y+7,9,"#FFFFFF" if dark else accent,True)

def _page(c, i, total, brand, sec, accent, dark=False):
    bg=INK if dark else "#F8FAFC"
    c.setFillColor(HexColor(bg)); c.rect(0,0,W,H,fill=1,stroke=0)
    c.setFillColor(HexColor(accent)); c.rect(0,H-5,W,5,fill=1,stroke=0)
    _label(c,brand,G,H-34,12,"#FFFFFF" if dark else INK,True)
    _label(c,sec,W-G,H-34,10,"#BED0DA" if dark else MUTED,True,"right")
    c.setStrokeColor(HexColor("#344A59" if dark else "#CFDBE3")); c.line(G,35,W-G,35)
    _label(c,"ESTUDO CONCEITUAL  /  NÃO EXECUTIVO",G,19,9,"#BED0DA" if dark else MUTED,True)
    _label(c,f"{i:02d} / {total:02d}",W-G,19,9,"#BED0DA" if dark else MUTED,False,"right")

def _image(c, source, x,y,w,h):
    iw,ih=source.size; scale=min(w/iw,h/ih)
    ww,hh=iw*scale,ih*scale
    c.setFillColor(HexColor(INK)); c.rect(x,y,w,h,fill=1,stroke=0)
    encoded=BytesIO(); source.save(encoded,format="JPEG",quality=91,optimize=True,subsampling=0); encoded.seek(0)
    c.drawImage(ImageReader(encoded),x+(w-ww)/2,y+(h-hh)/2,ww,hh)

def _validate_renders(paths):
    if len(paths)!=5: raise ValueError("Informe quatro vistas e um detalhe exclusivo (cinco arquivos).")
    out=[]; seen=set()
    for p in paths:
        with Image.open(p) as im:
            rgb=ImageOps.exif_transpose(im).convert("RGB")
        if min(rgb.size)<120: raise ValueError(f"Imagem muito pequena: {Path(p).name}")
        sample=rgb.resize((192,108),Image.Resampling.LANCZOS)
        sig=hashlib.sha256(sample.tobytes()).hexdigest()
        if sig in seen: raise ValueError("Há vistas repetidas; use imagens realmente distintas.")
        seen.add(sig); out.append(rgb)
    return out

def _top_positions(s):
    """Footprints for the schematic plan, omitting apparent overhead and base geometry."""
    w,d,_=s["volume"]
    result=[]
    for o in s["objetos"]:
        x,y,z=o["centro"]; a,b,c=o["dimensoes"]
        key=o.get("nome","").casefold()
        role=o.get("planta",o.get("categoria",""))
        if role=="ocultar" or (a>=.98*w and b>=.98*d and z<.15) or key.startswith(("piso","faixa led","testeira","forro","trilho")): continue
        if z-c/2>=1.95: continue
        kind = "parede" if "parede" in key else "componente"
        result.append((kind,x-a/2,y-b/2,a,b,o.get("forma")=="cylinder"))
    return sorted(result,key=lambda p:p[0]!="parede")

def _plan_primitives(s,x,y,avail_w,avail_h):
    w,d,h=s["volume"]
    sc=min(avail_w/w,avail_h/d); pw=w*sc; ph=d*sc
    xl=x+(avail_w-pw)/2; yb=y+(avail_h-ph)/2
    return xl,yb,pw,ph,sc

def _plan_draw(c,s,x,y,aw,ah,accent):
    w,d,h=s["volume"]; faces=s["briefing"]["faces_abertas"]
    xl,yb,pw,ph,sc=_plan_primitives(s,x,y,aw,ah)
    c.setFillColor(HexColor("#EDF3F6")); c.rect(xl,yb,pw,ph,fill=1,stroke=0)
    for kind,xx,yy,a,b,circular in _top_positions(s):
        c.setStrokeColor(HexColor("#6B8293")); c.setLineWidth(.72)
        c.setFillColor(HexColor("#B9C9D0" if kind=="parede" else "#DAE6EC"))
        l=xl+xx*sc; k=yb+yy*sc
        if circular: c.ellipse(l,k,l+a*sc,k+b*sc,fill=1,stroke=1)
        else:c.rect(l,k,a*sc,b*sc,fill=1,stroke=1)
    for face, pts in zip(FACES,((xl,yb,xl+pw,yb),(xl+pw,yb,xl+pw,yb+ph),(xl,yb+ph,xl+pw,yb+ph),(xl,yb,xl,yb+ph))):
        c.setDash(5,3) if face in faces else c.setDash()
        c.setStrokeColor(HexColor(accent if face in faces else INK))
        c.setLineWidth(2); c.line(*pts)
    c.setDash(); c.setLineWidth(.8); c.setStrokeColor(HexColor(MUTED))
    c.line(xl,yb-22,xl+pw,yb-22); c.line(xl,yb-2,xl,yb-27); c.line(xl+pw,yb-2,xl+pw,yb-27)
    _label(c,f"{_fmt(w)} m",xl+pw/2,yb-37,10,INK,True,"center")
    lx=xl-23; c.line(lx,yb,lx,yb+ph); c.line(xl-2,yb,lx-4,yb); c.line(xl-2,yb+ph,lx-4,yb+ph)
    c.saveState(); c.translate(lx-7,yb+ph/2); c.rotate(90)
    _label(c,f"{_fmt(d)} m",0,0,10,INK,True,"center"); c.restoreState()
    for name,px,py,align in (("FRENTE",xl+pw/2,yb-53,"center"),("FUNDO",xl+pw/2,yb+ph+12,"center")):
        _label(c,name,px,py,8,MUTED,True,align)
    return sc

def _plan_page(c,s,accent):
    w,d,h=s["volume"]; b=s["briefing"]
    _label(c,"Planta baixa cotada",G,458,32,INK,True)
    _label(c,"Vista superior  /  dimensões externas em metros",G,434,12,MUTED)
    c.setFillColor(white); c.roundRect(G,56,592,359,14,fill=1,stroke=0)
    _plan_draw(c,s,G+72,132,478,241,accent)
    _label(c,"DADOS DO ESTANDE",671,395,10,accent,True)
    info=[("Largura",f"{_fmt(w)} m"),("Profundidade",f"{_fmt(d)} m"),("Altura",f"{_fmt(h)} m"),("Área",f"{_fmt(w*d)} m²")]
    for i,(k,v) in enumerate(info):
        y=368-27*i; _label(c,k,671,y,11,MUTED); _label(c,v,W-G,y,13,INK,True,"right")
        c.setStrokeColor(HexColor(PALE));c.line(671,y-8,W-G,y-8)
    _label(c,"FACES ABERTAS",671,244,10,accent,True)
    for i,line in enumerate(_wrap(", ".join(b["faces_abertas"]) or "Não informadas",230,12)): _label(c,line,671,226-15*i)
    c.setDash(4,3); c.setStrokeColor(HexColor(accent)); c.setLineWidth(2);c.line(671,190,703,190);c.setDash()
    _label(c,"Face aberta",712,187,10,MUTED)
    c.setStrokeColor(HexColor(INK)); c.line(671,169,703,169); _label(c,"Demais limites do lote",712,166,10,MUTED)
    for i,line in enumerate(_wrap("Projeção esquemática. Elementos aéreos e piso não são exibidos separadamente. Cotas não substituem levantamento em campo.",239,10)):
        _label(c,line,671,130-14*i,10,MUTED)

def build_plan_pdf(scene,out,*,brand="Atlas 3D AI",accent=DEFAULT):
    s=_scene(scene); accent=_palette(accent); p=Path(out); p.parent.mkdir(parents=True,exist_ok=True)
    c=canvas.Canvas(str(p),pagesize=(W,H)); c.setTitle("Atlas 3D AI | Planta baixa cotada")
    _page(c,1,1,brand,"IMPLANTAÇÃO",accent); _plan_page(c,s,accent)
    c.showPage(); c.save(); return p

def build_plan_svg(scene,out,*,accent=DEFAULT):
    s=_scene(scene); accent=_palette(accent); p=Path(out); p.parent.mkdir(parents=True,exist_ok=True)
    w,d,h=s["volume"]; faces=s["briefing"]["faces_abertas"]
    esc=html.escape
    xl,yb,pw,ph,sc=_plan_primitives(s,116,154,478,241)
    def line(x1,y1,x2,y2,col=MUTED,dash=False,weight=1):
        return f'<line x1="{x1:.3f}" y1="{H-y1:.3f}" x2="{x2:.3f}" y2="{H-y2:.3f}" stroke="{col}" stroke-width="{weight}"'+(' stroke-dasharray="5 3"' if dash else '')+'/>'
    def txt(x,y,t,sz=12,anchor="start",rot=None):
        return f'<text x="{x:.3f}" y="{H-y:.3f}" font-size="{sz}" text-anchor="{anchor}"'+(f' transform="rotate({rot} {x:.3f} {H-y:.3f})"' if rot else '')+f'>{esc(str(t))}</text>'
    v=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d"><title id="t">Planta Atlas 3D AI</title><desc id="d">Vista superior com cotas externas, frente e faces abertas.</desc>',
       f'<rect width="{W}" height="{H}" fill="#F8FAFC"/>',
       f'<g font-family="Arial, sans-serif" fill="{INK}">',
       txt(G,465,"Planta baixa cotada",32),txt(G,435,"ESTUDO CONCEITUAL / NÃO EXECUTIVO",12),
       f'<rect x="{xl:.3f}" y="{H-yb-ph:.3f}" width="{pw:.3f}" height="{ph:.3f}" fill="#EDF3F6"/>']
    for kind,xx,yy,a,b,circular in _top_positions(s):
        x=xl+xx*sc;y=H-(yb+yy*sc); ww=a*sc;hh=b*sc
        fill="#B9C9D0" if kind=="parede" else "#DAE6EC"
        if circular: v.append(f'<ellipse cx="{x+ww/2:.3f}" cy="{y-hh/2:.3f}" rx="{ww/2:.3f}" ry="{hh/2:.3f}" fill="{fill}" stroke="#6B8293"/>')
        else: v.append(f'<rect x="{x:.3f}" y="{y-hh:.3f}" width="{ww:.3f}" height="{hh:.3f}" fill="{fill}" stroke="#6B8293"/>')
    for face, coords in zip(FACES,((xl,yb,xl+pw,yb),(xl+pw,yb,xl+pw,yb+ph),(xl,yb+ph,xl+pw,yb+ph),(xl,yb,xl,yb+ph))):
        opened=face in faces; v.append(line(*coords,col=accent if opened else INK,dash=opened,weight=2))
    lx=xl-23
    v += [line(xl,yb-22,xl+pw,yb-22),line(xl,yb-2,xl,yb-27),line(xl+pw,yb-2,xl+pw,yb-27),line(lx,yb,lx,yb+ph),line(xl-2,yb,lx-4,yb),line(xl-2,yb+ph,lx-4,yb+ph),
         txt(xl+pw/2,yb-37,f"{_fmt(w)} m",12,"middle"),txt(lx-8,yb+ph/2,f"{_fmt(d)} m",12,"middle",-90),
         txt(xl+pw/2,yb-56,"FRENTE",10,"middle"),txt(xl+pw/2,yb+ph+12,"FUNDO",10,"middle"),
         txt(671,350,f"Altura: {_fmt(h)} m",12),txt(671,326,f"Área: {_fmt(w*d)} m²",12),
         txt(671,297,"Faces abertas:",12)]
    for i, vline in enumerate(_wrap(", ".join(faces) or "Não informadas",230,12)):
        v.append(txt(671,277-i*15,vline,12))
    v += [line(671,222,700,222,col=accent,dash=True,weight=2),txt(711,219,"Face aberta",11),
          line(671,199,700,199,col=INK,weight=2),txt(711,196,"Demais limites do lote",11),'</g></svg>']
    p.write_text("\n".join(v),encoding="utf-8"); return p

def _contents(s):
    b=s["briefing"]; q=s.get("quantitativos",{})
    specs=[("IMPLANTAÇÃO",f'{_fmt(s["volume"][0])} × {_fmt(s["volume"][1])} m  /  altura {_fmt(s["volume"][2])} m')]
    fields=(("itens","Itens do briefing"),("materiais","Materiais solicitados"),("ambientes","Ambientes solicitados"),("iluminacao","Iluminação solicitada"),("observacoes","Observações do briefing"))
    for k,label in fields:
        val=b.get(k)
        if isinstance(val,(list,tuple)):val=", ".join(map(str,val))
        if val: specs.append((label,val))
    for k,v in q.items():
        if not isinstance(v,(dict,list)): specs.append((str(k).replace("_"," ").capitalize(),_fmt(v)))
    items=Counter(str(o.get("colecao","Componentes")) for o in s["objetos"])
    if items:specs += [("Grupos modelados", "; ".join(f"{g}: {n} peça(s)" for g,n in sorted(items.items())))]
    checks=[("Responsável técnico", "Dimensionar estrutura, estabilidade, cargas e fixação antes de fabricar."),
            ("Acessibilidade e circulação", "Verificar acessos, vãos, rotas de fuga e o manual da feira."),
            ("Montagem e instalações", "Conferir elétrica, iluminação, acabamentos, proteção do piso e medidas em campo."),
            ("Marcas e aprovação", "Validar arquivos de marca, aplicação, materiais e aprovação do cliente."),
            ("Escopo e preço", "Este material não aprova execução, não substitui projeto técnico e não fixa preços.")]
    extra=s.get("avisos",[])
    if isinstance(extra,str):extra=[extra]
    checks += [(f"Nota do modelo {i}",v) for i,v in enumerate(extra,1)]
    return specs,checks

def _parts(entries):
    sheet=[]; all_sheets=[]; rem=332
    for key,body in entries:
        key_lines=_wrap(key,215,12,True)
        body_lines=_wrap(body,612,12)
        while body_lines:
            if rem<48: all_sheets.append(sheet); sheet=[]; rem=332
            n=max(1,int((rem-14)/15))
            take=body_lines[:n]; body_lines=body_lines[n:]
            height=max(len(key_lines),len(take))*15+14
            sheet.append((key_lines,take,height)); rem-=height
            if body_lines: key_lines=_wrap(key+" (continuação)",215,12,True)
    if sheet or not all_sheets: all_sheets.append(sheet)
    return all_sheets

def _data_page(c,sheet,title,sub,accent):
    _label(c,title,G,457,32,INK,True); _label(c,sub,G,432,12,MUTED)
    y=400
    for k,body,height in sheet:
        c.setFillColor(white); c.roundRect(G,y-height+11,W-2*G,height-5,6,fill=1,stroke=0)
        for i,line in enumerate(k): _label(c,line,G+12,y-7-i*15,12,accent,True)
        for i,line in enumerate(body): _label(c,line,G+243,y-7-i*15,12,INK)
        y-=height

def build_pdf(scene,renders,out,*,brand="Atlas 3D AI",accent=DEFAULT):
    """Create a concept deck. Images must depict the same scene and be supplied in view order."""
    s=_scene(scene); im=_validate_renders(renders); accent=_palette(accent); p=Path(out)
    p.parent.mkdir(parents=True,exist_ok=True)
    b=s["briefing"]; w,d,h=s["volume"]
    specs,checks=map(_parts,_contents(s)); total=7+len(specs)+len(checks)
    c=canvas.Canvas(str(p),pagesize=(W,H),pageCompression=1)
    c.setTitle(str(b.get("nome","Atlas 3D AI"))+" | Estudo de estande")
    c.setAuthor(str(brand)); c.setSubject("Estudo conceitual de implantação")
    _page(c,1,total,brand,"APRESENTAÇÃO",accent,True)
    _pill(c,G,396,"ESTUDO DE ESTANDE",accent,True)
    raw_name=b.get("nome") or "Projeto conceitual"
    size=49
    title=_wrap(raw_name,790,size,True)
    if len(title)>2:
        size=38
        title=_wrap(raw_name,790,size,True)
    if len(title)>3:
        title=title[:3]
        while title[2] and stringWidth(title[2]+"…","Helvetica-Bold",size)>790: title[2]=title[2][:-1]
        title[2]+="…"
    yy=352
    for line in title:
        _label(c,line,G,yy,size,"#FFFFFF",True)
        yy-=size+4
    vals=[b.get("cliente"), b.get("evento")]
    for v in vals:
        if v:
            for line in _wrap(v,W-2*G,15)[:2]:
                if yy<164: break
                _label(c,line,G,yy,15,"#BED0DA"); yy-=18
    cards=(("ÁREA",f"{_fmt(w*d)} m²"),("DIMENSÕES",f"{_fmt(w)} × {_fmt(d)} m"),("ALTURA",f"{_fmt(h)} m"))
    for j,(k,v) in enumerate(cards):
        xx=G+j*294
        c.setFillColor(HexColor("#183346"));c.roundRect(xx,64,280,87,12,fill=1,stroke=0)
        _label(c,k,xx+19,121,10,"#BDD0D9",True);_label(c,v,xx+19,84,27,"#FFFFFF",True)
    c.showPage()
    for j in range(4):
        _page(c,j+2,total,brand,f"PERSPECTIVA 0{j+1}",accent)
        _label(c,VIEWS[j],G,457,29,INK,True); _label(c,CAPTIONS[j],G,434,12,MUTED)
        _image(c,im[j],G,52,W-2*G,364)
        c.showPage()
    _page(c,6,total,brand,"IMPLANTAÇÃO",accent); _plan_page(c,s,accent); c.showPage()
    i=7
    for label,subtitle,pages in (
        ("Memorial descritivo","Elementos solicitados e quantitativos preliminares.",specs),
        ("Validação técnica","Pontos para conferência antes do orçamento e da execução.",checks),
    ):
        for pgno,entries in enumerate(pages,1):
            _page(c,i,total,brand,f"DOCUMENTAÇÃO  /  {pgno:02d}",accent)
            _data_page(c,entries,label if pgno==1 else label+" (continuação)",subtitle,accent)
            c.showPage(); i+=1
    _page(c,i,total,brand,"ENCERRAMENTO",accent,True)
    _label(c,"Próximo passo",G,437,31,"#FFFFFF",True)
    for j,line in enumerate(_wrap("Validar a implantação e o escopo antes de passar ao detalhamento executivo.",263,15)):
        _label(c,line,G,399-j*21,15,"#BED0DA")
    _pill(c,G,253,"DETALHE CONCEITUAL",accent,True)
    _image(c,im[4],335,62,W-335-G,354)
    c.showPage(); c.save(); return p

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene")
    parser.add_argument("--renders",nargs=5,required=True,metavar="IMAGEM")
    parser.add_argument("--out",required=True)
    parser.add_argument("--plan")
    parser.add_argument("--plan-pdf")
    parser.add_argument("--brand",default="Atlas 3D AI")
    parser.add_argument("--accent",default=DEFAULT)
    a=parser.parse_args()
    print(build_pdf(a.scene,a.renders,a.out,brand=a.brand,accent=a.accent))
    if a.plan: print(build_plan_svg(a.scene,a.plan,accent=a.accent))
    if a.plan_pdf: print(build_plan_pdf(a.scene,a.plan_pdf,brand=a.brand,accent=a.accent))

if __name__=="__main__":main()
