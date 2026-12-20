---
name: sites-cinematograficos
description: "Constroi paginas em que a rolagem conduz uma camera por dentro de uma cena (o padrao dos sites de premio: MOSTAR, EVEREST, DRIP). Usar quando o pedido for um site 'de historia', parallax, 3D ou 'aquele efeito do Instagram'."
author: Axio Coder
---

MEDIDO A 2026-12-02, a construir a pagina de teste do aviao em `gerados/coder/documentos/pagina-de-teste/`. Nasceu do pedido: "queria que o padrao da criacao de sites do Axio fosse naquela qualidade".

## O QUE O UTILIZADOR VAI PERGUNTAR (e a resposta certa)

"Quando rolo o mouse, e um video que da play? Sao frames de imagem?"

Nem um nem outro, na maioria dos casos. Sao TRES tecnicas, e elas nao se confundem
(fontes: dappasol.com/guides/what-is-a-scroll-driven-3d-website, roughworks.ca/blog/
3d-website-threejs-vs-image-sequence-vs-video, fwdtools.com/ui-snippets/three-scroll-camera-path):

| tecnica | como funciona | quando | custo |
|---|---|---|---|
| WebGL em tempo real (Three.js) | cena 3D viva, o scroll move a CAMERA | objeto que se monta, se desmonta, se configura | pesado na GPU, precisa de fallback |
| Sequencia de imagens (frames) | 120-360 JPEGs pre-renderizados, troca-se a fonte conforme o scroll | UM objeto fixo que tem de ser fotorreal (o classico da Apple) | muitos ficheiros, tem de os segurar ate a imagem principal carregar |
| Video com scrub | um MP4 e `video.currentTime` segue o scroll | movimento de camera sobre algo ja filmado | exige servidor com HTTP Range E todos os frames como keyframe, senao o `currentTime` nao mexe e nao da erro |

**A quarta, que e a que eu uso para foto-real sem motor 3D: multiplano WebGL.** Camadas
de imagem com profundidades diferentes, a camera avanca em Z conforme o scroll. E a
tecnica da camera multiplana da Disney, feita em shader. Da 90% do efeito com 5% do peso,
roda a 99 q/s e nao tem dependencia nenhuma. Foi assim que o aviao saiu.

## A RECEITA DO MULTIPLANO (o que funcionou)

Ficheiros: `index.html` + `css/estilo.css` + `js/cena.js` (WebGL) + `js/pagina.js` (scroll).

1. **A trilha de scroll e uma div alta** (620-680vh) com uma `section` `position: sticky;
   top: 0; height: 100vh` dentro. Progresso = `-trilho.getBoundingClientRect().top /
   (trilho.offsetHeight - innerHeight)`.
2. **Cada camada e um quad full-screen** num programa WebGL unico, com `uEsc`, `uDes`,
   `uAlfa`. Um fragment shader so faz tudo: textura, vinheta, grao de filme e aberracao
   cromatica (3 leituras de textura, custa quase nada).
3. **A escala base e `cover`, calculada por eixo**: `escX = max(1, razaoImg/razaoTela)`,
   `escY = max(1, razaoTela/razaoImg)`. Sem isto a imagem estica.
4. **O movimento lateral vem de um PONTO DE INTERESSE (poi), nao de numeros a mao.**
   Cada camada declara onde esta o ponto (ex: a janela do aviao em `[0.285, 0.275]`) e a
   formula `des = -aPosDoPoi * esc * z` leva-o ao centro sozinho. Ajustar a composicao
   passa a ser mudar duas coordenadas, nunca refazer contas.
5. **CLAMP OBRIGATORIO**: `|des| <= (esc - 1) * 0.92`. Sem isto, um poi perto da borda
   empurra o quad e aparece a BORDA DA IMAGEM — o defeito que mata o efeito.
