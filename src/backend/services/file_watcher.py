import os
import threading
import time

from src.backend.config import DATA_DIR
from src.backend.state import estado, notificar_mudanca_arquivos

try:
    from watchfiles import Change, watch
except ImportError:
    Change = None
    watch = None

EXTENSOES_TEXTO = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".css", ".json", ".md",
    ".yaml", ".yml", ".toml", ".ini", ".cfg", ".txt", ".sh", ".bat", ".ps1",
    ".cpp", ".h", ".hpp", ".cc", ".c", ".java", ".go", ".rs", ".rb", ".php",
    ".sql", ".xml", ".csv", ".vue", ".svelte", ".env", ".gitignore",
}

ARQUIVOS_SEM_EXT = {
    "Dockerfile", "Makefile", "LICENSE", "README",
    ".env", ".gitignore", ".dockerignore", ".editorconfig",
}

PASTAS_IGNORADAS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", ".axio",
    "dist", "build", ".idea", ".vscode", ".next", ".nuxt", "target",
    ".ruff_cache", ".ai_memory", "Release", "Debug", "x64", "x86", "obj",
    "ipch", "CMakeFiles", "out",
}

SUFIXOS_DE_PROJETO = (".sln", ".vcxproj", ".props", ".pro")
NOMES_DE_PROJETO = ("CMakeLists.txt",)

ARQUIVOS_IGNORADOS = {"busca.txt", "busca_anterior.txt"}

# Ficheiros que o PROPRIO Axio escreve na raiz do projeto aberto. Nao sao trabalho
# do utilizador e nao podem anunciar-se como "o projeto mudou" (ver _e_do_axio).
# O `_rastreio_cursores.jsonl` e o diario de posicoes que o overlay.js escreve a
# cada movimento do cursor de CADA agente: MEDIDO neste projeto com 3 subagentes
# a ler (nenhuma escrita do utilizador), 12 gravacoes em 20 s so deste ficheiro.
FICHEIROS_DO_AXIO = {"_rastreio_cursores.jsonl"}
PREFIXOS_DO_AXIO = ("_rastreio_",)

_PASTA_DE_DADOS_DO_AXIO = os.path.abspath(DATA_DIR)

TAMANHO_MAX = 2 * 1024 * 1024
LIMITE_PRE_CACHE = 2000

INTERVALO_MINIMO_DE_AVISO = 0.7     # segundos entre dois avisos 'files_changed'

_cache = {}
_vistos = {}
_pastas_de_projeto = {}
_lock = threading.Lock()

# Cada vigia que corre AGORA: [(fio, evento-de-paragem)]. A paragem viaja como
# ARGUMENTO e nao por uma variavel global: era essa leitura tardia do global que
# deixava vigias imortais (ver parar_watcher).
_fios = []
_fios_lock = threading.Lock()

# Portao de ritmo das notificacoes (ver _avisar_mudanca).
_aviso_lock = threading.Lock()
_ultimo_aviso = 0.0
_aviso_pendente = None


def _rel(caminho):
    raiz = estado.get("pasta_raiz", "")
    if not raiz:
        return caminho.replace("\\", "/")
    try:
        return os.path.relpath(caminho, raiz).replace("\\", "/")
    except ValueError:
        return caminho.replace("\\", "/")

def e_pasta_de_outro_projeto(caminho):
    """Pasta que traz o proprio projeto (solucao, cmake, git) e um projeto a parte.

    O Axio nao a vigia nem a guarda no snapshot, tal como o .gitignore dele ja nao a
    versiona. Sem esta poda o boost de um projeto vizinho dentro de docs/ entrava na
    arvore: medido, 18754 ficheiros e 205 MB lidos a cada gravacao (67s a frio).
    """
    try:
        nomes = os.listdir(caminho)
    except OSError:
        return False
    if ".git" in nomes:
        return True
    return any(n in NOMES_DE_PROJETO or n.endswith(SUFIXOS_DE_PROJETO) for n in nomes)

def _em_pasta_de_outro_projeto(caminho):
    """Sobe a arvore a partir do ficheiro e diz se algum nivel e um projeto a parte."""
    raiz = os.path.abspath(estado.get("pasta_raiz", "") or "")
    pasta = os.path.dirname(os.path.abspath(caminho))
    while pasta and pasta != raiz and os.path.dirname(pasta) != pasta:
        marca = _pastas_de_projeto.get(pasta)
        if marca is None:
            marca = e_pasta_de_outro_projeto(pasta)
            _pastas_de_projeto[pasta] = marca
        if marca:
            return True
        pasta = os.path.dirname(pasta)
    return False

