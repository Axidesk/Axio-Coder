---
name: operar-iqbroker-no-preview
description: Opera o IQ Broker (trade.iqbroker.eu) pelo preview do Axio - CFD com margem (forex, cripto, acoes, commodities, ETF, indices). Traz os seletores data-testid exatos, o jeito rapido de ler preco/estado sem print, a troca de ativo, os indicadores, o tempo de vela / intervalo do grafico (com a armadilha do zoom) e a sequencia completa de abrir e fechar posicao. Usar quando for analisar ou negociar nessa plataforma.
---

# Operar o IQ Broker pelo preview (v2 - medido a 2026-12-20, conta DEMO)

URL: https://trade.iqbroker.eu/traderoom (sessao ja logada no preview via Google)

## ATALHO: `tool_iqbroker` (1 chamada faz tudo - usar ESTA em vez de juntar cliques)

| acao | args | efeito |
|---|---|---|
| `estado` | - | ativo, preco compra/venda, spread, vela, intervalo, investimento, disponivel, posicoes |
| `comprar` / `vender` | `valor` ($), `alavancagem`, `take_profit` (%), `stop_loss` (%), `confirmar` | abre o ticket se preciso, escreve os campos, clica Comprar/Vender e Confirma; devolve o dialogo (TP/SL) e o estado |
| `fechar` | `confirmar` | fecha a(s) posicao(oes) aberta(s) (botao "Fechar" + Confirmar) |
| `ajustar` | `take_profit` (%), `stop_loss` (`%` ou `+%`), `confirmar` | muda SL/TP da posicao aberta pelo popover `edit` (valores em $ = % do investimento); `stop_loss="+1.5"` (mais) = trava LUCRO de 1,5%; `confirmar=False` preenche e fecha SEM aplicar |
| `ativo` | `nome` (EUR/USD, BTC, NVDA...) | busca no campo Ticker e clica a linha |
| `vela` | `valor` = segundos (60, 300, 900, 3600...) | troca o Tempo de vela |
| `intervalo` | `valor` = segundos (120..2592000) | troca o Intervalo do grafico |
| `indicador` | `nome` (RSI, MACD, Bollinger...) | abre Indicadores -> Popular -> Aplicar -> fecha o painel |

Tudo por cliques JS (React) + avaliacao JS. Medido a funcionar: estado, ativo, comprar $1 x30, fechar, vela, intervalo, indicador (RSI/MACD/Bollinger).
Os cliques POR JS funcionam nestes botoes (nao precisa clique "real" do preview).

## Detalhes que o tool usa (para quando for preciso fazer a mao)

- **Busca de ativo**: clicar `HeaderSearch` abre o dialogo -> por o texto em `DesktopAssetSelectorSearch` com o SETTER NATIVO + evento `input` (funciona, filtra!) -> os resultados ficam em `[data-testid="searchResults"]` e cada linha tem `data-testid="<id>-row"` (TR, ex. `816-row` = Bitcoin) -> clicar a linha.
- **Ticket avancado**: `allSettingsButton` abre; `AdvancedOpenPosition-header-closeButton` fecha; os campos sao `inputValue-input` (1o Investimento, 2o Alavancagem) e aceitam setter nativo + `input` + `change`; com o ticket aberto ha DOIS `buyButton` (um escondido) - escolher o visivel (`offsetParent !== null`).
- **Lado no ticket avancado (medido 2026-12-21 00:24)**: com o ticket aberto o rodape so tem UM botao (`buyButton` visivel, "Comprar ..."). O lado escolhe-se em `[data-testid="PositionDirection"]` (SegmentedControl: `input[value="sell"]` / `input[value="buy"]`, clicar o `label[for]`). Depois de clicar "Vender" o rodape passa a `sellButton` visivel ("Vender ..."). **Trocar o lado ANTES de escrever TP/SL**: o preco equivalente de TP/SL depende da direcao (venda GBP/USD 1.27816: TP 3% -> 1.27701; SL 1.5% -> 1.27914). `tool_iqbroker` ja faz `_lado_no_ticket` antes dos campos.
- **Fechar posicao**: procurar o botao cujo TEXTO e `Fechar` (nao usar `[data-testid="close"]`, que pega o X da aba); depois `confirmButton`.
- **Ajustar SL/TP de posicao aberta (medido 2026-12-21 19:00)**: `[data-testid="edit"]` abre/fecha o `[data-testid="EditMarginalPositionForm"]` (Escape NAO fecha - clicar `edit` outra vez). Dentro: `TpslConfigurator-takeProfit` / `-stopLoss` com `input[data-testid="valueInput-input"]` em DINHEIRO (`$330` = 16,5% de $2000; `$30` = 1,5%) e `valueInput-description` ("Preco 1.27163 . Lucro +16.50%"). O `button[data-testid="signSwitch"]` do stopLoss troca o MODO (`aria-label` "Perda" <-> "Lucro"): no modo Lucro, `$30` vira "Preco 1.27802 . Lucro +1.50%" (trava lucro). Investimento em `[data-testid="investment"]` ("Investimento $2,000"). Aplicar = `[data-testid="applyButton"]`. `tool_iqbroker(acao="ajustar", ...)` faz tudo e aceita `confirmar=False` para so ver a descricao sem aplicar.
- **Esperas**: as navegacoes do SPA (indicators -> categories -> popular -> indicador) precisam de POLLING do seletor (nao um sleep fixo); ex. esperar `[data-testid="categoryLink-menuItem"]` existir, depois `IndicatorMenuItem-*` > 3.
- **Fora do traderoom (portfolio/detalhe da posicao)**: `tool_iqbroker` navega sozinho para `https://trade.iqbroker.eu/traderoom` antes de ler (`_garantir_traderoom`). Antes respondia "sem ativo / posicoes: nenhuma" com a posicao aberta e o agente tomava isso por fechamento falso.
- **Confirmar: esperar o dialogo e nunca repetir o clique**: `tool_iqbroker` espera o `confirmButton` (ate 5 s) e depois espera o dialogo FECHAR; se o botao continuar, o retorno traz AVISO para NAO clicar outra vez. Nunca misture `operar_preview(clicar)` com `tool_iqbroker(comprar/vender)` no mesmo botao: o clique por JS processa a ordem SEM fechar o dialogo e o clique real seguinte abre uma SEGUNDA posicao (aconteceu 2x no TRADER, -$22,52 e -$13,60). Depois de um clique por JS num botao que grava, leia `estado`/posicoes antes de qualquer gesto.
- **Hibernar entre leituras curtas**: o despertar aceita `depois_de` de 1 minuto para cima (era 10 min) — serve para acordar no fechamento de uma vela H1 (`depois_de='4m'`).



