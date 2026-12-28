"""Varredura de ficheiros do projeto partilhada pelos modulos de dominio.

Extensoes de codigo, pastas a ignorar, listagem e contagem de linhas, a forma
comparavel de um nome de pacote e a cache JSON do painel de informacoes. Vive
aqui, e nao num dos modulos de dominio, porque os tres (indice de codigo, retrato
do projeto e dependencias) precisam da MESMA varredura: com uma copia em cada um,
a primeira regra que mudasse deixava as outras a divergir em silencio.
"""
import os
import json
import time

from src.backend.services.file_service import resolver_caminho
from src.backend.state import estado, caminho_estado_projeto

EXTENSOES_CODIGO = (
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".html", ".css", ".cpp", ".cc", ".cxx", ".h", ".hpp", ".c",
    ".java", ".rs", ".go", ".rb", ".php", ".md",
    ".yaml", ".yml", ".toml", ".sh",
)
PALAVRAS_SENSIVEIS = (
    "credential", "secret", "password", "apikey", "api_key",
    "private_key", "access_key",
)
PASTAS_IGNORADAS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "env",
    "dist", "build", "vendor", ".axio", ".mempalace", "target", ".next", "gen",
    ".idea", ".vscode", "coverage", ".tox", ".nox", ".pytest_cache",
    "Release", "Debug", "x64", "x86", "obj", "ipch", "CMakeFiles", "out",
}
EXTENSOES_TEXTO = (
    ".txt", ".json", ".xml", ".ini", ".cfg", ".conf", ".env", ".log", ".csv",
    ".bat", ".cmd", ".ps1", ".cmake", ".props", ".filters", ".vcxproj", ".sln",
    ".pro", ".ui", ".tsv", ".example", ".sample",
)
NOMES_TEXTO_SEM_EXTENSAO = {
    ".env", ".gitignore", ".gitattributes", ".editorconfig", ".dockerignore",
    ".npmrc", ".babelrc", ".eslintrc", "dockerfile", "makefile", "license",
    "readme", "version", "notice", "authors",
}
NOMES_MANIFESTO = {
    "requirements.txt", "package.json", "pyproject.toml", "Pipfile",
    "CMakeLists.txt", "Cargo.toml", "go.mod", "vcpkg.json", "conanfile.txt",
}
EXTENSOES_PY = (".py",)
EXTENSOES_JS = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")
MAX_ARQUIVOS_INDEX = 3000


def caminho_relativo(caminho):
    raiz = estado.get("pasta_raiz", "")
    if not raiz:
        return caminho
    return os.path.relpath(caminho, raiz).replace("\\", "/")

def arquivos_de_codigo(max_arquivos=MAX_ARQUIVOS_INDEX):
    raiz = estado.get("pasta_raiz", "")
    if not raiz or not os.path.isdir(raiz):
        return []
    arquivos = []
    for root, dirs, files in os.walk(raiz):
        dirs[:] = [d for d in dirs if d not in PASTAS_IGNORADAS and not d.startswith(".")]
        for name in files:
            nome = name.lower()
            if not nome.endswith(EXTENSOES_CODIGO):
                continue
            if any(p in nome for p in PALAVRAS_SENSIVEIS):
                continue
            caminho = os.path.join(root, name)
            try:
                if os.path.getsize(caminho) > 512000:
                    continue
            except OSError:
                continue
            arquivos.append(caminho)
            if len(arquivos) >= max_arquivos:
                return arquivos
    return arquivos

def eh_arquivo_de_codigo(nome):
    """Codigo do projeto + manifestos de dependencias (assets ficam fora)."""
    if nome in NOMES_MANIFESTO:
        return True
    return os.path.splitext(nome)[1].lower() in EXTENSOES_CODIGO

def eh_arquivo_texto(nome):
    """Legivel para contar linhas: o codigo do projeto e os formatos de configuracao.

    Nao confundir com `eh_arquivo_de_codigo`: um `.env`, um `.gitignore` ou um
    `.log` contam-se em linhas mas nao sao codigo do projeto. O que nao for texto
    (imagem, executavel, .obj) nao se conta - mostra-se o tamanho.
    """
    if eh_arquivo_de_codigo(nome):
        return True
    ext = os.path.splitext(nome)[1].lower()
    if ext:
        return ext in EXTENSOES_TEXTO
    return nome.lower() in NOMES_TEXTO_SEM_EXTENSAO

def varrer_por_extensao(raiz, extensoes, maximo=MAX_ARQUIVOS_INDEX, ignoradas=PASTAS_IGNORADAS):
    """Ficheiros de uma pasta (recursivo) cuja extensao esta na lista, ordenados.

    Mesma politica de pastas ignoradas da varredura do projeto: o que nao entra no indice
    de codigo tambem nao entra aqui (build, .git, node_modules, pastas escondidas).
    `ignoradas` serve a varredura que so quer saber o que DECLARA algo (ex: a auditoria
    de ligacoes precisa dos ficheiros dentro de `vendor`, que sao codigo do projeto).
    """
    achados = []
    for pasta, dirs, ficheiros in os.walk(raiz):
        dirs[:] = [d for d in dirs if d not in ignoradas and not d.startswith(".")]
        for nome in ficheiros:
            if os.path.splitext(nome)[1].lower() in extensoes:
                achados.append(os.path.join(pasta, nome))
                if len(achados) >= maximo:
                    return sorted(achados)
    return sorted(achados)


def relativo_a(caminho, raiz):
    """Caminho curto e com barras normais para mostrar em relatorio."""
    try:
        return os.path.relpath(caminho, raiz).replace("\\\\", "/")
    except ValueError:
        return caminho