def _e_do_axio(caminho):
    """O ficheiro e bookkeeping do proprio Axio, dentro de um projeto aberto?

    O vigia olha a pasta do projeto; quando o projeto ABERTO e o proprio Axio (o
    caso de quem o desenvolve com ele), a pasta de dados da aplicacao fica lá
    dentro e cada gravacao interna - sessao, historico do chat, notas, temporarios -
    chegava a interface como se o utilizador tivesse mexido no projeto. Cada aviso
    desses custa, do lado da janela, um /api/explorer + um /api/env_info + a
    reconciliacao das abas + a recarga da aba aberta + um redesenno da arvore, e o
    numero de avisos cresce com o numero de agentes a correr. MEDIDO com 3
    subagentes a fazer SO leitura: 22 eventos de ficheiro em 20 s (1,1/s), todos
    deles do `_rastreio_cursores.jsonl` (12) e de `data/` (10) - zero do trabalho
    pedido. E esta a fila de trabalho que a interface paga sem nada ter mudado.
    """
    try:
        alvo = os.path.abspath(caminho)
    except (TypeError, ValueError):
        return False
    raiz = os.path.abspath(estado.get("pasta_raiz", "") or "")
    if raiz:
        try:
            # Se o utilizador abriu como projeto a propria pasta de dados do Axio de
            # dentro dela, a regra nao se aplica: ai esses ficheiros SAO o projeto.
            # (A comparacao e ao contrario de propósito: a pasta de dados estar
            # dentro do projeto e o caso NORMAL e nao desliga nada.)
            if os.path.commonpath([raiz, _PASTA_DE_DADOS_DO_AXIO]) == _PASTA_DE_DADOS_DO_AXIO:
                return False
        except ValueError:
            pass
    try:
        if os.path.commonpath([alvo, _PASTA_DE_DADOS_DO_AXIO]) == _PASTA_DE_DADOS_DO_AXIO:
            return True
    except ValueError:
        pass
    nome = os.path.basename(alvo)
    return nome in FICHEIROS_DO_AXIO or nome.startswith(PREFIXOS_DO_AXIO)


def _deve_avisar(caminho):
    """Portao de CAMINHO: decide o que a interface tem de ver, seja texto ou binario.

    E separado do portao de conteudo de proposito: um PNG largado na pasta nao
    tem diff de texto nenhum, mas tem de aparecer na arvore.
    """
    nome = os.path.basename(caminho)
    if nome in ARQUIVOS_IGNORADOS:
        return False
    if _e_do_axio(caminho):
        return False
    if nome.endswith(("~", ".swp", ".tmp", ".bak", ".orig")):
        return False
    partes = _rel(caminho).replace("\\", "/").split("/")
    if any(p in PASTAS_IGNORADAS for p in partes):
        return False
    return not _em_pasta_de_outro_projeto(caminho)

def _tem_conteudo_texto(caminho):
    nome = os.path.basename(caminho)
    if nome in ARQUIVOS_SEM_EXT:
        return True
    return os.path.splitext(caminho)[1].lower() in EXTENSOES_TEXTO

def _marca_do_disco(caminho):
    try:
        st = os.stat(caminho)
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size)

def notificar_gravacao(caminho, conteudo):
    """Sincroniza o cache do watcher após gravações feitas pelo backend/editor.

    Mantém o \"antes\" do watcher sempre alinhado ao último conteúdo conhecido,
    para que edições externas (VS Code etc.) sejam detectadas com a linha correta
    e edições internas não gerem falso positivo.
    """
    with _lock:
        if conteudo is None:
            _cache.pop(caminho, None)
        else:
            _cache[caminho] = conteudo

def _ler(caminho):
    try:
        st = os.stat(caminho)
    except OSError:
        return None
    if st.st_size > TAMANHO_MAX:
        return None
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None

def _preencher_cache(raiz):
    contador = 0
    with _lock:
        _cache.clear()
    for root, dirs, files in os.walk(raiz):
        dirs[:] = [d for d in dirs if d not in PASTAS_IGNORADAS
                   and not e_pasta_de_outro_projeto(os.path.join(root, d))]
        for nome in files:
            if contador >= LIMITE_PRE_CACHE:
                return
            caminho = os.path.join(root, nome)
            if not _deve_avisar(caminho) or not _tem_conteudo_texto(caminho):
                continue
            conteudo = _ler(caminho)
            if conteudo is not None:
                with _lock:
                    _cache[caminho] = conteudo
                contador += 1

