# 05 - Indicadores no grafico, rotacao de abas e outros timeframes

Medido em 2026-12-28 (USD/JPY, preview do IQ Broker). Testids que funcionaram.

## Gerir indicadores (aplicar / apagar na hora)

1. Abrir o painel: `tool_operar_preview(acao='clicar', seletor='[data-testid="indicators"]')` -> navega para /traderoom/chart-analysis e abre o "Chart analysis".
2. O painel lista em "Applied (N)" os indicadores aplicados: `[data-testid^="AppliedIndicatorPanel-"]`. Cada um tem 2 botoes:
   - `[data-testid="indicatorVisibility"]` (olho: esconder/mostrar)
   - `[data-testid="deleteIndicatorButton"]` (lixeira: remove)
   Ex.: apagar um dos 3 RSI repetidos: clicar `[data-testid="AppliedIndicatorPanel-853476580"] [data-testid="deleteIndicatorButton"]` (o id muda por sessao: ler `[data-testid^="AppliedIndicatorPanel-"]` antes).
3. Fechar o painel: `[data-testid="header-closeButton"]` -> volta para /traderoom.
4. O badge laranja do botao de indicadores na barra de baixo (`[data-testid="timeframeIndicator"]`) mostra QUANTOS indicadores estao aplicados (medido: 4 -> 3 RSI + Bollinger; depois de apagar 2 -> 2; + ADX -> 3).
5. ADICIONAR: no painel clicar `[data-testid="indicators-label"]` -> /chart-analysis/categories com as categorias:
   - Popular (`categoryLink-menuItem`), Momentum (`category-2-menuItem`), Trend (`category-3`), Volatility (`category-4`), Moving Averages (`category-5`), Volume (`category-6`), Other (`category-7`)
   Cada item da lista e `[data-testid="indicator-menuItem"]` (rotulo `indicator-label`). Clicar abre a pagina de parametros `/chart-analysis/indicators/<id>` (ex.: ADX = 114) com o botao Apply (`[data-testid="indicator-<sigla>-form-submitButton"]`, ex.: `indicator-adx-form-submitButton`; ha tambem `indicator-adx-form-resetButton` "By default"). Depois do Apply volta para /chart-analysis e o indicador entra em Applied (medido: ADX 14 entrou como "Average Directional Movement Index 14").
   - Se um clique por ponto errar o item (a linha muda de altura), marcar o elemento por JS (`el.setAttribute('data-axio-target','x')`) e clicar pelo seletor `[data-axio-target="x"]` — o operar_preview devolve a coordenada real que usou.
   - Lista Popular (28/12): Alligator, Average Directional Movement Index (ADX), Average True Range (ATR), Awesome Oscillator, Bollinger Bands, Detrended Price Oscillator (DPO), Fractal, MACD, Momentum, Moving Average, Parabolic SAR, Relative Strength Index (RSI), Stochastic Oscillator.

## Que indicador pedir a cada caso (variar, nunca empilhar)

| Situacao | Indicador | Leitura |
|---|---|---|
| Tendencia / direcao | EMA20 e EMA50 (H1/H4); ADX(14) | EMA20>EMA50 = alta (e o preco acima da EMA20); ADX >25 = tendencia forte, <20 = range |
| Range / lateral | RSI(14) + Bollinger(20,2) | %B (0 = banda de baixo, 1 = banda de cima), squeeze = largura minima |
| Volatilidade / tamanho do stop | ATR(14) | SL = 1 a 1,5 ATR do nivel; ATR baixo em feriado |
| Impulso / forca do movimento | MACD, Awesome Oscillator | histograma crescendo = impulso; divergencia = alerta |
| Exaustao / esticado | %B extremo (acima de 1 ou abaixo de 0), Stochastic | tocar banda + velho de rejeicao = candidato a volta |
| Reversao / trailing | Parabolic SAR, Fractal | SAR vira do lado do preco = stop movel |

- Teto no grafico: 3-4 indicadores (1 tendencia + 1 oscilador + 1 volatilidade). O resto (EMA, ATR, ADX...) calcular por Python no Yahoo (references/01) e so por no grafico o que ajuda a LER o candle.
- 1 RSI basta. 3 paineis de RSI desenham a mesma linha (mesmo periodo) - apagar os extras (feito a 28/12).
- Trocou o regime (range -> tendencia): tirar o oscilador e por ADX/EMA; nao deixar indicador que nao decide nada.
- Se a Bollinger ja esta no grafico, nao pedir mais uma: '%B' e 'largura' saem da mesma.

## Rotacao de abas (abrir, analisar, FECHAR)

- As abas ficam em `[data-testid^="AssetTab-"]` (ex.: AssetTab-1-margin_forex = EUR/USD, AssetTab-50-margin_cfd = Goldman Sachs, AssetTab-74-margin_cfd = Gold, AssetTab-6-margin_forex = USD/JPY).
- Aba NAO selecionada aparece colapsada no icone (40 px): titulo e X NAO estao pintados -> clicar o titulo/X por seletor falha com "nao esta pintado". Caminho: clicar o centro da aba (getBoundingClientRect -> ponto) -> ela expande e vira a selecionada -> clicar `[data-testid="AssetTab-..."] [data-testid="close"]`.
  Medido: fechar Goldman Sachs (sessao fechada, sem utilidade) levou 2 passos: selecionar (ponto 520,84) e depois o X (684,84).
- Regra: manter 2-3 abas. Par que nao vai ser analisado agora FECHA; abre outro pelo "+" ou pela busca (Ctrl+K). Ex. do dia: abas abertas Goldsmith/EUR/Gold/JPY -> fechou Goldman (bolsa fechada); sobraram EUR/USD, Gold, USD/JPY.
- Cuidado com tool_iqbroker(acao='ativo', nome='GOLD'): casou com Goldman Sachs. Usar 'XAU' para o ouro.

## Trocar o timeframe e testar outros

- Botao do timeframe: `[data-testid="ButtonSplit"]` (mostra "1h"). Clicar abre o dialogo com as opcoes em `[data-testid="label"]`: 1m, 5m, 15m, 30m, 1h, 4h, 1d, 1w, 1M. Ex. clicar no 15m: ponto (222,432) ou localizar o label por JS (getBoundingClientRect) e clicar nesse ponto.
- Usar M5/M15 para o timing de entrada (pullback para EMA20, rejeicao, RSI) e 4h para a tendencia maior; nao ficar so no H1.
- RESOLVIDO (29/12): com o preview escondido o print JA devolve as velas do timeframe novo (shim de requestAnimationFrame em preview-cdp.js) e escolher outro timeframe pelo menu 'Chart interval' funciona as escondidas (medido 15m->30m). Quem recusa e o APP: intervalo que o zoom/vela nao permite mostra o tooltip `[data-testid="scalingUnavailableTooltip"]` ("You cannot zoom in anymore with the time interval selected for candles and bars...") e o botao fica no 15m - o `operar_preview` agora relata o aviso ("A pagina mostrou: ..."). Para candles sem mexer no grafico: Yahoo no Python (interval=5m/15m/1h/4h; range 1d/5d).
- Exemplo de leitura M15 (28/12 23:31 UTC, USD/JPY): 15m RSI 37.8, %B 0.22, EMA20 162.658 > EMA50 162.629 (H1), preco 162.608 na zona de pullback 162.55-162.60; 4h RSI 74 (sobrecomprado), 4h EMA20 162.20 > EMA50 161.90 (tendencia up). Confluencia: compra so com vela M15 de confirmacao; risco de intervencao acima de 163.
