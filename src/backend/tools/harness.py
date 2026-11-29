"""Corre um trecho de codigo num processo novo, com o ambiente que ele exige.

O nucleo e `_correr_trecho`: escreve o trecho num ficheiro temporario do sistema,
corre-o com timeout que mata a arvore e apaga-o no fim. Os handlers
`tool_executar_python` e `tool_executar_js` sao cascas sobre o mapa `_TRECHOS`,
logo uma correccao no timeout ou no relatorio vale para os dois.

Os textos que se injetam antes do trecho vivem aqui, ao lado de quem os usa: o
cabecalho Python (sys.path com a raiz do Axio e do projeto aberto, cwd, utf-8), o
cabecalho JavaScript (cwd do projeto, `importarProjeto` para resolver um caminho
relativo a partir da pasta do ficheiro temporario) e o DOM falso, que e o maior
deles e o unico que se le como JavaScript.
"""

import json
import os
import re
import shutil
import sys
import tempfile
import time

from src.backend.config import APP_ROOT
from src.backend.services import executaveis
from src.backend.services.saida import linhas_com_termo, recortar_texto, repartir_teto
from src.backend.services.session import anotar_escrita_por_script
from src.backend.state import emit_event, estado, no_diretorio_do_axio
from src.backend.tools.process import correr_como_card
from src.backend.tools.registry import register

_TIMEOUT_TRECHO_MAX = 300
_LIMITE_SAIDA_PARCIAL = 4000
_ARRANQUE = time.time()
_PREFIXO_TEMP_PYTHON = "axio_python_"
_PREFIXO_TEMP_JS = "axio_js_"
_PREFIXO_TEMP_PHP = "axio_php_"

_PASTA_DOS_CABECALHOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cabecalhos")


def _texto_do_cabecalho(arquivo):
    """Le um dos textos injetados antes do trecho, guardado ao lado do modulo."""
    with open(os.path.join(_PASTA_DOS_CABECALHOS, arquivo), encoding="utf-8", newline="") as f:
        return f.read()


_CABECALHO_PYTHON = _texto_do_cabecalho("cabecalho_python.txt")

_CABECALHO_JS = _texto_do_cabecalho("cabecalho_js.txt")

_DOM_FALSO_JS = _texto_do_cabecalho("dom_falso.js")


def _snippet_python(codigo, raiz_projeto):
    """Codigo do agente com o cabecalho que o poe no ambiente certo.

    O cabecalho resolve o que eu repetia a mao em cada script de prova: sys.path
    com a raiz do Axio (para importar src.backend), sys.path com a raiz do projeto
    aberto, cwd nessa pasta e stdout/stderr em utf-8 (no Windows o subprocesso
    escreve em cp1252 e os acentos chegavam corrompidos ao relatorio).
    """
    return (
        _CABECALHO_PYTHON.replace("{RAIZ_APP_PY}", repr(APP_ROOT)).replace("{RAIZ_PY}", repr(raiz_projeto))
        + codigo
        + "\n"
    )

_NOMES_DO_CABECALHO_JS = frozenset(
    {"process", "fs", "path", "assert", "importarProjeto", "pathToFileURL", "__paraUrl", "__juntar"}
)
_INICIO_IMPORT_JS = re.compile(r"^\s*import\b")
_LIGACOES_IMPORT_JS = re.compile(r"^\s*import\s+(?:([\w$]+)\s*,?\s*)?(?:\*\s+as\s+([\w$]+)|\{([^}]*)\})\s*from\b")
_LIGACAO_DIRETA_JS = re.compile(r"^\s*import\s+([\w$]+)\s+from\b")

def _ligacoes_do_import(instrucao):
    achado = _LIGACOES_IMPORT_JS.match(instrucao)
    if achado:
        nomes = set()
        if achado.group(1):
            nomes.add(achado.group(1))
        if achado.group(2):
            nomes.add(achado.group(2))
        if achado.group(3):
            for parte in achado.group(3).split(","):
                if parte.strip():
                    nomes.add(parte.strip().split(" as ")[-1].strip())
        return nomes
    achado = _LIGACAO_DIRETA_JS.match(instrucao)
    return {achado.group(1)} if achado else set()

