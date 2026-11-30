---
name: medir-pagina-que-anima
description: Mede fps e fluidez de uma pagina que anima sem que o instrumento minta (os tres enganos medidos). Usar quando o desempenho de uma interface estiver em causa.
author: Axio Coder
---
MEDIDO A 2026-10-17 ao construir e medir `docs/pagina-de-teste/` (landing com reveal on scroll). Tres armadilhas apanhadas em sequencia, todas do INSTRUMENTO e nao da pagina:

1. `scroll-behavior: smooth` no CSS torna `window.scrollTo(0,0)` ASSINCRONO: a leitura logo depois devolve a posicao antiga (medido: pedi 0, li 2593). Para medir no topo, `window.scrollTo({top:0, behavior:'instant'})` - e mesmo assim so confiar na leitura seguinte.

2. `IntersectionObserver` NAO dispara com a vista em segundo plano (o renderer nao produz frames). Resultado: os elementos com `[data-animar]` ficam em `opacity: 0` para sempre e o print sai 100% de uma cor. Para fotografar o layout, forcar a revelacao antes: `document.querySelectorAll('[data-animar]').forEach(e=>e.classList.add('visivel'))`.

3. `Page.captureScreenshot` com `captureBeyondViewport: true` e coordenadas de DOCUMENTO devolve imagem VAZIA neste ambiente (regiao abaixo da primeira dobra, mesmo com o elemento enquadrado e a vista a frente). O caminho que funciona e recortar pelas coordenadas da VISTA (`getBoundingClientRect`). Corrigido em `src/preview-cdp.js:acaoPrint` (2026-10-17): tenta primeiro a area visivel, mede se a captura saiu uniforme com `uniformidadeDaCaptura` (nativeImage + toBitmap) e so entao tenta a pagina inteira, dizendo qual das duas veio.

ARMADILHA DE CSS (nao de medicao), apanhada no mesmo dia: `display: contents` no elemento ANULA o atributo `hidden` - a regra do autor vence a do navegador, e o campo que devia estar escondido aparece. O sintoma e subtil porque `getBoundingClientRect` continua a dar largura util e `offsetParent` ja e null de qualquer forma (contents nao gera caixa). A cura e explicita: `.campo[hidden] { display: none; }` DEPOIS da regra do display, em cada breakpoint que mude o display. Provado: altura da pagina 1520 -> 1582 ao escolher a opcao que revela o campo, e de volta ao esconder.

COMPENSACAO DO ZOOM na emulacao de largura (`src/preview-cdp.js:ligarViewport`): o zoom da interface (0.9 em 2026-10-17) faz `Emulation.setDeviceMetricsOverride({width:390})` produzir `innerWidth` 433. `getZoomFactor()` nao e fonte fiavel sozinho - a ferramenta passou a MEDIR e CORRIGIR-SE (ate 3 tentativas, `fator * alvo/medido`), devolvendo `exata` e o valor LIDO da pagina. Provado: pedir 390 -> manda 390, mede 433 -> reaplica 351, mede 390 (converge num passo); pagina presa em 980 devolve `exata:false`.
