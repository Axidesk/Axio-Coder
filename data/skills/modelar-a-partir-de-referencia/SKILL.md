---
name: modelar-a-partir-de-referencia
description: "Instrumenta a modelagem a partir de uma referencia visual: medir a malha, a convencao de eixos e o que decidir ANTES de desenhar. Usar ao modelar a partir de foto, prancha ou IFC de referencia."
author: Axio Coder
---
REESCRITA A 2026-09-27 (2a versao). Nasceu dos oito atritos que o agente acumulou a modelar um avatar (camera+audio) noutro projeto. Nao e modelagem de um modelo: e a instrumentacao que faz QUALQUER modelagem a partir de referencia caber em metade das chamadas - e a lista do que decidir ANTES de desenhar.

## 1. tool_medir_malha (src/backend/tools/malha.py) + geometry/inspecao.py
Le .obj/.glb/.gltf/.stl/.ply/.3mf/.off e devolve, TUDO MEDIDO: caixa por eixo + eixo mais longo, centro, pecas LIGADAS por arestas (uniao de conjuntos), eixos principais (PCA) e - com 'rodar' - grava uma copia rodada, medindo antes e depois.
- Armadilha vencida: um ficheiro que repete o vertice em cada triangulo daria UMA PECA POR FACE. A uniao e feita sobre vertices SOLDADOS por coordenada arredondada (CASAS=6). Provado: 2 cubos separados -> 2 pecas de 12 faces; malha duplicada byte a byte -> continua 2; dois cubos a partilhar UM canto -> 1 peca.
- Provado tambem: volume do cubo 2x2x2 = 8.0; PCA de caixa alta devolve o eixo Y com 6.0; 'rodar=x:90' numa caixa 2x6x4 grava um ficheiro que, LIDO DE VOLTA DO DISCO, mede 2x4x6. 'rodar' aceita varias separadas por ';' (ex: 'x:-90;z:90').
- E isto que responde "o que e este pedaco aceso?" sem adivinhar por sombra: num busto do three.js (LeePerrySmith.glb, 9279 vertices, 17684 triangulos) os 15 componentes sao cabeca+ombros 7646, boca x2, olhos x6 (globo+palpebras+pestanas) e ombros x2 - as "duas bolas" que se viam eram os GLOBOS OCULARES do proprio modelo.

## 2. A convencao de eixos escrita na ferramenta (vista.py + vision.py)
O DESENHADOR E Z-PARA-CIMA e o three.js/glTF e Y-PARA-CIMA. Sem isto um busto .glb sai DEITADO e o veredicto sobre a orientacao sai ao contrario do verdadeiro - a armadilha mais cara do outro projeto.
- tool_ver_imagem ganhou 'cima' ('y'/'z'); vazio decide pela extensao (.glb/.gltf -> y) e a LEGENDA DIZ SEMPRE qual foi usada, o motivo, e a caixa medida no ficheiro.
- PROVA DISCRIMINANTE: a MESMA malha desenhada de frente da 518x951 px com cima='y' (DE PE) e 861x575 px com cima='z' (DEITADA). O teste apanha o sentido, nao so a magnitude.
- DECISAO: NAO existe um segundo renderizador. O pedido era "um renderizador proprio em Python com a convencao do motor"; estender o desenhador que ja existe com uma convencao declarada resolve o mesmo sem deixar duas verdades sobre o mesmo modelo.

