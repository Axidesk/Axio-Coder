"""A fronteira de escrita de um subagente: so toca no que lhe foi entregue.

Dois agentes no mesmo arquivo desfazem o trabalho um do outro, e nenhum modelo
merece confianca para respeitar uma divisa que so esta escrita no prompt. A
divisa e imposta aqui, no despacho da ferramenta: quem escreve fora do
territorio recebe um bloqueio em texto e aprende com ele.

Sem subagente a correr (`_TERRITORIO` vazio) nao ha restricao nenhuma - o
agente principal mantem o acesso de sempre.
"""

import contextvars
import os

from src.backend.state import estado

_TERRITORIO = contextvars.ContextVar("territorio_do_subagente", default=None)

_FERRAMENTAS_DE_ESCRITA = (
    "tool_salvar_arquivo",
    "tool_substituir_texto",
    "tool_substituir_tudo",
    "tool_substituir_lote",
    "tool_substituir_regex",
    "tool_deletar_arquivo",
    "tool_mover_funcao_verbatim",
    "tool_mover_bloco_verbatim",
    "tool_remover_funcao",
    "tool_desfazer",
    "tool_refazer",
    "tool_restaurar_lixeira",
    "tool_transferir",
    "tool_baixar_arquivo",
    "tool_preparar_captura",
    "tool_publicar_git",
    "tool_publicar_release",
)

_ARGUMENTOS_DE_CAMINHO = (
    "caminho_relativo",
    "arquivo",
    "arquivo_origem",
    "arquivo_destino",
    "caminho",
    "ficheiro",
    "caminhos",
    "ficheiros",
    "origem",
    "destino",
    "pasta_js",
    "pasta",
    "alvo",
)


def definir(caminhos):
    """Prende esta linha de execucao a uma lista de pastas/arquivos."""
    limpos = [p for p in (_normalizar(c) for c in (caminhos or [])) if p]
    _TERRITORIO.set(limpos or None)


def limpar():
    _TERRITORIO.set(None)


def atual():
    return _TERRITORIO.get()


def bloqueio(nome, args):
    """Texto do bloqueio quando a ferramenta escreve fora do territorio, senao None."""
    permitidos = _TERRITORIO.get()
    if not permitidos or nome not in _FERRAMENTAS_DE_ESCRITA:
        return None
    fora = []
    for chave in _ARGUMENTOS_DE_CAMINHO:
        valor = (args or {}).get(chave)
        if not valor:
            continue
        for parte in str(valor).splitlines():
            alvo = _normalizar(parte)
            if alvo and not any(_dentro(alvo, raiz) for raiz in permitidos):
                fora.append(parte.strip())
    if not fora:
        return None
    return (
        "[TERRITORIO] Este subagente so pode escrever em: " + ", ".join(permitidos) + ". "
        "Bloqueado: " + ", ".join(fora) + ". "
        "Nao repitas a chamada: descreve no resumo o que precisava de mudar ai e deixa "
        "esse arquivo para o agente principal ou para o subagente dono dele."
    )


def _normalizar(caminho):
    texto = str(caminho or "").strip().strip('"').strip("'")
    if not texto:
        return ""
    if not os.path.isabs(texto):
        raiz = estado.get("pasta_raiz") or ""
        if not raiz:
            return ""
        texto = os.path.join(raiz, texto)
    return os.path.normcase(os.path.abspath(texto))


def _dentro(alvo, raiz):
    return alvo == raiz or alvo.startswith(raiz.rstrip(os.sep) + os.sep)
