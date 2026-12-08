import codecs
import ctypes
import locale
import math
import os
import re
import socket
import subprocess
import threading
import time
import webbrowser

from src.backend.services import arvore_processos, executaveis
from src.backend.services.process_manager import montar_env_processo, tokenizar_linha
from src.backend.services.saida import linhas_com_termo, recortar_linhas
from src.backend.services.sugestoes import detectar_url_na_saida
from src.backend.state import emit_event, estado, chave_do_workspace, ligar_workspace, desligar_workspace
from src.backend.tools.registry import register

@register(
    "tool_executar_comando",
    'Executa COMPILAÇÃO real (cmake --build build, make, g++, etc.). PROIBIDO usar para ler/editar/buscar/validar sintaxe (Python, sed, awk, grep, cat, echo, mkdir, type, node --check) — para isso use as ferramentas nativas: tool_ler_arquivo, tool_substituir_texto, tool_pesquisar_no_projeto, tool_validar_sintaxe. Use apenas para compilação que não tenha ferramenta nativa correspondente.',
    {
        'comando': {"tipo": "STRING", "obrig": True, "padrao": ""},
        'cwd': {"tipo": "STRING", "desc": "Pasta onde o comando corre. Vazio usa a pasta do projeto aberta.", "padrao": ""},
        'caminhos_extra': {"tipo": "STRING", "desc": "Pastas a por A FRENTE do PATH, separadas por ';'. Para o compilador de um toolchain que nao esta no PATH desta maquina (ex: o cargo do rustup, em %USERPROFILE%\\.rustup\\toolchains\\<toolchain>\\bin).", "padrao": ""},
        'tempo': {"tipo": "INTEGER", "desc": "Segundos antes de abortar (padrao 30). Compilar um projeto inteiro pede varios minutos.", "padrao": None},
        'filtro': {"tipo": "STRING", "desc": "Devolve so as linhas que contem algum destes termos, um por linha (ex: 'error:' e 'warning:' num build longo). Nao muda o comando, so o que volta para o chat.", "padrao": ""},
    },
)
def tool_executar_comando(comando: str, cwd: str = "", tempo=None, caminhos_extra: str = "", filtro: str = ""):
    emit_event("executing", function=f"Executando: {comando}")
    partes = (comando or "").strip().split()
    if not partes:
        return "ERRO: comando vazio."
    cmd_base = _normalizar_exe(partes[0])
    if cmd_base in COMANDOS_PROIBIDOS:
        sugestao = FERRAMENTA_NATIVA.get(cmd_base, "as ferramentas nativas correspondentes")
        return f"ERRO: O comando '{cmd_base}' é proibido. Motivo: existe ferramenta nativa mais segura e rastreável para isso. Use: {sugestao}."
    return tool_executar_processo(comando, modo="aguardar", timeout=tempo or 30, cwd=cwd,
                                  caminhos_extra=caminhos_extra, filtro=filtro)

_CONTADOR_PROCESSO = 0
_CONTADOR_PROCESSO_LOCK = threading.Lock()

def id_processo():
    """Contador unico do programa, e nao por area: dois cards de areas diferentes
    com o mesmo pid confundiam-se na janela, que indexa os cards pelo pid."""
    global _CONTADOR_PROCESSO
    with _CONTADOR_PROCESSO_LOCK:
        _CONTADOR_PROCESSO += 1
        return f"proc_{_CONTADOR_PROCESSO}"


SUFIXOS_DE_EXECUTAVEL = (".exe", ".cmd", ".bat")

ALIASES_DE_PYTHON = ("python", "python3", "py")

COMANDOS_PROIBIDOS = (
    "grep", "sed", "awk", "cat", "nano", "vim", "python", "python3", "py",
    "powershell", "pwsh", "cmd", "echo", "mkdir", "type",
)

SCRIPTS_PROIBIDOS = (
    "format.bat", "format.cmd", "del.bat", "del.cmd", "rd.bat", "rd.cmd",
    "diskpart.bat", "diskpart.cmd", "bcdedit.bat", "bcdedit.cmd",
    "reg.bat", "reg.cmd", "shutdown.bat", "shutdown.cmd", "cipher.bat", "cipher.cmd",
)

FERRAMENTA_NATIVA = {
    "grep": "tool_pesquisar_no_projeto",
    "findstr": "tool_pesquisar_no_projeto",
    "find": "tool_pesquisar_no_projeto",
    "sed": "tool_substituir_texto",
    "awk": "tool_substituir_texto",
    "cat": "tool_ler_arquivo",
    "type": "tool_ler_arquivo",
    "more": "tool_ler_arquivo",
    "head": "tool_ler_trecho_arquivo",
    "tail": "tool_ler_trecho_arquivo",
    "nano": "tool_substituir_texto",
    "vim": "tool_substituir_texto",
    "vi": "tool_substituir_texto",
    "notepad": "tool_substituir_texto",
    "echo": "tool_salvar_arquivo ou tool_substituir_texto",
    "mkdir": "tool_executar_processo",
    "md": "tool_executar_processo",
    "rm": "tool_deletar_arquivo (passa pela lixeira)",
    "del": "tool_deletar_arquivo (passa pela lixeira)",
    "erase": "tool_deletar_arquivo (passa pela lixeira)",
    "rmdir": "tool_deletar_arquivo (passa pela lixeira)",
    "rd": "tool_deletar_arquivo (passa pela lixeira)",
    "cp": "tool_transferir",
    "copy": "tool_transferir",
    "xcopy": "tool_transferir",
    "mv": "tool_transferir",
    "move": "tool_transferir",
    "ren": "tool_transferir",
    "dir": "tool_listar_pasta ou tool_listar_arvore",
    "ls": "tool_listar_pasta ou tool_listar_arvore",
    "tree": "tool_listar_arvore",
    "python": "tool_validar_sintaxe (sintaxe) ou tool_executar_processo (venv/pip/servidor)",
    "python3": "tool_validar_sintaxe (sintaxe) ou tool_executar_processo (venv/pip/servidor)",
    "py": "tool_validar_sintaxe (sintaxe) ou tool_executar_processo (venv/pip/servidor)",
    "powershell": "tool_executar_processo",
    "pwsh": "tool_executar_processo",
    "cmd": "tool_executar_processo",
    "ruff": "tool_auditar_codigo",
    "eslint": "tool_auditar_codigo",
    "flake8": "tool_auditar_codigo",
    "pylint": "tool_auditar_codigo",
    "mypy": "tool_auditar_codigo",
    "jscpd": "tool_analisar_similaridade",
    "taskkill": "tool_parar_processo",
}

COMANDOS_DESTRUTIVOS = (
    (r"\bgit\s+reset\s+--hard\b", "git reset --hard descarta alteracoes nao commitadas"),
    (r"\bgit\s+clean\s+-[a-z]*[fdx]", "git clean -f/-d/-x apaga ficheiros nao rastreados"),
    (r"\bgit\s+checkout\s+(--\s+)?\.(\s|$)", "git checkout . descarta alteracoes nao commitadas"),
    (r"\bgit\s+restore\s+(--staged\s+)?\.(\s|$)", "git restore . descarta alteracoes nao commitadas"),
    (r"\bgit\s+push\b[^|;&]*--force", "git push --force reescreve o historico remoto"),
    (r"\bgit\s+branch\s+-D\b", "git branch -D apaga uma branch sem confirmacao"),
    (r"\brm\s+[^|;&]*-[a-z]*[rf]", "rm -r/-f apaga sem passar pela lixeira"),
    (r"\b(del|erase)\s+[^|;&]*/[a-z]*[qs]", "del /s /q apaga sem passar pela lixeira"),
    (r"\b(rd|rmdir)\s+[^|;&]*/s\b", "rmdir /s apaga uma pasta inteira sem passar pela lixeira"),
    (r"\bformat\s+[a-z]:", "format apaga uma unidade inteira"),
    (r"\b(shutdown|reboot)\b", "desliga ou reinicia a maquina"),
    (r"\bdocker\s+(system|volume|image|builder)\s+prune\b", "docker prune apaga volumes e imagens"),
    (r"\btaskkill\s+[^|;&]*/f\b[^|;&]*/im\b", "taskkill /F /IM mata TODOS os processos com esse nome"),
    (r"\bdrop\s+(database|schema)\b", "DROP DATABASE descarta a base inteira, com todos os dados"),
    (r"\bdrop\s+table\b", "DROP TABLE descarta a tabela e os dados dela"),
    (r"\btruncate\s+table\b", "TRUNCATE TABLE esvazia a tabela sem passar por backup"),
)

MODULOS_PYTHON = (
    "venv", "pip", "flask", "uvicorn", "http.server", "pytest", "unittest",
    "ruff", "mypy", "black", "json.tool", "pipx", "ensurepip", "site", "compileall",
)

SUBCOMANDOS_DE_GESTOR_JS = (
    "install", "ci", "add", "remove", "uninstall", "update", "upgrade", "dedupe",
    "run", "test", "build", "dev", "start", "exec", "x", "dlx", "create", "init",
    "ls", "list", "why", "outdated", "audit", "view", "info", "pack", "prune",
    "cache", "config", "typecheck", "lint", "format", "check", "link",
)

SUBCOMANDOS_DE_GESTOR_PY = (
    "venv", "pip", "sync", "lock", "add", "remove", "uninstall", "run", "tree",
    "python", "tool", "cache", "self", "init", "export", "build", "install",
    "update", "upgrade", "show", "env", "new", "config", "check", "list",
    "inject", "reinstall", "download", "freeze", "wheel",
)

