"""Que modelo cada subagente usa, decidido por TIPO de trabalho.

O que a API expoe hoje (doc oficial, 2026-11-29): dois modelos - `deepseek-flash`
(V4.1-Flash-1017, com visao nativa) e `deepseek-v4-pro` (V4-Pro-0813, sem visao).
Rapido ou potente nao e outro modelo: e o parametro `thinking` (que vem LIGADO
por padrao) mais `reasoning_effort` (low/high/max).

A regra que amarra tudo: o subagente NUNCA sobe acima do maestro. Se a tarefa
precisa de mais do que o modelo que o utilizador escolheu, ela nao e tarefa de
subagente - e do agente principal. Subagente e para trabalho que se confere
barato: contar, procurar, ler e relatar.
"""

LEVES = ("varrer", "ler", "imagem")

_PEDE_CABECA = ("analis", "arquitet", "decid", "revis", "projet", "comparar", "auditar", "avaliar")

_POR_TIPO = {
    "varrer": "contar, procurar, listar, medir",
    "ler": "ler arquivo e relatar",
    "imagem": "olhar print, OCR, comparar imagem",
    "escrever": "escrever ou alterar arquivo",
    "computador": "operar a tela",
}

_FERRAMENTAS_DE_ESCRITA = (
    "tool_salvar_",
    "tool_substituir_",
    "tool_mover_",
    "tool_remover_",
    "tool_deletar_",
    "tool_marcar_",
    "tool_preparar_",
    "tool_gerar_modelo",
    "tool_transferir",
    "tool_baixar_",
    "tool_instalar_",
)

_ROTULOS = {
    "deepseek-flash": "DeepSeek Flash",
    "deepseek-v4-pro": "DeepSeek V4 Pro",
    "gemini-flash": "Gemini 3.8 Flash",
    "gemini": "Gemini 3.1 Pro",
}


def tipo_da_tarefa(tarefa, ferramentas=None):
    """O tipo declarado na tarefa; sem ele, inferido pelo que ela pede de facto.

    A regra do leve e a do trabalho que se confere barato: sem ferramenta de
    escrita e sem verbo de julgamento, o subagente leva o modelo rapido. Medido,
    a chamada cai de 2,2s para 1,0s e o resultado e o mesmo numa tarefa de mexer
    em atores ou de varrer arquivos.
    """
    declarado = str(tarefa.get("tipo") or "").strip().lower()
    if declarado in _POR_TIPO:
        return declarado

    pedidas = ferramentas
    if pedidas is None:
        pedidas = [str(p).strip() for p in (tarefa.get("ferramentas") or []) if str(p).strip()]
    if not pedidas:
        return "escrever"
    if any(p.startswith(_FERRAMENTAS_DE_ESCRITA) for p in pedidas):
        return "escrever"
    texto = str(tarefa.get("instrucao") or "").lower()
    if any(palavra in texto for palavra in _PEDE_CABECA):
        return "escrever"
    return "ler"


def escolher(tarefa, use_deepseek, ai_model, ferramentas=None):
    """(use_deepseek, ai_model, pensar) de um subagente, nunca acima do maestro."""
    tipo = tipo_da_tarefa(tarefa, ferramentas)
    if tipo not in LEVES:
        return bool(use_deepseek), ai_model, True
    if use_deepseek:
        return True, "deepseek-flash", False
    return False, "gemini-flash", False


def rotulo(use_deepseek, ai_model):
    """Nome legivel do modelo, para a faixa de agentes da interface."""
    chave = ai_model if not use_deepseek else (ai_model or "deepseek-flash")
    if use_deepseek and chave not in ("deepseek-flash", "deepseek-v4-pro"):
        chave = "deepseek-flash"
    return _ROTULOS.get(chave, chave)