## 3. A busca deixou de ler lixo (busca_texto.py e file_service.py)
Havia TRES pares de listas (busca_texto, file_service, file_service de novo) a dizer o que e binario e o que e pasta de build - e a da busca nao tinha audio/video/office. Foi por isso que uma busca no outro projeto estourou os 10s a varrer data/media.
- Agora ha UMA fonte: busca_texto.EXTS_BINARIAS (75 extensoes, com .mp3/.wav/.m4a/.mp4/.pdf/.docx/.xlsx/.glb/.wasm e o resto) e busca_texto.PASTAS_IGNORADAS; file_service.PASTAS_FORA_DA_BUSCA/EXT_FORA_DA_BUSCA passam a derivar delas (uma so lista, dois nomes de uso).
- PROVA: num temp com data/media/voz.mp3 e entrevista.wav cheios da marca, a busca encontrou a marca SO em notas.md. Discriminador: com o filtro de ontem, .mp3/.wav/.mp4/.m4a/.pdf/.docx/.xlsx/.glb apareciam como "lido"; hoje sao todos saltados (notas.md e index.js continuam a ser lidos).
- ARMADILHA: NAO pus 'vendor' na lista. Neste projeto ha CODIGO MEU em src/frontend/vendor/viewer/leitores/ (o leitor de IFC) - ignorar vendor tirava-me a busca a codigo que eu edito a serio. So entra o que e mesmo artefato de build.
- As listas do LISTAR (resumo_entradas/_DIRS_FORA_DA_LISTAGEM) ficaram de FORA desta unificacao de proposito: esconder .pdf/.docx de uma listagem de pasta esconderia os documentos que o utilizador quer ver. A lista da busca pode ser larga; a da listagem tem de ser curta.

## AS LICOES DE FORMA (o que decidir ANTES de desenhar uma cabeca)
- GEOMETRIA, NAO TINTA. Cinco rodadas a melhorar perfis, relevos e opacidades num objeto que nao tinha a forma certa: quando a malha passou a ser humana, tudo o que ja estava feito comecou a funcionar. Antes de afinar acabamento, confirme que a forma existe.
- SUPERFICIE DE REVOLUCAO nao cria cavidade (a orbita do olho e uma cova) e os polos convergem (e dai o bico no topo). Nao ha numero que arranje isso - muda-se a geometria.
- MEDIR A REFERENCIA ANTES DE MODELAR. Foi medir a foto ao pixel que disse "o olho esta a 60% do topo da cabeca" e que o modelo dele tinha 32%: faltava o cofre craniano inteiro. A intuicao errou por 28 pontos percentuais e custou 48 chamadas.
- O SENTIDO DO EIXO DECIDE-SE PELA ANATOMIA, NAO PELA ALGEBRA: [-y,+x,z] e [-y,-x,z] parecem iguais e um deles poe o busto de cabeca para baixo. O eixo mais largo de um busto sao os OMBROS: tem de cair em Y negativo.
- Procrustes/SVD entre a mesma malha com ordem diferente decide QUAL eixo casa com QUAL; nunca o sentido (devolve matriz limpa com os sinais trocados).
- DETECAO NAO E DESENHO: a malha do MediaPipe (468-478 pontos) e densidade de deteccao, nao de desenho - teto de detalhe baixo para um rosto grande. Para densidade a serio o caminho e subdivisao (Loop subdivision), que multiplica por 4x por nivel.
- WebGL: print de aba em segundo plano sai preto (o Chromium estrangula o desenho) e readPixels fora da tarefa do render devolve zeros sempre.

## O QUE FICA POR FAZER (e por que)
- BLENDER (bpy headless): e a FASE 5 do plano combinado com o utilizador. A via esta confirmada: UI Automation num viewport 3D nao serve (canvas opaco, zero controlos); o caminho e 'blender --background --python script.py'.
- tool_extrair_malha (MediaPipe Face Mesh sobre uma imagem): NAO vale a pena agora, e a razao e a licao do proprio projeto que a pediu - os 468 pontos sao densidade de deteccao (teto baixo) e o que resolveu o avatar foi uma malha humana real, nao a extraida. Exigiria dependencia nova (@mediapipe/tasks-vision, que nao esta no package.json), uma pagina do Chromium com WASM+canvas, uma rota e a malha canonica de 46 KB como queda quando o detector nao encontra rosto. Fica descartado ate haver um caso em que a anatomia DAQUELA imagem seja o que interessa.
- tool_encaixar_malha: descartado - o que dava (matriz MEDIDA, nunca adivinhada) ja sai de tool_medir_malha (PCA + caixa + rodar com prova).
- Malha canonica em data/malhas/canonical_face_model.obj: e dado, nao codigo, e so faz sentido com o ponto acima.

## COMO SE USA
Antes de modelar a partir de referencia: tool_medir_malha no ficheiro de partida (o que la esta, quantas pecas, que eixo e o mais longo) e tool_ver_imagem com cima= explicito quando a malha vier de outro motor. Medir a malha ANTES de a olhar evita as cinco rodadas a afinar tinta num objeto que nao tinha a forma.