FERRAMENTAS_DE_CODIGO = (
    "pytest", "ruff", "mypy", "black", "pylint", "flake8", "isort", "tox", "nox",
    "hatch", "pre-commit", "alembic", "eslint", "prettier", "vite", "webpack",
    "rollup", "esbuild", "parcel", "tsc", "tsx", "jest", "vitest", "mocha",
    "playwright", "cypress", "electron", "electron-builder", "next", "nuxt",
    "astro", "nodemon", "pm2", "just", "task", "sass", "tailwindcss",
)

COMPILADORES = (
    "cmake", "make", "mingw32-make", "ninja", "g++", "gcc", "clang", "clang++",
    "meson", "dotnet", "cargo", "rustc", "go", "javac", "nmake", "msbuild", "cl",
)

INSTALADORES_DE_PACOTES = (
    "maintenancetool", "qt-unified-windows-x64", "qt-unified-linux-x64",
    "qt-unified-macos-x64", "qt-online-installer",
)

SUBCOMANDOS_DE_INSTALADOR = (
    "install", "in", "search", "se", "list", "check-updates", "ch", "update", "up",
)

SUBCOMANDOS_DE_INSTALADOR_PROIBIDOS = ("remove", "rm", "purge")

VERSIONAMENTO_E_NUVEM = (
    "git", "gh", "glab", "docker", "docker-compose", "kubectl", "helm", "supabase",
    "firebase", "gcloud", "aws", "az", "vercel", "netlify", "wrangler", "flyctl",
    "mempalace",
)

MIDIA = ("ffmpeg", "ffprobe", "magick", "sox", "scenedetect")

REDE_E_SISTEMA = (
    "curl", "wget", "ping", "netstat", "tasklist", "taskkill", "sqlite3",
    "mysql", "mysqldump",
    "tar", "unzip", "zip", "7z",
    "cloudflared", "ngrok",
)

PACOTES_DE_CONSULTA_PIP = ("list", "freeze", "show", "check", "download", "wheel")

def _normalizar_exe(token):
    """Nome do executavel normalizado: sem caminho e sem sufixo .exe/.cmd/.bat."""
    exe = (token or "").replace("\\", "/").split("/")[-1].lower()
    for sufixo in SUFIXOS_DE_EXECUTAVEL:
        exe = exe.removesuffix(sufixo)
    return exe

def _alvo_do_python(partes):
    """(modulo, script) de um comando python, saltando as flags do interpretador.

    'python -u sonda.py' e o mesmo que 'python sonda.py': sem saltar o '-u' o script ficava
    fora do lugar e a chamada era recusada como se fosse 'python' sem argumentos.
    """
    indice = 1
    while indice < len(partes):
        token = partes[indice]
        if token == "-m" and indice + 1 < len(partes):
            return partes[indice + 1], ""
        if token in ("-c", "--command"):
            return "", ""
        if token in ("-X", "-W", "--check-hash-based-pycs") and indice + 1 < len(partes):
            indice += 2
            continue
        if token.startswith("-"):
            indice += 1
            continue
        return "", token
    return "", ""

def _subcomando_do_instalador(partes):
    """Primeiro argumento que nao e uma flag: nos instaladores da Qt o subcomando vem depois delas."""
    for token in partes[1:]:
        if not token.startswith("-"):
            return token.lower()
    return ""

_SAIDA_COM_OPCAO = re.compile(r"(?:^|\s)(?:-o|--output|--out)\s+(\"[^\"]+\"|'[^']+'|\S+)")
_SAIDA_COM_REDIRECAO = re.compile(r"(?:^|\s)\d?>>?\s*(\"[^\"]+\"|'[^']+'|[^\s&|]+)")

def _pasta_de_trabalho(cwd):
    """Pasta onde o processo corre: a indicada, ou a do projeto aberto. Sem nenhuma, nao adivinha.

    Um caminho RELATIVO resolve-se na pasta do projeto aberto - nunca na pasta de onde o Axio
    foi lancado. Sem isto, 'cwd=\".\"' punha o processo a correr dentro do proprio Axio e o
    servidor do projeto so falhava 30s depois, num erro que nao dizia onde tinha corrido.
    """
    pedido = (cwd or "").strip()
    raiz = (estado.get("pasta_raiz") or "").strip()
    if pedido and not os.path.isabs(pedido):
        alvo = os.path.join(raiz or os.getcwd(), pedido)
    else:
        alvo = pedido or raiz
    if not alvo:
        return "", ""
    alvo = os.path.abspath(alvo)
    if not os.path.isdir(alvo):
        return "", (f"ERRO: o comando nao corre num sitio que nao existe. Resolvi '{pedido or cwd}' "
                    f"para '{alvo}', que nao e uma pasta.")
    return alvo, ""

def _criar_pastas_de_saida(comando, pasta):
    """Cria as pastas onde o comando vai ESCREVER, antes de ele arrancar.

    Medido a 2026-10-18: 'curl -o _baixar/arquivo.zip' arrancou e so falhou com
    'Failed to open the file: No such file or directory' porque a pasta do destino
    nao existia - o curl nao cria pastas. A chamada gastou-se inteira para descobrir
    isso. Aqui as pastas de '-o', '--output' e '>' sao criadas antes do arranque.
    """
    criadas = []
    for padrao in (_SAIDA_COM_OPCAO, _SAIDA_COM_REDIRECAO):
        for encontro in padrao.finditer(comando or ""):
            alvo = encontro.group(1).strip().strip('"').strip("'")
            if not alvo or alvo.startswith("&") or alvo.startswith("-"):
                continue
            if "^" in alvo or "%" in alvo or "$(" in alvo:
                continue
            caminho = alvo if os.path.isabs(alvo) else os.path.join(pasta, alvo)
            pasta_do_alvo = os.path.dirname(os.path.abspath(caminho))
            if not pasta_do_alvo or os.path.isdir(pasta_do_alvo):
                continue
            try:
                os.makedirs(pasta_do_alvo, exist_ok=True)
                criadas.append(pasta_do_alvo)
            except OSError:
                continue
    return criadas

def _resolver_venv_curto(comando, pasta):
    """Troca 'venv:python' pelo interpretador do venv do projeto aberto.

    O caminho do venv escrito a mao e longo e erra-se; e a allowlist recusava o .exe do venv
    com argumentos. Com o atalho, escrever o interpretador do projeto deixa de ser um problema.
    """
    achado = re.match(r"""^\s*(?:"|')?venv:([^\s"']+)""", comando or "", re.IGNORECASE)
    if not achado:
        return comando
    pedido = achado.group(1)
    if not pedido.lower().startswith("python"):
        return comando
    caminho = executaveis.python_do_projeto(pasta or estado.get("pasta_raiz") or "")
    if not caminho:
        return comando
    return '"' + caminho + '"' + (comando or "")[achado.end():]

def _nota_do_ambiente(comando, pasta):
    """Onde o processo corre e com que python - dito sempre, para um erro de pasta ou de
    interpretador deixar de aparecer como uma avaria do comando."""
    partes = tokenizar_linha(comando or "")
    linha = f"[axio] pasta: {pasta}"
    if partes and _normalizar_exe(partes[0]) in ALIASES_DE_PYTHON:
        token = partes[0].strip("\"'")
        escrito = token if ("\\" in token or "/" in token) else "o do PATH (venv do Axio a frente)"
        linha += f" | python: {escrito}"
    return linha


def _exe_do_projeto(caminho, cwd=""):
    """Caminho do executavel .exe quando ele vive dentro da pasta do projeto aberto."""
    token = (caminho or "").strip().strip('"')
    if not re.search(r"\.exe$", token, re.IGNORECASE):
        return ""
    raiz = estado.get("pasta_raiz") or ""
    if not raiz:
        return ""
    raiz = os.path.abspath(raiz)
    alvo = os.path.abspath(os.path.join(cwd or raiz, token))
    if not os.path.isfile(alvo):
        return ""
    dentro = os.path.normcase(alvo)
    limite = os.path.normcase(raiz)
    if dentro != limite and not dentro.startswith(limite + os.sep):
        return ""
    return alvo


def _dica_do_exe_recusado(caminho):
    """O que fazer quando o .exe existe no disco mas vive fora da pasta do projeto aberto.

    Dois caminhos reais, e o aviso tem de os dizer: o programa saiu da pasta do projeto (e o
    caminho tem de ser o LITERAL, como aparece na arvore, porque as pastas hospedadas sao juncoes
    e o caminho de destino fica fora da raiz), ou e um programa de fora, que se lanca pela
    ferramenta de janelas. Sem isto, o aviso diz so o que nao pode ser feito.
    """
    token = (caminho or "").strip().strip('"')
    if not re.search(r"\.exe$", token, re.IGNORECASE):
        return ""
    if not os.path.isfile(os.path.abspath(token)):
        return ""
    return ("\nEste programa existe no disco: se saiu da pasta do projeto aberto, passe o caminho "
            "LITERAL como ele aparece na arvore do Axio; se e um programa de fora, quem o abre e a "
            "ferramenta de janelas - tool_operar_janela com acao='abrir'.")


def _comando_para_o_cmd(comando):
    """O cmd.exe nao aceita a barra ('/') a abrir o nome do programa.

    'pasta/programa.exe' aponta um ficheiro que existe, mas o cmd.exe le '-pasta' e responde
    "'pasta' nao e reconhecido como um comando". Aqui a barra vira a do Windows e um caminho
    relativo ganha o '.\\' que o cmd.exe exige para o procurar na pasta de trabalho. So o PRIMEIRO
    token e tocado: em 'node x.mjs --a/b' ou 'git diff -- a/b.txt' nada muda.
    """
    if os.name != "nt" or not isinstance(comando, str):
        return comando
    partes = tokenizar_linha(comando)
    if not partes or "/" not in partes[0]:
        return comando
    caminho = partes[0].replace("/", "\\")
    if not os.path.isabs(caminho):
        caminho = ".\\" + caminho
    return comando.replace(partes[0], caminho, 1)


