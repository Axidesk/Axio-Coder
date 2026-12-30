# 05 - Indicadores no grafico, rotacao de abas e outros timeframes

Medido em 2026-12-28 (USD/JPY, preview do IQ Broker). Testids que funcionaram.

## PRIMEIRO PASSO de qualquer analise: conferir os indicadores DA ABA

Os indicadores sao guardados POR ABA (por par): trocar de aba troca o conjunto. Medido 29/12 01:05-01:09 UTC: EUR/USD tinha Applied (4) = QUATRO linhas de Fibonacci (`IndicatorMenuItem-pwa-indicators.tool.fib`) e o USD/JPY tinha Applied (0), tudo vazio. Depois de arrumar: EUR/USD = BB + RSI (badge 2); USD/JPY = BB + RSI + ADX (badge 3).

Checklist de 30 segundos, antes de olhar o candle:
1. `document.querySelector('[data-testid="timeframeIndicator"]').innerText` -> o numero no badge do botao de indicadores e quantos estao aplicados NA ABA.
2. `tool_observar_preview(acao='avaliar', js='...')` no painel (botao `[data-testid="indicators"]`) -> "Applied (N)" e, em cada `[data-testid^="AppliedIndicatorPanel-"]`, o `data-testid` do `[data-testid^="IndicatorMenuItem-"]` de dentro diz o que e: `IndicatorMenuItem-front.BB` (Bollinger), `IndicatorMenuItem-front.platform.indicators.title-rsi` (RSI), `...title-adx` (ADX), `IndicatorMenuItem-pwa-indicators.tool.fib` (linha de Fibonacci - ferramenta grafica, aparece como "Lines / Graphic", sem nome).
3. Apagar sobras/redundantes (`deleteIndicatorButton` de cada painel) e por o que o caso pede (tabela de indicadores abaixo). Conferir a contagem depois: `document.querySelectorAll('[data-testid^="AppliedIndicatorPanel-"]').length`.
4. Trocar de aba = repetir do 1. ABA NOVA nasce VAZIA (ou com linha que sobrou de uso anterior).

Detalhes de execucao medidos a 29/12:
- DUPLICADO: o mesmo indicador pode estar aplicado DUAS vezes (medido 29/12 01:18 UTC: o EUR/USD tinha Applied (3) = Bollinger Bands 20,2 | RSI | Bollinger Bands 20,2). O badge so da a contagem - ao conferir, listar o NOME de cada `AppliedIndicatorPanel-*` e apagar o repetido pela lixeira DO PAINEL DELE (`[data-testid="AppliedIndicatorPanel-<id>"] [data-testid="deleteIndicatorButton"]`), nunca pela primeira lixeira da lista.
- Apagar: clicar `[data-testid^="AppliedIndicatorPanel-"] [data-testid="deleteIndicatorButton"]` remove UM. O `operar_preview` pode responder "O ALVO NAO mudou de estado" e, MESMO ASSIM, o indicador saiu (a contagem caiu 4->3 no instante). Conferir a contagem e seguir; nao repetir 2x no mesmo (o primeiro delete some com o elemento).
- Aplicar: `[data-testid="indicators-label"]` -> `[data-testid="categoryLink-menuItem"]` (Popular) -> clicar no item. Os itens NAO tem id unico (todos `indicator-menuItem`): marcar por JS (`el.setAttribute('data-axio-target','x')`) e clicar pelo seletor `[data-axio-target="x"]`. A pagina de parametros tem inputs com id proprio: `indicator-bb-form-periodInput-input` (20), `indicator-bb-form-deviationInput-input` (2), `indicator-rsi-form-periodInput-input` (14), `indicator-rsi-form-overboughtValueInput-input` (70), `...oversoldValueInput-input` (30), `indicator-adx-form-mainLinePeriodInput-input` (14). Botao: `indicator-<sigla>-form-submitButton` (bb, rsi, adx). Apply volta para /chart-analysis.
- Roteiro de 2 cliques em sequencia pode falhar no 2o passo porque a SPA ainda esta a renderizar a pagina nova ("Nenhum elemento encontrado para categoryLink-menuItem"): esperar ~1s e repetir o clique que faltou, em vez de refazer tudo.
- Fechar o painel: `[data-testid="header-closeButton"]` -> /traderoom. Conferir o grafico pelo PRINT (as bandas + 1 painel RSI + 1 painel ADX, como no USD/JPY).
- O espelho arquivo/aba: o estado do painel le a aba selecionada. No EUR/USD depois da limpeza o print mostrou so Bollinger + RSI (limpo, sem as linhas Fibonacci).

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

