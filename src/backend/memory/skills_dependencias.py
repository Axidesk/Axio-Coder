"""Bibliotecas que os scripts de uma skill pedem, instaladas quando a skill entra."""
import ast
import importlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

TIMEOUT_INSTALACAO = 300
_PASTAS_IGNORADAS = {".git", "node_modules", "__pycache__", ".venv", "venv", "env",
                     "dist", "build", ".axio", ".mypy_cache", ".pytest_cache"}
_EXTENSOES_JS = (".js", ".mjs", ".cjs", ".ts")
_RE_REQUIRE = re.compile(r"""(?:from\s*|require\(\s*|import\(\s*)['"]([^'"]+)['"]""")
_RE_PACOTE_NPM = re.compile(r"^(?:@[A-Za-z0-9][\w.-]*/)?[A-Za-z0-9][\w.-]*$")
_DISTRIBUICOES = {
    "PIL": "Pillow",
    "pptx": "python-pptx",
    "docx": "python-docx",
    "fitz": "PyMuPDF",
    "yaml": "PyYAML",
    "cv2": "opencv-python",
    "sklearn": "scikit-learn",
    "skimage": "scikit-image",
    "bs4": "beautifulsoup4",
    "dateutil": "python-dateutil",
    "dotenv": "python-dotenv",
    "jwt": "PyJWT",
    "Crypto": "pycryptodome",
    "nacl": "PyNaCl",
    "serial": "pyserial",
    "usb": "pyusb",
    "magic": "python-magic",
    "win32com": "pywin32",
    "win32api": "pywin32",
    "win32con": "pywin32",
    "win32gui": "pywin32",
    "pythoncom": "pywin32",
    "pywintypes": "pywin32",
    "pkg_resources": "setuptools",
    "OpenSSL": "pyOpenSSL",
    "defusedxml": "defusedxml",
    "lxml": "lxml",
    "pptxgenjs": "pptxgenjs",
}
_BUILTINS_NODE = {
    "assert", "async_hooks", "buffer", "child_process", "cluster", "console", "constants",
    "crypto", "dgram", "diagnostics_channel", "dns", "domain", "events", "fs", "http",
    "http2", "https", "inspector", "module", "net", "os", "path", "perf_hooks", "process",
    "punycode", "querystring", "readline", "repl", "stream", "string_decoder", "sys",
    "timers", "tls", "trace_events", "tty", "url", "util", "v8", "vm", "wasi",
    "worker_threads", "zlib",
}



def _raiz_do_axio():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def _modulo_instalado(nome):
    """`find_spec` e a medicao rapida (0,00s); `packages_distributions()` custava 13s."""
    try:
        return importlib.util.find_spec(nome) is not None
    except (ImportError, ValueError, AttributeError, TypeError):
        return False


def _modulos_locais(pasta):
    locais = set()
    for atual, pastas, ficheiros in os.walk(pasta):
        pastas[:] = [p for p in pastas if p not in _PASTAS_IGNORADAS]
        for nome in ficheiros:
            if nome.endswith(".py"):
                locais.add(nome[:-3])
        for nome in pastas:
            locais.add(nome)
    return locais


def _imports_python(pasta):
    achados = set()
    for atual, pastas, ficheiros in os.walk(pasta):
        pastas[:] = [p for p in pastas if p not in _PASTAS_IGNORADAS]
        for nome in ficheiros:
            if not nome.endswith(".py"):
                continue
            try:
                with open(os.path.join(atual, nome), "r", encoding="utf-8", errors="replace") as fh:
                    arvore = ast.parse(fh.read())
            except (OSError, SyntaxError, ValueError):
                continue
            for no in ast.walk(arvore):
                if isinstance(no, ast.Import):
                    for alias in no.names:
                        achados.add(alias.name.split(".")[0])
                elif isinstance(no, ast.ImportFrom) and no.level == 0 and no.module:
                    achados.add(no.module.split(".")[0])
    return achados


def _imports_node(pasta):
    achados = set()
    for atual, pastas, ficheiros in os.walk(pasta):
        pastas[:] = [p for p in pastas if p not in _PASTAS_IGNORADAS]
        for nome in ficheiros:
            if not nome.endswith(_EXTENSOES_JS):
                continue
            try:
                with open(os.path.join(atual, nome), "r", encoding="utf-8", errors="replace") as fh:
                    texto = fh.read()
            except OSError:
                continue
            for achado in _RE_REQUIRE.findall(texto):
                if achado.startswith((".", "/", "node:", "#")):
                    continue
                partes = [p for p in achado.split("/") if p]
                if not partes:
                    continue
                pacote = "/".join(partes[:2]) if achado.startswith("@") else partes[0]
                if pacote and _RE_PACOTE_NPM.match(pacote):
                    achados.add(pacote)
    return achados


def _node_modules(pasta):
    atual = os.path.abspath(pasta)
    while True:
        candidato = os.path.join(atual, "node_modules")
        if os.path.isdir(candidato):
            return candidato
        pai = os.path.dirname(atual)
        if pai == atual:
            break
        atual = pai
    candidato = os.path.join(_raiz_do_axio(), "node_modules")
    return candidato if os.path.isdir(candidato) else ""


