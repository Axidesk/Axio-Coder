"""Ferramenta de multiagentes: divide o trabalho e devolve so o resumo de cada um."""

import json

from src.backend.ai import subagentes
from src.backend.services import cena
from src.backend.state import estado
from src.backend.tools.registry import register


@register(
    "tool_agentes",
    "Divide um trabalho em subagentes que correm ao mesmo tempo, cada um com contexto e "
    "ferramentas proprios, e devolve o resumo de cada um. Use quando as partes forem "
    "independentes e valerem o custo de varias conversas. LEIA O MANUAL: tool_manual('tool_agentes')",
    {
        "tarefas": {
            "tipo": "STRING",
            "obrig": True,
            "desc": "JSON com a lista de tarefas: "
                    "[{\"nome\": \"...\", \"papel\": \"...\", \"instrucao\": \"...\", "
                    "\"territorio\": [\"pasta ou arquivo\"], \"ferramentas\": [\"tool_x\"]}]",
        },
        "objetivo": {
            "tipo": "STRING",
            "desc": "O que o conjunto tem de entregar no fim, numa frase",
        },
        "trabalhadores": {
            "tipo": "INTEGER",
            "desc": "Quantos agentes trabalham ao mesmo tempo (1 a 4). Escolhe pelo "
                    "trabalho: leva pequena com 2 ou 3, fila longa enche o teto. "
                    "Sem isto corre com um por tarefa, ate 4.",
        },
    },
    disponivel=lambda: bool(estado.get("multi_agentes")),
)
def tool_agentes(tarefas, objetivo="", trabalhadores=None):
    if not estado.get("multi_agentes"):
        return (
            "O modo Multi Agentes esta DESLIGADO no menu do +. "
            "Faz o trabalho sozinho, como sempre, ou pede ao utilizador para ligar o modo."
        )

    lista = _lista_de_tarefas(tarefas)
    if isinstance(lista, str):
        return lista

    try:
        cena.aquecer_a_cena()
    except Exception:
        pass

    modelo = estado.get("modelo_do_turno") or {}
    resultado = subagentes.executar(
        lista,
        modo=modelo.get("modo", "auto"),
        use_deepseek=bool(modelo.get("use_deepseek")),
        ai_model=modelo.get("ai_model", "gemini"),
        trabalhadores=trabalhadores,
    )
    corpo = subagentes.descrever(resultado)

    if objetivo:
        return f"Objetivo do conjunto: {objetivo}\n\n{corpo}"
    return corpo


def _lista_de_tarefas(tarefas):
    """A lista de tarefas pedida, ou o texto do erro quando o JSON nao serve."""
    if isinstance(tarefas, list):
        return tarefas
    texto = str(tarefas or "").strip()
    if not texto:
        return "ERRO: 'tarefas' veio vazio. Envia o JSON com pelo menos uma tarefa."
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as erro:
        return (
            f"ERRO: 'tarefas' nao e um JSON valido ({erro.msg}, linha {erro.lineno}). "
            "Envia uma lista de objetos com 'nome', 'papel', 'instrucao' e 'territorio'."
        )
    if isinstance(dados, dict):
        dados = dados.get("tarefas") or []
    if not isinstance(dados, list) or not dados:
        return "ERRO: 'tarefas' precisa de ser uma lista com pelo menos uma tarefa."
    return dados