def _validar_comando_processo(comando, cwd=""):
    cmd = (comando or "").strip()
    if not cmd:
        return False, "Comando vazio."
    partes = tokenizar_linha(cmd)
    exe = _normalizar_exe(partes[0])
    if not exe:
        return False, "Executável não identificado."

    irreversivel = comando_destrutivo(cmd)
    if irreversivel:
        return False, (
            f"Comando irreversivel recusado: {irreversivel}. Se e mesmo isto que queres, corre-o "
            "tu no painel do terminal - eu nao descarto trabalho sem uma pessoa a decidir."
        )

    if exe in ALIASES_DE_PYTHON:
        modulo, script = _alvo_do_python(partes)
        if modulo in MODULOS_PYTHON:
            return True, ""
        if script and script.endswith(".py"):
            return True, ""
        sugestao = ferramenta_nativa_do_comando(cmd)
        dica = f" Use: {sugestao}." if sugestao else ""
        return False, (f"Uso de '{exe}' não permitido. Permitido: {exe} -m <modulo> "
                       f"(venv/pip/flask/uvicorn/pytest/ruff/mypy/...), {exe} [-u] script.py, "
                       f"ou 'venv:python script.py' para correr no venv do projeto aberto.{dica}")

    if exe in ("pip", "pip3"):
        if len(partes) >= 2 and partes[1] in ("install",) + PACOTES_DE_CONSULTA_PIP:
            return True, ""
        return False, ("pip só é permitido com install/list/freeze/show/check/download/wheel "
                       "(os de consulta nao alteram nada).")

    if exe in ("uv", "poetry", "pipx"):
        if len(partes) >= 2 and partes[1] in SUBCOMANDOS_DE_GESTOR_PY:
            return True, ""
        return False, f"'{exe}' só é permitido com subcomandos de gestão de projeto ou pacotes."

    if exe in ("npx", "bunx"):
        return True, ""

    if exe in ("npm", "yarn", "pnpm", "bun", "deno"):
        if len(partes) >= 2 and partes[1] in SUBCOMANDOS_DE_GESTOR_JS:
            return True, ""
        return False, (f"'{exe}' só é permitido com subcomandos de instalação, execução de script "
                       "ou consulta (publicar nunca).")

    if exe == "node":
        return True, ""

    if exe == "flask":
        if len(partes) >= 2 and partes[1] == "run":
            return True, ""
        return False, "flask só é permitido com 'run'."

    if (exe in FERRAMENTAS_DE_CODIGO or exe in VERSIONAMENTO_E_NUVEM
            or exe in MIDIA or exe in REDE_E_SISTEMA):
        return True, ""

    if exe in COMPILADORES:
        return True, ""

    if exe in INSTALADORES_DE_PACOTES:
        sub = _subcomando_do_instalador(partes)
        if sub in SUBCOMANDOS_DE_INSTALADOR:
            return True, ""
        if sub in SUBCOMANDOS_DE_INSTALADOR_PROIBIDOS:
            return False, (
                f"'{exe} {sub}' desinstala componentes que ja estao instalados nesta maquina. "
                "Nao removo software instalado por iniciativa propria - se e mesmo isso que queres, "
                "corre-o tu no painel do terminal."
            )
        return False, (
            f"'{exe}' so e permitido com os subcomandos de consulta e instalacao "
            f"({', '.join(SUBCOMANDOS_DE_INSTALADOR)})."
        )

    if _exe_do_projeto(partes[0], cwd):
        return True, ""

    if re.search(r"\.(?:cmd|bat)$", partes[0], re.IGNORECASE):
        caminho = partes[0].strip('"')
        if os.path.isfile(caminho):
            if os.path.basename(caminho).lower() not in SCRIPTS_PROIBIDOS:
                return True, ""
            return False, (
                f"'{os.path.basename(caminho)}' mexe no disco ou no sistema de forma destrutiva. "
                "Corre-o tu no painel do terminal."
            )
        return False, (
            f"O script '{caminho}' nao existe no disco (ou o caminho tem espacos sem aspas). "
            "Confirme o caminho e repita-o entre aspas."
        )

    if not re.search(r"\.(?:exe|cmd|bat)$", partes[0], re.IGNORECASE) and re.search(r"\.(?:exe|cmd|bat)\b", cmd, re.IGNORECASE):
        return False, (
            f"O executável não foi reconhecido (li '{exe}'). O caminho tem espaços sem aspas, "
            "por isso o cmd.exe também não o executaria assim. Repita com o caminho entre aspas: "
            "\"C:\\caminho com espacos\\python.exe\" script.py"
        )
    sugestao = ferramenta_nativa_do_comando(cmd)
    dica = f" Use: {sugestao}." if sugestao else ""
    permitidos = ", ".join(sorted(set(
        COMPILADORES + FERRAMENTAS_DE_CODIGO + VERSIONAMENTO_E_NUVEM + MIDIA + REDE_E_SISTEMA
        + INSTALADORES_DE_PACOTES + ALIASES_DE_PYTHON
        + ("pip", "pip3", "uv", "poetry", "pipx", "npx", "bunx", "npm", "yarn", "pnpm",
           "bun", "deno", "node", "flask", "winget")
    ) - {"winget"}))
    return False, (
        f"Executável '{exe}' não está na lista permitida.{dica}\n"
        f"Permitidos: {permitidos}."
        f"{_dica_do_exe_recusado(partes[0])}"
    )


def ferramenta_nativa_do_comando(comando):
    """Ferramenta nativa que faz o mesmo que este comando, ou string vazia se nao houver."""
    partes = tokenizar_linha(comando or "")
    if not partes:
        return ""
    exe = _normalizar_exe(partes[0])
    sub = partes[1].lower() if len(partes) >= 2 else ""
    if exe in ALIASES_DE_PYTHON and sub == "-c":
        return "tool_executar_python"
    if exe == "node" and sub in ("-e", "--eval"):
        return "tool_executar_js"
    if exe == "node" and sub in ("--check", "-c"):
        return "tool_validar_sintaxe"
    return FERRAMENTA_NATIVA.get(exe, "")


def comando_destrutivo(comando):
    """Motivo pelo qual o comando e irreversivel, ou string vazia se nao for."""
    texto = (comando or "").strip()
    for padrao, motivo in COMANDOS_DESTRUTIVOS:
        if re.search(padrao, texto, re.IGNORECASE):
            return motivo
    return ""


def _codepage_console_windows():
    if os.name != "nt":
        return None
    try:
        cp = ctypes.windll.kernel32.GetConsoleOutputCP()
        if cp:
            return "cp%d" % cp
    except Exception:
        pass
    return None

def _parece_utf8(bruto):
    """Verdadeiro para UTF-8 valido e para a cauda de uma sequencia cortada a meio."""
    try:
        bruto.decode("utf-8")
        return True
    except UnicodeDecodeError as e:
        return e.reason == "unexpected end of data"

def _escolher_encoding_saida(bruto):
    if _parece_utf8(bruto):
        return "utf-8"
    candidatos = []
    oem = _codepage_console_windows()
    if oem:
        candidatos.append(oem)
    candidatos.extend(["cp850", "cp437", "cp1252"])
    for enc in candidatos:
        try:
            bruto.decode(enc)
            return enc
        except (UnicodeDecodeError, LookupError):
            continue
    return "utf-8"

class _DecodificadorSaida:
    """Fixa a pagina do stream quando aparece o primeiro byte nao-ASCII e guarda a
    cauda de uma sequencia cortada, para um bloco de 4096 bytes nao virar lixo."""

    def __init__(self):
        self.decoder = None
        self.pendente = b""

    def alimentar(self, bruto):
        if self.decoder is not None:
            return self.decoder.decode(bruto)
        self.pendente += bruto
        if self.pendente.isascii():
            texto = self.pendente.decode("ascii")
            self.pendente = b""
            return texto
        self.decoder = codecs.getincrementaldecoder(_escolher_encoding_saida(self.pendente))(errors="replace")
        texto = self.decoder.decode(self.pendente)
        self.pendente = b""
        return texto

    def fechar(self):
        if self.decoder is None:
            texto = self.pendente.decode("ascii", "replace")
            self.pendente = b""
            return texto
        return self.decoder.decode(b"", True)

def _texto_de_saida(bruto):
    """Descodifica a saida ja capturada de um subprocesso, sem nunca rebentar.

    Em modo texto e o proprio subprocesso que descodifica dentro da sua thread
    leitora: um byte fora do UTF-8 (o cp1252 de um comando do Windows) mata essa
    thread, imprime um traceback no terminal do Axio, a saida do comando perde-se
    INTEIRA e o stdout chega ao chamador como None (nao vazio). Aqui a leitura e
    binaria e a pagina sai do mesmo criterio que o stream usa.
    """
    if not bruto:
        return ""
    decodificador = _DecodificadorSaida()
    return decodificador.alimentar(bruto) + decodificador.fechar()

