---
name: desenhar-em-app-nativa
description: Desenha dentro de um programa nativo do Windows (traco, polilinha, arrasto do rato) pela ferramenta de janelas. Usar quando for preciso desenhar no Paint, no Photoshop ou em qualquer app que nao seja browser.
author: Axio Coder
---
MEDIDO A 2026-09-17, desenhando um foguete no Paint (mspaint.exe do Windows 11) com tool_operar_janela. Responde a "como se desenha dentro de uma app nativa" sem inventar.

RECEITA (tudo por nome, so o traco e gesto):
 1. `abrir alvo='mspaint'` -> devolve hwnd.
 2. `mapa`: a caixa do canvas vem agora numa linha `[sup]` (superficie de trabalho). No Paint e
    o Group `aid='image'` (2238,631 1409x1059). ANTES disto o canvas tinha de ser medido por fora
    com pywinauto, porque nao responde a gesto e por isso nao entra na lista de alvos.
 3. Ferramenta e cor: `clicar alvo='n:22'` (Pincéis) e `clicar alvo='n:29'` (Vermelho). As cores
    sao ListItems nomeados ('Preto','Vermelho','Turquesa','Índigo','Dourado','Marrom'...).
 4. `arrastar ponto='x1,y1 x2,y2 ...'` com as coordenadas do ecra (as mesmas da coluna 'caixa').

REGRAS DO TRAÇO (custaram tentativas):
 - 1 arrasto = 1 TRAÇO CONTINUO: cada par consecutivo de pontos e um segmento. Desenhar duas formas
   separadas no mesmo arrasto deixa uma linha parasita a liga-las. Uma forma por arrasto.
 - Cada segmento e um press/move/release proprio (a app desenha a reta entre o press e o release e
   ignora os movimentos do meio).
 - Uma cruz/estrela sai limpa com 5 pontos: '(x-10,y) (x+10,y) (x,y) (x,y-10) (x,y+10)' - a volta
   pelo centro sobrepoe-se a linha horizontal ja feita.
 - CIRCULO A MAO SAI FACETADO: com 12 pontos o resultado e um eneagono visivel (aconteceu com a lua).
   Nao vale a pena aproximar: as apps de desenho TEM ferramenta de forma (no Paint o submenu
   'Formas' tem Linha, Curva, Oval, Retangulo, Triangulo, Losango, Estrela...). Usa-se a forma dela.
 - O menu de formas so se descobre ABRINDO-o: o clique em 'Formas' (n:23) devolveu 49 alvos novos
   ja numerados (a partir de 2026-09-17, por _novos_no_clique). Enquanto o popup esta aberto, os
   itens dele ficam no INICIO da numeracao ('n:0' e o primeiro item do menu, nao o 'Arquivo').

LIMITE CONHECIDO: o Pixel Art/Raster e so a parte mecanica. Composicao (onde fica cada coisa) e
gasta raciocinio meu; gosto estetico nao e verificavel por mim. Escala para centenas de tracos sem
perder precisao (as coordenadas sao calculadas, nao adivinhadas) - o limite e tempo e planeamento.
