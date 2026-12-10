"""Generate checked, private conceptual stand deliverables; no external calls."""
import argparse, hashlib, json, os, shutil, subprocess, tempfile
from pathlib import Path
from PIL import Image
from atlas_layout import generate, memorial
from atlas_pdf import build_pdf, build_plan_svg, build_plan_pdf

VIEWS = ['vista_01.png','vista_02.png','vista_03.png','vista_04.png','encerramento.png']
ROOT=Path(__file__).resolve().parent
def project(briefing, out, *, blender='blender', brand='Atlas 3D AI', accent='#167C80'):
    out=Path(out).resolve()
    if out.exists(): raise ValueError('Escolha uma pasta de saída nova, sem sobrescrever entregas.')
    binary=shutil.which(blender)
    if not binary: raise RuntimeError('Blender indisponível. Use um ambiente com Blender instalado.')
    d=generate(briefing)
    out.parent.mkdir(exist_ok=True,parents=True)
    tmp=Path(tempfile.mkdtemp(prefix='atlas-build-',dir=out.parent))
    try:
        (tmp/'scene.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
        (tmp/'memorial.md').write_text(memorial(d),encoding='utf-8')
        with (tmp/'render.log').open('wb') as log:
            env=os.environ|{'BLENDER_USER_CONFIG':str(tmp/'blender-config')}
            proc=subprocess.run([binary,'-b','--factory-startup','--python-exit-code','1','--python',str(ROOT/'atlas_render.py'),'--',str(tmp/'scene.json'),str(tmp/'vistas')],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,timeout=600,check=False,env=env)
        if proc.returncode:
            tail='\n'.join((tmp/'render.log').read_text(errors='replace').splitlines()[-18:])
            raise RuntimeError(f'O Blender não concluiu (código {proc.returncode}).\n{tail}')
        files=[tmp/'vistas'/f for f in VIEWS]
        digest=set()
        for f in files:
            with Image.open(f) as img:
                if img.size!=(1920,1080):
                    raise ValueError('Dimensão inesperada: '+f.name)
                img.verify()
            digest.add(hashlib.sha256(f.read_bytes()).digest())
        if len(digest)!=5:raise ValueError('Há perspectivas repetidas. Revise as câmeras.')
        build_pdf(d,files,tmp/'Atlas_3D_Apresentacao.pdf',brand=brand,accent=accent)
        build_plan_svg(d,tmp/'Atlas_3D_Planta.svg',accent=accent)
        build_plan_pdf(d,tmp/'Atlas_3D_Planta.pdf',brand=brand,accent=accent)
        for p in (tmp/'Atlas_3D_Apresentacao.pdf',tmp/'Atlas_3D_Planta.pdf'):
            with p.open('rb') as f:
                if not f.read(5)==b'%PDF-': raise RuntimeError('PDF não validado: '+p.name)
        if (tmp/'blender-config').exists(): shutil.rmtree(tmp/'blender-config')
        tmp.rename(out)
    except BaseException:
        shutil.rmtree(tmp,ignore_errors=True)
        raise
    return out/'Atlas_3D_Apresentacao.pdf'

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('briefing',type=Path);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--blender',default='blender');p.add_argument('--brand',default='Atlas 3D AI')
    p.add_argument('--accent',default='#167C80');a=p.parse_args()
    print(project(json.loads(a.briefing.read_text(encoding='utf-8')),a.out,blender=a.blender,brand=a.brand,accent=a.accent))
if __name__=='__main__': main()
