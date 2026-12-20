from src.backend.state import emit_event, estado
from src.backend.tools.registry import register


@register(
    "tool_computador",
    "Uso do computador guiado por visao (DeepSeek Flash; Gemini so no navegador). Por padrao controla a TELA DO "
    "WINDOWS (qualquer programa: clicar, digitar, teclas, rolar, arrastar em pixels reais) - tela='browser' abre um "
    "Chromium (Playwright) e url_inicial escolhe. Para pagina web prefira tool_observar_preview/tool_operar_preview. "
    "Fluxo: acao='executar' (objetivo), 'continuar' retoma, 'encerrar' fecha. LEIA O MANUAL: tool_manual('tool_computador').",
    {
        "objetivo": {"tipo": "STRING", "desc": "Descricao da tarefa (ex: 'abrir as configuracoes do Bloco de notas')", "padrao": ""},
        "acao": {"tipo": "STRING", "desc": "executar (inicia nova tarefa), continuar (retoma acao pendente) ou encerrar", "enum": ["executar", "continuar", "encerrar"], "padrao": "executar"},
        "url_inicial": {"tipo": "STRING", "desc": "URL inicial opcional (abre no navegador)", "padrao": ""},
        "confirmar": {"tipo": "BOOLEAN", "desc": "True para autorizar uma acao pendente que exigia confirmacao", "padrao": False},
        "tela": {"tipo": "STRING", "desc": "desktop (tela do Windows inteira) ou browser (Chromium); vazio decide pelo modelo", "enum": ["desktop", "browser"], "padrao": ""},
    },
    disponivel="computer",
)
def tool_computador(objetivo="", acao="executar", url_inicial="", confirmar=False, tela=""):
    emit_event("executing", function="Uso do computador")
    from src.backend.ai.computer_use import executar_computador
    modelo = estado.get("modelo_do_turno") or {}
    return executar_computador(
        objetivo,
        acao=acao,
        url_inicial=url_inicial,
        confirmar=confirmar,
        use_deepseek=bool(modelo.get("use_deepseek")),
        ai_model=modelo.get("ai_model") or "gemini",
        tela=tela,
    )