def raiz_da_varredura(caminho_relativo):
    """Pasta a varrer: a indicada (um ficheiro vale a pasta dele) ou a raiz do projeto aberto."""
    if not caminho_relativo:
        raiz = estado.get("pasta_raiz", "")
        if not raiz or not os.path.isdir(raiz):
            return None, "ERRO: nao ha pasta de projeto aberta. Indique 'caminho_relativo'."
        return raiz, None
    absoluto, erro = resolver_caminho(caminho_relativo, permitir_extra=True)
    if erro:
        return None, erro
    if not os.path.exists(absoluto):
        return None, f"ERRO: '{caminho_relativo}' nao existe."
    return (absoluto if os.path.isdir(absoluto) else os.path.dirname(absoluto)), None

def contar_linhas(caminho):
    """Linhas de um ficheiro de texto (0 quando nao for legivel)."""
    try:
        with open(caminho, "r", encoding="utf-8", errors="ignore") as f:
            return sum(1 for _ in f)
    except OSError:
        return 0


_INDICE_ARQUIVOS = {"raiz": "", "itens": {}, "carregado": False, "alterado": False}
_VERSAO_INDICE_ARQUIVOS = 1


def _estado_do_indice():
    """Indice por ficheiro em memoria, carregado do disco uma vez por projeto."""
    raiz = estado.get("pasta_raiz", "")
    indice = _INDICE_ARQUIVOS
    if indice["carregado"] and indice["raiz"] == raiz:
        return indice
    itens = {}
    lido = ler_cache_projeto("indice_arquivos.json", ("itens",),
                             versao=_VERSAO_INDICE_ARQUIVOS)
    if lido and isinstance(lido.get("itens"), dict):
        itens = lido["itens"]
    indice.update({"raiz": raiz, "itens": itens, "carregado": True, "alterado": False})
    return indice


def _chave_do_indice(caminho, raiz):
    try:
        return os.path.relpath(caminho, raiz).replace("\\", "/").lower()
    except ValueError:
        return ""


def valor_do_ficheiro(caminho, tipo, calcular, entrada=None):
    """Guarda por ficheiro o que e caro calcular (linhas, imports), provado por mtime e tamanho.

    E a indexacao incremental das IDEs e do DDC do Unreal: o caro e ABRIR o
    ficheiro (parse da AST, contar linhas); so os que mudaram desde a ultima
    medicao sao relidos e o resto sai do indice. `entrada` poupa um stat quando
    quem chama ja tem o DirEntry de um scandir. O valor tem de ser JSON (lista,
    numero), porque o indice vive em disco entre reinicios.
    """
    raiz = estado.get("pasta_raiz", "")
    chave = _chave_do_indice(caminho, raiz) if raiz else ""
    if not chave:
        return calcular(caminho)
    try:
        st = entrada.stat() if entrada is not None else os.stat(caminho)
    except OSError:
        return calcular(caminho)
    indice = _estado_do_indice()
    item = indice["itens"].get(chave)
    if (isinstance(item, dict) and item.get("mtime") == st.st_mtime_ns
            and item.get("size") == st.st_size and tipo in item):
        return item[tipo]
    valor = calcular(caminho)
    if not (isinstance(item, dict) and item.get("mtime") == st.st_mtime_ns
            and item.get("size") == st.st_size):
        item = {"mtime": st.st_mtime_ns, "size": st.st_size}
        indice["itens"][chave] = item
    item[tipo] = valor
    indice["alterado"] = True
    return valor


def linhas_do_ficheiro(caminho, entrada=None):
    """Linhas de um ficheiro de texto, do indice quando ele nao mudou."""
    return valor_do_ficheiro(caminho, "linhas", contar_linhas, entrada)


def ler_cache_projeto(nome, chaves, versao=None):
    """Le um cache JSON do projeto; None se faltar o ficheiro ou vier incompleto.

    `chaves` sao as que tem de vir preenchidas para o cache servir: um ficheiro
    truncado, apanhado a meio de uma gravacao ou escrito por uma versao anterior
    nao pode passar por bom. `versao`, quando dada, exige que o cache tenha sido
    gravado por esta mesma versao da logica: a assinatura do projeto prova que os
    ficheiros nao mudaram, NAO que o retrato guardado foi medido como o codigo
    atual o mede - sem esta trava, um retrato antigo sobrevive ao reinicio e o
    painel continua a mostrar o desenho da versao anterior. Serve as duas medicoes
    lentas do painel (o retrato do projeto e os pacotes desatualizados), que
    guardam coisas diferentes no mesmo formato. Os caches poupam centenas de
    pedidos de rede e a leitura do projeto inteiro por dia.
    """
    caminho = caminho_estado_projeto(nome)
    if not caminho or not os.path.exists(caminho):
        return None
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            dados = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(dados, dict) or any(not dados.get(k) for k in chaves):
        return None
    if versao is not None and dados.get("versao") != versao:
        return None
    return dados

def gravar_cache_projeto(nome, conteudo):
    """Grava um cache JSON do projeto, carimbado com o instante da medicao.

    Melhor esforco: um cache que nao se consegue gravar nao pode derrubar a
    medicao que ja foi feita e ja esta em memoria.
    """
    caminho = caminho_estado_projeto(nome)
    if not caminho:
        return
    try:
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump({"ts": time.time(), **conteudo}, f)
    except OSError:
        pass


def gravar_indice_de_ficheiros():
    """Grava o indice por ficheiro em disco quando algo foi recalculado."""
    indice = _INDICE_ARQUIVOS
    if not indice["carregado"] or not indice["alterado"]:
        return
    gravar_cache_projeto("indice_arquivos.json",
                         {"versao": _VERSAO_INDICE_ARQUIVOS, "itens": indice["itens"]})
    indice["alterado"] = False

