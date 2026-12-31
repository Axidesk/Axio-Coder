import os
import json
import re
import time

from src.backend.config import APP_ROOT, caminho_data
from src.backend.services.persistencia import gravar_json_atomico
from src.backend.state import estado, projetos_ja_abertos

def _area_corrente(chave_area=None):
    if chave_area:
        return str(chave_area).strip()
    try:
        from src.backend.state import chave_do_workspace
        return chave_do_workspace() or "principal"
    except Exception:
        return "principal"


def _glossary_path(chave_area=None):
    chave = _area_corrente(chave_area)
    if chave == "principal":
        return caminho_data("glossary.json")
    return caminho_data("glossarios", chave + ".json")


def caminho_do_glossario(chave_area=None):
    return _glossary_path(chave_area)


ORDEM_DAS_CATEGORIAS = (
    "EDITOR", "PAINEL", "ESTILO", "TELA", "VISUALIZADOR", "FERRAMENTAS",
    "SERVICOS", "MEMORIA", "IA", "ROTAS", "GEOMETRIA", "BACKEND", "JANELA",
    "GERADOS", "DADOS", "OUTROS",
)

_CATEGORIAS_POR_PREFIXO = (
    ("src/frontend/js/editor/", "EDITOR"),
    ("src/frontend/js/chat/", "PAINEL"),
    ("src/frontend/js/viewer/", "VISUALIZADOR"),
    ("src/frontend/css/", "ESTILO"),
    ("src/frontend/", "TELA"),
    ("src/backend/tools/", "FERRAMENTAS"),
    ("src/backend/services/", "SERVICOS"),
    ("src/backend/memory/", "MEMORIA"),
    ("src/backend/ai/", "IA"),
    ("src/backend/routes/", "ROTAS"),
    ("src/backend/geometry/", "GEOMETRIA"),
    ("src/backend/", "BACKEND"),
    ("src/preview-cdp.js", "JANELA"),
    ("src/main.js", "JANELA"),
    ("src/overlay.js", "JANELA"),
    ("gerados/", "GERADOS"),
    ("data/", "DADOS"),
)


def categoria_do_termo(entrada):
    """Area do termo: o campo 'categoria' quando existe, senao o prefixo do arquivo."""
    categoria = str((entrada or {}).get("categoria") or "").strip().upper()
    if categoria:
        return categoria
    local = (entrada or {}).get("localizacao")
    arquivo = str(local.get("arquivo") or "").replace("\\", "/") if isinstance(local, dict) else ""
    for prefixo, nome in _CATEGORIAS_POR_PREFIXO:
        if arquivo.startswith(prefixo):
            return nome
    return "OUTROS"


def areas_do_glossario(termos):
    """Agrupa os termos pela area, na ordem fixa de ORDEM_DAS_CATEGORIAS."""
    grupos = {}
    for entrada in termos or []:
        grupos.setdefault(categoria_do_termo(entrada), []).append(entrada)
    ordem = [c for c in ORDEM_DAS_CATEGORIAS if c in grupos]
    ordem += sorted(c for c in grupos if c not in ORDEM_DAS_CATEGORIAS)
    return [(c, grupos[c]) for c in ordem]


def load_glossary(chave_area=None):
    caminho = _glossary_path(chave_area)
    if not os.path.exists(caminho):
        return {"termos": []}
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            dados = json.load(f)
        if not isinstance(dados, dict) or "termos" not in dados:
            return {"termos": []}
        return dados
    except Exception:
        return {"termos": []}

def save_glossary(dados, chave_area=None):
    """Grava o glossario de forma ATOMICA.

    A auto-curacao escreve este ficheiro em segundo plano enquanto o Flask o le
    a cada rodada; sem a troca atomica um load_glossary podia apanhar o ficheiro
    a meio e devolver o glossario vazio naquela rodada. A escrita em si vive em
    gravar_json_atomico, partilhada com o log de sessao e o radar de atrito.
    """
    caminho = _glossary_path(chave_area)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    return gravar_json_atomico(caminho, dados)

def normalizar(texto):
    if texto is None:
        return ""
    return str(texto).strip().lower()

def normalizar_lista(aliases):
    if aliases is None:
        return []
    if isinstance(aliases, str):
        raw = [a for a in aliases.replace("\r", "\n").replace("\n", ",").split(",") if a.strip()]
    elif isinstance(aliases, (list, tuple)):
        raw = [str(a) for a in aliases]
    else:
        return []
    vistos = []
    for a in raw:
        a = a.strip()
        if a and a.lower() not in vistos:
            vistos.append(a.lower())
    return vistos

