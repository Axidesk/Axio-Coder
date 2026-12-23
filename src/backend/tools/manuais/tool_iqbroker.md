# tool_iqbroker — operar o IQ Broker em 1 chamada

Abre/fecha/consulta posicoes no IQ Broker (trade.iqbroker.eu) pelo preview do Axio.
Faz por JS (React) o que o preview faria em 3-4 chamadas - sem print e sem mapa.
A receita completa da plataforma (seletores, indicadores, armadilhas) vive na skill
`operar-iqbroker-no-preview`.

## Acoes

| acao | args | o que faz |
|---|---|---|
| `estado` (padrao) | - | ativo, compra/venda (preco), spread, vela, intervalo, investimento, disponivel, posicoes, quantos botoes Fechar |
| `comprar` | `valor` ($), `alavancagem`, `take_profit` (%), `stop_loss` (%), `confirmar` | abre o ticket avançado se algum vier, escreve os campos, clica Comprar e Confirmar; devolve o texto do dialogo (Comprar/TP/SL) |
| `vender` | idem | idem, lado venda |
| `fechar` | `confirmar` | clica o primeiro botao "Fechar" visivel e confirma; repete ate 5 |
| `ajustar` | `take_profit` (%), `stop_loss` (% ou `+%`), `confirmar` | abre o popover `edit` da posicao aberta (`EditMarginalPositionForm`), escreve TP/SL em $ (pct x investimento), clica `applyButton`. `stop_loss='+1.5'` = trava LUCRO de 1,5% (o form tem dois modos do SL, Perda/Lucro, no `signSwitch`); sem sinal = perda. `confirmar=False` preenche e fecha SEM aplicar |
| `ativo` | `nome` (ex. `EUR/USD`, `BTC`, `NVDA`) | busca no campo Ticker, clica a 1a linha que casa |
| `vela` | `valor` = segundos (60, 300, 900, 3600...) | troca o Tempo de vela (candleSize-N) e devolve o **OHLC das ultimas 6 velas** do ativo (fonte publica, ver abaixo) |
| `velas` | `valor` = segundos (padrao 3600) | nao mexe no grafico: so le o estado e devolve o **OHLC das ultimas 6 velas** |
| `intervalo` | `valor` = segundos (120, 300, 900, 1800, 3600, 10800, 86400, 2592000) | troca o Intervalo do grafico (timeframe-N) |
| `indicador` | `nome` (ex. `RSI`, `MACD`, `Bollinger`) | painel Indicadores -> Popular -> 1o item que casa -> Aplicar -> fecha o painel |

## Regras que a medicao deixou

- **A vela tem de ser <= intervalo.** Se escolher intervalo menor que a vela (ex. vela 5m + intervalo 15 min),
  o app recusa em silencio (so um tooltip "Não é mais possível aumentar o zoom..."). Tente primeiro `vela`
  pequena (ex. 60) e depois o `intervalo`.
- **Há `buyButton`/`sellButton` DUPLICADOS no DOM** quando o ticket avançado esta aberto (um escondido, w=0).
  A ferramenta escolhe o visivel (`offsetParent !== null`), entao nao caia no erro de clicar no escondido.
- **O lado no ticket avançado escolhe-se em `[data-testid="PositionDirection"]`** (SegmentedControl com radios
  `value="sell"`/`"buy"`, clicar o `label[for]`) — o rodapé so tem UM botao, que nasce "Comprar" e passa a
  "Vender" (`sellButton`) depois de trocar o lado. A ferramenta troca o lado ANTES de escrever TP/SL (o preço
  equivalente de TP/SL depende da direção: vender -> TP abaixo do preço, SL acima). Medido 00:24: venda
  GBP/USD 1.27816, TP 3% -> 1.27701, SL 1.5% -> 1.27914.
- **`[data-testid="close"]` nao e o botao Fechar da posicao** (ha varios X de abas) - a ferramenta acha pelo TEXTO
  "Fechar" do botao.
- **Cliques por JS funcionam** nestes botoes React (medido: comprar/vender/fechar/confirmar, busca de ativo com
  setter nativo + evento input, inputs do ticket com o setter + input/change).