## O que a plataforma e

- **CFD com margem** (nao e binarias). Forex x2-x30; cripto x2; acoes x2-x5; commodities / ETF / indices tambem existem.
- Topo: botao "Demo" (`[data-testid="BalanceTypeButton"]`), Disponível/Investimento no `[data-testid="HeaderBalanceAvailable"]` / `[data-testid="HeaderBalanceInvestment"]`; "Pagamentos" (`paymentsButton`).
- Grafico = `<canvas>` (nao ha velas no DOM). Precos ao vivo, sim: vem no texto dos botoes Comprar/Vender.
- Abas de ativos no topo: `[data-testid="AssetTab-<id>-margin_forex"]` (ex.: `AssetTab-1-margin_forex` = EUR/USD, `AssetTab-6-margin_forex` = USD/JPY). Botao `[data-testid="add"]` = nova aba de ativo.
- Navegacao esquerda: `a[data-testid="NavigationMenuItem-trades"]` (Portfólio), `a[data-testid="NavigationMenuItem-discover"]` (Descobrir), `[data-testid="linkToProfile"]` (Perfil).

## LER O ESTADO EM 1 AVALIACAO JS (sem print)

```js
(() => {
  const t = s => { const e = document.querySelector(s); return e ? (e.innerText||'').replace(/\s+/g,' ').trim() : null; };
  const ats = [...document.querySelectorAll('[data-testid="positions-info"]')].map(e => (e.innerText||'').replace(/\s+/g,' ').trim());
  const pnl = [...document.querySelectorAll('[data-testid="pnl"]')].map(e => (e.innerText||'').replace(/\s+/g,' ').trim());
  return JSON.stringify({
    ativo: t('[data-testid="assetInfo-name"]'),
    compra: t('[data-testid="buyButton"]'),
    venda: t('[data-testid="sellButton"]'),
    vela: (document.querySelector('[data-testid="chartSettings"]')||{}).innerText,
    intervalo: t('[data-testid="timeframe"]'),
    investimento: t('[data-testid="HeaderBalanceInvestment"]'),
    disponivel: t('[data-testid="HeaderBalanceAvailable"]'),
    pnl_total: t('[data-testid="HeaderBalancePnl"]'),
    posicoes: ats.map((p,i) => [p, pnl[i]].filter(Boolean).join(' | '))
  });
})()
```

