"""Esqueleto estrutural de funcoes em JS/TS/C/C++/Rust, lido pelo tree-sitter.

Guarda a FORMA de cada funcao - a sequencia de nos da arvore, sem nomes, sem
valores e sem comentarios - num hash. E o que faz uma copia com variaveis
renomeadas cair no mesmo hash do original.

O equivalente em Python ja existia pelo ast, no indice de simbolos. Este modulo
cobre precisamente as linguagens em que o indice so comparava nomes: uma funcao
C++ copiada e renomeada passava despercebida.
"""
import hashlib
import os

_TAMANHO_MINIMO = 8
_NOS_DE_FUNCAO_JS = {
    "function_declaration", "function_expression", "method_definition",
    "generator_function_declaration", "arrow_function",
}
_NOS_DE_FUNCAO_C = {"function_definition"}
_NOS_DE_FUNCAO_RS = {"function_item"}

_FAMILIA = {
    ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript", ".jsx": "javascript",
    ".ts": "typescript", ".tsx": "tsx",
    ".c": "c", ".h": "c",
    ".cc": "cpp", ".cpp": "cpp", ".cxx": "cpp",
    ".hpp": "cpp", ".hh": "cpp", ".hxx": "cpp",
    ".rs": "rust",
}

_PARSERS = {}
_GRAMATICAS = {}


def familia(caminho):
    return _FAMILIA.get(os.path.splitext(caminho)[1].lower(), "")


def _gramatica(nome):
    if nome in _GRAMATICAS:
        return _GRAMATICAS[nome]
    if nome == "javascript":
        import tree_sitter_javascript as mod
        bruto = mod.language()
    elif nome == "typescript":
        import tree_sitter_typescript as mod
        bruto = mod.language_typescript()
    elif nome == "tsx":
        import tree_sitter_typescript as mod
        bruto = mod.language_tsx()
    elif nome == "c":
        import tree_sitter_c as mod
        bruto = mod.language()
    elif nome == "cpp":
        import tree_sitter_cpp as mod
        bruto = mod.language()
    elif nome == "rust":
        import tree_sitter_rust as mod
        bruto = mod.language()
    else:
        return None
    from tree_sitter import Language
    _GRAMATICAS[nome] = Language(bruto)
    return _GRAMATICAS[nome]


def _parser(nome):
    if nome in _PARSERS:
        return _PARSERS[nome]
    gramatica = _gramatica(nome)
    if gramatica is None:
        return None
    from tree_sitter import Parser
    _PARSERS[nome] = Parser(gramatica)
    return _PARSERS[nome]


def _nos_de_funcao(nome):
    if nome in ("javascript", "typescript", "tsx"):
        return _NOS_DE_FUNCAO_JS
    if nome in ("c", "cpp"):
        return _NOS_DE_FUNCAO_C
    return _NOS_DE_FUNCAO_RS


def _texto(no, fonte):
    return fonte[no.start_byte:no.end_byte].decode("utf-8", "ignore")


def _tipos(no, saida):
    if no.type in ("comment", "line_comment", "block_comment"):
        return
    saida.append(no.type)
    for filho in no.children:
        _tipos(filho, saida)


def _esqueleto(no):
    tipos = []
    _tipos(no, tipos)
    if len(tipos) < _TAMANHO_MINIMO:
        return "", len(tipos)
    return hashlib.sha1("|".join(tipos).encode("utf-8", "ignore")).hexdigest()[:16], len(tipos)


def _identificador_em(no, fonte):
    if no.type in ("identifier", "field_identifier", "type_identifier"):
        return _texto(no, fonte)
    if no.type == "qualified_identifier":
        nome = no.child_by_field_name("name")
        if nome is not None:
            return _texto(nome, fonte)
    for filho in no.children:
        achado = _identificador_em(filho, fonte)
        if achado:
            return achado
    return ""


def _nome(no, fonte):
    nome = no.child_by_field_name("name")
    if nome is not None:
        return _texto(nome, fonte)
    pai = no.parent
    if pai is not None and pai.type in ("variable_declarator", "assignment_expression"):
        alvo = pai.child_by_field_name("name") or pai.child_by_field_name("left")
        if alvo is not None:
            return _texto(alvo, fonte)
    if no.type == "assignment_expression":
        esquerda = no.child_by_field_name("left")
        if esquerda is not None:
            return _texto(esquerda, fonte)
    declarador = no.child_by_field_name("declarator")
    if declarador is not None:
        return _identificador_em(declarador, fonte)
    return ""


def _assinatura(no, fonte):
    corpo = no.child_by_field_name("body")
    fim = corpo.start_byte if corpo is not None else no.end_byte
    bruto = " ".join(fonte[no.start_byte:fim].decode("utf-8", "ignore").split())
    return bruto[:120]


def _funcoes(raiz, tipos):
    saida = []

    def andar(no):
        if no.type in tipos:
            saida.append(no)
            return
        for filho in no.children:
            andar(filho)

    andar(raiz)
    return saida


def _arvore(caminho, texto):
    nome = familia(caminho)
    if not nome:
        return None, b""
    parser = _parser(nome)
    if parser is None:
        return None, b""
    fonte = texto.encode("utf-8", "ignore")
    return parser.parse(fonte).root_node, fonte


def simbolos_por_arvore(caminho, texto):
    """Funcoes e metodos do ficheiro, com o esqueleto de cada um.

    Camada de arvore daquelas linguagens; quem despacha por extensao e chama e o
    indice de simbolos, que trata o Python pelo ast. Cada simbolo tem o mesmo
    formato nos dois caminhos: nome, tipo, linha, assinatura, esqueleto, tamanho.
    """
    raiz, fonte = _arvore(caminho, texto)
    if raiz is None:
        return []
    nome_familia = familia(caminho)
    simbolos = []
    vistos = set()
    for no in _funcoes(raiz, _nos_de_funcao(nome_familia)):
        nome = _nome(no, fonte)
        if not nome or nome in vistos:
            continue
        vistos.add(nome)
        esqueleto, tamanho = _esqueleto(no)
        simbolos.append([
            nome, "funcao", no.start_point[0] + 1,
            _assinatura(no, fonte), esqueleto, tamanho,
        ])
    return simbolos


def esqueleto_de(caminho, texto, nome):
    """Esqueleto de uma funcao pelo nome, para comparar antes de o ficheiro entrar no indice."""
    if not familia(caminho):
        return ""
    raiz, fonte = _arvore(caminho, texto)
    if raiz is None:
        return ""
    for no in _funcoes(raiz, _nos_de_funcao(familia(caminho))):
        if _nome(no, fonte) == nome:
            return _esqueleto(no)[0]
    return ""
