"""Pedidos ao utilizador durante a execucao: a pill que aparece acima do campo do chat."""
import time
import uuid

from src.backend.state import estado
from src.backend.tools.registry import register


def fila_de_pedidos():
    fila = estado.get("pedidos_ao_vivo")
    if not isinstance(fila, list):
        fila = []
        estado["pedidos_ao_vivo"] = fila
    return fila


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


def fechar_pedido(pedido_id):
    fila = fila_de_pedidos()
    for posicao, pedido in enumerate(fila):
        if pedido.get("id") == pedido_id:
            return fila.pop(posicao)
    return None


def listar_pedidos():
    agora = time.time()
    saida = []
    for pedido in fila_de_pedidos():
        restante = max(0, int(pedido.get("segundos", 30) - (agora - pedido.get("criado_em", agora))))
        saida.append({**pedido, "restante": restante})
    return saida


@register(
    "tool_pedir_ao_utilizador",
    "Pede algo ao utilizador DURANTE a execucao (uma imagem, uma verificacao no ecra, uma confirmacao): aparece como pill acima do campo do chat, com contador. Nao bloqueia: se ele nao responder, siga o trabalho.",
    {
        "texto": {"tipo": "STRING", "obrig": True, "desc": "O pedido, curto e concreto."},
        "segundos": {"tipo": "INTEGER", "padrao": 30, "desc": "Tempo sugerido para a acao."},
        "tipo": {"tipo": "STRING", "padrao": "acao", "desc": "acao | imagem | confirmacao"},
    },
)
def tool_pedir_ao_utilizador(texto, segundos=30, tipo="acao"):
    pedido = criar_pedido(texto, segundos, tipo)
    if not pedido:
        return "Pedido vazio: nada foi mostrado."
    return (f"Pill criada ({pedido['id']}): \"{pedido['texto']}\" com {pedido['segundos']}s. "
            f"Segue o trabalho sem esperar pela resposta.")