def _processar(changes):
    from src.backend.services.file_service import registrar_edicao_para_contexto

    avisar = False
    for change, caminho in changes:
        if not _deve_avisar(caminho):
            continue
        if change == Change.deleted:
            with _lock:
                antes = _cache.pop(caminho, None)
                _vistos.pop(caminho, None)
            if antes is not None:
                registrar_edicao_para_contexto(caminho, antes, None)
            avisar = True
            continue
        if _tem_conteudo_texto(caminho):
            atual = _ler(caminho)
            if atual is not None:
                with _lock:
                    antes = _cache.get(caminho)
                    _cache[caminho] = atual
                if antes != atual:
                    registrar_edicao_para_contexto(caminho, antes, atual)
                    avisar = True
                continue
        marca = _marca_do_disco(caminho)
        if marca is None:
            continue
        with _lock:
            anterior = _vistos.get(caminho)
            _vistos[caminho] = marca
        if anterior != marca:
            avisar = True
    if avisar:
        _avisar_mudanca()

def _emitir_aviso():
    try:
        notificar_mudanca_arquivos()
    except Exception:
        pass

def _disparar_aviso_pendente():
    """O ultimo aviso da rajada: sem ele, a ultima gravacao ficava por anunciar."""
    global _aviso_pendente, _ultimo_aviso
    with _aviso_lock:
        _aviso_pendente = None
        _ultimo_aviso = time.monotonic()
    _emitir_aviso()

def _avisar_mudanca():
    """Um 'files_changed' por RAJADA, nunca um por lote nem um por vigia.

    O aviso faz o renderer correr, por cada evento, um /api/env_info + um
    /api/explorer + a reconciliacao das abas + a recarga da aba aberta e um
    redesenno da arvore. Medido com 3+ subagentes a escrever: 4,5 avisos por
    segundo (o dobro do que um vigia so consegue, porque havia vigias a mais) e a
    interface a demorar segundos a abrir uma pasta. Com o portao de ritmo fica um
    aviso por rajada, e o ultimo nunca se perde: e agendado, nao descartado.
    """
    global _aviso_pendente, _ultimo_aviso
    with _aviso_lock:
        agora = time.monotonic()
        falta = INTERVALO_MINIMO_DE_AVISO - (agora - _ultimo_aviso)
        if falta <= 0:
            _ultimo_aviso = agora
            imediato = True
        else:
            imediato = False
            if _aviso_pendente is None:
                _aviso_pendente = threading.Timer(falta, _disparar_aviso_pendente)
                _aviso_pendente.daemon = True
                _aviso_pendente.start()
    if imediato:
        _emitir_aviso()

def _loop(raiz, parar):
    """O corpo do vigia. 'parar' chega por argumento - nunca lido de um global."""
    try:
        for changes in watch(
            raiz,
            watch_filter=None,
            debounce=800,
            step=50,
            stop_event=parar,
            recursive=True,
            raise_interrupt=False,
        ):
            if parar.is_set():
                break
            try:
                _processar(changes)
            except Exception:
                pass
    except Exception:
        pass

def iniciar_watcher():
    if watch is None:
        return
    parar_watcher()
    raiz = estado.get("pasta_raiz", "")
    if not raiz or not os.path.isdir(raiz):
        return
    _preencher_cache(raiz)
    parar = threading.Event()
    fio = threading.Thread(target=_loop, args=(raiz, parar), daemon=True,
                           name="vigia-de-ficheiros")
    with _fios_lock:
        # Um vigia que morreu sozinho nao precisa de ser parado nem contado.
        _fios[:] = [(t, e) for (t, e) in _fios if t.is_alive()]
        _fios.append((fio, parar))
    fio.start()

def parar_watcher():
    """Para TODOS os vigias lancados, um por um, pelo evento de cada um.

    Antes o evento de paragem vivia num global que o fio lia ja dentro do
    `watch(...)`: bastava uma troca de projeto/area entre o `start()` e essa
    leitura para o fio arrancar com `stop_event=None` e ficar imortal - um vigia
    que ninguem consegue parar, a varrer a arvore e a anunciar mudancas para
    sempre. MEDIDO com 4 areas abertas: 4 fios `_loop (file_watcher.py:197)` vivos
    no py-spy dump de um processo onde so devia haver um.
    """
    with _fios_lock:
        pendentes = list(_fios)
        _fios.clear()
    for _fio, parar in pendentes:
        parar.set()
    for fio, _parar in pendentes:
        if fio.is_alive():
            fio.join(timeout=2)