def _saida_filtrada(linhas_log, filtro):
    """So as linhas do registo que contem algum termo do filtro, com a contagem do que ficou de fora."""
    linhas_log = list(linhas_log or [])
    termos = [t.strip() for t in str(filtro or "").splitlines() if t.strip()]
    if not termos:
        return recortar_linhas(linhas_log)
    casadas = linhas_com_termo("\n".join(linhas_log), termos)
    cabeca = f"[filtro {', '.join(termos)}: {len(casadas)} de {len(linhas_log)} linhas]"
    if not casadas:
        return cabeca + "\n(nenhuma linha casou o filtro)"
    return cabeca + "\n" + recortar_linhas(casadas)

def _codificar_entrada_processo(texto):
    """UTF-8 primeiro: os subprocessos arrancam com PYTHONIOENCODING=utf-8, logo e
    UTF-8 que esperam na entrada; a pagina OEM so fica como recurso."""
    linha = str(texto) + "\r\n"
    candidatos = ["utf-8"]
    if os.name == "nt":
        candidatos.append(_codepage_console_windows())
        try:
            candidatos.append(locale.getpreferredencoding(False))
        except Exception:
            pass
    for enc in candidatos:
        if not enc:
            continue
        try:
            return linha.encode(enc)
        except (UnicodeEncodeError, LookupError):
            continue
    return linha.encode("utf-8", "replace")

def _emitir_saida_processo(pid, texto):
    dados = {"pid": pid, "chunk": texto}
    url = detectar_url_na_saida(texto)
    if url:
        dados["url"] = url
    emit_event("process_output", **dados)

def ler_saida_stream(pid, popen):
    try:
        stream = popen.stdout
        if not stream:
            return
        decodificador = _DecodificadorSaida()
        buffer = ""
        while True:
            bruto = stream.read1(4096) if hasattr(stream, "read1") else stream.read(4096)
            if not bruto:
                break
            texto = decodificador.alimentar(bruto)
            if not texto:
                continue
            _emitir_saida_processo(pid, texto)
            buffer += texto
            while "\n" in buffer:
                linha, buffer = buffer.split("\n", 1)
                _anexar_log_processo(pid, linha.rstrip("\r"))
        cauda = decodificador.fechar()
        if cauda:
            _emitir_saida_processo(pid, cauda)
            buffer += cauda
        if buffer:
            _anexar_log_processo(pid, buffer.rstrip("\r"))
    except Exception:
        pass

def _monitorar_processo_segundo_plano(pid, popen):
    """Espera pelo fim publicando o progresso que o proprio log do processo ja diz.

    Um processo em segundo plano corria ate ao fim em silencio: um build de minutos ficava com
    o cartao a mostrar so a ultima linha e o tempo, sem barra nenhuma. A cada passo curto le-se
    o log com o mesmo leitor dos cartoes e publica-se SO quando ha valor novo - um servidor que
    nao imprime progresso nenhum continua calado em vez de encher o ecra a cada 2 segundos.
    """
    inicio = time.time()
    visto = _visto_vazio()
    while True:
        try:
            codigo = popen.wait(timeout=PASSO_VIGIA_PROGRESSO)
        except subprocess.TimeoutExpired:
            _avisar_so_com_progresso(pid, time.time() - inicio, visto)
            continue
        except Exception:
            return
        break
    reg = estado.get("processos", {}).get(pid)
    if reg is None or reg.get("status") != "rodando":
        return
    reg["status"] = "ok" if codigo == 0 else "erro"
    emit_event("process_finished", pid=pid, exit_code=codigo, status=reg["status"])

_JUNTAS_PROCESSO = {}


def juntar_processo_ao_axio(pid):
    """Poe um processo numa junta (Job Object) do Windows, com ordem de morrer com ela.

    O Windows nao guarda a relacao pai-filho: o 'taskkill /T' percorre uma fotografia feita
    na hora e falha quando o pai ja saiu, deixando o neto vivo - foi assim que o Electron
    sobrevivia ao 'npm start' e ficava a segurar a camara. A junta agrupa-os pelo lado do
    sistema e morre com o Axio, que e o que impede os fantasmas entre reinicios.

    Serve qualquer processo, venha ele do iniciar_processo ou do shell do terminal: um cmd
    interativo com o cwd dentro de uma pasta prende-a, e o Move-Item do utilizador rebenta a
    meio (medido: 1h19 preso, partindo o projeto em dois).
    """
    if os.name != "nt" or not pid:
        return None
    try:
        import win32api
        import win32con
        import win32job
    except ImportError:
        return None
    try:
        junta = win32job.CreateJobObject(None, "")
        info = win32job.QueryInformationJobObject(junta, win32job.JobObjectExtendedLimitInformation)
        info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(junta, win32job.JobObjectExtendedLimitInformation, info)
        alca = win32api.OpenProcess(
            win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE, False, pid
        )
        win32job.AssignProcessToJobObject(junta, alca)
    except Exception:
        return None
    _JUNTAS_PROCESSO[pid] = junta
    return junta


def fechar_junta(pid):
    """Encerra a junta do processo: mata tudo o que ela agrupa, filhos desligados incluidos."""
    junta = _JUNTAS_PROCESSO.pop(pid, None)
    if junta is None:
        return False
    try:
        import win32job
        win32job.TerminateJobObject(junta, 0)
    except Exception:
        pass
    try:
        junta.Close()
    except Exception:
        pass
    return True


def matar_arvore(popen):
    if popen is None:
        return
    fechar_junta(getattr(popen, "pid", None))
    try:
        if popen.poll() is not None:
            return
    except Exception:
        pass
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(popen.pid)], capture_output=True)
        else:
            popen.terminate()
            try:
                popen.wait(timeout=5)
            except subprocess.TimeoutExpired:
                popen.kill()
    except Exception:
        try:
            popen.kill()
        except Exception:
            pass

def _porta_livre(preferida=5001):
    for porta in list(dict.fromkeys([preferida] + list(range(5001, 5201)))):
        if porta is None or porta == 5000:
            continue
        ocupada = False
        for familia, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::")):
            try:
                s = socket.socket(familia, socket.SOCK_STREAM)
            except OSError:
                continue
            try:
                s.bind((host, porta))
            except OSError:
                ocupada = True
            finally:
                try:
                    s.close()
                except Exception:
                    pass
            if ocupada:
                break
        if not ocupada:
            return porta
    return 5001

def _eh_comando_web(comando):
    cmd = (comando or "").strip()
    if not cmd:
        return False
    partes = tokenizar_linha(cmd)
    if not partes:
        return False
    exe = _normalizar_exe(partes[0])
    if exe in ("flask", "uvicorn"):
        return True
    if exe == "node":
        return bool(re.search(r"\S+\.(?:js|mjs|cjs)\b", cmd))
    if exe in ("python", "python3", "py"):
        return ("flask" in cmd) or ("uvicorn" in cmd) or bool(re.search(r"\S+\.py(?:\s|$)", cmd))
    if exe in ("npm", "npx", "yarn", "pnpm", "bun", "deno"):
        return any(p in cmd for p in ("start", "run dev", "run serve", "run start", "dev", "serve"))
    if exe in ("vite", "next", "nuxt", "astro", "nodemon"):
        return True
    if exe in ("uv", "poetry"):
        return "run" in cmd and any(p in cmd for p in ("flask", "uvicorn", "dev", "serve", "start"))
    return False

def _ajustar_porta_comando(comando):
    cmd = (comando or "").strip()
    if not cmd:
        return cmd, None
    m = re.search(r"(?<![\w])(--port[=\s]+|-p\s+)(\d+)", cmd)
    if m and m.group(2) == "5000":
        nova = _porta_livre()
        novo_cmd = re.sub(r"(?<![\w])(--port[=\s]+|-p\s+)5000", lambda mm: mm.group(1) + str(nova), cmd, count=1)
        return novo_cmd, nova
    if re.search(r"\bflask\s+run\b", cmd) and m is None:
        nova = _porta_livre()
        return f"{cmd} --port {nova}", nova
    return cmd, None

def _eh_servidor_http(comando):
    if not _eh_comando_web(comando):
        return False
    partes = tokenizar_linha(comando)
    if not partes:
        return False
    exe = _normalizar_exe(partes[0])
    if exe in ALIASES_DE_PYTHON:
        return True
    return exe in ("flask", "uvicorn", "node", "npm", "npx", "yarn", "pnpm", "bun", "deno",
                   "vite", "next", "nuxt", "astro", "nodemon")

def _porta_responde(porta, timeout=30):
    inicio = time.time()
    while time.time() - inicio < timeout:
        try:
            with socket.create_connection(("127.0.0.1", porta), timeout=1):
                return True
        except OSError:
            time.sleep(0.3)
    return False

def _abrir_navegador(url):
    try:
        return bool(webbrowser.open(url))
    except Exception:
        return False

def _anexar_log_processo(pid, linha):
    reg = _guardar_linha(pid, linha)
    vigia = (reg or {}).get("vigia")
    if vigia is None:
        return
    try:
        vigia(linha)
    except Exception:
        pass

def registrar_linha_processo(pid, linha):
    emit_event("process_output", pid=pid, line=linha)
    _guardar_linha(pid, linha)

def seguir_saida_processo(pid, vigia):
    """Liga um vigia a cada linha deste processo: o que ja saiu passa-lhe primeiro, e a partir
    dai cada linha nova. Sem o passado, um vigia ligado depois do arranque perdia tudo o que o
    processo escreveu antes de ele existir - e um depurador que morre logo (um erro de sintaxe)
    escreve o traceback inteiro nesse intervalo e nunca mais diz nada, deixando o vigia mudo
    para sempre. O que o vigia escrever no card vai por registrar_linha_processo, que nao volta
    a chama-lo - sem isso a linha que ele escreve voltava a entrar no vigia."""
    reg = estado.get("processos", {}).get(pid)
    if reg is None:
        return False
    anteriores = list(reg.get("log") or [])
    reg["vigia"] = vigia
    for linha in anteriores:
        try:
            vigia(linha)
        except Exception:
            pass
    return True

