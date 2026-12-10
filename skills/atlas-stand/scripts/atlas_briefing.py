"""Assistente de triagem para Atlas 3D AI v0.4.0; sem serviços externos."""
import re
import unicodedata
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

EXEMPLOS = {
    'balcao': ['balcao de atendimento para a recepcao dos visitantes', 'bancada para credenciamento e recepcao', 'recepcionar convidados no ponto inicial'],
    'deposito': ['deposito fechado para guardar caixas e materiais', 'estoque reservado para armazenar brindes e amostras', 'guardar o material extra em local trancado'],
    'expositor': ['expositor de produtos com prateleiras e nichos', 'mostrar produtos em uma vitrine iluminada', 'demonstracao de amostras no mostruario'],
    'led': ['iluminacao de destaque com fita led embutida', 'logo retroiluminado e luz indireta na testeira', 'efeito de luz no perimetro superior da fachada'],
    'mesas': ['mesas para conversar e fazer reunioes', 'espaco para negociacoes sentadas com clientes', 'area de reuniao com mobiliario para conversas'],
    'tv': ['tv ou monitor para exibir videos institucionais', 'tela para passar um filme da empresa', 'mostrar video institucional em display'],
}
VOCAB = {
    'piso': ('piso',), 'paredes': ('parede', 'paredes'), 'testeira': ('testeira',),
    'balcao': ('balcao', 'balcoes'), 'deposito': ('deposito', 'depositos'),
    'mesas': ('mesa', 'mesas'), 'cadeiras': ('cadeira', 'cadeiras'),
    'tv': ('tv', 'televisao'), 'led': ('led',), 'expositor': ('expositor', 'expositores'),
    'jardim': ('jardim',),
}
FACES = ('frente','direita','fundo','esquerda')
NUM = r'[0-9]+(?:[.,][0-9]+)?'
METROS = r'(?:m|metros?)'
NEG = re.compile(r'\b(?:sem|dispensar|excluir|remover|nao)\b')
def norm(x):
    return ''.join(c for c in unicodedata.normalize('NFD', x.casefold()) if unicodedata.category(c) != 'Mn')
def number(x): return float(x.replace(',', '.'))
def dimension(s, field):
    return {number(v) for v in re.findall(r'\b'+field+r'\s*(?:[:=]|de)?\s*('+NUM+r')\s*'+METROS+r'\b',s)}
def analyze(texto):
    if not isinstance(texto, str) or len(texto)>12000: raise ValueError('Use um briefing de até 12.000 caracteres.')
    s = norm(texto)
    values = {k: dimension(s, k) for k in ('largura','profundidade','altura')}
    # Só aceita medidas rotuladas para não confundir dimensões de móveis com as do estande.
    area_informada = {number(x) for x in re.findall(r'\barea\s*(?:[:=]|de)?\s*('+NUM+r')\s*m[²2]',s)}
    fields = {k: next(iter(v)) for k,v in values.items() if len(v)==1 and next(iter(v))>0}
    pend = [f'Confirmar {k} do estande (em m).' for k in values if k not in fields]
    labels = {
      k: (m.group(1).strip() if (m:=re.search(r'^\s*'+k+r'\s*:\s*([^\n;]+)',texto,re.I|re.M)) else '')
      for k in ('nome','cliente','evento')
    }
    pend += [f'Informar {k}.' for k,v in labels.items() if not v]
    if {'largura','profundidade'} <= fields.keys():
        fields['area'] = round(fields['largura']*fields['profundidade'], 4)
    if len(area_informada)>1 or area_informada and 'area' in fields and any(abs(x-fields['area'])>.01 for x in area_informada):
        pend.append('Área declarada incompatível com as medidas: revisar antes de exportar.')
    face_line = re.search(r'^\s*faces abertas\s*:\s*([^\n;.]+)',s,re.M)
    faces = [f for f in FACES if face_line and not NEG.search(face_line.group(1)) and re.search(r'\b'+f+r'\b',face_line.group(1))]
    if not faces: pend.append('Informar faces abertas: frente, direita, fundo ou esquerda.')
    lines = [x.strip() for x in re.split(r'[;\n!?]|(?<=[a-z])\.\s+',s) if x.strip()]
    def has(line, aliases): return any(re.search(r'\b'+a+r'\b',line) for a in aliases)
    items=set(); flagged=set()
    for line in lines:
        hits={k for k,v in VOCAB.items() if has(line,v)}
        (flagged if NEG.search(line) else items).update(hits)
    items-=flagged
    inferred = {}
    queries = [q for q in lines if len(q.split())>=3 and not NEG.search(q) and not re.match(r'^(nome|cliente|evento|faces abertas|largura|profundidade|altura|area)\b',q)]
    labels_ai = [k for k,v in EXEMPLOS.items() for _ in v]
    training = [x for v in EXEMPLOS.values() for x in v]
    if queries:
        model=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),sublinear_tf=True)
        mat=model.fit_transform(training)
        for sc in cosine_similarity(model.transform(queries),mat):
            k=labels_ai[int(sc.argmax())]
            score = float(sc.max())
            if score>=.27 and k not in items|flagged:
                inferred[k]=max(inferred.get(k,0),score)
    draft={**labels,**fields,'faces_abertas':faces,'itens':sorted(items)}
    return {'briefing':draft,'pendencias':pend,'itens_revisar':sorted(flagged),
            'sugestoes_ia':[{'item':k,'similaridade':round(v,2)} for k,v in sorted(inferred.items(),key=lambda p:(-p[1],p[0]))],
            'exportavel': not pend and not flagged,
            'uso':'Triagem preliminar; sugestões nunca entram automaticamente no briefing.'}

def approved_briefing(result, approved=()):
    """Exporta apenas itens confirmados; o motor paramétrico valida o layout."""
    if not result['exportavel']:
        raise ValueError('Revise as pendências e os itens com negação antes de exportar.')
    b=dict(result['briefing'])
    suggestions={x['item'] for x in result['sugestoes_ia']}
    if not set(approved)<=suggestions:
        raise ValueError('Aprovação contém itens não sugeridos.')
    b['itens']=sorted(set(b['itens'])|set(approved))
    return b