def _sem_imports_repetidos(codigo):
    """Larga do trecho os imports que o cabecalho ja declara (repeti-los rebenta o ficheiro
    com 'Identifier already declared'). So larga a instrucao quando TODOS os nomes que ela
    liga ja vem do cabecalho: import de outro modulo, ou de nomes novos do mesmo modulo,
    fica intacto.
    """
    linhas = codigo.splitlines(keepends=True)
    saida = []
    indice = 0
    while indice < len(linhas):
        linha = linhas[indice]
        if _INICIO_IMPORT_JS.match(linha):
            instrucao = linha
            fim = indice
            while ("from" not in instrucao
                   and instrucao.count("{") > instrucao.count("}")
                   and fim + 1 < len(linhas)):
                fim += 1
                instrucao += linhas[fim]
            ligacoes = _ligacoes_do_import(instrucao)
            if ligacoes and ligacoes <= _NOMES_DO_CABECALHO_JS:
                indice = fim + 1
                continue
        saida.append(linha)
        indice += 1
    return "".join(saida)

def _snippet_js(codigo, raiz_projeto):
    """Cabecalho do trecho JavaScript: poe o cwd na raiz do projeto aberto, para os
    caminhos relativos do trecho serem os mesmos que o agente usa nas ferramentas, e
    injeta criarDomFalso() (document/window minimos) para nao reescrever o stub de DOM
    em cada harness.
    """
    cabecalho = _CABECALHO_JS.replace("{RAIZ_JS}", json.dumps(raiz_projeto or ""))
    return cabecalho + _DOM_FALSO_JS + _sem_imports_repetidos(codigo) + "\n"

_CABECALHO_PHP = '''<?php
# Gerado por tool_executar_php num ficheiro temporario; apagado no fim.
# A raiz do projeto aberto esta em AXIO_RAIZ (o processo corre com o cwd nela).
define('AXIO_RAIZ', {RAIZ_PHP});
'''

def _snippet_php(codigo, raiz_projeto):
    """O PHP exige a tag de abertura, e a raiz do projeto vai numa constante (o `__DIR__` do trecho
    e a pasta temporaria, nao a do projeto: quem precisa de um ficheiro do projeto use AXIO_RAIZ)."""
    cabecalho = _CABECALHO_PHP.replace("{RAIZ_PHP}", json.dumps(raiz_projeto or ""))
    corpo = codigo.lstrip()
    if corpo.startswith("<?php"):
        corpo = corpo[5:]
    return cabecalho + corpo + "\n"

def _aviso_harness_velho():
    """O processo importou este modulo no arranque: se o ficheiro no disco for mais novo, o cabecalho
    injetado e o antigo e o trecho mente sobre o codigo de agora - o sintoma tipico e um auxiliar que
    existe no disco e da ReferenceError a correr.
    """
    try:
        editado = os.path.getmtime(os.path.abspath(__file__))
    except OSError:
        return ""
    if editado <= _ARRANQUE:
        return ""
    minutos = max(1, int((editado - _ARRANQUE) / 60))
    return ("AVISO: este harness foi editado ha ~" + str(minutos) + "min e o processo em curso ainda corre "
            "a versao de antes - Ctrl+Shift+B para entrar em vigor (o resultado abaixo pode nao refletir "
            "o ficheiro atual).")

def _filtrar_saida(texto, filtro, teto=0):
    """Devolve (linhas casadas, cabecalho). Sem filtro, devolve o texto recortado e sem cabecalho."""
    termos = [t.strip() for t in str(filtro or "").splitlines() if t.strip()]
    if not termos:
        return _recortar_saida(texto, teto), ""
    total = len((texto or "").splitlines())
    casadas = linhas_com_termo(texto, termos)
    cabeca = f"[filtro {termos}: {len(casadas)} de {total} linhas]"
    if not casadas:
        return "(nenhuma linha casou o filtro)", cabeca
    return _recortar_saida("\n".join(casadas), teto), cabeca

def _recortar_saida(texto, teto=0):
    """Recorta a saida pelas duas pontas; com 'teto' pedido na chamada, o tamanho e o do pedido."""
    if teto:
        return recortar_texto(texto, *repartir_teto(teto))
    return recortar_texto(texto)

