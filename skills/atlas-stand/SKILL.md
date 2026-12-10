---
name: atlas-stand
description: Converte briefings de estandes em estudo 3D conceitual com cinco vistas, planta cotada, memorial e PDF no mesmo chat.
---

# Atlas 3D AI 0.5.1

Use quando receber um briefing de estande com pedido de layout, vistas,
planta, memorial ou apresentação. Leia texto e anexos autorizados. Use a IA
do chat para identificar nome, cliente, evento, medidas em metros, faces
abertas, materiais, cores e itens. Registre quantidades comunicadas.
Não invente medidas ou nomes. Se faltar um dado indispensável, faça uma
pergunta objetiva. Não envie dados privados a serviços externos.

1. Normalize os dados no formato de `references/briefing.schema.json`.
   Não peça ao usuário que escreva JSON. Valide área, dimensões e faces;
   se não há certeza sobre um item, pergunte ou marque como pendência.
2. Execute `python scripts/atlas_complete.py briefing.json --out pasta_nova`
   em ambiente com Python 3.10+, Pillow, ReportLab e Blender 4.3+.
   O trabalho pode rodar em CPU, sem Kaggle nem chave de API.
3. Gere obrigatoriamente as cinco imagens Full HD nativas (1920 × 1080, 16:9) da mesma cena: perspectiva principal, outra diagonal elevada, vista de entrada, vista lateral e detalhe exclusivo. Preserve geometria, quantidade, posições e logotipos autorizados. Confira as imagens, a planta, o memorial e todas as páginas do PDF. Use
   os avisos do motor para identificar itens que não couberam ou não foram
   modelados. Marque o resultado como estudo conceitual: não atesta engenharia,
   dimensões de uma montagem real ou conformidade com o manual do evento.
4. Entregue o PDF, planta e, quando útil, o .blend/.glb realmente gerado.
   Não afirme que produziu um artefato se o host não conseguiu executá-lo.

Consulte `references/pipeline-completo.md`. O caso fictício reproduzível está
em `examples/exemplo_ficticio_9m2.json`. O motor aceita formatos retangulares e
faces configuráveis; não oferece formatos curvos, aprovação técnica, orçamento
automático, render fotorrealista garantido nem suporte irrestrito de mobiliário.