Devolve, ex.: `{"ativo":"EUR/USD","compra":"Comprar 1.06737","venda":"Vender 1.06706","vela":"1m","intervalo":"15m","investimento":"Investimento $0.00","disponivel":"Disponível $9,999.98","posicoes":[]}`.
- **Preco ask = o numero do `buyButton`, bid = o do `sellButton`**; o spread e a diferenca (ex. 1.06737 - 1.06706 = 31 pontos = "Spread 3.1" no painel).
- **Posicao aberta no traderoom** (medido 2026-12-20): o cabecalho do grafico ganha
  `[data-testid="positions-info"]` ("Comprar 161.78350"), `[data-testid="investment"]` ("Investimento $1")
  e `[data-testid="pnl"]` ("L/P -$0.01 (-1.00%)"); o total fica em `HeaderBalancePnl` ("Lucros/Perdas (Isolada) -$0.01").
  `estado` devolve ex.: `posicoes: Comprar 161.78350 | Investimento $1 | L/P -$0.01 (-1.00%)`.
  O `ACTIVE-1` pertence a pagina Portfolio (`/traderoom/trades`), nao ao traderoom.

## TROCAR DE ATIVO (mercado)

1. clicar `[data-testid="HeaderSearch"]` (a caixa "Ticker ou nome Ctrl+K") -> abre o dialogo do seletor de ativos (`DesktopAssetSelector...`).
2. abas: `[data-testid="SortMenu"]` ("Mais populares"), `[data-testid="LeverageMenu"]` ("Alavancagem"), `[data-testid="CategoriesMenu"]` ("Categorias").
3. em Categorias: `[data-testid="category-Forex"]`, `category-Stock` (Ações), `category-Crypto` (Cripto), `category-Commodity` (Commodities), `category-ETF`, `category-Index` (Índices).
4. a lista e `[data-testid="assetList"]` (uma TABLE virtualizada; as linhas sao DIVs com classe `_container_hs923_5`; linha FECHADA tem classe `_disabled_hs923_1` e texto "Abre em HH:MM:SS"). Clicar na linha escolhe o ativo.
5. busca: input `[data-testid="DesktopAssetSelectorSearch"]`.
6. fechar o dialogo: `[data-testid="DesktopAssetSelector-header-closeButton"]`.

Medido em 2026-12-20 (domingo 22:50 UTC):
- **Forex (24/7)**: EUR/USD, USD/JPY, GBP/USD, USD/CAD, USD/CHF, EUR/JPY, EUR/CAD (x2-x30).
- **Cripto (24/7, x2)**: BTCUSD, ETHUSD, XRPUSD, HBARUSD, HYPE, AAVEUSD, ZECUSD, XLMUSD, NEARUSDT, BCHUSD, DSHUSD, UNIUSD.
- **Ações (fechadas no domingo, x2-x5)**: NVIDIA NVDA, Tesla TESLA, Micron MU, Puma PUMd, SpaceX SPCX, LVMH MCp, Oracle ORCL, AMD, Atlassian TEAM, Wolfspeed WOLF, CoreWeave CRWV, MicroCloud HOLO, Intel INTC, Anthropic PBC ANT (NOVO)...

## GRAFICO - os 4 controles da barra de baixo

### 1) TEMPO DE VELA (candle size) - `[data-testid="chartSettings"]` (o 1o, mostra ex. "1m")

Clicar -> menu "Tempo de vela", com os botoes `candleSize-<segundos>`:
`candleSize-5` (5s), `-10` (10s), `-15`, `-30`, `-60` (1m), `-120` (2m), `-300` (5m), `-600` (10m), `-900` (15m), `-1800` (30m), `-3600` (1h), `-7200` (2h), `-14400` (4h), `-28800` (8h), `-43200` (12h), `-86400` (1d), `-604800` (1w), `-2592000` (1M).
- o escolhido ganha `data-active="true"`; o texto do botao passa a mostrar o novo valor.
- fechar o menu: `[data-testid="chartType-closeButton"]`.
- ha tambem um "Cronômetro de velas" (`candleTimerSwitch`) e uma "Faixa".

### 2) TIPO DE GRAFICO - o 2o `[data-testid="chartSettings"]` (icone, sem texto)

Menu "Tipo de grafico": itens `[data-testid="ChartTypeDesktop-menuItem"]` com texto **Linha / Linha com sombra / Velas (padrao) / Barras / Heikin-Ashi**.
Fechar: `[data-testid="chartTypeHeader-closeButton"]`.

### 3) INTERVALO DO GRAFICO (timeframe) - `[data-testid="timeframe"]` (mostra ex. "15m")

Menu "Intervalo do grafico" (o periodo mostrado): `[data-testid="timeframe-120"]` 2 min, `timeframe-300` 5 min, `timeframe-900` 15 min, `timeframe-1800` 30 min, `timeframe-3600` 1 hora, `timeframe-10800` 3 horas, `timeframe-86400` 1 dia, `timeframe-2592000` 30 dias.
Fechar: `[data-testid="timeframeHeader-closeButton"]`.