def identificador_concreto(identificador):
    if not identificador or not str(identificador).strip():
        return False
    ident = str(identificador).strip()
    vagos = ("coisa", "jeito", "aquilo", "isso", "algum", "algo", "elemento", "item", "botao", "janela")
    if ident.lower() in vagos:
        return False
    return True

_caminho_em_cache = {}
_CAMINHO_CACHE_MAX = 800
_CAMINHO_TTL = 60.0


def _marca_dos_projetos():
    try:
        return os.stat(os.path.join(APP_ROOT, "data", "projetos_abertos.json")).st_mtime_ns
    except OSError:
        return 0


def _resolver_caminho(arquivo):
    for base in (estado.get("pasta_raiz") or "", APP_ROOT):
        if not base:
            continue
        caminho = os.path.join(base, arquivo)
        if os.path.exists(caminho):
            return caminho
    for pasta in _pastas_de_outros_projetos():
        if os.path.normcase(os.path.abspath(pasta)) == os.path.normcase(os.path.abspath(APP_ROOT)):
            continue
        caminho = os.path.join(pasta, arquivo)
        if os.path.exists(caminho):
            return caminho
    return ""


def caminho_do_arquivo(arquivo):
    """Caminho absoluto de um arquivo citado pelo glossario.

    Mede primeiro contra a pasta do projeto aberto (termos do projeto do usuario)
    e, se ai nao existir, contra a raiz do Axio: o glossario e GLOBAL
    (data/glossary.json) e a maioria dos alvos sao ficheiros do proprio Axio. Sem
    a segunda base, abrir qualquer outro projeto fazia `verificar_glossario`
    marcar as ~46 entradas como "ausente" e encher o bloco de pendencias de ruido
    em todas as rodadas, apagando a linha conferida de cada termo.

    O resultado fica em cache por _CAMINHO_TTL segundos: a curadoria pergunta a
    mesma duzia de ficheiros centenas de vezes na mesma passagem, e cada resposta
    custa um `os.path.exists` por base. Medido a 2026-12-01: 7.920 stats, 12,3s.
    """
    if not arquivo:
        return ""
    if os.path.isabs(arquivo):
        return arquivo
    chave = (arquivo, estado.get("pasta_raiz") or "")
    guardado = _caminho_em_cache.get(chave)
    agora = time.time()
    if guardado is not None and agora - guardado[0] < _CAMINHO_TTL:
        return guardado[1]
    resultado = _resolver_caminho(arquivo)
    if len(_caminho_em_cache) >= _CAMINHO_CACHE_MAX:
        _caminho_em_cache.clear()
    _caminho_em_cache[chave] = (agora, resultado)
    return resultado


_bases_extra = {"marca": None, "pastas": []}


def _pastas_de_outros_projetos():
    """As pastas de projeto registadas, lidas uma vez por mudanca do registo.

    O glossario e GLOBAL (data/glossary.json) e tem termos dos varios projetos do
    utilizador: um alvo do Tibia74 marcado como ausente enquanto o Axio esta aberto
    enchia o bloco de pendencias de ruido em todas as rodadas.
    """
    marca = _marca_dos_projetos()
    if _bases_extra["marca"] != marca:
        _bases_extra["pastas"] = projetos_ja_abertos()
        _bases_extra["marca"] = marca
    return _bases_extra["pastas"]

def _alvo_do_identificador(identificador):
    """Reduz um identificador composto ao token que realmente existe no codigo.

    No glossario, alguns identificadores sao descritivos e nao um nome puro:
    'doPurgeTrash / setLimpezaLixeira', 'corDeFundoTerminal (theme.cursor)',
    '#term-log .xterm-scrollable-element > .slider'. Procurar a string inteira
    nunca casaria nada; aqui fica so o primeiro token utilizavel.
    """
    texto = (identificador or "").strip()
    for corte in (" > ", " / ", " (", "[", "{"):
        texto = texto.split(corte)[0].strip()
    if texto.startswith(("#", ".")) and " " in texto:
        texto = texto.split(" ")[0].strip()
    return texto

def _variantes_do_identificador(identificador):
    """Do identificador mais especifico para o mais generico.

    Um seletor composto ('#term-log .xterm > .scrollbar > .slider') tem de ser
    procurado primeiro INTEIRO: reduzido logo ao primeiro token, a linha medida e
    a do ancestral (a primeira linha onde '#term-log' aparece) e o glossario
    passa a apontar para o sitio errado sem que ninguem note. Um identificador com
    partes ('A / B') mede tambem a segunda, mas SO depois do alvo: a primeira parte
    e quem manda na linha, e inverter esta ordem muda a linha de tudo o que ja esta
    gravado.
    """
    texto = " ".join((identificador or "").split())
    variantes = [texto] if texto else []
    while variantes and " > " in variantes[-1]:
        variantes.append(variantes[-1].rsplit(" > ", 1)[0].strip())
    alvo = _alvo_do_identificador(identificador)
    if alvo and alvo not in variantes:
        variantes.append(alvo)
    for parte in texto.split(" / ")[1:]:
        parte = parte.strip()
        if parte and parte not in variantes:
            variantes.append(parte)
    return variantes

