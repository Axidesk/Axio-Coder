"""Indice de simbolos do projeto, construido no disco e consultado sob demanda.

Nao entra no prompt: custa zero tokens ate alguem perguntar. Existe para o gate de
edicao responder "esta funcao ja existe em ficheiro:linha" em vez de pedir ao modelo
para procurar a mao num projeto de centenas de ficheiros.
"""
import ast
import hashlib
import json
import os
import re
import time

_PY = (".py", ".pyw")
_JS = (".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx")
_C = (".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".hh", ".hxx")
_RS = (".rs",)
_EXTENSOES = _PY + _JS + _C + _RS

_PASTAS_FORA = {
    "node_modules", ".git", ".venv", "venv", "__pycache__", "build", "dist",
    "vendor", "gerados", ".axio", "release", "debug", "obj", "bin", "target",
    ".next", ".nuxt", "coverage", ".pytest_cache",
}

_MARCADORES = (".git", "package.json", "requirements.txt", "pyproject.toml",
               "CMakeLists.txt", "CMakePresets.json", "vcpkg.json")

_PALAVRAS_DE_CONTROLE = {
    "if", "for", "while", "switch", "catch", "return", "sizeof", "new", "delete",
    "else", "do", "case", "throw", "using", "namespace", "typedef", "struct",
    "class", "enum", "union", "template", "operator",
}

_RE_JS_FUNCAO = re.compile(
    r"^[ \t]*(?:export[ \t]+(?:default[ \t]+)?)?(?:async[ \t]+)?function[ \t]*\*?[ \t]*"
    r"([A-Za-z_$][\w$]*)[ \t]*\(", re.MULTILINE)
_RE_JS_SETA = re.compile(
    r"^[ \t]*(?:export[ \t]+)?(?:const|let|var)[ \t]+([A-Za-z_$][\w$]*)[ \t]*=[ \t]*"
    r"(?:async[ \t]*)?(?:\([^)\n]*\)|[A-Za-z_$][\w$]*)[ \t]*=>", re.MULTILINE)
_RE_JS_CLASSE = re.compile(
    r"^[ \t]*(?:export[ \t]+(?:default[ \t]+)?)?class[ \t]+([A-Za-z_$][\w$]*)", re.MULTILINE)
_RE_RUST_FUNCAO = re.compile(
    r"^[ \t]*(?:pub(?:\([^)]*\))?[ \t]+)?(?:const[ \t]+)?(?:async[ \t]+)?(?:unsafe[ \t]+)?"
    r"fn[ \t]+([A-Za-z_]\w*)", re.MULTILINE)
_RE_RUST_TIPO = re.compile(
    r"^[ \t]*(?:pub(?:\([^)]*\))?[ \t]+)?(?:struct|enum|trait)[ \t]+([A-Za-z_]\w*)", re.MULTILINE)

_RE_C_ASSINATURA = re.compile(
    r"^([A-Za-z_][\w:<>\*&\s\[\]]*?)\b([A-Za-z_]\w*)[ \t]*\(([^;{}\n]*)\)[ \t]*(?:const[ \t]*)?$",
    re.MULTILINE)

_TAMANHO_MINIMO_DO_ESQUELETO = 8
_PALAVRA_COMUM = 40
_VERSAO = 2


def raiz_do_projeto(caminho=None):
    """Pasta do projeto dona do indice.

    Primeiro sobe ate onde o indice ja vive - e isso que garante que um ficheiro de
    outro projeto nunca e comparado com os simbolos deste. Sem indice ainda, vale o
    primeiro marcador de projeto encontrado; sem marcador nenhum, a propria pasta.
    """
    atual = os.path.abspath(caminho or os.getcwd())
    if os.path.isfile(atual):
        atual = os.path.dirname(atual)
    sonda = atual
    while True:
        if os.path.exists(_ficheiro_do_indice(sonda)):
            return sonda
        pai = os.path.dirname(sonda)
        if pai == sonda:
            break
        sonda = pai
    sonda = atual
    while True:
        for marcador in _MARCADORES:
            if os.path.exists(os.path.join(sonda, marcador)):
                return sonda
        pai = os.path.dirname(sonda)
        if pai == sonda:
            return atual
        sonda = pai


def _ficheiro_do_indice(raiz):
    return os.path.join(raiz, ".axio", "indice_simbolos.json")


def _marcas_do_no(no, marcas):
    """Sequencia de tipos de no do corpo, sem nomes, sem valores e sem docstring.

    A docstring fica de fora porque e texto: duas copias da mesma logica quase nunca a
    repetem igual, e conta-la fazia a comparacao falhar precisamente no caso que ela
    existe para apanhar.
    """
    for filho in ast.iter_child_nodes(no):
        if (isinstance(filho, ast.Expr) and isinstance(filho.value, ast.Constant)
                and isinstance(filho.value.value, str)):
            continue
        marcas.append(type(filho).__name__)
        _marcas_do_no(filho, marcas)
    return marcas


def _esqueleto(no):
    """Impressao digital da FORMA da funcao: a sequencia de tipos de no, sem nomes nem valores.

    Nomes fora do calculo e o que faz uma copia com variaveis renomeadas (clone tipo 2)
    cair no mesmo esqueleto que o original.
    """
    marcas = _marcas_do_no(no, [])
    if len(marcas) < _TAMANHO_MINIMO_DO_ESQUELETO:
        return "", len(marcas)
    resumo = hashlib.sha1("|".join(marcas).encode("utf-8", "ignore")).hexdigest()[:16]
    return resumo, len(marcas)


def _assinatura_de_py(no):
    try:
        return "def {}({})".format(no.name, ast.unparse(no.args)[:120])
    except Exception:
        return "def " + no.name


def _simbolos_py(texto):
    try:
        arvore = ast.parse(texto)
    except SyntaxError:
        return []
    simbolos = []

    def visitar(corpo, prefixo):
        for no in corpo:
            if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
                esqueleto, tamanho = _esqueleto(no)
                simbolos.append([
                    prefixo + no.name, "funcao", no.lineno,
                    _assinatura_de_py(no), esqueleto, tamanho,
                ])
            elif isinstance(no, ast.ClassDef):
                simbolos.append([prefixo + no.name, "classe", no.lineno, "class " + no.name, "", 0])
                visitar(no.body, prefixo + no.name + ".")

    visitar(arvore.body, "")
    return simbolos


def _simbolos_js(texto):
    simbolos = []
    vistos = set()
    for padrao, tipo in ((_RE_JS_FUNCAO, "funcao"), (_RE_JS_SETA, "funcao"), (_RE_JS_CLASSE, "classe")):
        for achado in padrao.finditer(texto):
            nome = achado.group(1)
            if nome in vistos:
                continue
            vistos.add(nome)
            linha = texto.count("\n", 0, achado.start()) + 1
            simbolos.append([nome, tipo, linha, tipo + " " + nome, "", 0])
    return simbolos


def _simbolos_c(texto):
    simbolos = []
    vistos = set()
    for achado in _RE_C_ASSINATURA.finditer(texto):
        nome = achado.group(2)
        if nome in vistos or nome in _PALAVRAS_DE_CONTROLE:
            continue
        antes = achado.group(1).strip()
        if not antes or antes.split()[0] in _PALAVRAS_DE_CONTROLE:
            continue
        vistos.add(nome)
        linha = texto.count("\n", 0, achado.start()) + 1
        simbolos.append([nome, "funcao", linha, (antes + " " + nome)[:120], "", 0])
    return simbolos


def _simbolos_rust(texto):
    simbolos = []
    vistos = set()
    for padrao, tipo in ((_RE_RUST_FUNCAO, "funcao"), (_RE_RUST_TIPO, "tipo")):
        for achado in padrao.finditer(texto):
            nome = achado.group(1)
            if nome in vistos:
                continue
            vistos.add(nome)
            linha = texto.count("\n", 0, achado.start()) + 1
            simbolos.append([nome, tipo, linha, tipo + " " + nome, "", 0])
    return simbolos


def _simbolos_de(caminho, texto):
    ext = os.path.splitext(caminho)[1].lower()
    if ext in _PY:
        return _simbolos_py(texto)
    if ext in _JS:
        return _simbolos_js(texto)
    if ext in _C:
        return _simbolos_c(texto)
    if ext in _RS:
        return _simbolos_rust(texto)
    return []


def _ler(caminho):
    try:
        with open(caminho, "r", encoding="utf-8", errors="ignore") as arquivo:
            return arquivo.read()
    except OSError:
        return ""


def _varrer(raiz):
    for pasta, subpastas, ficheiros in os.walk(raiz):
        subpastas[:] = [nome for nome in subpastas
                        if nome.lower() not in _PASTAS_FORA and not nome.startswith(".")]
        for nome in ficheiros:
            if os.path.splitext(nome)[1].lower() in _EXTENSOES:
                yield os.path.join(pasta, nome)


def carregar(raiz=None):
    raiz = raiz_do_projeto(raiz)
    try:
        with open(_ficheiro_do_indice(raiz), "r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if isinstance(dados, dict) and isinstance(dados.get("ficheiros"), dict):
            dados["raiz"] = raiz
            return dados
    except (OSError, ValueError):
        pass
    return {"raiz": raiz, "gerado": 0.0, "ficheiros": {}}


def _gravar(raiz, dados):
    destino = _ficheiro_do_indice(raiz)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    temporario = destino + ".tmp"
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False)
    os.replace(temporario, destino)


def construir(raiz=None, forcar=False):
    """Atualiza o indice do projeto inteiro. Incremental por data de modificacao e tamanho.

    A pasta recebida e a que se indexa, sem subir: indexar o projeto do vizinho por
    causa de um marcador mais acima seria pior do que nao ter indice nenhum.
    """
    raiz = os.path.abspath(raiz or os.getcwd())
    dados = carregar(raiz)
    if dados.get("versao") != _VERSAO:
        forcar = True
    anteriores = dados["ficheiros"]
    atuais = {}
    novos = alterados = iguais = 0
    inicio = time.time()
    for caminho in _varrer(raiz):
        relativo = os.path.relpath(caminho, raiz).replace("\\", "/")
        try:
            estado = os.stat(caminho)
        except OSError:
            continue
        marca = [estado.st_mtime, estado.st_size]
        anterior = anteriores.get(relativo)
        if not forcar and anterior and anterior.get("marca") == marca:
            atuais[relativo] = anterior
            iguais += 1
            continue
        simbolos = _simbolos_de(caminho, _ler(caminho))
        atuais[relativo] = {"marca": marca, "simbolos": simbolos}
        if anterior:
            alterados += 1
        else:
            novos += 1
    removidos = len(set(anteriores) - set(atuais))
    dados["ficheiros"] = atuais
    dados["versao"] = _VERSAO
    dados["gerado"] = time.time()
    _gravar(raiz, dados)
    return {
        "raiz": raiz,
        "ficheiros": len(atuais),
        "simbolos": sum(len(item["simbolos"]) for item in atuais.values()),
        "novos": novos,
        "alterados": alterados,
        "iguais": iguais,
        "removidos": removidos,
        "ms": round((time.time() - inicio) * 1000),
    }


def atualizar_ficheiro(caminho_absoluto):
    """Refresca no indice so o ficheiro que acabou de ser gravado."""
    raiz = raiz_do_projeto(caminho_absoluto)
    dados = carregar(raiz)
    relativo = os.path.relpath(os.path.abspath(caminho_absoluto), raiz).replace("\\", "/")
    try:
        estado = os.stat(caminho_absoluto)
    except OSError:
        dados["ficheiros"].pop(relativo, None)
        _gravar(raiz, dados)
        return False
    simbolos = _simbolos_de(caminho_absoluto, _ler(caminho_absoluto))
    dados["ficheiros"][relativo] = {"marca": [estado.st_mtime, estado.st_size], "simbolos": simbolos}
    _gravar(raiz, dados)
    return True


def _chave_de_nome(nome):
    """Nome comparavel: sem caixa e sem separadores.

    E o que faz 'iniciar_ponte' encontrar 'iniciarPonte' - o JS escreve em camelCase e o
    Python em snake_case, e sem isto a mesma funcao parece nao existir de um lado para o outro.
    """
    return re.sub(r"[^a-z0-9]", "", str(nome or "").lower())


def _achados(dados, nome, ficheiro_ignorado=None):
    alvo = _chave_de_nome(nome)
    if not alvo:
        return []
    encontrados = []
    for relativo, item in dados["ficheiros"].items():
        if relativo == ficheiro_ignorado:
            continue
        for simbolo in item.get("simbolos", []):
            completo = str(simbolo[0])
            curto = completo.rsplit(".", 1)[-1]
            if alvo not in (_chave_de_nome(completo), _chave_de_nome(curto)):
                continue
            encontrados.append({
                "nome": completo, "tipo": simbolo[1], "ficheiro": relativo,
                "linha": simbolo[2], "assinatura": simbolo[3], "exato": True,
            })
    return encontrados


def procurar(nome, raiz=None, limite=6):
    """Simbolos com esse nome exato (ou o nome curto, no caso de um metodo)."""
    dados = carregar(raiz)
    encontrados = _achados(dados, nome)
    encontrados.sort(key=lambda item: (item["ficheiro"], item["linha"]))
    return encontrados[:limite]


def _radical(pedaco):
    """Palavra comparavel: o plural simples cai, para 'arquivo' casar com 'arquivos'."""
    pedaco = pedaco.lower()
    if len(pedaco) > 3 and pedaco.endswith("s") and not pedaco.endswith("ss"):
        return pedaco[:-1]
    return pedaco


def _palavras_de(nome):
    return {_radical(pedaco) for pedaco in re.split(r"[^A-Za-z0-9]+", str(nome or ""))
            if len(pedaco) >= 3}


def parecidos(nome, corpo_esqueleto="", raiz=None, ficheiro_ignorado=None, limite=4):
    """O que ja existe que esta perto do que se vai criar: nome igual em outro sitio,
    nome com as mesmas palavras, ou corpo com o mesmo esqueleto."""
    dados = carregar(raiz)
    por_nome = _achados(dados, nome, ficheiro_ignorado)
    palavras = _palavras_de(nome)
    achados = {}
    for item in por_nome:
        achados[item["ficheiro"] + ":" + str(item["linha"])] = dict(item, peso=99)
    if corpo_esqueleto:
        for relativo, item in dados["ficheiros"].items():
            if relativo == ficheiro_ignorado:
                continue
            for simbolo in item.get("simbolos", []):
                if len(simbolo) < 5 or simbolo[4] != corpo_esqueleto:
                    continue
                chave = relativo + ":" + str(simbolo[2])
                achados.setdefault(chave, {
                    "nome": simbolo[0], "tipo": simbolo[1], "ficheiro": relativo,
                    "linha": simbolo[2], "assinatura": simbolo[3], "exato": False, "peso": 98,
                })
    if palavras:
        frequencia = {}
        for item in dados["ficheiros"].values():
            for simbolo in item.get("simbolos", []):
                for pedaco in _palavras_de(str(simbolo[0]).rsplit(".", 1)[-1]):
                    frequencia[pedaco] = frequencia.get(pedaco, 0) + 1
        for relativo, item in dados["ficheiros"].items():
            if relativo == ficheiro_ignorado:
                continue
            for simbolo in item.get("simbolos", []):
                nome_existente = str(simbolo[0]).rsplit(".", 1)[-1]
                comuns = palavras & _palavras_de(nome_existente)
                if not comuns:
                    continue
                if len(comuns) < 2 and min(frequencia.get(pedaco, 0) for pedaco in comuns) > _PALAVRA_COMUM:
                    continue
                chave = relativo + ":" + str(simbolo[2])
                atual = achados.setdefault(chave, {
                    "nome": simbolo[0], "tipo": simbolo[1], "ficheiro": relativo,
                    "linha": simbolo[2], "assinatura": simbolo[3], "exato": False,
                })
                atual["peso"] = max(atual.get("peso", 0), len(comuns))
    lista = list(achados.values())
    lista.sort(key=lambda item: (-item.get("peso", 0), not item["exato"],
                                item["ficheiro"], item["linha"]))
    com_peso_alto = [item for item in lista if item.get("peso", 0) >= 2]
    if com_peso_alto:
        lista = com_peso_alto
    return lista[:limite]


def esqueleto_do_texto(caminho, texto, nome):
    """Esqueleto de uma funcao pelo texto editado, para comparar antes de o ficheiro entrar no indice."""
    if os.path.splitext(caminho)[1].lower() not in _PY:
        return ""
    try:
        arvore = ast.parse(texto or "")
    except SyntaxError:
        return ""
    for no in ast.walk(arvore):
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) and no.name == nome:
            return _esqueleto(no)[0]
    return ""
