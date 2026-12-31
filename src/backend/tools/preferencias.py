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
    "Le, grava e remove as preferencias PERMANENTES do utilizador. 'escopo'='global' (padrao: vale em QUALQUER projeto) ou 'projeto' (so carrega com este projeto aberto, fica no .axio dele). 'listar' da o indice por categoria; 'ler' le uma area ou categoria; 'escrever' grava (a 'area' e a chave - substitui; 'titulo' MAIUSCULAS; 'categoria' agrupa); 'acrescentar' junta topicos; 'remover' apaga. Texto em TOPICOS ('- regra'). LEIA O MANUAL: tool_manual('tool_gerenciar_preferencias').",
    {
        "acao": {
            "tipo": "STRING",
            "desc": "listar | ler | escrever | acrescentar | remover",
            "enum": ["listar", "ler", "escrever", "acrescentar", "remover"],
            "obrig": True,
        },
        "escopo": {
            "tipo": "STRING",
            "desc": "global (padrao) ou projeto",
            "enum": ["global", "projeto"],
            "padrao": "global",
        },
        "area": {
            "tipo": "STRING",
            "desc": "Assunto curto que identifica a preferencia (ex: 'bordas', 'transicoes', 'scrollbar'). E a chave: escrever na mesma area substitui. Em 'listar' filtra por ela; em 'ler' le essa area.",
            "padrao": "",
        },
        "texto": {
            "tipo": "STRING",
            "desc": "A preferencia em TOPICOS ('- regra' por linha), curta e conferivel no codigo (ex: '- Sem bordas em botoes, icones e cards.').",
            "padrao": "",
        },
        "titulo": {
            "tipo": "STRING",
            "desc": "Frase curta em MAIUSCULAS que o utilizador le no editor (ex: 'SEM BORDAS: SEPARAR POR COR E FUNDO'). A data entra sozinha.",
            "padrao": "",
        },
        "categoria": {
            "tipo": "STRING",
            "desc": "Categoria no indice (INTERFACE, TEXTO E IDIOMA, METODO, MEMORIA E PLANOS, CONFIGURACOES, ARQUIVOS E PASTAS). Em 'ler', le a categoria inteira.",
            "padrao": "",
        },
    },
)
def tool_gerenciar_preferencias(acao, area="", texto="", titulo="", categoria="", escopo="global"):
    acao = (acao or "").strip().lower()
    escopo = "projeto" if str(escopo or "").strip().lower() == "projeto" else "global"
    if acao == "listar":
        return _listar_preferencias(area, escopo)
    if acao == "ler":
        return _ler_preferencia(area, categoria, escopo)
    if acao == "escrever":
        try:
            item = preferencias.escrever(area, texto, titulo, categoria, escopo)
        except ValueError as e:
            return f"ERRO: {e}"
        return (f"Preferencia registada ({escopo}): [{item['area']}] {preferencias.titulo_de(item)} "
                f"({preferencias.categoria_de(item)}) - {item['texto']}")
    if acao == "acrescentar":
        try:
            item = preferencias.acrescentar(area, texto, escopo)
        except ValueError as e:
            return f"ERRO: {e}"
        return f"Preferencia [{item['area']}] acrescentada ({escopo}, {len(item['texto'])} chars no total)."
    if acao == "remover":
        if not preferencias.remover(area, escopo):
            return f"ERRO: nao ha preferencia na area '{area}' ({escopo})."
        return f"Preferencia '{area}' removida ({escopo})."
    return f"ERRO: acao desconhecida '{acao}'. Use listar, ler, escrever, acrescentar ou remover."


def _listar_preferencias(filtro="", escopo="global"):
    itens = preferencias.carregar(escopo)["itens"]
    agulha = (filtro or "").strip().lower()
    if not itens:
        return "Nenhuma preferencia registada."
    if not agulha:
        linhas = ["PREFERENCIAS REGISTADAS (indice por categoria; 'ler' com area=... devolve o texto):"]
        for categoria, lista in preferencias.areas_por_categoria(itens):
            linhas.append(f"[{categoria}]")
            for item in lista:
                linhas.append(f"- [{item.get('area')}] {preferencias.titulo_de(item)} - {preferencias.data_de(item)}"
                              f" ({len(str(item.get('texto') or ''))} chars)")
        return "\n".join(linhas)
    escolhidos = [item for item in itens if str(item.get("area", "")).lower() == agulha]
    if not escolhidos:
        return f"ERRO: nao ha preferencia na area '{filtro}'."
    linhas = []
    for item in escolhidos:
        texto = str(item.get("texto") or "")
        if len(texto) > 400:
            texto = texto[:400].rstrip() + f" [...] ({len(texto)} chars no total)"
        linhas.append(f"- [{item.get('area')}] {preferencias.titulo_de(item)} - "
                      f"{preferencias.data_de(item)}: {texto}")
    return "PREFERENCIAS REGISTADAS:\n" + "\n".join(linhas)


def _ler_preferencia(area="", categoria="", escopo="global"):
    itens = preferencias.carregar(escopo)["itens"]
    if not itens:
        return "Nenhuma preferencia registada."
    nome = (area or "").strip().lower()
    if nome:
        achados = [i for i in itens if str(i.get("area", "")).lower() == nome]
        if not achados:
            achados = [i for i in itens if nome in str(i.get("area", "")).lower()]
        if not achados:
            return f"ERRO: nao ha preferencia na area '{area}' (use listar para ver o indice)."
        return "\n\n".join(
            f"[{i.get('area')}] {preferencias.titulo_de(i)} - {preferencias.data_de(i)}\n{i.get('texto') or ''}"
            for i in achados)
    alvo = (categoria or "").strip().upper()
    if alvo:
        lista = [i for i in itens if preferencias.categoria_de(i) == alvo]
        if not lista:
            nomes = ", ".join(c for c, _ in preferencias.areas_por_categoria(itens))
            return f"ERRO: nao ha preferencias na categoria '{categoria}'. Categorias: {nomes}."
        linhas = [f"AREA {alvo} ({len(lista)} preferencia(s)):"]
        linhas += [f"[{i.get('area')}] {preferencias.titulo_de(i)} - {preferencias.data_de(i)}\n{i.get('texto') or ''}"
                   for i in lista]
        return "\n\n".join(linhas)
    return "ERRO: passe 'area' ou 'categoria' para ler."