def _relatorio_execucao(proc, limite, linguagem, filtro="", teto=0, nota=""):
    veredito = "OK" if proc.returncode == 0 else f"FALHOU (codigo de saida {proc.returncode})"
    saida, cabeca = _filtrar_saida(proc.stdout, filtro, teto)
    partes = [f"TRECHO {linguagem}: {veredito} | limite {limite}s | ficheiro temporario apagado",
              "--- stdout ---",
              saida or "(vazio)"]
    if nota:
        partes.insert(1, nota)
    if cabeca:
        partes.insert(1, cabeca)
    aviso = _aviso_harness_velho()
    if aviso:
        partes.insert(0, aviso)
    erro, _ = _filtrar_saida(proc.stderr, filtro, teto)
    if erro:
        partes.append("--- stderr ---")
        partes.append(erro)
    return "\n".join(partes)

_PREFIXOS_DE_PREPARO = ("import ", "from ", "#")

def _rotulo_teste(trecho, padrao):
    """Primeira linha que diz o que o trecho FAZ - os imports ficam de fora - para o
    terminal identificar o que esta a correr (o relatorio continua a voltar inteiro)."""
    primeira = ""
    for linha in trecho.splitlines():
        limpa = linha.strip()
        if not limpa:
            continue
        primeira = primeira or limpa
        if not limpa.startswith(_PREFIXOS_DE_PREPARO):
            return limpa[:100]
    return primeira[:100] or padrao

def _interpretador_python():
    if no_diretorio_do_axio():
        return sys.executable
    return executaveis.python_do_projeto(estado.get("pasta_raiz") or "")

def _interpretador_node():
    return shutil.which("node")

def _interpretador_php():
    return executaveis.php()

def _nota_interpretador(interpretador, raiz_projeto):
    """Qual interpretador correu o trecho, dito na propria resposta.

    Sem isto, uma sonda que corre no Python errado (sem as dependencias do projeto) parece
    que correu bem ate rebentar num import - e a culpa cai no codigo testado.
    """
    if not interpretador:
        return ""
    alvo = os.path.abspath(interpretador)
    if os.path.normcase(alvo) == os.path.normcase(os.path.abspath(sys.executable)):
        return "interpretador: o do Axio"
    raiz = os.path.abspath(raiz_projeto or "")
    if raiz and os.path.normcase(alvo).startswith(os.path.normcase(raiz) + os.sep):
        return "interpretador: " + os.path.relpath(alvo, raiz)
    return "interpretador: " + alvo

_TRECHOS = {
    "python": {
        "rotulo": "trecho Python",
        "linguagem": "PYTHON",
        "executavel": "python",
        "prefixo": _PREFIXO_TEMP_PYTHON,
        "sufixo": ".py",
        "snippet": _snippet_python,
        "interpretador": _interpretador_python,
        "argumentos": ["-u"],
    },
    "javascript": {
        "rotulo": "trecho JavaScript",
        "linguagem": "JAVASCRIPT",
        "executavel": "node",
        "prefixo": _PREFIXO_TEMP_JS,
        "sufixo": ".mjs",
        "snippet": _snippet_js,
        "interpretador": _interpretador_node,
    },
    "php": {
        "rotulo": "trecho PHP",
        "linguagem": "PHP",
        "executavel": "php",
        "prefixo": _PREFIXO_TEMP_PHP,
        "sufixo": ".php",
        "snippet": _snippet_php,
        "interpretador": _interpretador_php,
    },
}