**ARMADILHA MEDIDA (2026-12-20):** escolher um intervalo PEQUENO com a vela GRANDE demais faz o app RECUSAR em silencio e so mostrar um tooltip:
`"Não é mais possível aumentar o zoom com o intervalo de tempo selecionado para ver..."`.
A regra e: **a vela tem de ser <= intervalo** (ex.: com vela 5m nao da para pôr intervalo 15 min; com vela 1m -> intervalo 15 min funciona).
Sequencia que funcionou: `candleSize-60` (1m) -> `timeframe-900` (15 min) -> `data-active=true` no 900 e botao mostra "15m".
(O menu nao fecha sozinho: fechar pelo X acima.)

### 4) ZOOM do grafico - `[data-testid="minus"]` e `[data-testid="plus"]` (botoes redondos no rodape do grafico)

### Ferramentas de desenho (barra de baixo)
`drawingTool-H-Line` (Horizontal), `drawingTool-Line` (Linha), `drawingTool-T-Line` (Tendência), `drawingTool-Fibonacci` (Linhas), `drawingTool-V-Line` (Vertical), `drawingTool-ArrowLine` (Seta), `drawingTool-Freehand` (Lápis), `drawingTool-Rectangle` (Retângulo), `drawingTool-FibonacciArc` (Linhas de arco), `drawingTool-FibonacciSpiral` (Espiral), `drawingTool-Triangle` (Triângulo). (nao e preciso para analisar)

## INDICADORES

### Abrir o painel
- clicar `[data-testid="indicators"]` (icone no canto esquerdo da barra de baixo) -> navega para `/traderoom/chart-analysis`, painel "Análise do gráfico".
- menu do painel: `[data-testid="indicators-menuItem"]` (Indicadores), `graphicalTools-menuItem` (Ferramentas gráficas), `scripts-menuItem` (Scripts), `strategies-menuItem` (Estratégias), `templates-menuItem` (Modelos), `widgets-menuItem` (Widgets).
- fechar o painel: `[data-testid="header-closeButton"]` ou teclar Escape (volta para /traderoom).
- botao `[data-testid="RemoveAllButton"]` = "Excluir tudo" (remove todos os indicadores aplicados).

### Categorias de indicadores
- `[data-testid="categoryLink-menuItem"]` Popular
- `[data-testid="category-2-menuItem"]` Ímpeto (momentum) · `category-3-menuItem` Tendência · `category-4-menuItem` Volatilidade · `category-5-menuItem` Médias Móveis · `category-6-menuItem` Volume · `category-7-menuItem` Outros

### Lista Popular (nomes exatos)
Alligator · Average Directional Movement Index · Average True Range · Awesome Oscillator · Bollinger Bands · Detrended Price Oscillator (DPO) · Fractal · MACD · Momentum · Moving Average · Parabolic SAR · Relative Strength Index (RSI) · Stochastic Oscillator

Cada item do catalogo tem seletor `[data-testid="IndicatorMenuItem-<nome>"]` - ex.:
`[data-testid="IndicatorMenuItem-Relative Strength Index (RSI)"]`, `[data-testid="IndicatorMenuItem-MACD"]`, `[data-testid="IndicatorMenuItem-Bollinger Bands"]`.

### ADICIONAR um indicador (sequencia)
1. `clicar` em `[data-testid="IndicatorMenuItem-<Nome>"]` -> abre a pagina de configuracao (ex. `/traderoom/chart-analysis/indicators/108`).
2. a pagina traz os campos (ex. RSI: Período=14, Sobrecompra=70, Sobrevenda=30) e DOIS botoes:
   - `[data-testid="indicator-rsi-form-submitButton"]` = **Aplicar** (o sufixo `rsi` muda com o indicador)
   - `[data-testid="indicator-rsi-form-resetButton"]` = **Por padrão**
3. `clicar` em Aplicar -> volta para `/traderoom/chart-analysis`; o painel mostra `[data-testid="AppliedIndicators"]` = "Aplicado (1) ...".

### O QUE JA ESTA APLICADO
- `[data-testid="AppliedIndicators"]` (lista) e `[data-testid="AppliedIndicatorPanel-<id>"]` (cada um)
- `[data-testid="indicatorVisibility"]` = olho (mostrar/ocultar)
- `[data-testid="deleteIndicatorButton"]` = lixeira (remover aquele)
- Sem indicadores aplicados, `AppliedIndicators` = null.
- No grafico (traderoom) a legenda do indicador e desenhada (canvas) - o valor do RSI so se le por **print** (`tool_observar_preview acao='print'`).

