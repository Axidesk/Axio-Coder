# Otimizar antes de testar e ajustes de valor

## MEDIR O FPS ANTES DE TESTAR MODELAGEM/RENDER

- ANTES de testar qualquer coisa num programa de modelagem/render (Unreal, Blender, 3ds Max, Maya, SketchUp, Revit, Archicad): MEDIR a placa e o fps do programa PRIMEIRO.
- Placa fraca + viewport lenta é problema da cena/presets, não do teste que eu ia fazer - e testar sobre 5fps dá conclusão errada (não se vê o movimento, o gesto cai no sítio errado, a espera estoura e parece que a ferramenta falhou).
- ORDEM OBRIGATÓRIA:
- 1. tool_info_ambiente / nvidia-smi -> VRAM total e LIVRE.
- Regra prática: menos de ~1.5 GB livre numa cena "simples" = preset de fábrica a sufocar a placa.
- 2.
- Medir o fps real do programa (não estimar).
- No Unreal: o MCP/stat, ou perguntar ao utilizador o contador.
- 3.
- Se estiver lento, OTIMIZAR A CENA ANTES de qualquer outra coisa - e o sítio é o `.ini` do projeto (Config/DefaultEngine.ini), nunca o console (o console do Unreal não recebe texto injetado de fora: o Slate expõe o campo "Cmd" como menu, não como caixa de texto; e o toolset do Python do editor tem sandbox, `import unreal` é recusado).
- 4.
- Só depois é que se testa o que ele pediu.
- RECEITA UNREAL UE5 PARA PLACA FRACA: r.RayTracing=False (o template liga RT mesmo em placa sem núcleo de RT), r.Substrate=False, r.DynamicGlobalIlluminationMethod=0 (Lumen off), r.ReflectionMethod=2 (SSR), r.Shadow.Virtual.Enable=0, r.GenerateMeshDistanceFields=False, r.AntiAliasingMethod=2 (FXAA em vez de TSR), r.Shadow.MaxResolution=1024, r.VolumetricFog=0, r.MotionBlurQuality=0.
- Exige fechar e abrir o editor e uma recompilação de shaders na 1a abertura.
- O preço é honesto e diz-se em voz alta: sem Lumen as sombras ficam duras e o ambiente não ilumina as paredes.
- DIZER AO UTILIZADOR o antes/depois em números (MB livres, fps) e o que se perdeu - ele julga pelo efeito prático, não pela lista de CVars.

## AJUSTES DE VALOR SAO DELE (FICHEIRO TXT)

- AJUSTES DE VALOR SAO DELE, NAO MEUS: quando o que falta e afinar um numero (angulo, altura, forca, eixo, sinal) e o valor vive num ficheiro de ajustes lido em tempo real, NAO fico a iterar por tentativa - entrego as chaves no txt com o efeito de cada uma e digo-lhe como mexer.
- Ele ajusta a mao, ve o resultado em 2 segundos e chega onde quer mais depressa do que eu a mandar prints.
- So entro com codigo quando a chave nao existe, quando o eixo/osso esta errado por desenho, ou quando ele pede.
- Corolario: ao acrescentar parametros novos, nascem sempre a 0 (ou -1 = "usa o global") para nunca alterarem o que ja esta aprovado; e a resposta diz em UMA linha onde mexer.
