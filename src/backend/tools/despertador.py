"""Ferramenta do despertador: o agente marca quando quer ser acordado e encerra a rodada.

Distinta de 'tool_aguardar_confirmacao', que espera AQUI dentro e gasta o tempo da
rodada: esta grava a intencao, devolve o controlo ao utilizador e faz o Axio voltar
sozinho, com a nota do agente como primeira mensagem da rodada nova.
"""

from datetime import datetime

from src.backend.services import despertador
from src.backend.state import chave_do_workspace
from src.backend.tools.registry import register


@register(
    "tool_agendar_despertar",
    "Agenda um despertar: FECHA a rodada e o Axio volta sozinho quando a condicao se cumprir, com a 'nota' como primeira mensagem da rodada nova. O intervalo e escolha sua: de 1 minuto a dias ('30m', '2h', '2d'), o que a estrategia pedir - nunca para compilar, instalar ou testar, que se resolvem na mesma rodada. Gatilhos: depois_de, quando, quando_processo (o preferido para o que ja corre), quando_ficheiro; 'sinal' acorda mais cedo e 'prazo' e o teto. Detalhe de cada um: tool_manual('tool_agendar_despertar'). Ex.: {acao:'agendar', quando_processo:'proc_3', nota:'...', motivo:'...'}.",
    {
        "acao": {
            "tipo": "STRING",
            "desc": "agendar | estado | cancelar",
            "enum": ["agendar", "estado", "cancelar"],
            "padrao": "agendar",
        },
        "depois_de": {
            "tipo": "STRING",
            "desc": "Intervalo ate acordar, de 1 minuto a dias: '90' (minutos), '45s', '30m', '2h', '2d' ou '1h30'.",
            "padrao": "",
        },
        "quando": {
            "tipo": "STRING",
            "desc": "Instante de acordar: 'HH:MM' (hoje ou amanha) ou 'AAAA-MM-DD HH:MM'.",
            "padrao": "",
        },
        "quando_processo": {
            "tipo": "STRING",
            "desc": "Pid de um processo: acorda quando ele terminar (ex: 'proc_3' ou '8123').",
            "padrao": "",
        },
        "quando_ficheiro": {
            "tipo": "STRING",
            "desc": "Caminho que ainda nao existe: acorda quando ele aparecer.",
            "padrao": "",
        },
        "sinal": {
            "tipo": "STRING",
            "desc": "Texto ou expressao a vigiar na saida do processo de 'quando_processo': acorda MAIS "
                    "CEDO, com ele ainda a correr, quando a linha aparecer (ex: 'ERRO|Fatal|Traceback').",
            "padrao": "",
        },
        "prazo": {
            "tipo": "STRING",
            "desc": "Teto de espera: acorda mesmo sem a condicao se cumprir ('30m', '6h'). Serve para "
                    "nao dormir sobre um processo pendurado.",
            "padrao": "",
        },
        "nota": {
            "tipo": "STRING",
            "desc": "A instrucao que eu vou ler ao acordar: o que estava a esperar, o que ja esta feito e o que fazer a seguir (o que olhar/pesquisar se o resultado for o mesmo).",
            "padrao": "",
        },
        "motivo": {
            "tipo": "STRING",
            "desc": "Frase CURTA que o utilizador le na barra de status enquanto eu durmo, a dizer POR QUE parei (ex: 'a espera do resultado da campanha', 'construindo o produto'). Sem isto ele fica cego, sem saber porque decidi hibernar.",
            "padrao": "",
        },
        "area": {
            "tipo": "STRING",
            "desc": "Chave da area onde quero acordar, quando nao e a que estou a usar. Vazio = esta.",
            "padrao": "",
        },
        "pasta": {
            "tipo": "STRING",
            "desc": "Pasta do projeto onde quero acordar (ex: 'D:/.../VENDAS'). Vazio = a desta area.",
            "padrao": "",
        },
    },
)
def tool_agendar_despertar(acao="agendar", depois_de="", quando="", quando_processo="",
                           quando_ficheiro="", nota="", sinal="", prazo="", motivo="",
                           area="", pasta=""):
    acao = (acao or "agendar").strip().lower()
    if acao == "estado":
        return _texto_do_estado(area)
    if acao == "cancelar":
        resultado = despertador.cancelar("o agente desarmou o despertador", area=area)
        if not resultado.get("cancelado"):
            return f"Nao havia nada agendado ({resultado.get('motivo', '')})."
        return f"Despertador desarmado ({resultado.get('id', '')})."
    resultado = despertador.agendar(
        quando=quando,
        depois_de=depois_de,
        quando_processo=quando_processo,
        quando_ficheiro=quando_ficheiro,
        nota=nota,
        sinal=sinal,
        prazo=prazo,
        motivo=motivo,
        area=area,
        pasta=pasta,
    )
    if resultado.get("erro"):
        return "ERRO: " + resultado["erro"]
    texto = (
        "Despertador armado: " + resultado.get("descricao", "") + ".\n"
        f"Nota que vou ler ao acordar: {resultado.get('nota', '')}\n"
        "A rodada pode encerrar agora - eu volto sozinho no momento marcado. "
        "O utilizador pode cancelar pelo botao na barra de status."
    )
    if resultado.get("aviso"):
        texto += "\nAVISO: " + resultado["aviso"]
    return texto


def _texto_do_estado(area=""):
    dados = despertador.retrato(area)
    alvo = (area or "").strip()
    alvo = despertador.chave_da_area(alvo) if alvo else chave_do_workspace()
    if dados.get("estado") in ("nenhum", "", None) or dados.get("area") != alvo:
        outros = [o for o in (dados.get("todos") or []) if o.get("area") != alvo]
        texto = "Nada agendado nesta area."
        if outros:
            texto += "\nOutras areas com alarme: " + "; ".join(
                f"{o.get('nome') or o.get('area')} ({o.get('falta_humano') or o.get('estado')})"
                for o in outros
            )
        return texto
    return _texto_do_retrato(dados)


def _texto_do_retrato(dados):
    estado_atual = dados.get("estado")
    if estado_atual in ("nenhum", "", None):
        return "Nada agendado: nenhum despertador armado."
    if estado_atual == "armado":
        linhas = [
            f"Despertador ARMADO ({dados.get('id', '')}).",
            f"Gatilho: {dados.get('descricao', dados.get('descricao_do_gatilho', ''))}",
            f"Nota: {dados.get('nota', '')}",
        ]
        if dados.get("quando"):
            linhas.append(f"Instante marcado: {dados['quando']}")
        return "\n".join(linhas)
    if estado_atual == "disparado":
        return (
            "O despertador JA DISPAROU "
            f"({dados.get('disparado_em', '')}). Gatilho: {dados.get('descricao_do_gatilho', '')}\n"
            f"Nota: {dados.get('nota', '')}"
        )
    if estado_atual == "cancelado":
        cancelado_em = dados.get("cancelado_em", "")
        disparado_em = dados.get("disparado_em", "")
        quando = " as " + cancelado_em if cancelado_em else ""
        if disparado_em:
            return (
                "O despertador ja tinha DISPARADO as " + disparado_em +
                " e foi cancelado depois" + quando +
                f". Motivo: {dados.get('motivo') or 'nao registado'}."
            )
        return "O ultimo despertador foi cancelado" + quando + "."
    return f"Estado do despertador: {estado_atual} ({datetime.now().strftime('%H:%M')})."