def _do_requirements(pasta):
    caminho = os.path.join(pasta, "requirements.txt")
    if not os.path.isfile(caminho):
        return []
    nomes = []
    try:
        with open(caminho, "r", encoding="utf-8", errors="replace") as fh:
            for linha in fh:
                linha = linha.split("#", 1)[0].strip()
                if not linha or linha.startswith("-"):
                    continue
                nome = re.split(r"[<>=!~\[; ]", linha, 1)[0].strip()
                if nome:
                    nomes.append(nome)
    except OSError:
        return []
    return nomes


def _do_package_json(pasta):
    caminho = os.path.join(pasta, "package.json")
    if not os.path.isfile(caminho):
        return []
    try:
        with open(caminho, "r", encoding="utf-8", errors="replace") as fh:
            dados = json.load(fh)
    except (OSError, ValueError):
        return []
    if not isinstance(dados, dict):
        return []
    nomes = []
    for chave in ("dependencies", "devDependencies", "peerDependencies"):
        bloco = dados.get(chave)
        if isinstance(bloco, dict):
            nomes.extend(bloco.keys())
    return nomes


def _sem_duplicados(lista):
    vistos = set()
    saida = []
    for item in lista:
        chave = item.lower()
        if chave in vistos:
            continue
        vistos.add(chave)
        saida.append(item)
    return saida


def faltando(pasta):
    """(distribuicoes pip, pacotes npm) que os scripts da skill pedem e o ambiente nao tem."""
    pasta = os.path.abspath(str(pasta or ""))
    if not os.path.isdir(pasta):
        return [], []
    stdlib = set(getattr(sys, "stdlib_module_names", ()))
    locais = _modulos_locais(pasta)
    python = []
    for modulo in sorted(_imports_python(pasta)):
        if modulo.startswith("_") or modulo in stdlib or modulo in locais:
            continue
        if _modulo_instalado(modulo):
            continue
        python.append(_DISTRIBUICOES.get(modulo, modulo))
    requeridos = [n for n in _do_requirements(pasta) if not _modulo_instalado(n.replace("-", "_"))]
    python = _sem_duplicados(python + requeridos)

    no_modules = _node_modules(pasta)
    node = []
    for pacote in sorted(_imports_node(pasta)):
        if pacote in _BUILTINS_NODE:
            continue
        if no_modules and os.path.isdir(os.path.join(no_modules, *pacote.split("/"))):
            continue
        node.append(pacote)
    node = _sem_duplicados(node + [n for n in _do_package_json(pasta)
                                  if not (no_modules and os.path.isdir(os.path.join(no_modules, *n.split("/"))))])
    return python, node


def _instalar_pip(pacote):
    comando = [sys.executable, "-m", "pip", "install", pacote,
               "--disable-pip-version-check", "--no-input", "--quiet"]
    try:
        proc = subprocess.run(
            comando, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=TIMEOUT_INSTALACAO, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as erro:
        return False, str(erro)
    if proc.returncode == 0:
        return True, ""
    saida = (proc.stderr or proc.stdout or "").strip().splitlines()
    return False, (saida[-1] if saida else "pip falhou")


def _instalar_npm(pacote, cwd):
    npm = shutil.which("npm")
    if not npm:
        return False, "npm nao esta no PATH"
    comando = [npm, "install", pacote + "@latest", "--no-save", "--no-audit", "--no-fund"]
    try:
        proc = subprocess.run(
            comando, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=TIMEOUT_INSTALACAO, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as erro:
        return False, str(erro)
    if proc.returncode == 0:
        return True, ""
    saida = (proc.stderr or proc.stdout or "").strip().splitlines()
    return False, (saida[-1] if saida else "npm falhou")


def _texto_da_nota(instalados, falhas):
    partes = []
    if instalados:
        partes.append("instalei as bibliotecas que os scripts pedem (%s)" % ", ".join(instalados))
    if falhas:
        partes.append("nao consegui instalar %s" % "; ".join("%s: %s" % par for par in falhas))
    return " | ".join(partes)


def instalar_da_skill(pasta):
    """Instala o que falta para os scripts da skill correrem; nunca levanta."""
    try:
        python, node = faltando(pasta)
    except Exception as erro:
        return {"instalados": [], "falhas": [], "nota": "nao consegui ler as dependencias da skill (%s)" % erro}
    if not python and not node:
        return {"instalados": [], "falhas": [], "nota": ""}
    instalados = []
    falhas = []
    for pacote in python:
        ok, erro = _instalar_pip(pacote)
        if ok:
            instalados.append(pacote)
        else:
            falhas.append((pacote, erro))
    if instalados:
        importlib.invalidate_caches()
    if node:
        cwd = os.path.dirname(_node_modules(pasta)) or _raiz_do_axio()
        for pacote in node:
            ok, erro = _instalar_npm(pacote, cwd)
            if ok:
                instalados.append(pacote)
            else:
                falhas.append((pacote, erro))
    return {"instalados": instalados, "falhas": falhas, "nota": _texto_da_nota(instalados, falhas)}