def _guardar_linha(pid, linha):
    """Guarda uma linha no log do processo e devolve o registo (None se ele ja nao existe)."""
    reg = estado.get("processos", {}).get(pid)
    if reg is None:
        return None
    reg["log"].append(linha)
    if len(reg["log"]) > 2000:
        reg["log"] = reg["log"][-2000:]
    return reg

def _abrir_quando_pronto(pid, porta):
    url = f"http://127.0.0.1:{porta}"
    if not _porta_responde(porta, timeout=30):
        achada = _ultima_url_do_registo(pid)
        dica = f" O processo escreveu este endereco: {achada}." if achada else ""
        registrar_linha_processo(pid, f"[axio] esperei pela porta {porta} em 127.0.0.1 e ninguem respondeu em 30s.{dica}")
        return
    if _abrir_navegador(url):
        registrar_linha_processo(pid, f"[axio] navegador aberto em {url}")
    else:
        registrar_linha_processo(pid, f"[axio] não consegui abrir o navegador; abra manualmente: {url}")


def _variaveis_da_linha(texto):
    saida = {}
    for linha in (texto or "").splitlines():
        linha = linha.strip()
        if not linha or "=" not in linha:
            continue
        nome, valor = linha.split("=", 1)
        if nome.strip():
            saida[nome.strip()] = valor.strip()
    return saida


@register(
    "tool_executar_processo",
    "Corre processos longos ou de bootstrap: venv e instalacoes com modo='aguardar', servidores com modo='segundo_plano' (fica a correr, com pid). LEIA O MANUAL: tool_manual('tool_executar_processo').",
    {
        'comando': {"tipo": "STRING", "obrig": True, "padrao": ""},
        'modo': {"tipo": "STRING", "enum": ['aguardar', 'segundo_plano'], "padrao": "aguardar"},
        'timeout': {"tipo": "INTEGER", "padrao": None},
        'cwd': {"tipo": "STRING", "desc": "Pasta onde o processo corre. Vazio usa a pasta do projeto aberta.", "padrao": ""},
        'caminhos_extra': {"tipo": "STRING", "desc": "Pastas a por A FRENTE do PATH, separadas por ';'. Para programas fora do Python que precisam do seu proprio bin para arrancar (um toolchain, um kit do Qt) - o build script dessa linguagem procura o seu compilador no PATH.", "padrao": ""},
        'ambiente': {"tipo": "STRING", "desc": "Variaveis de ambiente a acrescentar ao processo, uma por linha no formato NOME=valor. Para o que nao entra por argumento na linha de comando: um alvo de teste, um caminho de SDK, uma opcao que o programa so le do ambiente. As variaveis daqui ganham as que o Axio ja poe (PATH do venv, PYTHONUTF8).", "padrao": ""},
        'filtro': {"tipo": "STRING", "desc": "Devolve so as linhas da saida que contem algum destes termos, um por linha (ex: 'error' e 'warning' num build, 'ERRO' numa instalacao). O comando corre inteiro; muda so o que volta para o chat - e a resposta diz quantas linhas de quantas casaram.", "padrao": ""},
    },
    disponivel="edicao",
)
def tool_executar_processo(comando: str, modo: str = "aguardar", timeout=None, cwd: str = "",
                           caminhos_extra: str = "", ambiente: str = "", filtro: str = ""):
    pasta_de_trabalho, erro_pasta = _pasta_de_trabalho(cwd)
    if erro_pasta:
        return erro_pasta
    comando = _resolver_venv_curto(comando, pasta_de_trabalho)
    try:
        timeout = int(timeout) if timeout is not None else 300
    except (TypeError, ValueError):
        timeout = 300
    if timeout < 5:
        timeout = 5

    pastas_criadas = _criar_pastas_de_saida(comando, pasta_de_trabalho)
    nota_ambiente = _nota_do_ambiente(comando, pasta_de_trabalho)
    ok, motivo = _validar_comando_processo(comando, pasta_de_trabalho)
    if not ok:
        return f"ERRO: {motivo}"
    if pastas_criadas:
        nota_ambiente += (" Pastas de destino que nao existiam e foram criadas: "
                          + ", ".join(pastas_criadas) + ".")

    comando, porta_ajustada = _ajustar_porta_comando(comando)
    eh_web = _eh_comando_web(comando)
    porta_env = porta_ajustada
    if eh_web and porta_env is None:
        porta_env = _porta_livre()

    nota_porta = ""
    if porta_ajustada:
        nota_porta = f" (porta HTTP ajustada: {porta_ajustada})"
    elif eh_web and porta_env:
        nota_porta = f" (porta sugerida via env PORT/FLASK_RUN_PORT: {porta_env})"

    emit_event("executing", function=f"Executando em {pasta_de_trabalho}: {comando}")
    try:
        extras = [p.strip().strip('"') for p in (caminhos_extra or "").split(";") if p.strip()]
        reg = iniciar_processo(comando, cwd=pasta_de_trabalho, porta_env=porta_env, modo=modo,
                               acompanhar=(modo == "segundo_plano"), caminhos_extra=extras,
                               ambiente=_variaveis_da_linha(ambiente))
    except OSError as e:
        return f"ERRO: nao consegui iniciar o processo ({e}).\n{nota_ambiente}"
    pid = reg["id"]
    popen = reg["popen"]
    leitor = reg["_leitor"]

    try:
        if modo == "segundo_plano":
            if _eh_servidor_http(comando) and porta_env:
                threading.Thread(target=_na_area, args=(reg["workspace"], _abrir_quando_pronto, pid, porta_env),
                                 daemon=True).start()
            return (f"PROCESSO INICIADO EM SEGUNDO PLANO (pid={pid}){nota_porta}. "
                    f"Acompanhe em /api/processos e encerre com /api/processo/{pid}/parar.\n{nota_ambiente}")

        if not _esperar_com_progresso(popen, pid, timeout):
            matar_arvore(popen)
            reg["status"] = "timeout"
            emit_event("process_finished", pid=pid, exit_code=None, status="timeout")
            return f"ERRO: o processo excedeu {timeout}s e foi abortado."

        leitor.join(timeout=5)
        reg["status"] = "ok" if popen.returncode == 0 else "erro"
        emit_event("process_finished", pid=pid, exit_code=popen.returncode, status=reg["status"])
        saida = _saida_filtrada(reg["log"], filtro)
        if reg["status"] == "ok":
            base = saida if saida.strip() else "SUCESSO: processo concluído sem saída."
            return f"{base}{nota_porta}\n{nota_ambiente}"
        return f"ERRO (exit code {popen.returncode}):\n{saida}\n{nota_ambiente}"
    except Exception as e:
        reg["status"] = "erro"
        emit_event("process_finished", pid=pid, exit_code=None, status="erro")
        return f"ERRO: {e}"

ESPERA_MORTE = 0.25
TENTATIVAS_MORTE = 4


def parar_processo_reg(pid, reg, arvore=True):
    """Marca o processo como parado, encerra a arvore e devolve quem morreu e quem escapou."""
    popen = reg.get("popen")
    alvos = []
    if popen is not None and processo_vivo(reg):
        alvos = arvore_processos.arvore(getattr(popen, "pid", 0))
    reg["status"] = "parado"
    raiz = getattr(popen, "pid", 0) if popen is not None else 0
    if popen is not None:
        if arvore:
            matar_arvore(popen)
        elif raiz:
            _matar_pid(raiz)
    sobraram = _encerrar_sobreviventes(alvos) if arvore else _filhos_de_pe(alvos, raiz)
    emit_event("process_finished", pid=pid, exit_code=None, status="parado")
    return {"alvos": alvos, "sobraram": sobraram, "arvore": arvore}


def _esperar_morrer(pids):
    """Reconta os pids ao longo de um curto intervalo: a morte de um processo nao e instantanea."""
    restantes = arvore_processos.vivos(pids)
    for _ in range(TENTATIVAS_MORTE):
        if not restantes:
            return []
        time.sleep(ESPERA_MORTE / TENTATIVAS_MORTE)
        restantes = arvore_processos.vivos(pids)
    return restantes


def _matar_pid(pid):
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, timeout=10)
        else:
            os.kill(int(pid), 9)
    except Exception:
        pass


def _encerrar_sobreviventes(alvos):
    """Segunda passagem pelos que escaparam a junta, um a um pelo pid, e reconta."""
    pids = [item["pid"] for item in alvos if item.get("existe")]
    if not pids:
        return []
    sobraram = _esperar_morrer(pids)
    if not sobraram:
        return []
    for item in sobraram:
        _matar_pid(item["pid"])
    return _esperar_morrer([item["pid"] for item in sobraram])

def _filhos_de_pe(alvos, raiz):
    """Reconta, sem matar nada, os descendentes que ficaram de pe depois de a raiz sair."""
    pids = [item["pid"] for item in alvos if item.get("existe") and item.get("pid") != raiz]
    if not pids:
        return []
    return _esperar_morrer(pids)

def _na_area(chave, funcao, *args):
    """Corre uma thread de apoio já presa à área que lançou o processo.

    O leitor da saída vive numa thread própria, e sem esta marca ele lia o estado
    do workspace principal: um processo de outra área perdia o log e a saída.
    """
    ligar_workspace(chave)
    try:
        return funcao(*args)
    finally:
        desligar_workspace()

