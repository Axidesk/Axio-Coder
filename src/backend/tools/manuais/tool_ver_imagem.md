# tool_ver_imagem

Entrega ao modelo uma imagem, uma pagina de PDF ou um modelo 3D desenhado. O que
ficou no esquema e o efeito e o formato de cada valor; a prova e as armadilhas
ficam aqui.

## O QUE ELA FAZ, POR INTEIRO

Entrega a VOCE como imagem um ficheiro do projeto, seja ele uma imagem (png, jpg,
gif, webp, bmp, ico), uma PAGINA de um PDF ('pagina') ou um MODELO 3D (.ifc, ou
malha stl/obj/ply/glb) desenhado dos angulos que pedir em 'vista'. Use-a para
olhar para um icone, um esquema, uma prancha ou um desenho de referencia, e para
CONFERIR com os olhos o modelo que acabou de gerar: a medicao prova que a
geometria saiu como pediu, so o olho prova que era a geometria certa. Num modelo
3D, 'focar' isola as pecas cujo nome ou classe contenham um texto (ex: 'estrela').

## 'cima' - por que existe

O desenhador e Z-para-cima (IFC, CAD) e o three.js/glTF e Y-para-cima: sem isto um
busto .glb sai DEITADO e o julgamento sai ao contrario do verdadeiro. Vazio decide
pela extensao (.glb/.gltf -> y) e a legenda diz sempre qual foi usada - se o
desenho aparecer deitado, repita com o outro valor.

## 'regiao' - o teto de ~800x800

A imagem inteira chega ao modelo dentro de um teto de ~800x800 px equivalentes e
um texto de 8 px de altura desaparece la dentro, enquanto o mesmo texto recortado
e ampliado fica legivel. E por isso que 'regiao' e' o caminho para LER letra
pequena. Num modelo 3D a regiao e ignorada.

## 'ampliar' e 'perfil'

A ampliacao nao inventa detalhe nenhum: torna grande o que ja la esta. O 'perfil'
devolve, junto da imagem, a leitura NUMERICA dela (variancia por linha e por
coluna, quantas linhas e colunas sao constantes) e um aviso quando um dos eixos tem
variacao ~0 - e o que denuncia uma projecao colapsada ou invertida sem gastar tres
tentativas a olhar.

## 'comparar_com'

Caminho de uma imagem de referencia (foto, render, prancha). Cada vista sai LADO A
LADO com ela, a referencia a esquerda - e a forma de julgar semelhanca sem alternar
entre duas imagens. Use sempre que estiver a modelar a partir de uma referencia
visual.
