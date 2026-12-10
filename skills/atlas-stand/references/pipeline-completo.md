# Motor completo 0.5.1
Dependências: Python 3.10+, Pillow, ReportLab e Blender 4.3+ no PATH.
Use scikit-learn apenas para o módulo de triagem local; no chat a IA que recebe
o briefing já pode normalizar texto e anexos diretamente. Sem chave de API.

## Exemplo verificável
```sh
python scripts/atlas_complete.py examples/exemplo_ficticio_9m2.json --out entrega-nova
```
O comando cria cena JSON/Blender, cinco PNG de 1920×1080 feitos da mesma cena,
memorial técnico preliminar, planta cotada PDF/SVG e uma apresentação PDF.
O GLB só é entregue se o exportador realmente o gravar. A versão 0.5 não
garante USDZ; o exportador da versão anterior foi mantido como fluxo separado.

Nenhuma pasta existente é sobrescrita. O Blender roda na CPU, não precisa de TPU. O Cycles usa materiais físicos, texturas procedurais, fontes de luz de área e câmeras de perspectiva com enquadramento calculado. O pavilhão fictício é contexto de apresentação, não entra na planta nem no GLB. As cinco vistas têm resolução nativa de 1920 × 1080. O resultado depende do detalhamento do modelo, materiais e logos fornecidos; não descreva como foto real ou projeto executivo.
Perceba que malhas paramétricas são representações conceituais, não desenhos
executivos ou comprovação de circulações normativas. O motor explicita o que
não coube ou não foi modelado. Não invente medidas, logotipos, preços, materiais
nem aprovação técnica.

Os layouts podem ter faces abertas na frente, direita, fundo e esquerda
(a geometria é retangular). O padrão do PDF é neutro e aceita rótulo e cor da
marca com `--brand` e `--accent`. Para apresentação no template institucional
com logos/portfólio privados, preserve o fluxo separado de apresentação
da Sucesso. Não combine ativos de uma empresa com os de outra.
