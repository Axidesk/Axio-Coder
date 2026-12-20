# tool_iqbroker — operar o IQ Broker em 1 chamada

Abre/fecha/consulta posicoes no IQ Broker (trade.iqbroker.eu) pelo preview do Axio.
Faz por JS (React) o que o preview faria em 3-4 chamadas - sem print e sem mapa.
A receita completa da plataforma (seletores, indicadores, armadilhas) vive na skill
`operar-iqbroker-no-preview`.

## Acoes

| acao | args | o que faz |
|---|---|---|
| `estado` (padrao) | - | ativo, compra/venda (preco), spread, vela, intervalo, investimento, disponivel, posicoes, quantos botoes Fechar |
| `comprar` | `valor` ($, opcional), `alavancagem` (opcional), `confirmar` | abre o ticket avançado se `valor`/`alavancagem`, clica Comprar e Confirmar |
| `vender` | idem | idem, lado venda |
| `fechar` | `confirmar` | clica o primeiro botao "Fechar" visivel e confirma; repete ate 5 |
| `ativo` | `nome` (ex. `EUR/USD`, `BTC`, `NVDA`) | busca no campo Ticker, clica a 1a linha que casa |
| `vela` | `valor` = segundos (60, 300, 900, 3600...) | troca o Tempo de vela (candleSize-N) |
| `intervalo` | `valor` = segundos (120, 300, 900, 1800, 3600, 10800, 86400, 2592000) | troca o Intervalo do grafico (timeframe-N) |
| `indicador` | `nome` (ex. `RSI`, `MACD`, `Bollinger`) | painel Indicadores -> Popular -> 1o item que casa -> Aplicar -> fecha o painel |

## Regras que a medicao deixou

- **A vela tem de ser <= intervalo.** Se escolher intervalo menor que a vela (ex. vela 5m + intervalo 15 min),
  o app recusa em silencio (so um tooltip "Não é mais possível aumentar o zoom..."). Tente primeiro `vela`
  pequena (ex. 60) e depois o `intervalo`.
- **Há `buyButton`/`sellButton` DUPLICADOS no DOM** quando o ticket avançado esta aberto (um escondido, w=0).
  A ferramenta escolhe o visivel (`offsetParent !== null`), entao nao caia no erro de clicar no escondido.
- **`[data-testid="close"]` nao e o botao Fechar da posicao** (ha varios X de abas) - a ferramenta acha pelo TEXTO
  "Fechar" do botao.
- **Cliques por JS funcionam** nestes botoes React (medido: comprar/vender/fechar/confirmar, busca de ativo com
  setter nativo + evento input, inputs do ticket com o setter + input/change).
- **O spread e o custo**: com $1 no EUR/USD (x30, volume $30) o L/P nasce -$0.01 (~1%). No BTC x2, $1 -> volume $2.
- `valor`/`alavancagem` escrevem nos inputs `inputValue-input` (1o = Investimento $, 2o = Alavancagem) do
  ticket avançado (aberto por `allSettingsButton`, fechado por `AdvancedOpenPosition-header-closeButton`).
- Categorias de ativos: Forex (x2-x30, 24/7), Cripto (x2, 24/7), Ações/ETF/Commodities/Índices (fechadas fora
  do pregao - "Abre em HH:MM:SS").
- Se nao houver posicao aberta, `fechar` diz "Nenhuma posicao aberta para fechar".
- O preview tem de estar em trade.iqbroker.eu (sessao Google ja logada; cookies persistem).
- O estado tambem pode ser lido direto (sem ferramenta): a avaliacao JS da skill devolve JSON com os mesmos campos.

## Exemplos

```
tool_iqbroker(acao="estado")
tool_iqbroker(acao="ativo", nome="BTC")
tool_iqbroker(acao="vela", valor="60")         # 1m
tool_iqbroker(acao="intervalo", valor="900")   # 15 min
tool_iqbroker(acao="indicador", nome="RSI")
tool_iqbroker(acao="comprar", valor="1", alavancagem="2")
tool_iqbroker(acao="fechar")
```