6. **Crossfade com rampa curta** (0.045 do progresso) entre camadas. A camada nova entra
   enquanto a velha sai; as duas crescem, e o olho le isso como avanco continuo.
7. **Um FLASH de luz no ponto de corte** (um quad de cor quente com alpha em sino,
   ~0.06 de largura). E o que transforma "duas imagens a cruzarem-se" em "atravessei o sol
   e sai do outro lado". Sem ele ve-se a costura.
8. **Suavizacao do progresso** (`alvo + (p - alvo) * 0.145` a 60 q/s) — e o `scrub: 0.6`
   do GSAP feito a mao. Tira o tremor do trackpad e da a sensacao de camera com massa.
9. **Parallax do ponteiro** com intensidade por camada (`prof`): as proximas movem mais.
   E o que mantem a cena viva quando o scroll esta parado.

## AS ARMADILHAS QUE JA ME CUSTARAM UM TESTE

- **A rampa de entrada esconde a primeira camada.** `alfa = rampa(p, 0, 0.03)` da 0 em
  `p = 0` — a pagina abre PRETA (aconteceu). Cure: se `fi[0] <= 0`, a entrada vale 1.
  Vale igual para a primeira legenda de texto.
- **Em tela vertical o cover recorta 3-4x.** Numa 390x844, uma imagem 16:9 e ampliada
  3.85x e o ponto de interesse SAI da vista — o hero abre a mostrar o centro da foto e
  nao a janela. Cure: no vertical, comecar o caminho do poi ja a 52% (`foco = 0.52`).
- **Texto branco sobre imagem clara nao se le.** Tres camadas de cura, todas necessarias:
  `text-shadow` (0 3px 34px rgba(0,0,0,.6)), veu em degrade na base do palco (0.92 -> 0),
  e um scrim no header fixo (senao "The retreat" desaparece no ceu). Foi medido a olho,
  em print, e o primeiro texto caiu em cima do ROSTO da modelo.
- **O hero centrado nao serve sempre.** Centrado, o titulo caiu na cara da passageira.
  Embaixo a esquerda, sobre o veu, le-se. Olhe a composicao da imagem ANTES de escolher
  onde poe o texto — o gerador nao sabe onde vai o titulo.
- **Comprimir e obrigatorio.** Cinco imagens 1536x864 sairam com 4.38 MB do gerador.
  JPEG qualidade 82 + optimize + progressive: 0.90 MB, sem diferenca visivel.

## O QUE NAO SE NEGOCEIA NUMA ENTREGA DESTAS

- **Texto em HTML de verdade**, nunca desenhado no canvas: e o que o Google le.
- **`prefers-reduced-motion`**: sem cena, uma foto estatica e as legendas em fluxo normal.
- **Sem WebGL** (ou contexto perdido): `body.sem-cena`, a primeira imagem como fundo, e
  as secoes empilhadas. Nunca um canvas vazio a olhar para o visitante.
- **Celular**: mesma entrega, nao "depois". Testar a 390 com `tool_observar_preview
  (largura=390, mobile=true)` e olhar. Formulario/CTA a largura toda, titulo menor.
- **Medir os quadros** com `tool_observar_preview(acao='quadros')`. Abaixo de 60 q/s com
  p95 acima de 20 ms, cortar camadas ou baixar o DPR (teto 2).
- **Scrollbar fina e `scrollbar-gutter: stable`** — sem isso o texto desloca-se quando a
  barra aparece.
- **Zero dependencias** quando o efeito cabe em WebGL puro. Nada de puxar three.js por CDN
  para desenhar cinco quads (e o CDN falha offline e a pagina fica preta).

## OBJETO 3D A SERIO QUE EXPLODE COM O SCROLL (motor AXIO 1.6, 2026-12-02)

Quando o pedido e "um objeto que se desmonta" (motor, drone, camara, relogio) o
multiplano NAO serve: as camadas sao fotografia, e aqui as pecas tem de se separar
com identidade propria. E geometria 3D real, e a receita e outra.

