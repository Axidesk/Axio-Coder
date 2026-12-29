# 01 - Screening de ativos (Yahoo 60m)

Colar em tool_executar_python. Le os candles H1 fechados (descarta o em formacao) e mede RSI14, Bollinger(20,2), EMA20/50 e ATR14.

```python
import requests, datetime as dt

def candles(ticker, rng='5d'):
    url = 'https://query1.finance.yahoo.com/v8/finance/chart/' + ticker + '?interval=60m&range=' + rng
    r = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=20)
    j = r.json()['chart']['result'][0]
    ts, q = j['timestamp'], j['indicators']['quote'][0]
    rows = [(dt.datetime.fromtimestamp(t, dt.UTC).replace(tzinfo=None), q['open'][i], q['high'][i], q['low'][i], q['close'][i])
            for i, t in enumerate(ts) if q['close'][i] is not None]
    now = dt.datetime.now(dt.UTC).replace(tzinfo=None)
    return [r for r in rows if r[0].replace(minute=0, second=0, microsecond=0) + dt.timedelta(hours=1) <= now]

def rsi(cl, n=14):
    g = l = 0.0
    for i in range(1, n + 1):
        d = cl[i] - cl[i - 1]; g += max(d, 0); l += max(-d, 0)
    ag, al = g / n, l / n
    for i in range(n + 1, len(cl)):
        d = cl[i] - cl[i - 1]
        ag = (ag * (n - 1) + max(d, 0)) / n; al = (al * (n - 1) + max(-d, 0)) / n
    return 100.0 if al == 0 else 100 - 100 / (1 + ag / al)

def bb(cl, n=20, k=2):
    s = sum(cl[-n:]) / n
    sd = (sum((c - s) ** 2 for c in cl[-n:]) / n) ** 0.5
    return s, s + k * sd, s - k * sd

def ema(vals, n):
    k = 2 / (n + 1); e = vals[0]
    for v in vals[1:]: e = v * k + e * (1 - k)
    return e

def atr(rows, n=14):
    trs = []
    for i in range(1, len(rows)):
        h, l, pc = rows[i][2], rows[i][3], rows[i - 1][4]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(trs[-n:]) / n

ativos = [('GBPUSD=X', 'GBP/USD'), ('EURUSD=X', 'EUR/USD'), ('JPY=X', 'USD/JPY'), ('AUDUSD=X', 'AUD/USD'), ('BTC-USD', 'BTC/USD')]
for ticker, nome in ativos:
    rows = candles(ticker)
    if len(rows) < 30:
        print(nome, 'sem candles'); continue
    cl = [r[4] for r in rows]
    s, up, lo = bb(cl)
    posb = (cl[-1] - lo) / (up - lo) * 100 if up > lo else 50
    print('%-8s C=%.5f RSI=%.1f BB%%=%.0f EMA20=%.5f EMA50=%.5f ATR=%.5f' % (
        nome, cl[-1], rsi(cl[-40:]), posb, ema(cl[-60:], 20), ema(cl[-100:], 50), atr(rows[-30:])))
```

## Como ler o rankeamento

- Tendencia de alta: preco > EMA20 > EMA50 e RSI 50-68 -> comprar pullback na EMA20/Bollinger media; SL 1-1,5 ATR abaixo; alvo no topo anterior estendido.
- Tendencia de baixa: preco < EMA20 < EMA50 e RSI 30-50 -> vender repique na EMA20/EMA50; SL acima do nivel; alvo no fundo anterior.
- BB%% >= 90 com RSI > 65: esticado perto da banda superior -> nao comprar ali; esperar pullback ou rejeicao para vender contra o range.
- BB%% <= 15 com RSI < 35: fundo da banda -> nao vender ali; esperar repique ou confirmacao de rompimento com fechamento H1.
- Bandas muito estreitas (squeeze): range; operar so as bordas ou esperar rompimento fechado.
- ATR14 e a regua do stop: 1 ATR = distancia tipica do H1; usar 1 a 1,5 ATR alem do nivel tecnico.
- Spread tambem entra no ranking: medir no tool_iqbroker(acao='estado') (ex: USD/JPY 0,063 = 6,3 pips em horario fino e caro; GBP/USD 1,4 pip normal).

## Outros timeframes (timing fino)

- Basta trocar `interval` e `range` na mesma funcao `candles`: 15m/5d (timing de entrada), 5m/1d (scalp), 60m/1mo (tendencia), 1d/3mo (contexto diario).
- Na sessao asiatica (00:00-07:00 UTC) o 5m costuma devolver 2 ou 3 candles so - nao use para decidir; use o 15m.
- A ULTIMA linha da lista e o candle EM FORMACAO e aparece com O=H=L=C (um so tick). Descartar antes de avaliar fechamento (o filtro de hora fechada do script H1 acima ja faz isso).
- `yfinance` NAO esta instalado no interpretador do Axio - usar `requests` direto na chart API (como o script acima). Erro: ModuleNotFoundError: No module named 'yfinance'.

## Fonte

- Yahoo Finance chart API 60m: usado desde 23/12 com sucesso nos 5 ativos acima. Em feriado devolve None -> usar o preco do print do broker.