def iniciar_processo(comando, cwd=None, porta_env=None, modo="aguardar", acompanhar=False, stdin_pipe=False,
                     caminhos_extra=None, rotulo=None, controles=None, ambiente=None):
    """Abre o comando, registra-o em estado['processos'] e liga o leitor da saida.
    Devolve o registo (com a thread leitora em '_leitor'). Com 'acompanhar' liga tambem o
    monitor que fecha o processo nos eventos quando ele terminar sozinho; quem espera pela
    conclusao (modo 'aguardar') passa False e trata o fim por si, para nao haver dois fim.
    Com 'stdin_pipe' a entrada fica aberta para escrever_stdin_processo (cards do terminal)."""
    cwd = cwd or estado.get("pasta_raiz", "") or os.getcwd()
    comando = _comando_para_o_cmd(comando)
    pid = id_processo()
    reg = {"id": pid, "comando": comando, "status": "rodando", "log": [], "cwd": cwd,
           "popen": None, "stdin": None, "modo": modo, "nascimento": time.time(),
           "rotulo": rotulo or "", "controles": list(controles or [])}
    estado["processos"][pid] = reg
    emit_event("process_started", pid=pid, comando=comando, modo=modo, cwd=cwd,
               rotulo=rotulo or "", controles=reg["controles"])
    kwargs = {
        "shell": True,
        "cwd": cwd,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "stdin": subprocess.PIPE if stdin_pipe else subprocess.DEVNULL,
        "env": montar_env_processo(comando, porta_env, caminhos_extra, ambiente),
    }
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        popen = subprocess.Popen(comando, **kwargs)
    except OSError:
        reg["status"] = "erro"
        emit_event("process_finished", pid=pid, exit_code=None, status="erro")
        raise
    reg["popen"] = popen
    reg["stdin"] = popen.stdin
    reg["junta"] = juntar_processo_ao_axio(popen.pid)
    chave = chave_do_workspace()
    reg["workspace"] = chave
    reg["_leitor"] = threading.Thread(target=_na_area, args=(chave, ler_saida_stream, pid, popen), daemon=True)
    reg["_leitor"].start()
    if acompanhar:
        threading.Thread(target=_na_area, args=(chave, _monitorar_processo_segundo_plano, pid, popen), daemon=True).start()
    return reg

def escrever_stdin_processo(pid, texto, timeout=2.0):
    """Escreve uma linha no stdin de um processo gerido aberto com 'stdin_pipe'.
    Devolve (ok, motivo). A linha vai com CRLF porque o cmd.exe so a da por completa assim;
    a escrita corre numa thread com limite porque um processo que nao le o pipe o enche
    (~64KB) e a escrita bloqueia para sempre."""
    reg = estado.get("processos", {}).get(pid)
    if reg is None:
        return False, "processo nao encontrado"
    popen = reg.get("popen")
    entrada = reg.get("stdin")
    if popen is None or entrada is None:
        return False, "este processo nao aceita entrada"
    try:
        if popen.poll() is not None:
            return False, "o processo ja terminou"
    except Exception:
        return False, "o processo ja terminou"
    bruto = _codificar_entrada_processo(texto)
    pronto = threading.Event()
    resultado = {"erro": ""}

    def _gravar():
        try:
            entrada.write(bruto)
            entrada.flush()
        except (OSError, ValueError) as e:
            resultado["erro"] = str(e)
        finally:
            pronto.set()

    threading.Thread(target=_gravar, daemon=True).start()
    if not pronto.wait(timeout):
        return False, "o processo nao esta a ler a entrada"
    if resultado["erro"]:
        return False, f"nao consegui escrever: {resultado['erro']}"
    return True, ""

@register(
    "tool_parar_processo",
    'Para (mata) um processo em segundo plano pelo pid, com a arvore inteira. Use para encerrar servidores e processos longos antes de reinicia-los. Obtenha os pids em /api/processos. A resposta PROVA o que aconteceu: diz quantos processos a arvore tinha, quais morreram e se algum sobreviveu (com pid e nome) - sao os que seguram a porta que voce acha livre. Com arvore=false mata SO o processo pedido e deixa os filhos de pe - e o caminho para libertar um executavel que esta preso (um painel que segura o proprio exe para recompilar) sem derrubar o que ele lancou.',
    {
        'pid': {"tipo": "STRING", "desc": 'Identificador do processo (ex: proc_1)', "obrig": True, "padrao": ""},
        'arvore': {"tipo": "BOOLEAN", "desc": 'True (padrao) mata a arvore inteira; false mata so este processo e deixa os filhos a correr (continuam agrupados na junta do Axio, logo fecham com ele)', "padrao": True},
    },
    disponivel="edicao",
)
def tool_parar_processo(pid: str, arvore: bool = True):
    emit_event("executing", function="Parando processo")
    pid = (pid or "").strip()
    if not pid:
        return "ERRO: informe o pid do processo a parar."
    reg = estado.get("processos", {}).get(pid)
    if reg is None:
        return f"ERRO: processo '{pid}' nao encontrado. Liste os pids em /api/processos."
    return _texto_da_paragem(pid, parar_processo_reg(pid, reg, arvore))


def _texto_da_paragem(pid, relato):
    """A prova da paragem: a arvore que existia, o que morreu e o que ficou de pe."""
    vivos = [item for item in (relato.get("alvos") or []) if item.get("existe")]
    sobraram = relato.get("sobraram") or []
    escaparam = {item["pid"] for item in sobraram}
    inteira = relato.get("arvore", True)
    if not vivos:
        return f"Processo {pid} parado: a arvore ja estava morta quando o pedido chegou."
    if inteira:
        linhas = [
            f"Processo {pid} parado: a arvore tinha {len(vivos)} processo(s), "
            f"morreram {len(vivos) - len(escaparam)}."
        ]
    else:
        linhas = [
            f"Processo {pid} parado sem a arvore: morreu so ele, "
            f"{len(escaparam)} filho(s) ficaram de pe."
        ]
    for item in sorted(vivos, key=lambda i: (i["nivel"], i["pid"])):
        marca = "SOBREVIVEU" if item["pid"] in escaparam else "morto"
        linhas.append(f"  {'  ' * item['nivel']}{item['pid']} {item['nome'] or '?'} [{marca}]")
    if sobraram:
        quem = ", ".join(f"{item['pid']} {item['nome'] or '?'}" for item in sobraram)
        if inteira:
            linhas.append(
                f"AVISO: {quem} continua(m) vivo(s) - sem permissao para matar ou fora do alcance da "
                "junta. Confirme com tool_listar_processos antes de arrancar outro igual."
            )
        else:
            linhas.append(
                f"Deixados de pe de proposito (arvore=false): {quem}. Continuam agrupados na junta "
                "do Axio, logo fecham com ele."
            )
    return "\n".join(linhas)

@register(
    "tool_listar_processos",
    'Lista os processos em segundo plano iniciados pelo Axio (pid, comando, estado). Use para saber o que esta a correr antes de parar ou reiniciar algo. Com saida>0 mostra tambem as ultimas linhas que cada processo escreveu - o caminho para ler a resposta de um processo que continua a correr (um depurador, um servidor) sem o parar. Com pid= mostra so esse processo, em vez de despejar a lista toda; com esperar= aguarda que ele termine antes de responder - e assim que se acompanha um build ou uma instalacao longa numa chamada so, em vez de sondar a lista repetidas vezes.',
    {
        "pid": {
            "tipo": "STRING",
            "desc": "Mostra so este processo (ex: proc_12). Vazio mostra todos.",
            "padrao": "",
        },
        "saida": {
            "tipo": "INTEGER",
            "desc": "Quantas linhas do fim da saida de cada processo mostrar (0 = so o estado).",
            "padrao": 0,
        },
        "esperar": {
            "tipo": "INTEGER",
            "desc": "Segundos a aguardar que o processo de 'pid' termine antes de responder (0 = nao espera).",
            "padrao": 0,
        },
    },
    disponivel="edicao",
)
def tool_listar_processos(pid="", saida=0, esperar=0):
    """Lista os processos em segundo plano iniciados pelo Axio (pid, comando, estado).

    Permite saber o que esta a correr (servidores, watchers) sem ter de decorar
    os pids nem consultar /api/processos manualmente. Com 'saida' traz tambem o fim
    do que cada um escreveu, que e a unica forma de ler um processo que nao terminou.
    Com 'pid' aponta a um so e com 'esperar' aguarda que ele acabe, devolvendo o
    estado final e a saida - o fim de um build numa chamada em vez de N sondagens.
    """
    emit_event("executing", function="Listando processos em segundo plano")
    registros = estado.get("processos", {})
    if not registros:
        return "Nenhum processo em segundo plano nesta sessao."
    alvo = str(pid or "").strip()
    if alvo:
        registros = {alvo: registros[alvo]} if alvo in registros else {}
        if not registros:
            return f"Nao ha processo em segundo plano com o pid {alvo}."
    nota = ""
    if alvo and int(esperar or 0) > 0:
        reg = registros[alvo]
        inicio = time.time()
        while processo_vivo(reg) and time.time() - inicio < float(esperar):
            time.sleep(0.5)
        decorrido = time.time() - inicio
        nota = (
            f"{alvo} terminou ao fim de {_idade_texto(decorrido)}."
            if not processo_vivo(reg)
            else f"{alvo} continua a correr depois de {_idade_texto(decorrido)} de espera."
        )
    linhas = []
    for chave, reg in registros.items():
        if processo_vivo(reg):
            estado_txt = "rodando"
        else:
            estado_txt = reg.get("status", "parado")
            if str(estado_txt).lower() == "rodando":
                estado_txt = "terminado"
        bloco = f"{chave}: {reg.get('comando', '(desconhecido)')} [{estado_txt}]"
        if saida and saida > 0:
            cauda = [str(linha) for linha in (reg.get("log") or [])[-int(saida):]]
            if cauda:
                bloco += "\n" + "\n".join("    " + linha for linha in cauda)
        linhas.append(bloco)
    corpo = "Processos em segundo plano:\n" + "\n".join(linhas)
    return f"{nota}\n{corpo}" if nota else corpo