def _correr_trecho(chave, trecho, timeout, rotulo="", interpretador="", filtro="", teto=0):
    """Escreve o trecho num ficheiro temporario do sistema, corre-o num processo novo
    com timeout que mata a arvore, apaga o ficheiro e devolve o relatorio."""
    cfg = _TRECHOS[chave]
    interpretador = (interpretador or "").strip() or cfg["interpretador"]()
    if not interpretador:
        aviso = (f"ERRO: o '{cfg['executavel']}' nao esta no PATH desta maquina e nao foi indicado "
                 "nenhum interpretador, logo nao ha como correr um trecho desta linguagem.")
        procurados = executaveis.LOCAIS_CONHECIDOS.get(chave)
        if procurados:
            aviso += (" Ja procurei em " + ", ".join(procurados)
                      + " nas unidades fixas e nas pastas de programas, sem encontrar.")
        return aviso
    try:
        limite = max(1, min(int(timeout or 60), _TIMEOUT_TRECHO_MAX))
    except (TypeError, ValueError):
        limite = 60
    raiz_projeto = estado.get("pasta_raiz") or APP_ROOT
    nome = (rotulo or "").strip() or _rotulo_teste(trecho, cfg["rotulo"])
    emit_event("executing", function=f"Executando {cfg['rotulo']} em processo novo: {nome}")
    anotar_escrita_por_script()
    fd, caminho = tempfile.mkstemp(prefix=cfg["prefixo"], suffix=cfg["sufixo"])
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(cfg["snippet"](trecho, raiz_projeto))
        linha = " ".join(f'"{parte}"' for parte in [interpretador, *cfg.get("argumentos", []), caminho])
        resultado = correr_como_card(linha, cwd=raiz_projeto, timeout=limite,
                                     rotulo=f"{cfg['executavel']} {nome}")
    except OSError as e:
        return f"ERRO: nao consegui executar o trecho ({e})."
    finally:
        try:
            os.remove(caminho)
        except OSError:
            pass
    if getattr(resultado, "status", "") == "timeout":
        aviso = (f"ERRO: o trecho passou de {limite}s e a arvore de processos foi encerrada. Se o codigo "
                 "abria um servidor ou um loop sem fim, e esse o motivo; nada do projeto foi alterado.")
        parcial = _recortar_saida(resultado.stdout, teto)
        return f"{aviso}\n--- stdout (ate ao limite) ---\n{parcial}" if parcial.strip() else aviso
    return _relatorio_execucao(resultado, limite, cfg["linguagem"], filtro, teto,
                               _nota_interpretador(interpretador, raiz_projeto)
                               + _nota_de_escrita_direta(trecho))

_MARCA_DE_TRECHO = re.compile(r"(?m)^[ \t]*#{3,}[ \t]*(.+?)[ \t]*$")


def _dividir_trechos(texto):
    """Divide 'trechos' em blocos (rotulo, codigo), um por linha de '### rotulo'."""
    texto = (texto or "").strip()
    if not texto:
        return []
    marcas = list(_MARCA_DE_TRECHO.finditer(texto))
    if not marcas:
        return [("", texto)]
    blocos = []
    for ordem, marca in enumerate(marcas):
        fim = marcas[ordem + 1].start() if ordem + 1 < len(marcas) else len(texto)
        corpo = texto[marca.end():fim].strip()
        if corpo:
            blocos.append((marca.group(1).strip(), corpo))
    return blocos


def _correr_varios(chave, blocos, timeout, rotulo="", interpretador="", filtro="", teto=0):
    """Corre cada bloco no seu processo: o que rebentar nao impede os seguintes, tudo numa chamada."""
    total = len(blocos)
    partes = []
    for ordem, (nome, corpo) in enumerate(blocos, 1):
        saida = _correr_trecho(chave, corpo, timeout, nome or rotulo, interpretador=interpretador,
                               filtro=filtro, teto=teto)
        partes.append(f"=== {ordem}/{total}: {nome or f'trecho {ordem}'} ===\n{saida}")
    return (f"{total} trechos, cada um no seu processo (o que rebentar nao impede os seguintes), "
            "nesta mesma chamada:\n\n" + "\n\n".join(partes))

_PADROES_DE_ESCRITA = (
    r"open\s*\([^)]*['\"][wax]\+?['\"]",
    r"\.write_text\s*\(",
    r"\.write_bytes\s*\(",
    r"writeFileSync\s*\(",
)


def _nota_de_escrita_direta(trecho):
    """Diz que o trecho grava no disco por codigo, e qual e o caminho nativo para isso."""
    for padrao in _PADROES_DE_ESCRITA:
        if re.search(padrao, trecho or ""):
            return ("\\nNOTA: este trecho escreve no disco por codigo. O que ele mudar entra no card no "
                    "fim do turno e fica na pilha de desfazer; para editar um ficheiro do PROJETO, a via "
                    "nativa (tool_substituir_texto) mostra o diff na hora e e a preferida.")
    return ""

