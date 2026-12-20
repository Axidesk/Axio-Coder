from src.backend.state import emit_event, estado
from src.backend.tools.registry import register


@register(
    "tool_computador",
    "Controla um navegador Chromium real (uso do computador via Gemini 3.8 Flash ou DeepSeek Flash + Playwright). "
    "Use quando o usuario pedir para automatizar o navegador: navegar, clicar, digitar, preencher formularios, "
    "testar um fluxo web ou coletar informacao de sites. Para tarefas de codigo (ler/editar arquivos), use as "
    "ferramentas normais de arquivo, nao esta. Fluxo: acao='executar' (objetivo e url_inicial opcional), "
    "acao='continuar' e acao='encerrar'. LEIA O MANUAL: tool_manual('tool_computador').",
    {
        "objetivo": {"tipo": "STRING", "desc": "Descricao da tarefa de navegacao (ex: 'buscar Gemini API no Google')", "padrao": ""},
        "acao": {"tipo": "STRING", "desc": "executar (inicia nova tarefa), continuar (retoma acao pendente) ou encerrar", "enum": ["executar", "continuar", "encerrar"], "padrao": "executar"},
        "url_inicial": {"tipo": "STRING", "desc": "URL inicial opcional para abrir antes de comecar", "padrao": ""},
        "confirmar": {"tipo": "BOOLEAN", "desc": "True para autorizar uma acao pendente que exigia confirmacao", "padrao": False},
    },
    disponivel="computer",
)
def tool_computador(objetivo="", acao="executar", url_inicial="", confirmar=False):
    emit_event("executing", function="Uso do computador (navegador)")
    from src.backend.ai.computer_use import executar_computador
    modelo = estado.get("modelo_do_turno") or {}
    return executar_computador(
        objetivo,
        acao=acao,
        url_inicial=url_inicial,
        confirmar=confirmar,
        use_deepseek=bool(modelo.get("use_deepseek")),
        ai_model=modelo.get("ai_model") or "gemini",
    )