def _padroes_do_identificador(ident):
    """Padroes que DEFINEM o identificador, nao os que apenas o mencionam.

    A distincao e o que decide entre "a casa do simbolo" e "um sitio onde ele
    aparece": `id="term-log"` cria o elemento, `#term-log` num CSS so o estiliza.
    """
    if ident.startswith("#"):
        return (f'id="{ident[1:]}"', f"id='{ident[1:]}'", ident)
    if ident.startswith("."):
        return (ident[1:],)
    return (f"def {ident}(", f"function {ident}(", f"class {ident}",
            f"{ident} = function", f"{ident}: function", f"{ident} = (",
            f"{ident} =", f"{ident}:")


_regex_em_cache = {}
_REGEX_CACHE_MAX = 2000


def _regex_do_identificador(ident):
    """Padroes de definicao do identificador, compilados uma vez.

    A versao anterior testava cada padrao contra cada linha em Python puro:
    medido a 2026-12-01, 95 milhoes de comparacoes por rodada so no medidor do
    glossario. Compilado, o mesmo trabalho corre no motor de regex em C.
    """
    if ident in _regex_em_cache:
        return _regex_em_cache[ident]
    padroes = _padroes_do_identificador(ident)
    regex = re.compile("|".join(re.escape(p) for p in padroes)) if padroes else None
    if len(_regex_em_cache) >= _REGEX_CACHE_MAX:
        _regex_em_cache.clear()
    _regex_em_cache[ident] = regex
    return regex


def _linha_da_variante(linhas, ident):
    """Numero da primeira linha que casa com um identificador simples."""
    numero = _linha_de_definicao(linhas, ident)
    if numero:
        return numero
    if ident.startswith(("#", ".")):
        return None
    texto = linhas if isinstance(linhas, str) else "".join(linhas)
    posicao = texto.find(ident)
    if posicao < 0:
        return None
    return texto.count("\n", 0, posicao) + 1


def _linha_de_definicao(linhas, ident):
    """Linha onde o identificador e DEFINIDO; sem a queda para a simples mencao."""
    regex = _regex_do_identificador(ident)
    if regex is None:
        return None
    texto = linhas if isinstance(linhas, str) else "".join(linhas)
    achado = regex.search(texto)
    if not achado:
        return None
    return texto.count("\n", 0, achado.start()) + 1

_linhas_em_cache = {}
_LINHAS_CACHE_MAX = 300


def _linhas_do_arquivo(caminho):
    """Linhas do ficheiro, reaproveitadas enquanto a assinatura nao mudar.

    A curadoria da memoria chama o medidor dezenas de vezes para o MESMO
    ficheiro (uma nota que cita 20 simbolos do mesmo modulo le e varre o modulo
    20 vezes). Medido a 2026-12-01: 35.395 varreduras por rodada, 16s de CPU
    para responder a algo que cabe numa leitura. A assinatura e (mtime, tamanho),
    por isso um ficheiro editado volta a ser lido.
    """
    try:
        st = os.stat(caminho)
    except OSError:
        return None
    assinatura = (st.st_mtime_ns, st.st_size)
    guardado = _linhas_em_cache.get(caminho)
    if guardado is not None and guardado[0] == assinatura:
        return guardado
    try:
        with open(caminho, "r", encoding="utf-8", errors="replace") as f:
            linhas = f.readlines()
    except OSError:
        return None
    if len(_linhas_em_cache) >= _LINHAS_CACHE_MAX:
        _linhas_em_cache.clear()
    _linhas_em_cache[caminho] = (assinatura, linhas)
    return assinatura, linhas


_resultado_em_cache = {}
_RESULTADO_CACHE_MAX = 4000


_texto_em_cache = {}


def _texto_do_arquivo(caminho):
    """Texto inteiro do ficheiro, junto uma vez e reaproveitado pela assinatura."""
    obtido = _linhas_do_arquivo(caminho)
    if obtido is None:
        return None
    assinatura, linhas = obtido
    guardado = _texto_em_cache.get(caminho)
    if guardado is not None and guardado[0] == assinatura:
        return guardado[1]
    texto = "".join(linhas)
    if len(_texto_em_cache) >= _LINHAS_CACHE_MAX:
        _texto_em_cache.clear()
    _texto_em_cache[caminho] = (assinatura, texto)
    return texto


