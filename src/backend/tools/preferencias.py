"""Ferramenta das preferencias de layout e estilo do utilizador.

O gosto do utilizador nao se adivinha: ele diz uma vez e eu tenho de o aplicar
sempre. Guardado no DATA_DIR do Axio (e nao na pasta do projeto), o bloco entra
em TODA a rodada seja qual for o projeto aberto - e por isso esta ferramenta
tambem serve para CONFERIR o que ja esta registado antes de decidir um layout.
"""

from src.backend.services import preferencias
from src.backend.tools.registry import register


@register(
    "tool_gerenciar_preferencias",
    "Le, grava e remove as preferencias PERMANENTES de layout e estilo do utilizador (o bloco entra em todas as rodadas e vale em qualquer projeto). 'listar' mostra (com 'area' filtra; texto longo sai em previa curta); 'escrever' grava (a 'area' e a chave - substitui, nao acumula); 'acrescentar' junta um paragrafo ao texto da area sem o redigitar; 'remover' apaga. Use 'escrever'/'acrescentar' SEMPRE que o utilizador corrigir um detalhe. LEIA O MANUAL: tool_manual('tool_gerenciar_preferencias').",
    {
        "acao": {
            "tipo": "STRING",
            "desc": "listar | escrever | acrescentar | remover",
            "enum": ["listar", "escrever", "acrescentar", "remover"],
            "obrig": True,
        },
        "area": {
            "tipo": "STRING",
            "desc": "Assunto curto que identifica a preferencia (ex: 'bordas', 'transicoes', 'scrollbar'). E a chave: escrever na mesma area substitui. No 'listar', filtra por essa area.",
            "padrao": "",
        },
        "texto": {
            "tipo": "STRING",
            "desc": "A preferencia em si, acionavel e conferivel (ex: 'Sem bordas em botoes, icones, inputs e cards: separar por cor e por fundo suave no hover.').",
            "padrao": "",
        },
    },
)
def tool_gerenciar_preferencias(acao, area="", texto=""):
    acao = (acao or "").strip().lower()
    if acao == "listar":
        return _listar_preferencias(area)
    if acao == "escrever":
        try:
            item = preferencias.escrever(area, texto)
        except ValueError as e:
            return f"ERRO: {e}"
        return f"Preferencia registada: [{item['area']}] {item['texto']}"
    if acao == "acrescentar":
        try:
            item = preferencias.acrescentar(area, texto)
        except ValueError as e:
            return f"ERRO: {e}"
        return f"Preferencia [{item['area']}] acrescentada ({len(item['texto'])} chars no total)."
    if acao == "remover":
        if not preferencias.remover(area):
            return f"ERRO: nao ha preferencia na area '{area}'."
        return f"Preferencia '{area}' removida."
    return f"ERRO: acao desconhecida '{acao}'. Use listar, escrever, acrescentar ou remover."


def _listar_preferencias(filtro=""):
    itens = preferencias.carregar()["itens"]
    agulha = (filtro or "").strip().lower()
    if not itens:
        return "Nenhuma preferencia registada."
    if not agulha:
        linhas = [f"- [{item.get('area')}] ({len(str(item.get('texto') or ''))} chars)" for item in itens]
        return "PREFERENCIAS REGISTADAS (passe area=... para ver o texto):\n" + "\n".join(linhas)
    escolhidos = [item for item in itens if str(item.get("area", "")).lower() == agulha]
    if not escolhidos:
        return f"ERRO: nao ha preferencia na area '{filtro}'."
    linhas = []
    for item in escolhidos:
        texto = str(item.get("texto") or "")
        if len(texto) > 400:
            texto = texto[:400].rstrip() + f" [...] ({len(texto)} chars no total)"
        linhas.append(f"- [{item.get('area')}] {texto}")
    return "PREFERENCIAS REGISTADAS:\n" + "\n".join(linhas)