## ABRIR POSICAO (sequencia completa, sem print no meio)

1. (opcional) definir investimento e alavancagem no painel direito (ver abaixo).
2. `clicar` em `[data-testid="buyButton"]` (COMPRAR) ou `[data-testid="sellButton"]` (VENDER).
   - abre o dialogo `[data-testid="OpenPositionConfirmation"]` ("Abrir esta negociação?"), com Preço de abertura, Investimento, Alavancagem, Volume, Custo do spread, Swap e o botao **Confirmar**.
3. `clicar` em `[data-testid="confirmButton"]` -> a posicao abre.
4. conferir via leitura JS: `HeaderBalanceInvestment` = "Investimento $1.00", `HeaderBalanceAvailable` cai, `[data-testid="ACTIVE-1"]` aparece.

O dialogo de confirmacao e o `confirmButton` sao os MESMOS para abrir e para fechar - nao precisa print entre o 2 e o 3: basta clicar os dois em sequencia.

### Investimento e alavancagem (painel direito padrao)
- "Investir ($)" (`#mantine-... > div > div` — o bloco) e "Alavancagem ×30". Ao redor, botoes `[data-testid="decrease"]`/`[data-testid="increase"]` (o 1o par e o do investimento em y≈135-149, o 2o par o da alavancagem em y≈195-209).
- Alternativa segura: abrir o TICKET COMPLETO (abaixo) onde investimento e alavancagem sao `input`s editaveis.

### TICKET COMPLETO ("Todos os ajustes") - `[data-testid="allSettingsButton"]`
Abre o painel `AdvancedOpenPosition` com TUDO:
- `[data-testid="AdvancedOpenPosition-header-closeButton"]` = X para voltar ao painel normal
- `[data-testid="DefaultViewSwitch"]` = "Sempre mostrar todos os ajustes" (interruptor)
- `[data-testid="MarginModeSelect"]` = "Margem isolada"
- `[data-testid="inputValue-input"]` x2: 1o = **Investimento ($)**, 2o = **Alavancagem** (inputs de verdade; da para `escrever`)
- `[data-testid="increment"]` / `[data-testid="decrement"]` (passo)
- `[data-testid="presetButton"]` x3: "$49.50", "$99", "Máx."
- `[data-testid="checkbox"]` x3: "Compre quando o preço =", "Take Profit", "Stop Loss"; e `[data-testid="keepPositionOpen"]` ("Usar o saldo para manter a posição aberta")
- linhas: Stop Out (-50% do investimento), Custo do spread, Próximo swap, Volume, Disponível após a operação
- `[data-testid="buyButton"]` grande no rodape (OPS: com o ticket aberto existem DOIS buyButton: um escondido (w=0) do painel padrao e o visivel; `seletor=[data-testid="buyButton"]` pega o escondido e o clique falha -> use o mapa/`ponto` ou volte ao painel normal pelo X antes de comprar).

### TAKE PROFIT / STOP LOSS (medido 2026-12-20)

No ticket completo, "Take Profit" e "Stop Loss" sao CHECKBOXES (nao ligadas por padrao;
`input[type="checkbox"]` dentro do `<label>` com o texto "Take Profit"/"Stop Loss").
Ao marcar, aparece o campo `[data-testid="TpslConfigurator-takeProfit"] [data-testid="valueInput-input"]`
(e `...-stopLoss`) com rotulo "%" e placeholder "Nao configurado".

- O valor e **% DO INVESTIMENTO** (lucro/prejuizo), NAO preco: com $1, "10" = +$0.10 (USD/JPY 161.7935 -> preco 162.33279).
- A descricao ao lado (`[data-testid="valueInput-description"]`) mostra o preco equivalente: "Preco 162.33279 · Lucro +$0.10".
- Aceita decimal ("1.5" -> "-1.5 :: Preco 161.67765 · Perda -$0.02").
- Escrever com o SETTER NATIVO + input + change; a descricao atualiza.
- O dialogo de confirmacao mostra "Take Profit +3% (161.94528) Stop Loss -1.5% (161.67365)".
- `tool_iqbroker(acao='comprar', valor='1', alavancagem='30', take_profit='3', stop_loss='1.5')` ja faz isso
  (funcoes `_marcar_tpsl` / `_escrever_tpsl` em tools/iqbroker.py).

## FECHAR POSICAO