- **O spread e o custo**: com $1 no EUR/USD (x30, volume $30) o L/P nasce -$0.01 (~1%). No BTC x2, $1 -> volume $2.
- **`take_profit`/`stop_loss` sao % do INVESTIMENTO** ("Percentual de lucro %" / "Percentual de prejuizo %"): com $1, `take_profit=3` = +$0.03 e `stop_loss=1.5` = -$0.02. A tela mostra o preco
  equivalente (ex. USD/JPY 161.7855: TP 3% -> 161.945; SL 1.5% -> 161.678). A ferramenta marca a checkbox
  "Take Profit"/"Stop Loss" e escreve em `[data-testid="TpslConfigurator-takeProfit"] [data-testid="valueInput-input"]`
  (idem para `stopLoss`) com setter nativo + input/change.
- **Posicao aberta (traderoom)**: cabecalho do grafico: `[data-testid="positions-info"]` = "Comprar 161.78350",
  `[data-testid="investment"]` = "Investimento $1", `[data-testid="pnl"]` = "L/P -$0.01 (-1.00%)";
  `[data-testid="HeaderBalancePnl"]` = total. O `ACTIVE-*` e da pagina Portfolio (/traderoom/trades), nao do traderoom -
  por isso `estado` le `positions-info`/`investment`/`pnl`.
- **Ajustar SL/TP de posicao aberta (`ajustar`)**: o botao e `[data-testid="edit"]` (abre/fecha o
  `[data-testid="EditMarginalPositionForm"]`); dentro ha `TpslConfigurator-takeProfit` / `-stopLoss` com
  `input[data-testid="valueInput-input"]` em **DINHEIRO** (`$330` = 16.5% de $2000) e um
  `valueInput-description` ("Preco 1.27163 . Lucro +16.50%"). O `button[data-testid="signSwitch"]` do
  stopLoss alterna o modo (`aria-label` = "Perda" ou "Lucro") — no modo **Lucro** o mesmo `$30` vira
  "Preco 1.27802 . Lucro +1.50%" (trava lucro). O investimento sai de `[data-testid="investment"]`
  ("Investimento $2,000"). Aplicar: `[data-testid="applyButton"]`; confirmar=False fecha pelo proprio `edit`.
  Medido 19:00: TP 16.5% -> $330 ("Preco 1.27163 . Lucro +16.50%"); SL '+1.5' -> $30 no modo Lucro
  ("Preco 1.27802 . Lucro +1.50%"), sem aplicar.
- **`vela` reajusta o `intervalo` sozinho** (5m -> 1h; 15m -> 3h). Para outro intervalo, chame `intervalo` depois.
- **`vela` espera o menu abrir**: `candleSize-N` so existe depois de `chartSettings` abrir (a ferramenta
  espera ate 2,5 s e reabre o menu uma vez) — a lista real vai de `candleSize-5` a `candleSize-2592000`
  (`candleSize-3600` = 1h existe; medido).
- **`ativo` substitui o instrumento da aba ATIVA** (nao abre aba nova).
- **Dialogo de confirmacao**: depois do clique em Comprar/Vender, mostra Preco de abertura, Investimento, Alavancagem,
  Volume, Take Profit +3% (preco), Stop Loss -1.5% (preco) e o `confirmButton`. O retorno traz `Confirmacao: ...`.
- **Botao Fechar da posicao**: tem `data-testid="close"` mas com TEXTO "Fechar" (ha varios "close" X de abas) -
  a ferramenta procura pelo texto.
- `valor`/`alavancagem` escrevem nos inputs `inputValue-input` (1o = Investimento $, 2o = Alavancagem) do
  ticket avançado (aberto por `allSettingsButton`, fechado por `AdvancedOpenPosition-header-closeButton`).
- Categorias de ativos: Forex (x2-x30, 24/7), Cripto (x2, 24/7), Ações/ETF/Commodities/Índices (fechadas fora
  do pregao - "Abre em HH:MM:SS").
- Se nao houver posicao aberta, `fechar` diz "Nenhuma posicao aberta para fechar".
- O preview tem de estar em trade.iqbroker.eu (sessao Google ja logada; cookies persistem).
- O estado tambem pode ser lido direto (sem ferramenta): a avaliacao JS da skill devolve JSON com os mesmos campos.

- **`capturar=True` tira um print do preview logo depois da acao, na MESMA chamada** (espera 0,5 s para a
  pagina repintar; devolve `{texto, imagem}`). Substitui o par `vela/indicador/ativo` + `tool_observar_preview(print)`:
  uma chamada em vez de duas. Se o print sair com o estado antigo, repita com espera - a pagina React
  pinta em ~200-400 ms.

