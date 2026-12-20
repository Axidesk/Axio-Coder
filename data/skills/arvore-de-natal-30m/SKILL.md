---
name: arvore-de-natal-30m
description: "O caderno de encargos da arvore de Natal de 30 m: leitura da imagem-alvo, o nucleo generico da geometria e as armadilhas medidas."
author: Axio Coder
---
REFERENCIA PERMANENTE (2026-09-18, atualizada 2026-09-21). O modelo ATUAL e `gerados/arvore/arvore_v4.ifc` (casca facetada com flocos vazados na propria chapa, 148 k triangulos, 5,76 MB, 0 avisos); o `arvore_v2.ifc` e o `arvore_v3.ifc` ficam no disco como versoes anteriores para comparar. Esta nota guarda o caderno de encargos do desenho, o nucleo generico e as armadilhas de medicao - tudo o que continua valido entre iteracoes.

## NUNCA APAGAR (sao as ENTRADAS)
`gerados/arvore/imagens/WhatsApp Image 2026-09-11 at 17.51.30.jpeg` (a forma) e `gerados/arvore/Arvore_Giratoria_30m_Memorial_Preliminar.pdf` (a escala e o caderno de encargos).

## LEITURA DA IMAGEM-ALVO (o caderno de encargos do desenho)
Render de marketing com setas e legendas, ceu azul-escuro, iluminacao noturna. As legendas SAO requisitos: "estrutura com paineis inclinados" / "revestimento em metal com acabamento premio dourado" / "estrela em 3D com LEDs e efeito especial" / "flocos de neve, estrelas e padroes luminosos em LED, com variacao de cores (branco quente e branco frio)" / "iluminacao em cascata com efeito de movimento" / "base fechada e reforcada para o sistema giratorio, sem entrada no centro".
1. ESTRELA 3D multiponta cristalina com LEDs, bicos compridos a irradiar em 3D (familia "estrela de Moravia"), assente num MASTRO fino dourado que desce ate ao vertice do cone. NAO e um poligono plano extrudado - e um solido espetado. AINDA E O PONTO MAIS FRACO DO MODELO (2026-09-21).
2. CORPO: cone FACETADO (nunca liso). Cada painel e um PLANO com angulo proprio - um vira a face para ca, o seguinte para la - e as arestas entre eles sao duras. Costelas/batentes dourados SALIENTES a toda a altura, a convergir para o topo. Painel fino translucido RECUADO em relacao a costela: e o recuo que da a "profundidade e brilho" da legenda. Sem curva nenhuma na base. DESLOCAR NAO INCLINA - numa geratriz conica, mover um painel ao longo da normal deixa-o tangente a MESMA superficie (foi o erro da v2, que ficou lisa); o angulo proprio sai de `malhas.rodar`.
3. FLOCOS: flocos de neve em GRADE sobre cada painel, em linhas horizontais, MAIORES em baixo e MENORES em cima. Na referencia NAO sao pecas 3D coladas por cima: sao o RECORTE da propria chapa (a luz e interna e passa entre eles) -> `malhas.placa_vazada`. Na v4 sao 408 celulas vazadas de 15 tipos com tamanhos que se repetem; a v2 tinha o espalhamento certo e o erro dela foi fazê-los em 3D em vez de os entalhar na chapa.
4. BASE: tambor baixo e facetado, com MOTIVO DE ESTRELA DE 8 PONTAS (rosa-dos-ventos) dourado no centro de cada face e juntas verticais iluminadas; CORNIJA saliente no topo do tambor e plinto na base. O utilizador (2026-09-18) diz que na referencia a base e MAIS LARGA do que o memorial sugere (10-12 m) e que e essa largura que a torna esbelta - remedir contra a imagem antes de fixar, nao herdar do memorial. Na v4 o tambor alarga para o chao (raio 10,35 -> 8,90) acompanhando a inclinacao do cone.
5. Iluminacao em cascata e anel de vegetacao ao nivel do chao.
6. FLOCOS, gravidade: o utilizador quer os flocos A SERIO (cada um com a sua dimensao, como na imagem) mesmo que sejam ~1500 pecas. O plano B medido e o `IfcMappedItem` (uma geometria partilhada por mil instancias).