1. Com posicao aberta aparece o botao **Fechar** (texto `Fechar`, `data-testid="close"`), no cabecalho do grafico (perto de x≈800, y≈139 na janela 1081x1005).
2. **NAO usar `seletor=[data-testid="close"]`** para isso: ha varios "close" (o X de cada aba do grafico) e o primeiro do DOM nao e o Fechar -> o clique falha ("nao esta pintado").
   - caminho medido: `tool_observar_preview acao='mapa'` e copiar o seletor da linha que diz `'Fechar'` (ex. `#mantine-krqt1p9xb-target`) e clicar nele.
3. Abre o mesmo dialogo de confirmacao -> `[data-testid="confirmButton"]`.
4. Conferir: `HeaderBalanceInvestment` = "Investimento $0.00", `ACTIVE-1` some.

## PORTFOLIO (/traderoom/trades)
`a[data-testid="NavigationMenuItem-trades"]`. Blocos: "Ativas" / "Fechadas" (Hoje). Testids: `[data-testid="CLOSED-1"]`, `[data-testid="ACTIVE-1"]`, `profit-amount`, `profit-percent`, `investment-amount`, `position-direction`, `PortfolioViewSwitch`, `TotalInvestment`, `MoneyAmount-total-investment-amount`, `details-toggle`, `Accordion`.
O texto do card ACTIVE-1: "EUR/USD 1.06701 1.06733 -$0.01 -1.00% $1.00" = ativo, preco entrada?, preco atual?, L/P, %, investimento.

## DESCOBRIR (/traderoom/discover)
`a[data-testid="NavigationMenuItem-discover"]` - "Tendências atuais, previsões e ideias": cartoes Verificação (questionário), Guia de interface, Estratégias. Conteudo dinamico; medido vazio (so os cartoes).

## Outros
- `[data-testid="themeToggleButton"]` (Tema), `paymentsButton` (Pagamentos), `FooterFullscreenButton`, `FooterSoundButton`, `FooterSupportButton`.
- menu "Todos os ajustes" tambem tem `settingsButton`, `SettingsHint`, `HideBalanceToggle`.

## INTERFACE COMPLETA (v3 - medido a 2026-12-20 23:45-23:52 UTC)

### Print na MESMA chamada: `capturar=True`
`tool_iqbroker(acao='vela', valor='300', capturar=True)` executa a acao, espera 0,5 s e tira o print do
preview, devolvendo `{texto, imagem}` na mesma resposta (1 chamada em vez de 2). Se o print sai com o estado
antigo, a pagina React pinta em ~200-400 ms: repetir o print. Nao usar quando a pagina esta a meio de uma
navegacao do SPA.

### Abas - fechar o que nao se usa (REGRA)
- Abas internas de ativo: `[data-testid^="AssetTab-"]`, cada uma com `data-tab-id` (identidade real; o
  `data-testid` repete quando ha dois EUR/USD) e um `button[data-testid="close"]` (20x20). A selecionada tem
  `_selected_` na className. Fechar as nao selecionadas:
  `[...document.querySelectorAll('[data-testid^="AssetTab-"]')].filter(t => !t.className.includes('_selected_')).forEach(t => t.querySelector('button[data-testid="close"]').click())`
- Abas do preview do Axio: `#preview-tabs .preview-tab` -> `.preview-tab-x` (opacity 0 fora do hover; o clique
  por JS funciona: `document.querySelector('[data-aba="paba-N"] .preview-tab-x').click()`).
- Regra: manter SO a aba que esta em analise; fechar os pares descartados na hora (evita poluir e gastar chamadas).

### Estado guardado no navegador (limpar pelo localStorage)
- **Desenhos**: `localStorage['pwa.indicators.appliedgraphicaltools']` =
  `{"<conta>": {"<assetId>": [{indicatorType:"Fibonacci", assetId:1, data:{v1,v2,t1,t2,color,width,id}}]}}`.
  (Medido: 4 Fibonacci no EUR/USD = assetId 1, da conta demo 1914433073.)
- **Indicadores aplicados**: `localStorage['pwa.indicators.appliedindicators']` =
  `{"<conta>": [{indicatorType:"RSI", tabId:"<uuid>", data:{...}}, ...]}` (por tab interno).
- **Abas internas**: `localStorage['pwa.traderoomtabs']` = `{"<conta>": {"tabs":[{assetId, id, selected, settings:{candleSize, timeframe, chartType, autoScale, heikenAshi, candleTimer}}]}}`.
- **Limpar tudo**: `localStorage.removeItem('pwa.indicators.appliedgraphicaltools'); localStorage.removeItem('pwa.indicators.appliedindicators'); location.reload()`
  -> medido: depois do reload o grafico fica sem indicadores (`AppliedIndicators` ausente, `timeframeIndicator`
  some) e sem desenhos. Usar quando quiser o grafico limpo (sem o que nao se vai usar).

