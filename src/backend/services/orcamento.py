"""Orcamento do trabalho autonomo: o teto de gasto e o registo de cada lancamento.

Sem teto definido nenhum gasto passa - e a regra que transforma um cartao guardado
no cofre numa autonomia com stop loss. Cada lancamento leva motivo porque e por ele
que o dono audita, dias depois, o que a maquina decidiu gastar.
"""

import json
import threading
import time
import urllib.request
from datetime import datetime

from src.backend.config import caminho_data
from src.backend.services.persistencia import gravar_json_atomico
from src.backend.services.settings import load_settings

NOME_ARQUIVO = "orcamento.json"
SALDO_URL = "https://api.deepseek.com/user/balance"
SALDO_VALIDADE = 300
_SALDO_EM_MEMORIA = {"quando": 0.0, "dados": None}


def _caminho():
    return caminho_data(NOME_ARQUIVO)


def _ler():
    try:
        with open(_caminho(), "r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar(dados):
    gravar_json_atomico(_caminho(), dados or {})


def _agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _numero(valor):
    try:
        return round(float(str(valor).replace(",", ".").strip()), 2)
    except (TypeError, ValueError):
        return 0.0


def dinheiro(valor):
    return f"{_numero(valor):,.2f}".replace(",", " ").replace(".", ",") + " EUR"


def definido(dados=None):
    dados = dados if dados is not None else _ler()
    return _numero(dados.get("teto")) > 0


CATEGORIAS_DE_OPERACAO = {"api", "credito", "tokens", "operacao"}


def _do_cartao(lancamento):
    """Diz se o lancamento saiu do cartao.

    Credito de API e custo de operacao da maquina, nao compra feita com o cartao:
    se descontasse do teto, o dinheiro que o dono deu para gastar encolhia cada
    vez que o agente pensava - e o agente chegou a subir o teto a mao para
    compensar, falseando o limite. O lancamento fica no registo (auditoria),
    mas fora da conta do cartao.
    """
    if not isinstance(lancamento, dict):
        return False
    if lancamento.get("estado") != "aprovado":
        return False
    return (lancamento.get("categoria") or "").strip().lower() not in CATEGORIAS_DE_OPERACAO


def gasto(dados=None):
    dados = dados if dados is not None else _ler()
    total = 0.0
    for lancamento in dados.get("lancamentos") or []:
        if _do_cartao(lancamento):
            total += _numero(lancamento.get("valor"))
    return round(total, 2)


def resta(dados=None):
    dados = dados if dados is not None else _ler()
    return round(_numero(dados.get("teto")) - gasto(dados), 2)


def definir_teto(valor):
    numero = _numero(valor)
    if numero < 0:
        return {"ok": False, "erro": "O teto nao pode ser negativo."}
    dados = _ler()
    dados["teto"] = numero
    dados.setdefault("lancamentos", [])
    if not dados.get("criado_em"):
        dados["criado_em"] = _agora()
    _gravar(dados)
    return {"ok": True, "teto": numero, "gasto": gasto(dados), "resta": resta(dados)}


def registar(valor, motivo, categoria=""):
    numero = _numero(valor)
    if numero <= 0:
        return {"ok": False, "erro": "O valor tem de ser maior que zero."}
    motivo = (motivo or "").strip()
    if not motivo:
        return {"ok": False, "erro": "Todo gasto precisa de motivo: e por ele que o dono audita depois."}
    dados = _ler()
    if not definido(dados):
        return {"ok": False, "erro": "Nao ha teto definido. Sem teto, nenhum gasto passa."}
    categoria = (categoria or "").strip() or "geral"
    if categoria.lower() in CATEGORIAS_DE_OPERACAO:
        lancamento = {
            "quando": _agora(),
            "valor": numero,
            "motivo": motivo,
            "categoria": categoria,
            "estado": "aprovado",
        }
        dados.setdefault("lancamentos", []).append(lancamento)
        _gravar(dados)
        return {
            "ok": True,
            "lancamento": lancamento,
            "fora_do_cartao": True,
            "gasto": gasto(dados),
            "resta": resta(dados),
        }
    disponivel = resta(dados)
    if numero > disponivel:
        return {
            "ok": False,
            "erro": f"RECUSADO: {dinheiro(numero)} passa do que resta ({dinheiro(disponivel)}) "
                    f"do teto de {dinheiro(dados.get('teto'))}.",
            "resta": disponivel,
        }
    lancamento = {
        "quando": _agora(),
        "valor": numero,
        "motivo": motivo,
        "categoria": (categoria or "").strip() or "geral",
        "estado": "aprovado",
    }
    dados.setdefault("lancamentos", []).append(lancamento)
    _gravar(dados)
    return {"ok": True, "lancamento": lancamento, "gasto": gasto(dados), "resta": resta(dados)}


def _chave_api():
    try:
        return str((load_settings().get("deepseek") or {}).get("api_key") or "").strip()
    except Exception:
        return ""


def saldo_api(recarregar=False, esperar=True):
    """Credito que resta na API, lido do fornecedor (com cache de SALDO_VALIDADE).

    `esperar=False` e para quem esta a SERVIR um ecra: devolve o ultimo valor
    conhecido e manda a leitura para segundo plano. MEDIDO a 2026-12-08, na janela
    de Configuracoes: a rota /api/creditos chama isto no caminho do pedido com um
    timeout de 8 s - com o fornecedor lento (o caso de 3+ agentes a consumir a
    mesma chave) a janela ficava ate 8 s sem pintar. Ler um saldo nao e razao para
    segurar a interface; a leitura continua a acontecer, so deixa de ser a frente.
    """
    if not recarregar and _SALDO_EM_MEMORIA["dados"] is not None:
        if (time.time() - _SALDO_EM_MEMORIA["quando"]) < SALDO_VALIDADE:
            return _SALDO_EM_MEMORIA["dados"]
    if not esperar:
        return _saldo_sem_prender_o_pedido()
    return _saldo_do_fornecedor()


_LEITURA_DO_SALDO = {"fio": None}
_LEITURA_DO_SALDO_LOCK = threading.Lock()

# Quanto um ECRÃ espera pelo fornecedor antes de mostrar o valor anterior. Curto de
# proposito: o ecra nao e o sitio de esperar por uma API de terceiros.
ESPERA_MAXIMA_DO_ECRA = 1.2


def _saldo_sem_prender_o_pedido():
    """Le o saldo em segundo plano, esperando o minino: um so fio de cada vez.

    Devolve o valor fresco quando o fornecedor responde dentro de
    ESPERA_MAXIMA_DO_ECRA e, quando nao responde, o ultimo valor conhecido - a
    leitura continua ate acabar e o pedido seguinte ja a encontra feita. Sem o
    registo do fio, cada pedido do ecra abria a SUA leitura e o fornecedor
    recebia uma rajada de pedidos iguais.
    """
    with _LEITURA_DO_SALDO_LOCK:
        fio = _LEITURA_DO_SALDO.get("fio")
        if fio is None or not fio.is_alive():
            fio = threading.Thread(target=_saldo_do_fornecedor, daemon=True, name="saldo-da-api")
            _LEITURA_DO_SALDO["fio"] = fio
            fio.start()
    fio.join(timeout=ESPERA_MAXIMA_DO_ECRA)
    guardado = _SALDO_EM_MEMORIA["dados"]
    if guardado is not None:
        return guardado
    return {"ok": False, "erro": "A ler o credito da API: o valor aparece no proximo pedido."}


def _saldo_do_fornecedor():
    """O corpo bloqueante de saldo_api: fala com o fornecedor e guarda o resultado."""
    chave = _chave_api()
    if not chave:
        return {"ok": False, "erro": "Sem chave da API nas Configuracoes: nao da para medir o credito."}
    pedido = urllib.request.Request(
        SALDO_URL,
        headers={"Authorization": f"Bearer {chave}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(pedido, timeout=8) as resposta:
            corpo = json.loads(resposta.read().decode("utf-8"))
    except Exception as erro:
        return {"ok": False, "erro": f"A leitura do saldo falhou: {erro}"}
    contas = corpo.get("balance_infos") or []
    conta = contas[0] if contas else {}
    resultado = {
        "ok": True,
        "disponivel": bool(corpo.get("is_available")),
        "moeda": conta.get("currency", "USD"),
        "saldo": _numero(conta.get("total_balance")),
        "ofertado": _numero(conta.get("granted_balance")),
        "carregado": _numero(conta.get("topped_up_balance")),
        "lido_em": _agora(),
    }
    dados = _ler()
    anterior = dados.get("saldo_api") or {}
    if anterior.get("valor") is not None:
        resultado["anterior"] = _numero(anterior.get("valor"))
        resultado["anterior_em"] = anterior.get("lido_em", "")
        resultado["gasto_desde"] = round(resultado["anterior"] - resultado["saldo"], 2)
    dados["saldo_api"] = {"valor": resultado["saldo"], "lido_em": resultado["lido_em"]}
    try:
        _gravar(dados)
    except OSError:
        pass
    _SALDO_EM_MEMORIA["dados"] = resultado
    _SALDO_EM_MEMORIA["quando"] = time.time()
    return resultado


def retrato():
    dados = _ler()
    return {
        "definido": definido(dados),
        "teto": _numero(dados.get("teto")),
        "gasto": gasto(dados),
        "resta": resta(dados),
        "criado_em": dados.get("criado_em", ""),
        "lancamentos": dados.get("lancamentos") or [],
    }


def texto_do_retrato(dados=None):
    dados = dados or retrato()
    if not dados.get("definido"):
        return ("Sem teto definido: NENHUM gasto passa ate o dono fixar um valor. "
                "Defina com acao='definir' e valor=<o limite>.")
    linhas = [
        f"Teto: {dinheiro(dados.get('teto'))}  |  Gasto: {dinheiro(dados.get('gasto'))}  |  "
        f"Resta: {dinheiro(dados.get('resta'))}",
        "(teto e registo desta ferramenta, nao o saldo do banco: o cartao nao e consultado)",
    ]
    saldo = saldo_api()
    if saldo.get("ok"):
        linhas.append(
            f"Credito de API: {saldo.get('saldo'):.2f} {saldo.get('moeda')} "
            f"(lido {saldo.get('lido_em')})"
        )
    else:
        linhas.append(f"Credito de API: nao medido - {saldo.get('erro')}")
    lancamentos = dados.get("lancamentos") or []
    if not lancamentos:
        return "\n".join(linhas) + "\nNenhum lancamento ainda."
    linhas.append("")
    for lancamento in lancamentos[-25:]:
        linhas.append(
            f"  {lancamento.get('quando', '')}  {dinheiro(lancamento.get('valor'))}"
            f"  [{lancamento.get('categoria', 'geral')}]  {lancamento.get('motivo', '')}"
        )
    if len(lancamentos) > 25:
        linhas.append(f"  ... e mais {len(lancamentos) - 25} lancamento(s).")
    return "\n".join(linhas)