IDADE_PROCESSO_ANTIGO = 30 * 60
LIMITE_BLOCO_PROCESSOS = 12


def processo_vivo(reg):
    """O processo do registo ainda corre? Um popen ja fechado da False, sem levantar."""
    popen = (reg or {}).get("popen")
    if popen is None:
        return False
    try:
        return popen.poll() is None
    except Exception:
        return False


def _idade_texto(segundos):
    if segundos < 60:
        return f"{int(segundos)}s"
    if segundos < 3600:
        return f"{int(segundos // 60)}min"
    return f"{segundos / 3600:.1f}h"


def limpar_processos_encerrados():
    """Tira do registo o que ja terminou: a lista e uma so e nao pode crescer a cada rodada."""
    registros = estado.get("processos", {})
    mortos = [pid for pid, reg in list(registros.items()) if not processo_vivo(reg)]
    for pid in mortos:
        registros.pop(pid, None)
        fechar_junta(pid)
    return len(mortos)


def bloco_processos():
    """O que continua a correr de rodadas anteriores, dito ao agente no inicio de cada rodada.

    Um servidor esquecido segura portas, ficheiros e a placa de video, e volta como erro que
    ninguem liga ao processo que o deixou de pe. Com isto o agente sabe o que ficou antes de
    comecar e limpa o que ja nao serve antes de arrancar outro igual.
    """
    limpar_processos_encerrados()
    agora = time.time()
    vivos = [(pid, reg) for pid, reg in estado.get("processos", {}).items() if processo_vivo(reg)]
    if not vivos:
        return ""
    linhas = []
    antigos = 0
    for pid, reg in vivos[:LIMITE_BLOCO_PROCESSOS]:
        idade = agora - float(reg.get("nascimento") or agora)
        velho = idade > IDADE_PROCESSO_ANTIGO
        antigos += 1 if velho else 0
        linhas.append(f"- {pid}: {str(reg.get('comando'))[:90]} "
                      f"[{reg.get('modo') or '?'}, {_idade_texto(idade)}"
                      f"{', ANTIGO' if velho else ''}]")
    if len(vivos) > LIMITE_BLOCO_PROCESSOS:
        linhas.append(f"- (+{len(vivos) - LIMITE_BLOCO_PROCESSOS} processos; a lista completa esta "
                      "em /api/processos)")
    aviso = (
        f" {antigos} dele(s) corre(m) ha mais de meia hora: pare o que ja nao serve com"
        " tool_parar_processo ANTES de arrancar outro igual - dois servidores na mesma porta sao"
        " a origem dos erros que ninguem liga ao processo."
        if antigos else ""
    )
    return (
        "=== PROCESSOS AINDA A CORRER (de rodadas anteriores) ===\n"
        f"{len(vivos)} processo(s) em segundo plano continuam vivos nesta sessao.{aviso}\n"
        + "\n".join(linhas)
        + "\nIsto e estado, nao instrucao: a tarefa pedida vem primeiro e um processo que serve o"
        " trabalho em curso nao se para.\n"
    )


def run_com_timeout(cmd, timeout=60, cwd=None):
    """Executa um comando externo com timeout que realmente funciona no Windows.

    subprocess.run(..., shell=True, timeout=...) mata apenas o shell; o processo
    neto (ex: node via npx) herda os pipes de stdout/stderr e o communicate()
    nunca retorna, ignorando o timeout. Aqui usamos Popen + communicate(timeout)
    e, ao estourar, encerramos a arvore inteira com matar_arvore antes de relancar
    subprocess.TimeoutExpired para o chamador tratar.
    """
    cmd = _comando_para_o_cmd(cmd)
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=isinstance(cmd, str),
        cwd=cwd or None,
    )
    juntar_processo_ao_axio(proc.pid)
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        matar_arvore(proc)
        parcial = parcial_err = b""
        try:
            parcial, parcial_err = proc.communicate(timeout=5)
        except Exception:
            pass
        raise subprocess.TimeoutExpired(cmd, timeout,
                                        output=_texto_de_saida(parcial),
                                        stderr=_texto_de_saida(parcial_err)) from None
    return subprocess.CompletedProcess(proc.args, proc.returncode,
                                       _texto_de_saida(out), _texto_de_saida(err))


FATIA_PROGRESSO_PROCESSO = 2.0
PASSO_VIGIA_PROGRESSO = 0.25

_FASE_DA_COMPILACAO = 0.05
_UNIDADES_ATE_MEIA_BARRA = 100
_FIM_DA_COMPILACAO = 0.95

_ROTULO_CURTO = 32
_CAUDA_CURTA = 68
_CAUDA_LONGA = 160

_RE_ETAPAS = re.compile(r"\[\s*(\d+)\s*/\s*(\d+)\s*\]")
_RE_PERCENTO = re.compile(r"(\d{1,3}(?:[.,]\d+)?)\s*%")
_RE_FONTE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*\.(?:c|cc|cpp|cxx)\b", re.IGNORECASE)
_RE_LINHA_FONTE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*\.(?:c|cc|cpp|cxx)\Z", re.IGNORECASE)

_RE_GERACAO_FIM = re.compile(r"finished\s+generating\s+code", re.IGNORECASE)
_RE_GERACAO = re.compile(r"\bgenerating\s+code\b", re.IGNORECASE)
_RE_ALVO_DO_BUILD = re.compile(
    r"\s*(?:\d+>\s*)?(clcompile|compiling|checking|linking|link|building|bundling)\b",
    re.IGNORECASE,
)
_RE_BUILD_FIM = re.compile(
    r"finished\s+[`'\"]?[\w\-.]+[`'\"]?\s+profile"
    r"|build\s+succeeded"
    r"|\bbuilt\s+in\b"
    r"|pronto\s*:",
    re.IGNORECASE,
)

_ALVOS_DE_COMPILACAO = ("clcompile", "compiling", "checking", "building", "bundling")

_ALVO_PARA_FASE = {
    **{alvo: _FASE_DA_COMPILACAO for alvo in _ALVOS_DE_COMPILACAO},
    "linking": 0.62,
    "link": 0.62,
}
_FIM_DA_GERACAO = 0.90
_TOPO_DA_GERACAO = 0.98

_FASES_DA_INSTALACAO = (
    ("successfully installed", 1.0),
    ("installing collected packages", 0.80),
    ("downloading", 0.35),
    ("collecting", 0.15),
)


def _rotulo_do_comando(comando):
    """O programa por tras do comando, sem caminho nem argumentos - 'MSBuild.exe', nao o caminho todo."""
    texto = str(comando or "").strip()
    if not texto:
        return "processo"
    corte = texto.lower().find(".exe")
    if corte >= 0:
        primeiro = texto[:corte + 4]
    elif texto[0] in "\"'":
        fim = texto.find(texto[0], 1)
        primeiro = texto[1:fim] if fim > 0 else texto[1:]
    else:
        primeiro = texto.split()[0]
    nome = os.path.basename(primeiro.replace("\\", "/").replace('"', "").rstrip("/")) or primeiro
    return nome[:_ROTULO_CURTO]


def duracao_texto(decorrido):
    total = int(decorrido)
    if total < 60:
        return f"{total}s"
    minutos, segundos = divmod(total, 60)
    if minutos < 60:
        return f"{minutos}m{segundos:02d}s"
    horas, minutos = divmod(minutos, 60)
    return f"{horas}h{minutos:02d}m"


def _ultima_linha_legivel(log):
    """A ultima linha que se le. As linhas monstruosas (o comando do CL.exe com 72 ficheiros) nao contam."""
    for linha in reversed(log):
        texto = " ".join(str(linha).split())
        if not texto or len(texto) > _CAUDA_LONGA:
            continue
        if len(texto) <= _CAUDA_CURTA:
            return texto
        corte = texto[:_CAUDA_CURTA]
        espaco = corte.rfind(" ")
        return (corte[:espaco] if espaco > 20 else corte) + "..."
    return ""

_RE_URL_NA_SAIDA = re.compile(r"https?://[^\s\"'>\]]+")

def _ultima_url_do_registo(pid):
    """Ultimo endereco http que o processo escreveu - a porta que ele abriu de facto."""
    reg = estado.get("processos", {}).get(pid) or {}
    for linha in reversed(reg.get("log") or []):
        achado = _RE_URL_NA_SAIDA.search(linha or "")
        if achado:
            return achado.group(0).rstrip(".,;)")
    return ""


def _texto_de_progresso(reg, decorrido):
    partes = [_rotulo_do_comando(reg.get("comando")), "-", duracao_texto(decorrido)]
    cauda = _ultima_linha_legivel(reg.get("log") or [])
    if cauda:
        partes.append("| " + cauda)
    return " ".join(partes)


def _fase_da_instalacao(texto):
    """A fase de uma instalacao, pelo que o pip escreve: recolher, descarregar, instalar."""
    baixo = texto.lower()
    for marca, valor in _FASES_DA_INSTALACAO:
        if marca in baixo:
            return valor
    return None