### Barra de baixo do grafico (`[data-testid="BottomToolbar"]`)
1o `timeframeIndicator` (numero de indicadores aplicados?) - `indicators` (abre Analise do grafico) -
`chartSettings` (texto "1m" = tempo de vela) - `chartSettings` (icone, sem texto = tipo de grafico) -
`timeframe` (texto "1h" = intervalo) - `DrawingTools` (11 ferramentas) - `decrease`/`increase` (zoom) -
`buyButton`/`sellButton` - `allSettingsButton` - `FooterSupportButton` - `FooterSoundButton` - `FooterFullscreenButton`.

### Ferramentas graficas (`[data-testid="DrawingTools"]` / painel Analise do grafico > Ferramentas graficas)
Barra de baixo (11): `drawingTool-H-Line` (Horizontal), `drawingTool-Line` (Linha), `drawingTool-T-Line`
(Tendencia), `drawingTool-Fibonacci` (Linhas = Fibonacci), `drawingTool-V-Line` (Vertical),
`drawingTool-ArrowLine` (Seta), `drawingTool-Freehand` (Lapis), `drawingTool-Rectangle` (Retangulo),
`drawingTool-FibonacciArc` (Linhas de arco), `drawingTool-FibonacciSpiral` (Espiral), `drawingTool-Triangle`.
A mesma lista no painel (grupos: Linhas / Fibonacci / Formas) com itens `[data-testid="<Nome>-menuItem"]` e
`[data-testid="IndicatorMenuItem-pwa-indicators.tool.<nome>"]` (h-line, line, t-line, v-line, arrow-line,
freehand, fib, fib-arc, fib-spiral, rectangle, triangle) e `[data-testid="ArrowLine-menuItem"]` etc.
Sao desenhos no canvas - nao ha DOM da linha: para apagar, limpar o localStorage acima + reload (nao
existe botao de "excluir desenhos" visivel).

### Painel Analise do grafico (`/traderoom/chart-analysis`)
Itens: `graphicalTools-menuItem` (Ferramentas graficas), `indicators-menuItem` (Indicadores),
`scripts-menuItem` (Scripts: "Documentacao", "Nenhum indicador de script adicionado", "Colar", "Importar"),
`strategies-menuItem` (Estrategias: abas "Baseados em estrategia" / "Novo" - vazio no demo),
`templates-menuItem` (Modelos), `widgets-menuItem` (Widgets). Fecha: `header-closeButton`.

### Configuracoes do grafico (`[data-testid="chartSettings"]`)
- Tempo de vela: `candleSize-5` a `candleSize-2592000`.
- `autoscale` / `autoScaleSwitch`: "Escalonamento automatico" (liga/desliga).
- `candleTimer` / `candleTimerSwitch`: "Cronometro de velas".
- `chartType-closeButton`: fecha o menu.

### Ticket completo - campos que existem (nem todos usados pela tool)
`inputValue-input` (1o Investimento $, 2o Alavancagem), `TpslConfigurator-takeProfit` / `-stopLoss`,
`PendingOrderPrice` (checkbox "Compre quando o preco =" - ordem pendente: ao ligar aparece um input),
`keepPositionOpen` / checkbox "Usar o saldo para manter a posicao aberta", `DefaultViewSwitch`,
`MarginModeSelect`, `presetButton` ($49.50, $99, Max.), `increment`/`decrement`, `buyButton`/`sellButton`.
A `tool_iqbroker` preenche investimento, alavancagem, TP e SL (falta: preco pendente e "usar saldo").

## RITMO: analisar, entrar, hibernar e voltar

- **Nao ficar na chamada a esperar a operacao fechar.** Depois de abrir (ou fechar) a posicao, usar
  `tool_agendar_despertar(depois_de='30m', nota='ver o resultado da posicao ...')` - a rodada encerra e o
  Axio acorda sozinho para ver o L/P (o `estado` da tool le `positions-info`/`pnl`).
- Para decidir no dia seguinte: `tool_agendar_despertar(quando='HH:MM', nota=...)`.
- O despertador agora e **por area (workspace)**: varias areas podem ter alarmes ao mesmo tempo (ex.: VENDAS
  + TRADER). Ao clicar no icone do relogio aparecem os cards de todas as areas; clicar num card troca o
  anel/ponteiros do icone para o tempo daquele card.
- **Antes de entrar, ler noticias/macro com `tool_buscar_web`** (calendario, decisao de juros, dados) -
  a analise do grafico (velas, RSI, Bollinger, tendencia) diz o lado; a noticia explica o risco do momento.
  O DOM nao tem as velas (canvas): a leitura visual e por `capturar=True` / print.

## Limites e armadilhas