## NUCLEO GENERICO (nao apagar)
- `geometry/pecas.py` - modelo neutro (Perfil 2D + Extrusao/Revolucao) e `volume_previsto()` por Pappus. Caminho do SOLIDO ANALITICO, o unico que da STEP exato.
- `geometry/casca.py` - o cone dividido em sectores (painel e costela a alternar) e aneis, com perfil de relevo; `Casca` agrupa e da `ponto(s,z)`, `cantos(...)` e `alturas()`. Tem nota propria: a LEI DA PLANICIDADE. Serve qualquer torre, agulha ou casca facetada.
- `geometry/malhas.py` (so 3D) - tronco, anel, toro, tubo, prisma_entre(N lados), prisma_de_contorno, orientar_contorno, expandir_contorno, caixa, caixa_orientada, piramide, faixa, estrela, placa_vazada, retangulo_2d, rodar (da o angulo proprio a um painel), repartir (N posicoes com escala), somar, volume_com_sinal, orientada, malha_fechada (toda a aresta em exactamente 2 faces), resumo, ponto_na_face. Convencao: volume com sinal POSITIVO = faces viradas para fora.
- `geometry/poligonos.py` (2D, nasceu do corte do malhas.py) - `pares_fechados`, `triangular` (ear clipping puro) e `triangular_com_vaos(externo_2d, buracos_2d)` - a PORTA DE ENTRADA de uma face plana com vaos: limpa e orienta os aneis, valida os vaos e ESCOLHE o algoritmo pela forma do contorno (convexo -> Delaunay filtrada pelo shapely; concavo -> ear clipping), com a AREA como juiz unico. Devolve (pontos, aneis, triangulos).
- `geometry/raster.py` - o z-buffer por pixel (motor numba + caminho vetorizado de rede). Substituiu a ordenacao por profundidade media.
- `geometry/montagem.py` - `Montador`: arvore espacial (projeto/terreno/edificio/niveis), materiais, psets, grupos, documento, classe IFC por peca, escrita e `validar()`. E O ESCRITOR DE IFC DE MALHA.
- `geometry/exportador_ifc.py` / `exportador_step.py` - caminho do solido analitico (cadquery/OpenCASCADE no STEP).
- `geometry/vista.py` - o OLHO (nota propria) + `tools/vision.py:tool_ver_imagem`.
- `geometry/catalogo.py` - `MODELOS = {}`, vazio DE PROPOSITO: e o ponto de extensao.
- `tools/modelagem.py` - `tool_gerar_modelo` (uma ferramenta, sem nome de modelo) + `EXPORTADORES` (formato -> escrever/medir/validar/abre_em).

PENDENTE DE CONSOLIDACAO, a decidir com o utilizador:
- `exportador_ifc.py` e `montagem.py` escrevem os DOIS IFC (o primeiro so com perfis extrudados/revolucoes, o segundo com malhas + arvore espacial + materiais). O desenho limpo e o Montador aceitar tambem uma `Peca` e ficar a ser o unico escritor de IFC.

## PROIBIDO (regra do utilizador)
Nenhum modulo ou ferramenta especifica de modelo dentro do nucleo, e nenhuma `tool_gerar_arvore`. Durante a iteracao, scripts de bancada na RAIZ sao permitidos; no fim consolidam-se as TECNICAS genericas nos modulos acima e o que for so da arvore morre com ela. Teste de decisao para o que e generico: o nome refere este modelo? o corpo tem medidas/angulos/contagens que so fazem sentido nele? Se sim -> script. A regra esta nas INSTRUCOES PERMANENTES (`ai/instructions.py:DIRETRIZ_FERRAMENTAS_GENERICAS`), nao so aqui.

