"""Pedidos ao utilizador durante a execucao: a pill que aparece acima do campo do chat."""
import time
import uuid

from src.backend.state import estado
from src.backend.tools.registry import register

PEDIDO_EXPIRADO = "expirou"
PEDIDO_ATENDIDO = "atendido"
PEDIDO_CANCELADO = "cancelado"


def fila_de_pedidos():
    fila = estado.get("pedidos_ao_vivo")
    if not isinstance(fila, list):
        fila = []
        estado["pedidos_ao_vivo"] = fila
    return fila


def respostas_de_pedidos():
    guardadas = estado.get("pedidos_respondidos")
    if not isinstance(guardadas, dict):
        guardadas = {}
        estado["pedidos_respondidos"] = guardadas
    return guardadas


def criar_pedido(texto, segundos, tipo):
    pedido = {
        "id": uuid.uuid4().hex[:10],
        "texto": (texto or "").strip()[:400],
        "segundos": max(5, min(int(segundos or 30), 900)),
        "tipo": tipo or "acao",
        "criado_em": time.time(),
        "hora": time.strftime("%H:%M:%S"),
        "estado": "aberto",
    }
    fila = fila_de_pedidos()
    fila.append(pedido)
    while len(fila) > 6:
        fila.pop(0)
    return pedido


def fechar_pedido(pedido_id, resposta=""):
    fila = fila_de_pedidos()
    for posicao, pedido in enumerate(fila):
        if pedido.get("id") == pedido_id:
            fila.pop(posicao)
            respostas_de_pedidos()[pedido_id] = {
                "resposta": (resposta or "").strip(),
                "hora": time.time(),
            }
            return pedido
    return None


def cancela_o_pedido(pedido_id):
    respostas_de_pedidos()[pedido_id] = {"resposta": "", "hora": time.time()}
    return fechar_pedido(pedido_id)


def listar_pedidos():
    agora = time.time()
    saida = []
    for pedido in fila_de_pedidos():
        restante = max(0, int(pedido.get("segundos", 30) - (agora - pedido.get("criado_em", agora))))
        saida.append({**pedido, "restante": restante})
    return saida


def _resposta_do_pedido(pedido_id):
    guardadas = respostas_de_pedidos()
    return guardadas.pop(pedido_id, None)


def esperar_pedido(pedido_id, segundos):
    """Bloqueia ate o utilizador carregar no OK (ou o tempo da pill esgotar).

    O pedido ao utilizador e uma PARAGEM deliberada do trabalho: pedir uma coisa e
    continuar a fazer outra da o mesmo que nao pedir. Devolve um dicionario com
    ``estado`` e a ``resposta`` que ele escreveu no campo.
    """
    fim = time.time() + segundos
    while time.time() < fim:
        pronto = _resposta_do_pedido(pedido_id)
        if pronto is not None:
            return {"estado": PEDIDO_ATENDIDO, "resposta": pronto.get("resposta", "")}
        if estado.get("cancel_requested"):
            cancela_o_pedido(pedido_id)
            return {"estado": PEDIDO_CANCELADO, "resposta": ""}
        if not any(p.get("id") == pedido_id for p in fila_de_pedidos()):
            pronto = _resposta_do_pedido(pedido_id)
            if pronto is not None:
                return {"estado": PEDIDO_ATENDIDO, "resposta": pronto.get("resposta", "")}
        time.sleep(0.25)
    fechar_pedido(pedido_id, "")
    return {"estado": PEDIDO_EXPIRADO, "resposta": ""}


@register(
    "tool_pedir_ao_utilizador",
    "Pede algo ao utilizador e ESPERA pela resposta: aparece uma pill por cima do campo do chat, com contador, e o trabalho fica parado ate ele carregar no OK ou o tempo acabar. Use sempre que precisar de um print, de uma confirmacao no ecra ou de uma decisao que so ele pode dar. LEIA O MANUAL: tool_manual('tool_pedir_ao_utilizador').",
    {
        "texto": {"tipo": "STRING", "obrig": True, "desc": "O pedido, curto e concreto."},
        "segundos": {"tipo": "INTEGER", "padrao": 120, "desc": "Quanto tempo esperar pela resposta."},
        "tipo": {"tipo": "STRING", "padrao": "acao", "desc": "acao | imagem | confirmacao"},
        "esperar": {"tipo": "BOOLEAN", "padrao": True, "desc": "false so avisa e segue."},
    },
)
def tool_pedir_ao_utilizador(texto, segundos=120, tipo="acao", esperar=True):
    pedido = criar_pedido(texto, segundos, tipo)
    if not pedido:
        return "Pedido vazio: nada foi mostrado."
    if not esperar:
        return (f"Pill criada ({pedido['id']}): \"{pedido['texto']}\" com {pedido['segundos']}s. "
                f"Segue o trabalho sem esperar pela resposta.")
    resultado = esperar_pedido(pedido["id"], pedido["segundos"])
    if resultado["estado"] == PEDIDO_ATENDIDO:
        resposta = resultado["resposta"]
        if resposta:
            return (f"O utilizador atendeu o pedido ({pedido['id']}) e escreveu: \"{resposta}\". "
                    "Siga esta resposta.")
        return (f"O utilizador atendeu o pedido ({pedido['id']}) - carregou no OK sem escrever nada. "
                "Continue a partir dai.")
    if resultado["estado"] == PEDIDO_CANCELADO:
        return f"Pedido ({pedido['id']}) cancelado porque a rodada foi interrompida."
    return (f"O utilizador NAO respondeu ao pedido ({pedido['id']}) em {pedido['segundos']}s. "
            "Nao repita a espera: siga o trabalho e diga no fim o que ficou a espera.")
