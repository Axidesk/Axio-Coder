"""Varias chamadas de ferramenta de uma resposta: juntas quando e seguro.

Uma resposta do modelo pode trazer varias chamadas, e o loop executava-as em
fila. Ler tres pastas, procurar em tres sitios ou medir tres arquivos nao tem
razao nenhuma para esperar um pelo outro.

O que NAO se parte e o que disputa estado: escrita de arquivo, terminal e
processos, a tela (preview e janelas), git, MCP e a memoria. Essas continuam em
fila, na ordem em que o modelo as pediu.
"""

from concurrent.futures import ThreadPoolExecutor

from src.backend.state import chave_do_workspace, ligar_area_da_thread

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

SO_DO_PRINCIPAL = (
    "tool_executar_processo",
    "tool_parar_processo",
    "tool_listar_processos",
    "tool_gerir_projeto",
    "tool_operar_",
    "tool_observar_",
    "tool_capturar_",
    "tool_medir_pintura",
    "tool_medir_fluidez",
    "tool_agentes",
    "tool_agendar_",
    "tool_reiniciar_",
    "tool_aguardar_",
    "tool_publicar_",
    "tool_instalar_",
    "tool_remover_mcp",
    "tool_gerenciar_memoria",
    "tool_gerenciar_preferencias",
    "tool_gerenciar_glossario",
    "tool_gerenciar_cofre",
    "tool_gerenciar_bootstrap",
    "tool_gerenciar_banco_vetorial",
    "tool_buscar_web",
)


def pode_correr_junto(nome):
    """Diz se uma ferramenta pode ser executada ao mesmo tempo que outra."""
    return not any(str(nome).startswith(prefixo) for prefixo in _NAO_SE_PARTEM)


def disponivel_para_subagente(nome):
    """Diz se a ferramenta pode entrar no conjunto de um subagente.

    Nao e a pergunta de pode_correr_junto: essa e sobre correr AO MESMO TEMPO,
    esta e sobre PODER USAR. Confundir as duas deixava o subagente sem nenhuma
    ferramenta de escrita - a lista de paralelismo exclui justamente
    tool_salvar_ e tool_substituir_, e um agente que nao escreve nao serve.

    O que fica de fora e o recurso UNICO do programa - terminal, processos,
    preview, janelas, git, memoria e os proprios agentes. Escrever ficheiros
    nao e recurso unico: cada subagente tem o seu territorio, imposto no
    despacho por ai/territorio.py.
    """
    if any(str(nome).startswith(prefixo) for prefixo in SO_DO_PRINCIPAL):
        return False
    return True


def correr(chamadas, executar):
    """Resultados na MESMA ordem das chamadas, juntos so quando todas podem."""
    chamadas = list(chamadas)
    if len(chamadas) < 2 or not all(pode_correr_junto(c.name) for c in chamadas):
        return [executar(c) for c in chamadas]
    dono = chave_do_workspace()

    def _prender_ao_turno(chamada):
        ligar_area_da_thread(dono)
        return executar(chamada)

    with ThreadPoolExecutor(max_workers=min(MAX_JUNTAS, len(chamadas))) as pool:
        return list(pool.map(_prender_ao_turno, chamadas))