## ARMADILHAS QUE CONTINUAM VALIDAS (nao repetir a medicao)
- ifcopenshell 0.8.5 (pip): `create_shape` devolve VAZIO nos 4 kernels (`has_occ` False); medir SEMPRE pelo `geom.iterator` + `ifcopenshell.util.shape.get_volume`.
- UNIDADES (forma CORRETA, medida): `ifcopenshell.api.run("unit.assign_unit", modelo, length={"is_metric": True, "raw": "METERS"})`. Sem isto o ficheiro nasce em MILIMETROS. O `raw` NAO e argumento de topo - `raw="METERS"` levanta `TypeError`.
- `ifcopenshell.api.unit` nao e acessivel como atributo sem correr algo do modulo (import preguicoso): `inspect.signature(...)` levanta `AttributeError`.
- STEP: nada de `transformShape` com rotacao (non-orthogonal GTrsf); usar `cq.Workplane(cq.Plane(origin, xDir, normal))`.
- O viewer le `vendor/viewer/dist/` (empacotado por esbuild): editar `js/viewer/**` so vale depois de `npm run build:viewer`. As abas guardam o modelo EM MEMORIA: ficheiro regerado so aparece depois de `acao='recarregar'`.
- IFC tem tesselagem (~0,013% abaixo da formula nas revoluces); STEP poliedrico fecha ao bit.
- `norma(ponto)` inclui o z; o raio de um ponto e `hypot(x, y)`.
- O `Montador` indexa materiais pelo NOME: passar a entidade devolvida por `material()` para `peca()` nao escreve estilo NEM associacao - ficheiro sem cor e com validacao a dizer 0 avisos.
- A ponte de um vao vai SEMPRE ao contorno EXTERNO, nunca de vao para vao (inverte a travessia e o volume deixa de bater). O volume e a prova de uma triangulacao, nao a contagem de triangulos.
- TRIANGULACAO COM VAOS (MEDIDO 2026-09-21): a Delaunay filtrada fecha ao bit em contorno CONVEXO (0,0000000 % de desvio no volume, de 0 a 7 vaos, malha fechada) mas deixa area por cobrir em contorno CONCAVO (1,1 a 1,8), e tentar fechar com pontos novos nao converge (10 iteracoes, ainda 1,9e-3, e o `difference` acaba a rebentar). Por isso a escolha e por CONVEXIDADE, com a area como juiz - nunca um caminho so.
- O limite do ear clipping e GEOMETRICO, nao numerico: cada vao entra na travessia por uma fenda de largura zero e as fendas cruzam-se entre si. Medido: hexagonos pequenos e afastados passam em 3 vaos; 3 flocos de 6 pontas, 3 retangulos ou 4 vaos de 12 pontos travam; a partir de 5 falha antes de haver ponte livre.
- Fechar NAO e estar orientada: uma malha pode fechar (todas as arestas em 2 faces) e ter a travessia trocada, dando 1/3 do volume e as faces viradas para dentro. Medir SEMPRE o volume com sinal.
- Ear clipping falha em silencio sem tres cuidados: limite de tentativas que nao encolhe, pontos consecutivos coincidentes limpos (`_sem_repetidos`), e so os vertices REFLEXOS invalidam uma orelha.
- Face grande concentrica fura as vizinhas se a pintura ordenar por profundidade media - RESOLVIDO em 2026-09-21 pelo z-buffer (`raster.py`). A primitiva certa para uma face continua a ser `malhas.faixa` (grelha), nunca um leque.
- `vista._base_camera` tinha o sinal da elevacao trocado: toda a vista com elevacao positiva olhava de BAIXO. Corrigido em 2026-09-21.
- O `escola.ifc` da pasta `gerados/` NAO foi gerado por mim: e o RST Advanced Sample Project da Autodesk (Revit 24.3.10.22). Nao serve de comparacao de qualidade.
