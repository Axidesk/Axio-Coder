"""Ferramenta do modo persistente: abre, conclui, pausa e consulta a missao deste workspace.

Enquanto a missao estiver ativa, o loop nao deixa a rodada fechar: devolve ao
modelo uma mensagem de continuacao, no mesmo turno, ate o criterio de fim ser
cumprido e provado (acao='concluir') ou o modo ser pausado/parado.
"""

from src.backend.services import persistente
from src.backend.state import estado, emit_event
from src.backend.tools.registry import register


@register(
    "tool_modo_persistente",
    "Abre, conclui, pausa ou consulta a MISSAO PERSISTENTE deste workspace: com ela ativa o sistema devolve uma "
    "mensagem de continuacao no mesmo turno em vez de deixar a rodada fechar. Use acao='iniciar' (objetivo + "
    "criterio_fim + plano) ao comecar; 'concluir' so com prova; 'pausar'/'retomar'/'estado'. "
    "LEIA O MANUAL: tool_manual('tool_modo_persistente')",
    {
        "acao": {
            "tipo": "STRING",
            "desc": "iniciar | concluir | pausar | retomar | estado",
            "enum": ["iniciar", "concluir", "pausar", "retomar", "estado"],
            "padrao": "estado",
        },
        "objetivo": {
            "tipo": "STRING",
            "desc": "O que tem de ser entregue, em uma ou duas frases concretas (no iniciar).",
            "padrao": "",
        },
        "criterio_fim": {
            "tipo": "STRING",
            "desc": "O que tem de ser verdade, e como se prova, para a missao valer como concluida.",
            "padrao": "",
        },
        "plano": {
            "tipo": "STRING",
            "desc": "Nome (ou caminho) do plano .md ja criado com tool_iniciar_plano.",
            "padrao": "",
        },
        "prova": {
            "tipo": "STRING",
            "desc": "No concluir: o que foi entregue e como se verifica.",
            "padrao": "",
        },
        "motivo": {
            "tipo": "STRING",
            "desc": "No pausar: o motivo, numa frase.",
            "padrao": "",
        },
    },
    disponivel=lambda: bool(estado.get("modo_persistente")) or persistente.ativo(),
)
def tool_modo_persistente(acao="estado", objetivo="", criterio_fim="", plano="", prova="", motivo=""):
    if not (bool(estado.get("modo_persistente")) or persistente.ativo()):
        return ("O Modo Persistente esta DESLIGADO neste workspace. Peca ao utilizador para ligar o interruptor "
                "'Modo Persistente' no menu + do chat - cada projeto tem o seu interruptor.")
    acao = str(acao or "estado").strip().lower()
    if acao == "iniciar":
        if persistente.ativo():
            return "Ja existe uma missao persistente ativa neste workspace. Use acao='estado', 'pausar' ou 'concluir'."
        modelo = estado.get("modelo_do_turno") or {}
        resultado = persistente.iniciar(objetivo, criterio_fim, plano,
                                        pasta=estado.get("pasta_raiz") or "", modelo=modelo)
        if not resultado.get("ok"):
            return f"ERRO: {resultado.get('erro')}"
        emit_event("status", message="Modo persistente: missao iniciada.")
        return ("MODO PERSISTENTE ATIVO neste workspace. Enquanto ele estiver ativo, o sistema NAO deixa a rodada "
                "fechar: quando voce tentar terminar, recebe uma mensagem de continuacao no mesmo turno. Trabalhe "
                "pelo plano, prove cada passo e so encerre com acao='concluir' e a prova do criterio de fim.")
    if acao == "concluir":
        resultado = persistente.concluir(prova)
        if not resultado.get("ok"):
            return f"ERRO: {resultado.get('erro')}"
        emit_event("status", message="Modo persistente: missao concluida.")
        return "Missao persistente CONCLUIDA. Entregue agora o texto final ao utilizador com a prova do que foi feito."
    if acao == "pausar":
        resultado = persistente.pausar(motivo)
        if not resultado.get("ok"):
            return f"ERRO: {resultado.get('erro')}"
        emit_event("status", message="Modo persistente: missao pausada.")
        return ("Missao persistente PAUSADA: a rodada pode fechar agora. Retome com acao='retomar' na proxima "
                "mensagem do utilizador.")
    if acao == "retomar":
        resultado = persistente.retomar()
        if not resultado.get("ok"):
            return f"ERRO: {resultado.get('erro')}"
        emit_event("status", message="Modo persistente: missao retomada.")
        return ("Missao persistente RETOMADA: o sistema volta a continuar o turno ate o criterio de fim ser "
                "cumprido e provado.")
    dados = persistente.estado_atual()
    if not dados.get("ativo"):
        return "Nenhuma missao persistente neste workspace."
    situacao = "concluida" if dados.get("concluido") else ("pausada" if dados.get("pausado") else "ativa")
    linhas = [
        f"Missao persistente ({situacao}) | volta {int(dados.get('voltas') or 0) + 1} | "
        f"inicio {persistente._relogio(dados.get('inicio'))} | saldo {persistente.texto_do_saldo()}",
        f"Objetivo: {dados.get('objetivo', '')}",
        f"Criterio de fim: {dados.get('criterio_fim', '')}",
        f"Plano: {dados.get('plano', '')}",
        f"Voltas seguidas sem progresso: {int(dados.get('sem_progresso') or 0)}",
    ]
    if dados.get("motivo_pausa"):
        linhas.append(f"Motivo da pausa: {dados.get('motivo_pausa')}")
    if dados.get("prova_final"):
        linhas.append(f"Prova final: {dados.get('prova_final')}")
    return "\n".join(linhas)