def _fase_anunciada(texto, fase, geracao):
    """A fase que a linha anuncia, quando nao ha numero nenhum para contar. (fase, geracao).

    Cada ferramenta diz onde esta a sua maneira: o MSVC pelos alvos ('ClCompile:' a compilar,
    'Link:' a ligar) e pelo LTCG ('Generating code'/'Finished generating code'); o cargo pelo
    'Compiling <crate>' de cada unidade e pelo 'Finished `release` profile' do fim; o ninja e
    o make pelos '[feitos/total]', que sao contados noutro sitio. Uma instalacao diz-se pelo
    pip. E o degrau que resta quando o programa nao da percentagem - um build com tudo ja
    compilado nao tem ficheiro nenhum para contar e ficava sem barra nenhuma.
    """
    if _RE_BUILD_FIM.search(texto):
        return (max(fase, _TOPO_DA_GERACAO) if fase is not None else _TOPO_DA_GERACAO), True
    if _RE_GERACAO_FIM.search(texto):
        return (max(fase, _TOPO_DA_GERACAO) if fase is not None else _TOPO_DA_GERACAO), True
    if geracao or _RE_GERACAO.search(texto):
        return (max(fase, _FIM_DA_GERACAO) if fase is not None else _FIM_DA_GERACAO), True
    achado = _RE_ALVO_DO_BUILD.match(texto)
    if achado:
        alvo = _ALVO_PARA_FASE[achado.group(1).lower()]
        return (max(fase, alvo) if fase is not None else alvo), geracao
    marcado = _fase_da_instalacao(texto)
    if marcado is not None and (fase is None or marcado > fase):
        return marcado, geracao
    return fase, geracao


def _progresso_do_log(log):
    """Quanto o proprio programa ja disse que fez, de 0 a 1 - None quando nao disse nada.

    Le o que as ferramentas de build escrevem: '[45/120]' (ninja, make), uma percentagem
    qualquer, ou, no MSVC, os ficheiros ja compilados contra os que a linha de comando do
    CL.exe mandou compilar. Cada invocacao do CL.exe e um lote e os lotes somam-se - o lote
    novo so aparece depois de o anterior ter acabado, logo um segundo projeto do mesmo .sln
    continua a contagem em vez de a reiniciar. A compilacao enche ate _FIM_DA_COMPILACAO; o
    resto e o linker, que fecha com a percentagem do LTCG quando a imprime. Quando o programa
    anuncia unidades sem dizer quantas sao ao todo - o cargo, com um 'Compiling <crate>' por
    unidade - a compilacao enche por elas de forma saturante: sem total nao ha percentagem
    exata, mas a barra acompanha o trabalho em vez de ficar presa no degrau de arranque.
    Sem numero nenhum para contar resta a fase: _fase_anunciada diz onde o build esta.
    """
    etapas = None
    percento = None
    fase = None
    geracao = False
    unidades = 0
    lotes = []
    nomes = set()
    feitos = set()
    for bruto in log:
        texto = str(bruto)
        achado = _RE_ETAPAS.search(texto)
        if achado:
            denominador = int(achado.group(2))
            if denominador > 0:
                etapas = min(1.0, int(achado.group(1)) / denominador)
        achado = _RE_PERCENTO.search(texto)
        if achado:
            valor = float(achado.group(1).replace(",", "."))
            if 0 <= valor <= 100:
                percento = min(1.0, valor / 100.0)
        fase, geracao = _fase_anunciada(texto, fase, geracao)
        alvo = _RE_ALVO_DO_BUILD.match(texto)
        if alvo and alvo.group(1).lower() in _ALVOS_DE_COMPILACAO:
            unidades += 1
        fontes = _RE_FONTE.findall(texto)
        if len(fontes) >= 3 and ".exe" in texto.lower():
            if nomes:
                lotes.append((len(nomes), len(feitos)))
            nomes = {os.path.basename(f.replace("\\", "/")) for f in fontes}
            feitos = set()
        elif nomes:
            limpa = texto.strip().strip('"')
            nome = os.path.basename(limpa.replace("\\", "/"))
            if _RE_LINHA_FONTE.search(limpa) and nome in nomes:
                feitos.add(nome)
    if nomes:
        lotes.append((len(nomes), len(feitos)))
    if lotes:
        total = sum(t for t, _ in lotes)
        prontos = sum(f for _, f in lotes)
        if total:
            compilado = prontos / total
            if compilado < 1.0:
                medido = _FIM_DA_COMPILACAO * compilado
            elif percento is not None:
                medido = _FIM_DA_COMPILACAO + (1.0 - _FIM_DA_COMPILACAO) * percento
            else:
                medido = _FIM_DA_COMPILACAO
            return max(medido, fase) if fase is not None else medido
    if etapas is not None:
        return etapas
    if fase is not None:
        if geracao and percento is not None:
            return max(fase, _FIM_DA_GERACAO + (_TOPO_DA_GERACAO - _FIM_DA_GERACAO) * percento)
        if unidades > 1 and fase == _FASE_DA_COMPILACAO:
            cheio = 1 - math.exp(-unidades / _UNIDADES_ATE_MEIA_BARRA)
            return _FASE_DA_COMPILACAO + (_FIM_DA_GERACAO - _FASE_DA_COMPILACAO) * cheio
        return fase
    if percento is not None:
        return percento
    return None


def _avisar_progresso(pid, decorrido):
    reg = estado.get("processos", {}).get(pid) or {}
    emit_event("executing",
               function=_texto_de_progresso(reg, decorrido),
               pid=pid,
               decorrido=int(decorrido),
               progresso=_progresso_do_log(reg.get("log") or []))


def _visto_vazio():
    return {"linhas": 0, "valor": None, "avisado_em": time.time()}


def _avisar_progresso_se_mudou(pid, decorrido, visto):
    """Avisa o ecra assim que o progresso muda - e, sem mudanca, de FATIA em FATIA.

    O valor so e recalculado quando o log cresce: varrer o log inteiro a cada
    PASSO_VIGIA_PROGRESSO sobre um log que nao mudou era trabalho de graca.
    """
    log = (estado.get("processos", {}).get(pid) or {}).get("log") or []
    agora = time.time()
    if len(log) != visto["linhas"]:
        visto["linhas"] = len(log)
        valor = _progresso_do_log(log)
        if valor is not None and valor != visto["valor"]:
            visto["valor"] = valor
            visto["avisado_em"] = agora
            _avisar_progresso(pid, decorrido)
            return
    if agora - visto["avisado_em"] >= FATIA_PROGRESSO_PROCESSO:
        visto["avisado_em"] = agora
        _avisar_progresso(pid, decorrido)


def _avisar_so_com_progresso(pid, decorrido, visto):
    """Publica o progresso apenas quando ele muda mesmo - nada de avisos sem valor novo."""
    log = (estado.get("processos", {}).get(pid) or {}).get("log") or []
    if len(log) == visto["linhas"]:
        return
    visto["linhas"] = len(log)
    valor = _progresso_do_log(log)
    if valor is None or valor == visto["valor"]:
        return
    visto["valor"] = valor
    visto["avisado_em"] = time.time()
    _avisar_progresso(pid, decorrido)


def _esperar_com_progresso(popen, pid, timeout):
    """Espera pelo fim em passos curtos, avisando o ecra do que ja corre.

    Sem isto um passo longo (um pip install de gigabytes, um build) fica minutos calado e
    nao se sabe se anda ou morreu. Devolve False quando o tempo acaba.
    """
    inicio = time.time()
    visto = _visto_vazio()
    while time.time() - inicio < timeout:
        try:
            popen.wait(timeout=PASSO_VIGIA_PROGRESSO)
            return True
        except subprocess.TimeoutExpired:
            _avisar_progresso_se_mudou(pid, time.time() - inicio, visto)
    return False


def correr_como_card(comando, cwd=None, timeout=300, caminhos_extra=None, rotulo=None):
    """Corre o comando como card do terminal (visivel, com parar) e espera pelo fim.

    Quem espera e _esperar_card, que a cada passo publica o progresso lido do proprio
    log do processo: qualquer programa que imprima '[feitos/total]' enche a barra, sem
    precisar de saber nada do Axio.
    """
    reg = iniciar_processo(comando, cwd=cwd, modo="card", acompanhar=True,
                           caminhos_extra=caminhos_extra, rotulo=rotulo)
    return _esperar_card(reg, timeout)


def _esperar_card(reg, timeout):
    pid = reg["id"]
    inicio = float(reg.get("nascimento") or time.time())
    visto = _visto_vazio()
    while time.time() - inicio < timeout:
        if reg.get("status") != "rodando":
            return _resultado_do_card(reg)
        time.sleep(PASSO_VIGIA_PROGRESSO)
        _avisar_progresso_se_mudou(pid, time.time() - inicio, visto)
    popen = reg.get("popen")
    if popen is not None:
        matar_arvore(popen)
    reg["status"] = "timeout"
    emit_event("process_finished", pid=pid, exit_code=None, status="timeout")
    return _resultado_do_card(reg)


def _resultado_do_card(reg):
    leitor = reg.get("_leitor")
    if leitor is not None:
        leitor.join(timeout=5)
    popen = reg.get("popen")
    codigo = None
    if popen is not None:
        try:
            codigo = popen.returncode if popen.returncode is not None else popen.poll()
        except Exception:
            codigo = None
    matar_arvore(popen)
    resultado = subprocess.CompletedProcess(reg.get("comando"), codigo,
                                            "\n".join(reg.get("log") or []), "")
    resultado.status = reg.get("status")
    resultado.pid = reg.get("id")
    return resultado