@register(
    "tool_executar_python",
    "Roda um trecho de Python num processo novo (nada fica na pasta do projeto) e devolve stdout, stderr e o codigo de saida. Use para PROVAR comportamento (um assert sobre a funcao lida do disco); para ler, editar ou buscar ha ferramenta propria. O cabecalho traz correr() e processos(); passe 'filtro' quando so parte da saida importar. LEIA O MANUAL: tool_manual('tool_executar_python').",
    {
        "codigo": {"tipo": "STRING", "obrig": False, "desc": "Codigo Python a executar (varios imports e asserts sao bem-vindos). Pode ficar vazio quando usa 'trechos'."},
        "trechos": {"tipo": "STRING", "desc": "VARIOS trechos numa so chamada, cada um no seu processo - o que rebentar nao impede os seguintes. Cada trecho abre com uma linha '### nome' e o codigo vem por baixo (ex: '### leitura\\nprint(1)\\n### despacho\\nprint(2)'). Sem nenhuma linha '###' o texto todo corre como um trecho so. Use em vez de repetir esta ferramenta cinco vezes para cinco provas independentes.", "padrao": ""},
        "timeout": {"tipo": "INTEGER", "desc": "Segundos maximos (default 60, teto 300)", "padrao": 60},
        "rotulo": {"tipo": "STRING", "desc": "Nome curto do que este trecho faz, para o card do terminal (ex: 'Bluesky: criar a app password'). Sem ele o card mostra a primeira linha com conteudo - e como quase todos os trechos comecam por imports iguais, probes distintos ficam com o mesmo nome e parecem o mesmo a repetir-se.", "padrao": ""},
        "filtro": {"tipo": "STRING", "desc": "Um ou mais termos, um por linha: volta so as linhas do stdout/stderr que contem algum deles, com a contagem do que casou. Use quando a saida for grande e so uma parte interessar (so os erros, so os nomes de uma pasta, so o que sobrou).", "padrao": ""},
        "teto_saida": {"tipo": "INTEGER", "desc": "Teto em caracteres para a saida devolvida (0 = o padrao, que corta entre as duas pontas). Passe o numero que o aviso de corte indicar quando precisar de ver o texto inteiro - ex: um censo, uma listagem longa.", "padrao": 0},
        "interpretador": {"tipo": "STRING", "desc": "Caminho do python.exe a usar. Sem isto, o trecho corre no venv do PROJETO aberto quando ele tiver um (.venv/venv/env) e, na pasta do Axio, no interpretador que corre o Axio. Passe o caminho quando o projeto tiver mais do que um ambiente. O interpretador usado vem dito na resposta.", "padrao": ""},
    },
)
def tool_executar_python(codigo="", timeout=60, rotulo="", filtro="", teto_saida=0, interpretador="",
                         trechos=""):
    blocos = _dividir_trechos(trechos)
    if blocos:
        return _correr_varios("python", blocos, timeout, rotulo, interpretador=interpretador,
                              filtro=filtro, teto=teto_saida)
    trecho = (codigo or "").strip()
    if not trecho:
        return ("ERRO: 'codigo' vazio. Informe o trecho Python a executar - ou varios de uma vez em "
                "'trechos', com uma linha '### nome' a abrir cada um.")
    return _correr_trecho("python", trecho, timeout, rotulo, interpretador=interpretador,
                          filtro=filtro, teto=teto_saida)

