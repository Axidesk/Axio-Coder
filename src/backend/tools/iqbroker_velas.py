"""Velas OHLC do instrumento ativo, lidas do Yahoo Finance (chart API v8).

O grafico do IQ Broker e um canvas (sem DOM de velas) e a pagina nao expoe
os candles; a fonte publica devolve o mesmo ativo em OHLC para analise.
"""

import datetime
import time

import requests

_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{simbolo}"
_CABECALHOS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Accept": "application/json",
}
_CRIPTO = {"BTC", "ETH", "SOL", "XRP", "DOGE", "ADA", "LTC", "BNB", "DOT", "AVAX",
           "LINK", "MATIC", "SHIB", "TRX", "TON", "BCH", "ATOM", "XLM", "UNI"}
_METAIS = {"XAU": "GC=F", "XAG": "SI=F"}
_SUPORTADOS = (
    (60, "1m", 60, "1d"),
    (120, "2m", 120, "5d"),
    (300, "5m", 300, "5d"),
    (900, "15m", 900, "1mo"),
    (1800, "30m", 1800, "1mo"),
    (3600, "60m", 3600, "3mo"),
    (86400, "1d", 86400, "6mo"),
    (604800, "1wk", 604800, "2y"),
    (2592000, "1mo", 2592000, "5y"),
)
_NOME = {"1m": "1m", "2m": "2m", "5m": "5m", "15m": "15m", "30m": "30m",
         "60m": "1h", "1d": "1d", "1wk": "1sem", "1mo": "1mes"}


def simbolo_do_ativo(ativo):
    bruto = str(ativo or "").strip().upper().replace(" ", "")
    if not bruto:
        return ""
    if "/" in bruto:
        base, cotacao = bruto.split("/", 1)
        if base in _METAIS and cotacao in ("USD", "USDT"):
            return _METAIS[base]
        if base in _CRIPTO:
            return f"{base}-{cotacao}"
        return f"{base}{cotacao}=X"
    return bruto


def _escolher_intervalo(segundos):
    alvo = max(1, int(segundos or 60))
    return min(_SUPORTADOS, key=lambda t: (abs(t[0] - alvo), t[0]))


def _casas(preco):
    valor = abs(float(preco or 0))
    if valor >= 1000:
        return 2
    if valor >= 10:
        return 3
    return 5


def _pip(ativo, preco):
    bruto = str(ativo or "").strip().upper()
    if "/" not in bruto:
        return 0.0
    base = bruto.split("/", 1)[0].strip()
    if base in _CRIPTO or base in _METAIS:
        return 0.0
    return 0.01 if abs(float(preco or 0)) >= 50 else 0.0001


def _balde(vela, intervalo, duracao):
    if intervalo == "1mo":
        data = datetime.datetime.fromtimestamp(vela["t"], datetime.timezone.utc)
        return (data.year, data.month)
    return vela["t"] // duracao


def ler_velas(ativo, segundos=3600, quantidade=6):
    simbolo = simbolo_do_ativo(ativo)
    if not simbolo:
        return None, "sem ativo na pagina do traderoom"
    _, intervalo, _, alcance = _escolher_intervalo(segundos)
    try:
        resp = requests.get(_URL.format(simbolo=simbolo),
                            params={"interval": intervalo, "range": alcance},
                            headers=_CABECALHOS, timeout=12)
    except Exception as exp:
        return None, f"falha de rede ao consultar {simbolo}: {type(exp).__name__}"
    if resp.status_code != 200:
        return None, f"{simbolo} recusado pela fonte (HTTP {resp.status_code})"
    try:
        resultado = resp.json()["chart"]["result"][0]
        tempos = resultado.get("timestamp") or []
        quote = (resultado.get("indicators") or {}).get("quote", [{}])[0]
    except Exception as exp:
        return None, f"resposta ilegivel da fonte para {simbolo} ({type(exp).__name__})"
    duracao = next((t[2] for t in _SUPORTADOS if t[1] == intervalo), 60)
    velas = []
    baldes = set()
    for i, marca in enumerate(tempos):
        try:
            abertura, maxima, minima, fecho = (quote["open"][i], quote["high"][i],
                                               quote["low"][i], quote["close"][i])
        except (KeyError, IndexError, TypeError):
            continue
        if None in (abertura, maxima, minima, fecho):
            continue
        vela = {"t": int(marca), "o": float(abertura), "h": float(maxima),
                "l": float(minima), "c": float(fecho)}
        balde = _balde(vela, intervalo, duracao)
        if balde in baldes:
            continue
        baldes.add(balde)
        velas.append(vela)
    if not velas:
        return None, f"a fonte nao devolveu velas para {simbolo} ({intervalo})"
    return {"simbolo": simbolo, "intervalo": intervalo, "velas": velas[-max(1, int(quantidade or 6)):]}, ""


def texto_velas(ativo, segundos=3600, quantidade=6):
    pacote, erro = ler_velas(ativo, segundos, quantidade)
    if erro:
        return f"OHLC: sem velas ({erro})."
    simbolo = pacote["simbolo"]
    intervalo = pacote["intervalo"]
    velas = pacote["velas"]
    duracao = next((t[2] for t in _SUPORTADOS if t[1] == intervalo), 60)
    nome = _NOME.get(intervalo, intervalo)
    pedido = int(segundos or 60)
    cabeca = f"Velas OHLC - {simbolo} - {nome} (Yahoo Finance)"
    if duracao != pedido:
        cabeca += f" [pedido {pedido}s; a fonte usa {nome}]"
    casas = _casas(velas[-1]["c"])
    pip = _pip(ativo, velas[-1]["c"])
    agora = time.time()
    linhas = [cabeca]
    for vela in velas:
        hora = datetime.datetime.fromtimestamp(vela["t"], datetime.timezone.utc).strftime("%d/%m %H:%M")
        variacao = (vela["c"] - vela["o"]) / vela["o"] * 100.0 if vela["o"] else 0.0
        extra = ""
        if pip:
            extra = f" {variacao / 100.0 * vela['o'] / pip:+.1f} pips"
        em_formacao = " (em formacao)" if vela["t"] + duracao > agora else ""
        linhas.append(
            f"{hora} UTC  O {vela['o']:.{casas}f}  H {vela['h']:.{casas}f}  "
            f"L {vela['l']:.{casas}f}  C {vela['c']:.{casas}f}  "
            f"D {variacao:+.2f}%{extra}{em_formacao}"
        )
    return "\n".join(linhas)