- **Nao existe MCP** para a plataforma (buscado no registry: "iqbroker trading" -> 0).
- E React/Mantine: depois de cada navegacao/aba, os seletores aparecem com um pequeno atraso; esperar a pagina pintar.
- **Sessao**: login ja feito no preview (Google); os cookies ficam. Com outra conta, e login Google.
- O grafico e canvas -> analise visual = `tool_observar_preview acao='print'`; leitura de numeros = a avaliacao JS acima.
- Em domingo, acoes/ETF/commodities estao FECHADAS ("Abre em HH:MM:SS") - so Forex e Cripto estao abertos.
- Os ids `#mantine-xxxx` **mudam a cada recarga** - nunca guardar num roteiro; usar `data-testid` ou o mapa.
- **Cuidado com campos duplicados**: com o ticket completo aberto ha dois `buyButton`/`sellButton` no DOM (um escondido) - conferir pelo mapa ou fechar o ticket antes.
- **Armadilha do zoom no intervalo**: ver acima - a vela tem de ser <= intervalo, senao o app so mostra um tooltip e nao troca.
- **`vela` reajusta o `intervalo` sozinho** (medido: 5m -> 1h, 15m -> 3h; 1m -> ficou 1h). Para outro intervalo, chamar `intervalo` depois.
- **`ativo` (busca) substitui o instrumento da ABA ATIVA** - nao abre aba nova.
- **`estado` da ferramenta** le `positions-info` / `investment` / `pnl` (cabecalho do grafico) e `HeaderBalancePnl` - antes lia `ACTIVE-*` e dizia "posicoes: nenhuma" com posicao aberta.
- Spread: ~2-3 pontos no EUR/USD (3.5 pips aprox); custo de spread no ticket = $0.00 no demo para $1 (mas o L/P nasce negativo em -$0.01 = 1% do investimento de $1).

## Testes reais feitos (2026-12-20, demo)

- Compra EUR/USD $1 x30 -> confirmButton -> posicao aberta (ACTIVE-1, Investimento $1.00, Disponível $9,998.99, L/P -$0.01) -> Fechar -> confirm -> fechada, Disponível $9,999.98.
- RSI adicionado: indicadores-menuItem -> IndicatorMenuItem-Relative Strength Index (RSI) -> Aplicar (indicator-rsi-form-submitButton) -> AppliedIndicators "Aplicado (1)".
- Candle size trocado 1m->5m (candleSize-300) e 5m->1m (candleSize-60) com `data-active=true`.
- Timeframe 1h -> 15 min com candle 1m (timeframe-900).
- Categorias de ativos: Forex/Cripto/Ações/Commodities/ETF/Índices; lista de acoes com "Abre em ...".

## Teste real de day trade (2026-12-20 23:27 UTC, demo)

- Analise: EUR/USD (1m/15m/5m/15m), GBP/USD, USD/JPY e BTC. USD/JPY: recuperacao de 161.62 (23:00) para 161.79, RSI ~62, tendencia 68%.
- `tool_iqbroker(acao='ativo', nome='USD/JPY')` (trocou a aba ativa), `vela` 60 -> 300, `indicador Bollinger`.
- Compra USD/JPY $1 x30 em 161.78350 com `take_profit=3` (161.94528) e `stop_loss=1.5` (161.67365) - pelo ticket completo (checkboxes TP/SL + inputs `valueInput-input`).
- Confirmacao mostrou "Preco de abertura 161.78150 .. Take Profit +3% (161.94328) Stop Loss -1.5% (161.67365)".
- Posicao apareceu no cabecalho do grafico (`positions-info`) com L/P `-$0.01 (-1.00%)`; `HeaderBalanceInvestment` = $1.00, `disponivel` $9,998.98.

## OHLC das velas e menu de candles preso (2026-12-23)

- O grafico e canvas: nao ha DOM de velas e a pagina nao expoe os candles. **`tool_iqbroker(acao='vela')` agora devolve o OHLC das ultimas 6 velas** (fonte publica Yahoo Finance, `v8/finance/chart`) junto com o estado; `velas` (valor=segundos, padrao 3600) le o OHLC sem mexer no grafico. Simbolo: `AAA/BBB` -> `AAABBB=X`; cripto `BTC-USD`; ouro/prata `GC=F`/`SI=F`; acao = ticker.
- **Armadilha medida (2026-12-23)**: o popover `Suas contas` (mantine `role="dialog"`) pode ficar aberto e o `chartSettings` deixa de abrir a lista -> `ERRO: sem candleSize-N`; o `balanceSelectorHeader-closeButton` e o Escape por JS nao fecham. Recarregar o traderoom resolve. Para nao depender do menu, use `acao='velas'`.