@register(
    "tool_executar_js",
    "Corre um trecho de JavaScript (Node, ESM) num processo novo e devolve stdout, stderr e o codigo de saida; nada fica na pasta do projeto. Use para PROVAR comportamento em JS: assert sobre uma funcao lida do disco, stub de DOM/globais, o mesmo codigo antes e depois de uma mudanca. NAO serve para ler, editar ou buscar codigo - para isso ha ferramenta propria. O harness pronto (criarDomFalso, funcaoDoDisco, moduloDoDisco) e as armadilhas conhecidas estao em tool_manual('tool_executar_js').",
    {
        "codigo": {"tipo": "STRING", "obrig": False, "desc": "Codigo JavaScript (ESM) a executar (imports e asserts sao bem-vindos). Imports de modulos do projeto tem de ser por caminho ABSOLUTO: use pathToFileURL(path.join(process.cwd(), 'src/...')).href. Pode ficar vazio quando usa 'trechos'."},
        "trechos": {"tipo": "STRING", "desc": "VARIOS trechos numa so chamada, cada um no seu processo - o que rebentar nao impede os seguintes. Cada trecho abre com uma linha '### nome' e o codigo vem por baixo. Sem nenhuma linha '###' o texto todo corre como um trecho so.", "padrao": ""},
        "timeout": {"tipo": "INTEGER", "desc": "Segundos maximos (default 60, teto 300)", "padrao": 60},
        "rotulo": {"tipo": "STRING", "desc": "Nome curto do que este trecho faz, para o card do terminal (ex: 'Provar o arredondamento das abas'). Sem ele o card fica com a primeira linha do codigo, que quase sempre e um import - igual ao de todos os outros.", "padrao": ""},
        "filtro": {"tipo": "STRING", "desc": "Um ou mais termos, um por linha: volta so as linhas do stdout/stderr que contem algum deles, com a contagem do que casou. Use quando a saida for grande e so uma parte interessar.", "padrao": ""},
        "teto_saida": {"tipo": "INTEGER", "desc": "Teto em caracteres para a saida devolvida (0 = o padrao, que corta entre as duas pontas). Passe o numero que o aviso de corte indicar quando precisar de ver o texto inteiro.", "padrao": 0},
    },
)
def tool_executar_js(codigo="", timeout=60, rotulo="", filtro="", teto_saida=0, trechos=""):
    blocos = _dividir_trechos(trechos)
    if blocos:
        return _correr_varios("javascript", blocos, timeout, rotulo,
                              filtro=filtro, teto=teto_saida)
    trecho = (codigo or "").strip()
    if not trecho:
        return ("ERRO: 'codigo' vazio. Informe o trecho JavaScript a executar - ou varios de uma vez "
                "em 'trechos', com uma linha '### nome' a abrir cada um.")
    return _correr_trecho("javascript", trecho, timeout, rotulo, filtro=filtro, teto=teto_saida)

@register(
    "tool_executar_php",
    "Corre um trecho de PHP num processo novo e devolve stdout, stderr e o codigo de saida; cwd = raiz do projeto. Sem 'interpretador' procura o php.exe instalado. LEIA O MANUAL: tool_manual('tool_executar_php').",
    {
        "codigo": {"tipo": "STRING", "obrig": False, "desc": "Codigo PHP a executar (a tag <?php e opcional). Pode ficar vazio quando usa 'trechos'."},
        "trechos": {"tipo": "STRING", "desc": "VARIOS trechos numa so chamada, cada um no seu processo - o que rebentar nao impede os seguintes. Cada trecho abre com uma linha '### nome' e o codigo vem por baixo. Sem nenhuma linha '###' o texto todo corre como um trecho so.", "padrao": ""},
        "timeout": {"tipo": "INTEGER", "desc": "Segundos maximos (default 60, teto 300)", "padrao": 60},
        "rotulo": {"tipo": "STRING", "desc": "Nome curto do que este trecho faz, para o card do terminal", "padrao": ""},
        "interpretador": {"tipo": "STRING", "desc": "Caminho do php.exe. Sem isto, procura no PHP_EXE, no PATH e nos locais habituais de instalacao.", "padrao": ""},
        "filtro": {"tipo": "STRING", "desc": "Um ou mais termos, um por linha: volta so as linhas do stdout/stderr que contem algum deles, com a contagem do que casou. Use quando a saida for grande e so uma parte interessar.", "padrao": ""},
        "teto_saida": {"tipo": "INTEGER", "desc": "Teto em caracteres para a saida devolvida (0 = o padrao, que corta entre as duas pontas). Passe o numero que o aviso de corte indicar quando precisar de ver o texto inteiro.", "padrao": 0},
    },
)
def tool_executar_php(codigo="", timeout=60, rotulo="", interpretador="", filtro="", teto_saida=0,
                      trechos=""):
    blocos = _dividir_trechos(trechos)
    if blocos:
        return _correr_varios("php", blocos, timeout, rotulo, interpretador,
                              filtro=filtro, teto=teto_saida)
    trecho = (codigo or "").strip()
    if not trecho:
        return ("ERRO: 'codigo' vazio. Informe o trecho PHP a executar - ou varios de uma vez em "
                "'trechos', com uma linha '### nome' a abrir cada um.")
    return _correr_trecho("php", trecho, timeout, rotulo, interpretador, filtro=filtro, teto=teto_saida)
