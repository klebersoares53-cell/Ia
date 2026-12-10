"""Structural tests with synthetic images and a fictitious 3×3 m corner booth."""
import json
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw

from atlas_pdf import build_pdf, build_plan_pdf, build_plan_svg

SCENE = {
 "volume":[3,3,2.7],
 "briefing":{"nome":"Estande Aurora | estudo visual","cliente":"Empresa Fictícia","evento":"Feira de Demonstração","faces_abertas":["frente","direita"],
             "itens":["balcão","expositor"], "materiais":["MDF"], "observacoes":"Conferir com o manual de montagem."},
 "objetos":[
  {"nome":"Piso","colecao":"Piso","centro":[1.5,1.5,0.05],"dimensoes":[3,3,.1],"forma":"box"},
  {"nome":"Parede de fundo","colecao":"Estrutura","centro":[1.5,2.95,1.2],"dimensoes":[3,.1,2.4]},
  {"nome":"Balcão","colecao":"Atendimento","centro":[.8,1.1,.5],"dimensoes":[.8,.4,1]},
  {"nome":"Mesa","colecao":"Atendimento","centro":[1.8,2.1,.5],"dimensoes":[.5,.5,1],"forma":"cylinder"}],
 "quantitativos":{"area_bruta_m2":9,"componentes_geometricos":4},
 "avisos":["Estudo preliminar. Validar fixação e estabilidade."]
}

def create_fixture(directory):
 d=Path(directory); d.mkdir(parents=True,exist_ok=True); paths=[]
 for i,col in enumerate(("#315369","#86A5B5","#546761","#233D55","#29717E")):
  im=Image.new("RGB",(1100,619),col); draw=ImageDraw.Draw(im)
  draw.polygon([(70+i*12,485),(230,240+i*48),(870,145),(1010,484)],fill="#D1DFE4")
  draw.rectangle((255+i*30,270-i*16,410+i*30,460),fill="#304A59")
  draw.ellipse((580+i*35,330-i*15,790+i*19,450-i*15),fill="#0D2239")
  p=d/f"vista-{i+1}.png"; im.save(p); paths.append(p)
 return paths

def page_count(p):
 if shutil.which('pdfinfo'):
  val=subprocess.check_output(["pdfinfo",str(p)],text=True)
  return int(re.search(r"^Pages:\s+(\d+)",val,re.M)[1])
 return len(re.findall(rb"/Type\s*/Page\b",p.read_bytes()))

class AtlasPdfTest(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.dir=Path(self.temp.name)
  self.renders=create_fixture(self.dir)
 def tearDown(self): self.temp.cleanup()
 def test_pdf_plan(self):
  pdf=build_pdf(SCENE,self.renders,self.dir/"apresentacao.pdf",brand="Marca Exemplo",accent="#E4A347")
  self.assertEqual(page_count(pdf),9)
  pp=build_plan_pdf(SCENE,self.dir/"planta.pdf")
  self.assertEqual(page_count(pp),1)
  svg=build_plan_svg(SCENE,self.dir/"planta.svg")
  ns={"s":"http://www.w3.org/2000/svg"}
  root=ET.parse(svg).getroot()
  labels=[x.text for x in root.findall(".//s:text",ns)]
  self.assertEqual(labels.count("3 m"),2)
  self.assertIn("Área: 9 m²",labels)
  self.assertIn("frente, direita",labels)
  self.assertEqual(len([x for x in root.findall(".//s:line",ns) if "stroke-dasharray" in x.attrib]),3)
 def test_duplicate_and_bounds_rejected(self):
  with self.assertRaisesRegex(ValueError,"repetidas"): build_pdf(SCENE,self.renders[:4]+self.renders[:1],self.dir/"bad.pdf")
  with self.assertRaisesRegex(ValueError,"cinco"): build_pdf(SCENE,self.renders[:4],self.dir/"bad.pdf")
  moved=json.loads(json.dumps(SCENE)); moved["objetos"][0]["centro"][0]=0
  with self.assertRaisesRegex(ValueError,"excede"): build_plan_svg(moved,self.dir/"bad.svg")
 def test_long_memorial(self):
  s = json.loads(json.dumps(SCENE)); s["avisos"] += ["Detalhe de validação técnica. Verifique sempre com responsável técnico." for i in range(26)]
  p = build_pdf(s,self.renders,self.dir/"estendido.pdf")
  self.assertGreater(page_count(p),9)

if __name__=="__main__":unittest.main()