## Abas, desenhos e indicadores (estado da plataforma)

- **Abas de ativos internas** (`AssetSelectorTabs`): cada `[data-testid^="AssetTab-"]` tem
  `data-tab-id` e um `button[data-testid="close"]` (20x20). `data-testid` repete-se (`AssetTab-1-margin_forex`
  para dois EUR/USD diferentes), entao a identidade e o `data-tab-id`. Fechar:
  `[...document.querySelectorAll('[data-testid^="AssetTab-"]')].filter(t => !t.className.includes('_selected_'))`
  -> `t.querySelector('button[data-testid="close"]').click()`. Manter so a aba em uso.
- **Abas do preview do Axio**: `#preview-tabs .preview-tab` tem `.preview-tab-x` (opacity 0 fora do hover -
  o clique por JS funciona: `document.querySelector('[data-aba="paba-N"] .preview-tab-x').click()`).
- **Desenhos** ficam em `localStorage['pwa.indicators.appliedgraphicaltools']`
  (`{"<conta>": {"<assetId>": [{indicatorType:"Fibonacci", assetId:1, data:{v1,v2,t1,t2,...}}]}}`) e os
  **indicadores aplicados** em `localStorage['pwa.indicators.appliedindicators']` (`{"<conta>": [{indicatorType:"RSI", tabId:...}]}`).
  Para limpar TUDO (o que nao quer manter): `localStorage.removeItem(...)` das duas chaves + recarregar a pagina.
  Medido: depois do reload o grafico fica sem indicadores (`#AppliedIndicators` ausente) e sem desenhos.
- **Ferramentas graficas** (painel Analise do grafico > Ferramentas graficas; 11 ferramentas em 3 grupos):
  Linhas: `drawingTool-ArrowLine` (Seta), `drawingTool-H-Line` (Horizontal), `drawingTool-Line` (Linha),
  `drawingTool-Freehand` (Lapis), `drawingTool-T-Line` (Tendencia), `drawingTool-V-Line` (Vertical);
  Fibonacci: `drawingTool-FibonacciArc` (Linhas de arco), `drawingTool-Fibonacci` (Linhas), `drawingTool-FibonacciSpiral` (Espiral);
  Formas: `drawingTool-Rectangle`, `drawingTool-Triangle`.
  Sao a mesma barra do fundo do grafico (`[data-testid="DrawingTools"]`).
- **Painel Analise do grafico** (`[data-testid="indicators"]` -> `/traderoom/chart-analysis`): itens
  `graphicalTools-menuItem` (Ferramentas graficas), `indicators-menuItem` (Indicadores),
  `scripts-menuItem` (Scripts - "Colar"/"Importar", lista vazia por omissao), `strategies-menuItem` (Estrategias),
  `templates-menuItem` (Modelos), `widgets-menuItem` (Widgets). Fecha por `header-closeButton`.
- **Configuracoes do grafico** (`[data-testid="chartSettings"]`): `candleSize-N` (5s..1M), `autoscale`/`autoScaleSwitch`
  (Escalonamento automatico), `candleTimer`/`candleTimerSwitch` (Cronometro de velas).
- **Ticket completo** (`allSettingsButton`): inputs `inputValue-input` (1o Investimento $, 2o Alavancagem),
  `TpslConfigurator-takeProfit`/`stopLoss` (checkbox + `valueInput-input`), `PendingOrderPrice` (checkbox
  "Compre quando o preco =" - ordem pendente, tem input depois de ligar) e "Usar o saldo para manter a posicao
  aberta" (checkbox). A ferramenta ainda preenche so investimento/alavancagem/TP/SL.

## Exemplos

```
tool_iqbroker(acao="estado")
tool_iqbroker(acao="estado", capturar=True)
tool_iqbroker(acao="ativo", nome="BTC", capturar=True)
tool_iqbroker(acao="vela", valor="60")         # 1m
tool_iqbroker(acao="intervalo", valor="900")   # 15 min
tool_iqbroker(acao="indicador", nome="RSI", capturar=True)
tool_iqbroker(acao="comprar", valor="1", alavancagem="2")
tool_iqbroker(acao="comprar", valor="1", alavancagem="30", take_profit="3", stop_loss="1.5", capturar=True)
tool_iqbroker(acao="fechar")
tool_iqbroker(acao="ajustar", stop_loss="+1.5", confirmar=False)   # ve como ficaria, sem aplicar
tool_iqbroker(acao="ajustar", stop_loss="+1.5")                  # trava lucro de 1.5% ($30 em $2000)
tool_iqbroker(acao="ajustar", take_profit="16.5", stop_loss="-7.65")
```

