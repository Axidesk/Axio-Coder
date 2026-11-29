"""Varias chamadas de ferramenta de uma resposta: juntas quando e seguro.

Uma resposta do modelo pode trazer varias chamadas, e o loop executava-as em
fila. Ler tres pastas, procurar em tres sitios ou medir tres arquivos nao tem
razao nenhuma para esperar um pelo outro.

O que NAO se parte e o que disputa estado: escrita de arquivo, terminal e
processos, a tela (preview e janelas), git, MCP e a memoria. Essas continuam em
fila, na ordem em que o modelo as pediu.
"""

from concurrent.futures import ThreadPoolExecutor

MAX_JUNTAS = 4

_NAO_SE_PARTEM = (
    "tool_salvar_",
    "tool_substituir_",
    "tool_mover_",
    "tool_remover_",
    "tool_deletar_",
    "tool_restaurar_",
    "tool_desfazer",
    "tool_refazer",
    "tool_marcar_",
    "tool_publicar_",
    "tool_instalar_",
    "tool_transferir",
    "tool_baixar_",
    "tool_preparar_",
    "tool_gerenciar_",
    "tool_executar_processo",
    "tool_parar_processo",
    "tool_listar_processos",
    "tool_gerir_projeto",
    "tool_operar_",
    "tool_observar_",
    "tool_capturar_",
    "tool_medir_pintura",
    "tool_medir_fluidez",
    "tool_mcp",
    "tool_agentes",
    "tool_agendar_",
    "tool_reiniciar_",
    "tool_aguardar_",
    "tool_buscar_web",
)


_SO_EM_FILA = (
    "tool_mcp",
)


def pode_correr_junto(nome):
    """Diz se uma ferramenta pode ser executada ao mesmo tempo que outra."""
    return not any(str(nome).startswith(prefixo) for prefixo in _NAO_SE_PARTEM)


def disponivel_para_subagente(nome):
    """Diz se a ferramenta pode entrar no conjunto de um subagente.

    Nao e a mesma pergunta de pode_correr_junto: aqui o que decide e poder ser
    USADA, nao poder ser usada ao mesmo tempo. O MCP de um programa de fora
    (Unreal, Blender) e um recurso unico - o subagente usa-o, mas a chamada
    entra numa fila global em mcp_cliente, nunca corre em paralelo com outra.
    """
    if pode_correr_junto(nome):
        return True
    return any(str(nome).startswith(prefixo) for prefixo in _SO_EM_FILA)


def correr(chamadas, executar):
    """Resultados na MESMA ordem das chamadas, juntos so quando todas podem."""
    chamadas = list(chamadas)
    if len(chamadas) < 2 or not all(pode_correr_junto(c.name) for c in chamadas):
        return [executar(c) for c in chamadas]
    with ThreadPoolExecutor(max_workers=min(MAX_JUNTAS, len(chamadas))) as pool:
        return list(pool.map(executar, chamadas))