**Motor escolhido: three.js local, nunca CDN.** Copiar `node_modules/three/build/
three.module.js` + `three.core.js` para `vendor/` da pagina (o module importa o core
por caminho relativo - os dois tem de la estar). CDN falha offline e a pagina fica
preta; o vendor sao 2 MB e nunca mente.

**Primitivas procedurais, nao modelo importado.** Caixas, cilindros, toros e
TubeGeometry (CatmullRomCurve3) fazem um motor inteiro em ~180 meshes. Vantagens
sobre um GLB: controlo total da animacao por peca, zero download, e cada peca tem
nome. Um modelo descarregado da web nunca tem as pecas separadas por nome.

**Cada peca e um Group com quatro numeros**: `dir` (direcao normalizada), `dist`,
`atraso` (0-1) e a posicao base zero. A posicao no ecra e
`dir * dist * suave((e - atraso*0.85) / 0.35)` - o stagger sai do atraso, nunca de
uma tabela de keyframes.

**O ENCAIXE DA CAMARA E POR ESFERA, e isto e o que separa o resultado de amador:**
medir `Box3.setFromObject(raiz)` com as pecas na posicao base e outra vez com todas
em `dir*dist`; guardar os dois raios e os dois centros. Por quadro,
`raio = lerp(r0, r1, e)` e `dist = raio / sin(min(fovV, fovH)/2) * 1.12`. Sem isto
acontece o que aconteceu na primeira tentativa: o objeto cortado no topo ao abrir e
minusculo ao fechar. O `min(fovV, fovH)` resolve o telemovel sem media query.

**Caixa deixa de ler como caixa com o TRONCO DE PIRAMIDE**: `CylinderGeometry(1, k, h,
4)` + `rotateY(Math.PI/4)` da um frustum retangular; escalar em x/z da-lhe a
proporcao. Foi o que virou o carter e o bloco de "tabua" em "motor". Com k=0.78 o
carter le-se como casco de barco - 0.88 e o ponto.

**Pecas que explodem em +Z projetam-se POR CIMA do objeto** quando a camara esta no
quadrante +Z: o coletor de admissao ficava uma barra diagonal a atravessar o bloco.
Mandar a admissao para CIMA (dir [0,1,0.3]) resolveu de vez.

**Motor a trabalhar antes de abrir:** angulo da manivela a rodar; pino em
`(x, R cos θ, R sin θ)`; pisto em `y = cy + sqrt(L² - cz²)`; biela orientada por
`quaternion.setFromUnitVectors(UP, direcao)`. Multiplicar o angulo por `(1 - e*1.7)`
faz a cambota PARAR alinhada quando o objeto abre - sem isso as bielas ficam
tortas no ar e le-se como avaria.

**Perf medida nesta pagina:** 99.3 q/s, p95 10.1 ms, 0 quadros acima de 32 ms
(1048x997, DPR 2, env map de canvas + 4 luzes direcionais + grade de fundo).

## O CICLO DE TRABALHO, NA ORDEM

1. Ler a referencia (video, print, site) com `tool_ver_video` / `tool_ver_imagem` e dizer
   em uma frase a direcao visual. Variar a paleta e a tipografia em relacao ao ultimo
   projeto entregue — a receita e catalogo, nao molde.
2. Decidir a LISTA DE CAMADAS antes de gerar imagem: quantas, em que ordem, onde esta o
   ponto de interesse de cada uma. Uma camada a mais e peso sem efeito.
3. Gerar 16:9 com `tool_gerar_imagem` (Cloudflare `flux-2-klein-9b` para herois,
   `flux-1-schnell` para volume) e OLHAR cada uma.
4. Comprimir e copiar para `assets/`.
5. Montar a cena, testar a 1068 e a 390, corrigir o contraste a OLHO em print.
6. Medir quadros, consola e rede. So entao dizer que esta pronto.