def achar_linha_identificador(arquivo, identificador):
    """Mede no ficheiro a linha onde o identificador vive; None se nao achar.

    E o que impede o glossario de apodrecer: sem esta medicao, o campo 'linha'
    e so um numero escrito de memoria que fica errado em silencio quando o
    arquivo e reescrito (foi o que aconteceu ao index.html, que passou de ~1300
    para ~600 linhas e deixou ~20 entradas a apontar para o vazio).
    """
    caminho = caminho_do_arquivo(arquivo)
    if not caminho or not os.path.isfile(caminho):
        return None
    obtido = _linhas_do_arquivo(caminho)
    if obtido is None:
        return None
    assinatura, linhas = obtido
    chave = (caminho, assinatura, identificador)
    if chave in _resultado_em_cache:
        return _resultado_em_cache[chave]
    numero = None
    for variante in _variantes_do_identificador(identificador):
        numero = _linha_da_variante(linhas, variante)
        if numero:
            break
    if len(_resultado_em_cache) >= _RESULTADO_CACHE_MAX:
        _resultado_em_cache.clear()
    _resultado_em_cache[chave] = numero
    return numero


EXTENSOES_DE_ALVO = (".py", ".js", ".mjs", ".cjs", ".html", ".css")
PASTAS_IGNORADAS_ALVO = {
    ".venv", "venv", "__pycache__", ".git", "node_modules", "build", "dist",
    ".vs", "site-packages", ".trash", "gerados",
}
LIMITE_FICHEIROS_ALVO = 1500
LIMITE_BYTES_ALVO = 512 * 1024
MAX_CANDIDATOS_ALVO = 6


def _caminhos_para_alvo():
    """(arquivo relativo, caminho absoluto) dos ficheiros onde um alvo pode viver.

    Duas bases, pela mesma razao de `caminho_do_arquivo`: o glossario e global
    (data/glossary.json) e a maioria dos alvos sao ficheiros do proprio Axio, que
    nao estao dentro da pasta de outro projeto.
    """
    bases = []
    for base in (estado.get("pasta_raiz") or "", APP_ROOT):
        if base and os.path.isdir(base) and base not in bases:
            bases.append(base)
    saida = []
    vistos = set()
    for base in bases:
        for raiz, pastas, ficheiros in os.walk(base):
            pastas[:] = [p for p in pastas if p not in PASTAS_IGNORADAS_ALVO and not p.startswith(".")]
            for nome in ficheiros:
                if not nome.endswith(EXTENSOES_DE_ALVO):
                    continue
                caminho = os.path.join(raiz, nome)
                try:
                    if os.path.getsize(caminho) > LIMITE_BYTES_ALVO:
                        continue
                except OSError:
                    continue
                real = os.path.realpath(caminho)
                if real in vistos:
                    continue
                vistos.add(real)
                saida.append((os.path.relpath(caminho, base).replace(os.sep, "/"), caminho))
                if len(saida) >= LIMITE_FICHEIROS_ALVO:
                    return saida
    return saida


def localizar_alvos(identificadores, fontes=None):
    """{identificador: [(arquivo, linha), ...]} onde cada um esta DEFINIDO.

    Uma varredura para todos: o custo esta em ler os ficheiros, nao em comparar
    linhas, por isso procurar dez identificadores numa passada custa o mesmo que
    procurar um. Devolve ate MAX_CANDIDATOS_ALVO por identificador - quem chama
    decide se o alvo e unico (e entao o movimento e facto medido) ou ambiguo (e
    entao e uma proposta).
    """
    variantes = {}
    for ident in identificadores or []:
        bruto = (ident or "").strip()
        if bruto and bruto not in variantes:
            variantes[bruto] = _variantes_do_identificador(bruto)
    if not variantes:
        return {}
    if fontes is None:
        fontes = _caminhos_para_alvo()
    achados = {ident: [] for ident in variantes}
    pendentes = set(variantes)
    for relativo, caminho in fontes:
        if not pendentes:
            break
        texto = _texto_do_arquivo(caminho)
        if texto is None:
            continue
        for ident in list(pendentes):
            if len(achados[ident]) >= MAX_CANDIDATOS_ALVO:
                pendentes.discard(ident)
                continue
            for variante in variantes[ident]:
                numero = _linha_de_definicao(texto, variante)
                if numero:
                    achados[ident].append((relativo, numero))
                    break
    return {ident: locais for ident, locais in achados.items() if locais}

