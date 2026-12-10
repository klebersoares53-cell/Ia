import json
from atlas_briefing import analyze
base = """Nome: Estudo 30
Cliente: Empresa Fictícia
Evento: Feira de Demonstração
Largura: 5 m; profundidade: 6 m; altura: 4 m; área: 30 m²
Faces abertas: frente e direita
Queremos mostrar produtos em uma vitrine iluminada.
Uma bancada para credenciamento e recepção.
Piso e cadeiras.
"""
r=analyze(base)
assert r['exportavel'] and r['briefing']['area']==30
assert r['briefing']['faces_abertas']==['frente','direita']
assert set(r['briefing']['itens'])=={'piso','cadeiras'}
assert {'expositor','balcao'} <= {i['item'] for i in r['sugestoes_ia']}
assert not analyze(base.replace('30 m²','45 m²'))['exportavel']
assert not analyze(base.replace('5 m','0 m'))['exportavel']
assert not analyze(base+'\nLargura: 8 m')['exportavel']
assert not analyze(base.replace('altura: 4 m','sem altura definida'))['exportavel']
q=analyze(base+'\nSem balcão ou TV.')
assert {'balcao','tv'} == set(q['itens_revisar']) and not q['exportavel']
assert not {'balcao','tv'} & {i['item'] for i in q['sugestoes_ia']}
assert not analyze('olá tudo bem')['exportavel']
print(json.dumps(r,ensure_ascii=False,indent=2))
