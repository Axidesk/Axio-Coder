# Pagina de produto nasce viva

- PÁGINA DE PRODUTO/SITE NASCE VIVA, NÃO SÓ BONITA.
- Por omissão uma landing leva movimento de verdade:
- (1) FUNDO WebGL com shader GLSL que reage ao mouse (fbm/ruído + luz radial suave, grão fino), e fallback em gradiente CSS quando não houver contexto.
- NÃO puxar three.js só para um fundo — three/WebGL 3D só quando houver cena 3D a sério (aí sim, com a API real do pacote, nunca de memória).
- (2) CURSOR próprio que persegue o rato com atraso físico e cresce sobre elemento interativo; mais uma luz suave que acompanha o ponteiro.
- (3) SCROLL-DRIVEN ANIMATIONS NATIVAS (animation-timeline: view()/scroll(), animation-range) em vez de biblioteca de scroll — MAS sempre com animation-duration: 1ms + fill both, para que um navegador sem suporte mostre o estado FINAL em vez de esconder o conteúdo.
- Nunca entregar conteúdo que depende do scroll para ficar visível sem essa rede.
- (4) CARTÕES com tilt 3D no mouse e botões magnéticos; brilho/desfoque nos fundos em vez de caixas com contorno.
- (5) TIPOGRAFIA grande e apertada: clamp() na escala e letter-spacing negativo (~-0.04em) nos títulos.
- (6) CONTADORES que sobem ao entrar na tela (IntersectionObserver), marquee de logos que pausa no hover, barra de progresso do scroll.
- ACABAMENTO É A MESMA QUANTIDADE DE CÓDIGO FEITA AO CONTRÁRIO: mesmo mockup, piloto ou projeto de teste entrega-se com cara de produto acabado.
- Mas NADA disto substitui a MEDIÇÃO: validar a 1440 e a 390 (e o formulário a 390, uma coluna) antes de dizer que está pronto.