- Botao do timeframe: `[data-testid="timeframe"]` (mostra o actual, ex. "15m"); clicar abre o dropdown `Chart interval` (o proprio botao passa a aria-expanded="true"), com as opcoes em `[data-testid="timeframe-<segundos>"]`: timeframe-120 (2 min), timeframe-300 (5 min), timeframe-900 (15 min), timeframe-1800 (30 min), timeframe-3600 (1 hour), timeframe-10800 (3 hours), timeframe-86400 (1 day).
- Trocar de timeframe: `tool_operar_preview(acao="clicar", seletor="[data-testid=\"timeframe-3600\"]")`. MEDIDO 29/12 00:56 UTC, preview ESCONDIDO: 15m -> 1h, a SPA recarrega /traderoom e o botao passa a mostrar "1h"; o print seguinte ja traz as velas do periodo novo (nao fica preto). O `operar_preview` relata o efeito certo ("aria-expanded true" e "a pagina navegou para /traderoom").
- Usar M5/M15 para o timing de entrada (pullback para EMA20, rejeicao, RSI) e 4h para a tendencia maior; nao ficar so no H1.
- RESOLVIDO (29/12): com o preview escondido o print JA devolve as velas do timeframe novo (shim de requestAnimationFrame em preview-cdp.js) e escolher outro timeframe pelo menu 'Chart interval' funciona as escondidas (medido 15m->30m). Quem recusa e o APP: intervalo que o zoom/vela nao permite mostra o tooltip `[data-testid="scalingUnavailableTooltip"]` ("You cannot zoom in anymore with the time interval selected for candles and bars...") e o botao fica no 15m - o `operar_preview` agora relata o aviso ("A pagina mostrou: ..."). Para candles sem mexer no grafico: Yahoo no Python (interval=5m/15m/1h/4h; range 1d/5d).
- Exemplo de leitura M15 (28/12 23:31 UTC, USD/JPY): 15m RSI 37.8, %B 0.22, EMA20 162.658 > EMA50 162.629 (H1), preco 162.608 na zona de pullback 162.55-162.60; 4h RSI 74 (sobrecomprado), 4h EMA20 162.20 > EMA50 161.90 (tendencia up). Confluencia: compra so com vela M15 de confirmacao; risco de intervencao acima de 163.

## Horario de pico (sessoes) - pesquisado 29/12

Fontes: academy.ftmo.com/lesson/forex-trading-hours-and-sessions, newyorkcityservers.com/blog/best-time-to-trade-forex, forexforstarters.com/markets/majors/gbp-usd/best-trading-hours (nenhuma oficial: tratar como indicacao).

| Sessao | UTC | Pico |
|---|---|---|
| Sydney | 22:00-07:00 | AUD, NZD (baixa liquidez) |
| Toquio | 00:00-09:00 | USD/JPY (~33% do volume diario) |
| Londres | 08:00-17:00 | GBP/USD, EUR/USD; primeiras 2h as mais dinamicas |
| Nova York | 13:00-22:00 | dados dos EUA as 13:30 UTC |
| OVERLAP Londres-NY | 13:00-17:00 | PICO MAXIMO (~50% do volume diario) |
| Overlap Toquio-Londres | 08:00-09:00 | JPY crosses |

- Melhores dias: terca a quinta (qua/qui maior range). Evitar sexta a tarde (depois do fecho de Londres), domingo a noite e feriados. Fim de dezembro e inicio de janeiro: liquidez fina (fontes FTMO).
- Regra pratica da missao: armar o despertar as 07:50 UTC (abertura de Londres) e as 12:50 UTC (inicio do overlap). O despertador so aceita UM alarme por area - o segundo SOBRESCREVE o primeiro; conferir com acao='estado' depois de armar.

