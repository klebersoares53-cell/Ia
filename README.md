# Atlas 3D AI · Skill de estandes

A Skill transforma o briefing em estudo conceitual de estande: cena
paramétrica, quatro perspectivas e um detalhe feitos no Blender, planta
cotada, memorial e apresentação PDF. A execução é local na máquina selecionada,
sem chave de API ou GPU/TPU obrigatória.

## Para a equipe
1. Baixe [o pacote Atlas 3D AI v0.5.1](dist/Atlas_3D_AI_Skill_0.5.1.zip).
2. Importe a Skill ou carregue o plugin em um ambiente ChatGPT/Codex que ofereça
   instalação de Skills/plugins personalizados. O pacote tem o manifesto e a
   pasta da Skill. Se só for possível importar a Skill, use a pasta
   `skills/atlas-stand`. São necessárias permissões do plano ou do workspace
   para instalação e um computador com Blender para gerar os artefatos.
3. No chat, mande algo como:
   **“Use Atlas 3D AI. Estande fictício 3 × 3 m, altura 2,8 m, frente e
   direita abertas, um balcão, um expositor e portfólio PDF.”**
   Não inclua dados de clientes em espaços públicos.

## Testar por terminal
Com Python 3.10+ e Blender 4.3+ instalados:
```sh
python -m pip install -r requirements-atlas.txt
PYTHONPATH=skills/atlas-stand/scripts python -m unittest discover -s tests -p 'test_*.py' -v
python skills/atlas-stand/scripts/atlas_complete.py \
  skills/atlas-stand/examples/exemplo_ficticio_9m2.json --out entrega-demo
```
O processo exige uma pasta de saída nova. ReportLab monta os PDFs; o
Blender Cycles gera cinco PNG Full HD (1920×1080) com materiais físicos, texturas, iluminação e câmeras em perspectiva, além da cena .blend e GLB quando disponível.

**Limites:** geometrias retangulares e biblioteca paramétrica de elementos.
O PDF é conceitual. Alvará, estabilidade, elétrica, segurança contra incêndio,
acessibilidade e manual do evento exigem validação profissional.
O workflow histórico `atlas-render.yml` permanece separado desta entrega.