## OHLC das velas (2026-12-23)

O grafico do IQ Broker e um canvas (nao ha DOM de velas) e a pagina nao expoe os candles; por isso
`vela` le o OHLC de fonte publica (Yahoo Finance, `v8/finance/chart`) para o **ativo ativo**
(`assetInfo-name`) e devolve 6 velas no fim da resposta:

```
Velas OHLC - GBPUSD=X - 1h (Yahoo Finance)
23/12 16:00 UTC  O 1.27369  H 1.27520  L 1.27369  C 1.27465  D +0.08% +9.6 pips
23/12 17:00 UTC  O 1.27465  H 1.27515  L 1.27405  C 1.27504  D +0.03% +3.9 pips
23/12 18:00 UTC  O 1.27496  H 1.27533  L 1.27486  C 1.27497  D +0.00% +0.2 pips (em formacao)
```

- Simbolo: `AAA/BBB` -> `AAABBB=X` (forex); cripto (`BTC/USD`) -> `BTC-USD`; ouro/prata
  (`XAU/USD`, `XAG/USD`) -> `GC=F` / `SI=F`; ticker de acao (`NVDA`) -> `NVDA`.
- Intervalo: a fonte tem 1m, 2m, 5m, 15m, 30m, 1h, 1d, 1sem, 1mes. Pedido sem equivalente
  (ex. 10m=600) usa o suportado mais proximo e o cabecalho diz `[pedido 600s; a fonte usa 5m]`.
- `(em formacao)` = a vela ainda nao fechou. A vela extra do minuto corrente que a fonte devolve
  no fim e descartada (mesmo balde da vela real).
- `pips` so para pares de moeda fiat; cripto/metal/acao mostram so a variacao `%`.
- Se a fonte falhar (rede, simbolo desconhecido/404), o estado normal vem e a ultima linha diz
  `OHLC: sem velas (...)` — a acao `vela` em si nao falha por isso.
- Trocar a fonte/ativo nao muda o feed do broker: os numeros podem diferir por 1 pip do grafico.
- **Menu de candles preso (medido 2026-12-23)**: o popover `Suas contas` (mantine `role="dialog"`) as vezes fica
  aberto e o `chartSettings` deixa de abrir a lista (`ERRO: sem candleSize-N`). Recarregar o traderoom
  resolve; e para nao depender do menu, `velas` devolve o OHLC sem tocar no grafico.

## Robustez do estado e do confirmar (2026-12-22)

- **Fora do traderoom, a ferramenta volta sozinha**: se o preview estiver no portfolio
  (`/traderoom/trades`) ou no detalhe de uma posicao fechada, `estado`/`comprar`/`vender`/`fechar`/
  `ajustar`/`ativo`/`vela`/`intervalo`/`indicador` abrem `https://trade.iqbroker.eu/traderoom`
  antes de ler (`_garantir_traderoom`). Era a causa do "sem ativo / posicoes: nenhuma" com a
  posicao aberta.
- **`_confirmar` espera o `confirmButton` aparecer (ate 5 s)** antes de clicar - o dialogo do
  IQ Broker as vezes so monta depois de o ticket/fechar responder.
- **Depois de confirmar, a ferramenta espera o dialogo FECHAR** (`_dialogo_fechou`). Se o botao
  Confirmar continuar na pagina, o retorno traz um AVISO: **nao clique outra vez** - o clique
  anterior PODE ter processado a ordem (aconteceu 2x no TRADER: duas posicoes abertas, -$22,52 e
  -$13,60).
- **Nunca misture `operar_preview(clicar)` com `tool_iqbroker(comprar/vender)` sobre o mesmo
  botao Confirmar**: o clique por JS processa a ordem SEM fechar o dialogo; o clique real
  seguinte (no mesmo botao) abre uma SEGUNDA posicao. Depois de um clique por JS num botao
  que grava, leia o estado/posicoes antes de qualquer novo gesto.