### Quando acordar: pelo PICO, nunca de hora em hora (regra do utilizador, 30/12 00:25 UTC)

O utilizador cortou a vigilia de 1h em hora: "n precisa ficar acordando de hora em hora, PRINCIPALMENTE qd esta em horario q n eh pico comercial... marcar so pra acordar no outro dia no horario de pico, ou pouco antes pra sondar o mercado ... se perceber q so ta gastando chamada sempre reajusta o alarme pra sempre tentar pegar os melhores momentos".

Ordem para escolher a hora do alarme (sempre nesta ordem):
1. POSICAO ABERTA -> acompanha de perto: 15-20 min perto do gatilho do SL (lucro >= +$80 / nivel), 1h no maximo; H1 fecha e decide a saida ou o aperto do stop.
2. SEM POSICAO, dentro do pico -> 1h, so enquanto o preco estiver a <=25 pips de uma zona de entrada (a H1 muda o quadro).
3. SEM POSICAO, preco longe das zonas ou sessao morta (22:00-07:50 UTC, fim de tarde de sexta) -> NAO acordar. Armar para o proximo pico: 07:50 UTC (Londres) ou 12:50 UTC (overlap Londres-NY).
4. EVENTO marcado (FOMC, CPI, payrolls, MoF, fecho de mes) -> 20-30 min antes do horario do evento, mesmo fora do pico.
5. FEIRA FECHADA / feriado / vespera (Natal, Ano Novo): 1 despertar por dia no maximo, ou nenhum - liquidez fina e spread largo nao pagam a chamada.

Regra do desgaste: **2 despertares seguidos com o preco praticamente igual = rearmar mais longe** (2h, proximo pico, ou amanha). Acordar, ver o mesmo numero e dormir de novo e o pior gasto de chamada que existe. O dia normal (sem posicao) tem 2-3 despertares: 07:50, 12:50 e um no meio da tarde (15:30/16:30 nas horas dos dados dos EUA), nunca 24.

## Abrir o painel de analise QUEBRA o vender/comprar do tool_iqbroker (medido 29/12 12:53 UTC)

- Abrir o "Chart analysis" (badge `timeframeIndicator` -> /traderoom/chart-analysis) muda a ROTA. Chamar `tool_iqbroker(acao='vender'|'comprar')` com o preview nessa rota devolve `ERRO: o dialogo de confirmacao nao apareceu - nada foi confirmado.` MESMO ASSIM o bilhete avancado ficou preenchido (Investimento, alavancagem, TP/SL) e o dialogo "Open this trade?" existe na pagina, com o botao `[data-testid="confirmButton"]`.
- Caminho que funcionou: ler o dialogo por `avaliar` (papel: "Open this trade? | Opening price | Investment | Leverage | Volume | Spread cost | Take Profit +X% (preco) | Stop Loss -Y% (preco)"), clicar o `[data-testid="confirmButton"]` UMA vez com clique real (`tool_operar_preview(acao='clicar', seletor=...)`) e conferir `[data-testid="positions-info"]` / `investment` / `pnl`. O botao desapareceu da pagina = confirmou (nao clicar outra vez).
- Melhor ainda: FECHAR o painel (`[data-testid="header-closeButton"]` -> volta a /traderoom) antes de chamar `tool_iqbroker(comprar/vender)`.
- Preco do TP/SL: os % do bilhete sao % do INVESTIMENTO e o pip do GBP/USD com $2.000 x30 (volume $60,000 em USD, nao em GBP) vale ~$4,69 (60.000/1,2785 = 46.930 GBP x 0,0001). Ex.: TP +17,6% = $352 -> 75 pips -> 1.27098; SL -10,9% = $218 -> 46,5 pips -> 1.28313. Conferir no dialogo se o preco de TP/SL e o que se quer ANTES de confirmar.
