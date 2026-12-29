import json
import os
import re
import shutil
import subprocess
import ctypes
import sys
import threading
import time
import unicodedata
from importlib import metadata

from src.backend.state import estado, MAX_UNDO, caminho_estado_projeto, MSG_SEM_PASTA
from src.backend.config import APP_ROOT
from src.backend.services.busca_texto import EXTS_BINARIAS, PASTAS_IGNORADAS
from src.backend.services.file_watcher import notificar_gravacao

def dirs_leitura_extra():
    dirs = []
    raiz_app = APP_ROOT
    if raiz_app not in dirs:
        dirs.append(raiz_app)
    raw = os.getenv("DIRS_LEITURA_PERMITIDOS", "")
    if raw:
        for parte in re.split(r"[;,\n]", raw):
            parte = parte.strip().strip('"').strip("'")
            if parte:
                dirs.append(os.path.abspath(os.path.expanduser(parte)))
    raiz = estado.get("pasta_raiz")
    if raiz:
        candidatos = [
            os.path.join(raiz, "..", ".venv"),
            os.path.join(raiz, "..", "venv"),
            os.path.join(raiz, ".venv"),
            os.path.join(raiz, "venv"),
        ]
        for c in candidatos:
            c = os.path.abspath(c)
            if os.path.isdir(c) and c not in dirs:
                dirs.append(c)
    return dirs

def venv_projeto():
    raiz = estado.get("pasta_raiz")
    if not raiz:
        return None
    try:
        entradas = sorted(os.listdir(raiz))
    except OSError:
        entradas = []
    preferidos = [n for n in (".venv", "venv") if n in entradas]
    restante = [n for n in entradas if n not in preferidos]
    for nome in preferidos + restante:
        cand = os.path.join(raiz, nome)
        if not os.path.isdir(cand):
            continue
        if os.name == "nt":
            py = os.path.join(cand, "Scripts", "python.exe")
            scripts = os.path.join(cand, "Scripts")
        else:
            py = os.path.join(cand, "bin", "python")
            scripts = os.path.join(cand, "bin")
        if os.path.isfile(py):
            return {"dir": cand, "python": py, "scripts": scripts, "nome": nome}
    try:
        app_dir = APP_ROOT
        raiz_abs = os.path.abspath(raiz)
        if raiz_abs == app_dir or raiz_abs.startswith(app_dir + os.sep):
            if getattr(sys, "base_prefix", None) and sys.prefix != sys.base_prefix:
                if os.name == "nt":
                    scripts = os.path.join(sys.prefix, "Scripts")
                else:
                    scripts = os.path.join(sys.prefix, "bin")
                nome = os.path.basename(os.path.abspath(sys.prefix)) or ".venv"
                return {"dir": sys.prefix, "python": sys.executable, "scripts": scripts, "nome": nome}
    except Exception:
        pass
    return None

def _caminho_proibido(alvo):
    try:
        norm = os.path.normpath(alvo)
    except Exception:
        return False
    partes = [p for p in norm.replace("\\", "/").split("/") if p]
    return any(p == ".trash" for p in partes)

def caminho_contido(alvo, base):
    """Diz se `alvo` esta dentro de `base` (ou e igual a ela).

    normcase iguala 'D:\\Proj' e 'd:/proj' no Windows; drives diferentes fazem
    commonpath levantar ValueError, tratado como 'fora'.
    """
    try:
        a = os.path.normcase(os.path.abspath(alvo))
        b = os.path.normcase(os.path.abspath(base))
        return os.path.commonpath([a, b]) == b
    except ValueError:
        return False

def _pastas_do_axio_editaveis():
    return (os.path.join(APP_ROOT, "data", "skills"),)


def _ficheiros_do_axio_editaveis():
    return (os.path.join(APP_ROOT, "data", "mcp.json"),)


def _validar_contencao(alvo, raiz_abs, permitir_extra, permitir_escrita):
    """Politica de contencao: dentro da raiz passa; fora depende do modo.

    Escrita fora da pasta do projeto e sempre recusada. Leitura fora so passa
    com permitir_extra, que e o que sustenta a navegacao do explorer (breadcrumb
    absoluto quando 'dentro_da_raiz' e falso). Pasta anexada pelo utilizador na
    arvore (services/anexos.py) conta como dentro do projeto para ler e escrever.
    """
    if caminho_contido(alvo, raiz_abs):
        return None
    from src.backend.services.anexos import contida_em_anexada
    if contida_em_anexada(alvo):
        return None
    if permitir_escrita:
        if caminho_contido(alvo, os.path.join(APP_ROOT, "gerados")):
            return None
        if any(caminho_contido(alvo, pasta) for pasta in _pastas_do_axio_editaveis()):
            return None
        normalizado = os.path.normcase(os.path.abspath(alvo))
        if any(normalizado == os.path.normcase(os.path.abspath(ficheiro))
               for ficheiro in _ficheiros_do_axio_editaveis()):
            return None
        from src.backend.services.pastas_de_programa import pastas_permitidas
        if any(caminho_contido(alvo, pasta) for pasta in pastas_permitidas()):
            return None
        return (f"ERRO: escrita fora da pasta do projeto e bloqueada "
                f"(projeto aberto: {raiz_abs}). Escreva dentro dele, em "
                f"{os.path.join(APP_ROOT, 'gerados')}, na biblioteca do Axio "
                f"({os.path.join(APP_ROOT, 'data', 'skills')} ou "
                f"{os.path.join(APP_ROOT, 'data', 'mcp.json')}) ou numa pasta de programa permitida - "
                f"fora de tudo isso, so por tool_executar_python.")
    if not permitir_extra:
        return "ERRO: o caminho esta fora da pasta do projeto."
    return None

def resolver_caminho(caminho_relativo, permitir_extra=True, permitir_escrita=False):
    raiz = estado.get("pasta_raiz")
    if not raiz:
        return None, MSG_SEM_PASTA
    raiz_abs = os.path.abspath(raiz)
    alvo = os.path.abspath(os.path.join(raiz_abs, caminho_relativo))
    if _caminho_proibido(alvo):
        return None, "ERRO: caminho dentro da lixeira (área protegida)."
    erro_contencao = _validar_contencao(alvo, raiz_abs, permitir_extra, permitir_escrita)
    if erro_contencao:
        return None, erro_contencao
    return alvo, None

def resolver_caminho_arquivo(caminho):
    if not caminho:
        return None, "caminho não informado"
    if os.path.isabs(caminho) and not estado.get("pasta_raiz"):
        alvo = os.path.abspath(caminho)
        if _caminho_proibido(alvo):
            return None, "ERRO: caminho dentro da lixeira (área protegida)."
        return alvo, None
    return resolver_caminho(caminho, permitir_extra=True)

def versao_pacote(nome):
    try:
        return metadata.version(nome)
    except Exception:
        return "desconhecida"

PASTAS_FORA_DA_BUSCA = PASTAS_IGNORADAS
EXT_FORA_DA_BUSCA = tuple(sorted(EXTS_BINARIAS)) + (".lock", ".min.js", ".min.css")

def raiz_repositorio(caminho):
    """Sobe a partir de `caminho` ate encontrar a pasta .git. Devolve "" se nao houver repo."""
    atual = os.path.abspath(caminho)
    if os.path.isfile(atual):
        atual = os.path.dirname(atual)
    while True:
        if os.path.isdir(os.path.join(atual, ".git")):
            return atual
        pai = os.path.dirname(atual)
        if pai == atual:
            return ""
        atual = pai

GIT_TIMEOUT = 600

def git_saida(raiz, *args):
    """Roda git dentro da raiz do repositorio. Devolve (saida_texto, erro)."""
    try:
        proc = subprocess.run(["git", "-C", raiz] + list(args), capture_output=True, timeout=GIT_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, (f"git {' '.join(args)} passou de {GIT_TIMEOUT}s e foi interrompido. Nao e falha do git: "
                      "e o limite desta ferramenta. Num repositorio que recebe milhares de ficheiros de uma vez "
                      "(bibliotecas, binarios) o add e o commit levam minutos, e o que ja entrou no stage fica "
                      "la - repita o que faltar em vez de procurar um erro no git.")
    except Exception as e:
        return None, f"falha ao executar git: {e}"
    if proc.returncode != 0:
        detalhe = (proc.stderr or b"").decode("utf-8", "replace").strip()
        return None, detalhe or f"git devolveu o codigo {proc.returncode}"
    return proc.stdout.decode("utf-8", "replace"), None

def caminho_na_revisao(caminho_relativo, revisao):
    """Resolve (raiz_do_repo, caminho_dentro_do_repo) para consultar uma revisao git."""
    alvo, erro = resolver_caminho(caminho_relativo, permitir_extra=True)
    if erro:
        return None, erro
    raiz = raiz_repositorio(alvo)
    if not raiz:
        return None, "ERRO: a pasta do projeto nao e um repositorio git; nao ha revisoes para consultar."
    return (raiz, os.path.relpath(alvo, raiz).replace(os.sep, "/")), None

def conteudo_de_revisao(caminho_relativo, revisao):
    """Le o ficheiro como estava numa revisao git (ex: 'HEAD'), mesmo se ja nao existe no disco."""
    dados, erro = caminho_na_revisao(caminho_relativo, revisao)
    if erro:
        return None, erro
    raiz, rel = dados
    texto, erro_git = git_saida(raiz, "show", f"{revisao}:{rel}")
    if erro_git:
        return None, f"ERRO: '{rel}' nao existe na revisao {revisao} ({erro_git})."
    return texto, None

def codificacao_do_ficheiro(caminho_absoluto):
    """A codificacao em que o ficheiro esta gravado, para o ler sem descartar caracteres."""
    try:
        with open(caminho_absoluto, "rb") as f:
            bruto = f.read()
    except OSError:
        return "utf-8"
    for codificacao in ("utf-8", "cp1252"):
        try:
            bruto.decode(codificacao)
            return codificacao
        except UnicodeDecodeError:
            continue
    return "latin-1"

def buscar_em_revisao(termo, revisao, raiz_projeto):
    """Procura `termo` (literal, NFC) nos ficheiros de texto de uma revisao git.

    Usa a MESMA normalizacao e as mesmas pastas/extensoes ignoradas da busca no
    disco, para os dois resultados serem comparaveis linha a linha. E o que permite
    ver o que uma refatoracao tirou de um ficheiro depois de o codigo ja ter saido
    do disco. Devolve (lista_de_resultados, erro).
    """
    raiz = raiz_repositorio(raiz_projeto)
    if not raiz:
        return None, "ERRO: a pasta do projeto nao e um repositorio git; nao ha revisoes para consultar."
    listagem, erro = git_saida(raiz, "ls-tree", "-r", "--name-only", "-z", revisao)
    if erro:
        return None, f"ERRO: revisao '{revisao}' indisponivel ({erro})."
    termo_norm = normalizar_unicode(termo)
    resultados = []
    inicio = time.time()
    for rel in [p for p in listagem.split("\0") if p]:
        if time.time() - inicio > 10:
            resultados.append("[AVISO] Timeout de 10s atingido. Resultados parciais.")
            break
        if any(p in PASTAS_FORA_DA_BUSCA or p.startswith('.') for p in rel.split("/")[:-1]):
            continue
        if rel.endswith(EXT_FORA_DA_BUSCA):
            continue
        texto, erro_ficheiro = git_saida(raiz, "show", f"{revisao}:{rel}")
        if erro_ficheiro or not texto or len(texto) > 512000:
            continue
        for i, linha in enumerate(texto.splitlines()):
            if termo_norm in normalizar_unicode(linha):
                resultados.append(f"{rel} (Linha {i+1}): {linha.strip()}")
    return resultados, None

_DIRS_FORA_DA_LISTAGEM = {'.git', 'node_modules', 'build', '__pycache__', '.vs', 'Intermediate',
                          'Binaries', 'Saved', 'Release', 'Debug', 'x64', 'x86', 'obj', 'ipch',
                          'CMakeFiles', 'out'}
_EXT_BINARIAS = ('.exe', '.dll', '.obj', '.lib', '.o', '.so', '.a', '.dylib', '.png', '.jpg', '.pdb')

def e_item_oculto(nome, eh_pasta):
    """Verdadeiro para o que a listagem esconde: pasta de sistema/build, ponto inicial ou binario."""
    if nome in _DIRS_FORA_DA_LISTAGEM or nome.startswith('.'):
        return True
    return (not eh_pasta) and nome.endswith(_EXT_BINARIAS)

def resumo_entradas(caminho_alvo, incluir_ocultos=False):
    """Varre o diretorio UMA vez e devolve (entradas visiveis, quantos itens ficaram ocultos).

    A listagem esconde pastas de sistema/build e binarios. Sem o contador, uma pasta
    com um .o dentro parecia igual antes e depois de compilar, e a conclusao errada
    era "o compilador nao produziu nada". Nada fica oculto sem aviso.

    Com `incluir_ocultos` (o olho do explorer), os mesmos itens entram na lista
    marcados com `oculto`, para o frontend os pintar apagados - o que existe
    passa a estar a vista, sem deixar de se distinguir do que e do projeto.
    """
    entradas = []
    ocultos = 0
    for item in os.listdir(caminho_alvo):
        eh_pasta = os.path.isdir(os.path.join(caminho_alvo, item))
        escondido = e_item_oculto(item, eh_pasta)
        if escondido:
            ocultos += 1
            if not incluir_ocultos:
                continue
        entrada = {"nome": item, "tipo": "dir" if eh_pasta else "file"}
        if escondido:
            entrada["oculto"] = True
        entradas.append(entrada)
    return entradas, ocultos

def entradas_diretorio(caminho_alvo, incluir_ocultos=False):
    return resumo_entradas(caminho_alvo, incluir_ocultos)[0]

_RE_ESCAPE_U4 = re.compile(r'\\u([0-9a-fA-F]{4})')
_RE_ESCAPE_U8 = re.compile(r'\\U([0-9a-fA-F]{8})')


def _decodificar_escape(m):
    try:
        return chr(int(m.group(1), 16))
    except (ValueError, OverflowError):
        return m.group(0)


def normalizar_unicode(texto: str) -> str:
    """Normaliza para NFC e decodifica escapes Unicode literais (ex: 'ú' -> 'u').
    Resolve falha de match quando o arquivo grava acentos como 'ú' literal
    ou em mistura NFC/NFD.

    Serve para COMPARAR. Nunca use o resultado como base de gravacao: num ficheiro
    que tenha a sequencia literal \\uXXXX (regex JS, JSON, documentacao) ela vira
    o caractere real e o ficheiro inteiro fica alterado."""
    if '\\u' in texto or '\\U' in texto:
        texto = _RE_ESCAPE_U4.sub(_decodificar_escape, texto)
        texto = _RE_ESCAPE_U8.sub(_decodificar_escape, texto)
    return normalizar_nfc(texto)


def normalizar_nfc(texto: str) -> str:
    return unicodedata.normalize('NFC', texto)

def aplicar_snapshot(entrada, reverso):
    """Aplica um snapshot de arquivo (usado por undo/redo).

    reverso=True  -> restaura o estado ANTES da edição
    reverso=False -> reaplica o estado DEPOIS da edição
    """
    caminho = entrada["caminho"]
    conteudo = entrada["antes"] if reverso else entrada["depois"]

    if conteudo is None:
        if os.path.exists(caminho):
            os.remove(caminho)
        return

    diretorio = os.path.dirname(caminho)
    if diretorio:
        os.makedirs(diretorio, exist_ok=True)
    with open(caminho, 'w', encoding='utf-8') as f:
        f.write(conteudo)

def _coletar_grupo_do_topo(grupo, pilha):
    """Remove do topo das pilhas de um grupo atômico as entradas correspondentes."""
    entradas = []
    for hist in estado["file_history"].values():
        if hist[pilha] and hist[pilha][-1].get("grupo") == grupo:
            entradas.append(hist[pilha].pop())
    return entradas

def _desfazer_ou_refazer(caminho, acao):
    """Executa undo ou redo para um arquivo, retornando um dict de resultado.

    acao == "undo"  -> restaura o estado ANTES da edição mais recente
    acao == "redo"  -> reaplica o estado DEPOIS da edição desfeita mais recente
    """
    origem = "undo" if acao == "undo" else "redo"
    destino = "redo" if acao == "undo" else "undo"
    reverso = acao == "undo"
    hist = estado["file_history"].get(caminho) if caminho else None
    if not hist or not hist[origem]:
        verbo = "desfazer" if acao == "undo" else "refazer"
        return {"status": "empty", "message": f"Nada para {verbo} neste arquivo."}

    entrada = hist[origem].pop()
    grupo = entrada.get("grupo")
    entradas = [entrada]
    if grupo:
        entradas.extend(_coletar_grupo_do_topo(grupo, origem))

    try:
        for e in reversed(entradas):
            aplicar_snapshot(e, reverso=reverso)
    except Exception as ex:
        for e in reversed(entradas):
            estado["file_history"].setdefault(e["caminho"], {"undo": [], "redo": []})[origem].append(e)
        return {"status": "error", "message": str(ex)}

    for e in entradas:
        estado["file_history"].setdefault(e["caminho"], {"undo": [], "redo": []})[destino].append(e)
    nome = os.path.basename(entrada["caminho"])
    verbo = "Desfeito" if acao == "undo" else "Refeito"
    return {"status": "ok", "message": f"{verbo}: {nome}", "entradas": entradas}

def desfazer_edicao(caminho):
    return _desfazer_ou_refazer(caminho, "undo")

def refazer_edicao(caminho):
    return _desfazer_ou_refazer(caminho, "redo")

def _primeira_linha_alterada(antes, depois):
    """Retorna a 1ª linha efetivamente alterada entre dois conteúdos (1-based)."""
    if antes is None:
        return 1
    if depois is None:
        return None
    linhas_a = antes.splitlines()
    linhas_b = depois.splitlines()
    n = min(len(linhas_a), len(linhas_b))
    for i in range(n):
        if linhas_a[i] != linhas_b[i]:
            return i + 1
    if len(linhas_a) != len(linhas_b):
        return n + 1
    return None

def registrar_edicao_para_contexto(caminho_absoluto, antes, depois):
    """Registra (arquivo + linha) para injetar no contexto do próximo turno.

    Não mexe no histórico de desfazer/refazer nem em arquivos_tocados; apenas
    alimenta a lista que informa ao modelo "o que foi editado recentemente",
    incluindo edições manuais feitas pelo usuário no editor (estilo Cursor).
    """
    if antes is not None and antes == depois:
        return
    linha = _primeira_linha_alterada(antes, depois)
    pasta_raiz = estado.get("pasta_raiz", "")
    try:
        rel = os.path.relpath(caminho_absoluto, pasta_raiz).replace("\\", "/") if pasta_raiz else caminho_absoluto.replace("\\", "/")
    except ValueError:
        rel = caminho_absoluto.replace("\\", "/")
    edicoes = estado.setdefault("edicoes_rodada", [])
    edicoes[:] = [e for e in edicoes if e["arquivo"] != rel]
    edicoes.append({"arquivo": rel, "linha": linha})
    notificar_gravacao(caminho_absoluto, depois)

def registrar_edicao(caminho_absoluto, antes, depois, grupo=None):
    """Registra uma edição no histórico de desfazer/refazer.

    'antes' é None quando o arquivo não existia antes da edição.
    'grupo' agrupa edições atômicas (ex: mover origem+destino) para desfazer/refazer juntas.
    """
    if antes is not None and antes == depois:
        return

    registrar_edicao_para_contexto(caminho_absoluto, antes, depois)

    estado["arquivos_tocados"].add(caminho_absoluto)

    hist = estado["file_history"].setdefault(caminho_absoluto, {"undo": [], "redo": []})

    entrada = {
        "caminho": caminho_absoluto,
        "antes": antes,
        "depois": depois,
    }
    if grupo:
        entrada["grupo"] = grupo
    hist["undo"].append(entrada)

    if len(hist["undo"]) > MAX_UNDO:
        hist["undo"] = hist["undo"][-MAX_UNDO:]

    hist["redo"].clear()

def capturar_snapshot():
    """Captura o estado atual (conteúdo) de todos os arquivos tocados na sessão.

    Retorna um dicionário {caminho_relativo: {"conteudo": str|None}}. Quando o
    arquivo não existe mais no disco (foi criado e depois removido), `conteudo`
    é None, indicando que a restauração deve remover o arquivo.
    """
    pasta_raiz = estado.get("pasta_raiz", "")
    snapshot = {}
    for caminho in sorted(estado.get("arquivos_tocados", set())):
        try:
            rel = os.path.relpath(caminho, pasta_raiz).replace("\\", "/") if pasta_raiz else caminho.replace("\\", "/")
        except ValueError:
            rel = caminho.replace("\\", "/")

        if os.path.exists(caminho):
            try:
                with open(caminho, "r", encoding="utf-8") as f:
                    conteudo = f.read()
            except (OSError, UnicodeDecodeError):
                continue
            snapshot[rel] = {"conteudo": conteudo}
        else:
            snapshot[rel] = {"conteudo": None}
    return snapshot

def raiz_abs():
    raiz = estado.get("pasta_raiz", "")
    return os.path.abspath(raiz) if raiz else ""

def calcular_posicao_relativa(cwd, raiz_abs):
    """Devolve (relativo, dentro) de um caminho em relacao a raiz do projeto.

    `relativo` usa sempre '/' como separador. `dentro` indica se o caminho esta
    contido na raiz (ou e igual a ela).
    """
    relativo = ""
    dentro = False
    if raiz_abs:
        try:
            relativo = os.path.relpath(cwd, raiz_abs).replace("\\", "/")
        except ValueError:
            relativo = ""
        dentro = caminho_contido(cwd, raiz_abs)
    return relativo, dentro

def raiz_lixeira():
    raiz = estado.get("pasta_raiz", "")
    if not raiz:
        return ""
    return caminho_estado_projeto("logs", "session_logs", ".trash")

def _meta_lixeira_path(lixeira_raiz, ts_dir):
    """Caminho do manifesto de uma operacao da lixeira (irmao do diretorio).

    O manifesto guarda o caminho original e o tipo do item apagado. Fica FORA do
    diretorio do item para nao ser restaurado junto com ele.
    """
    return os.path.join(lixeira_raiz, "." + ts_dir + ".json")

def _gravar_meta_lixeira(lixeira_raiz, ts_dir, rel, tipo):
    """Registra o caminho original de um item movido para a lixeira."""
    try:
        with open(_meta_lixeira_path(lixeira_raiz, ts_dir), "w", encoding="utf-8") as f:
            json.dump({"caminho": rel.replace(os.sep, "/"), "tipo": tipo}, f, ensure_ascii=False)
    except OSError as e:
        print(f"Erro ao gravar manifesto da lixeira {ts_dir}: {e}")

def _ler_meta_lixeira(lixeira_raiz, ts_dir):
    """Le o manifesto de uma operacao da lixeira (None quando nao existe)."""
    try:
        with open(_meta_lixeira_path(lixeira_raiz, ts_dir), "r", encoding="utf-8") as f:
            meta = json.load(f)
    except (OSError, ValueError):
        return None
    return meta if isinstance(meta, dict) else None

def _dirs_vazios_lixeira(ts_path):
    """Diretorios da lixeira cuja subarvore nao contem nenhum arquivo.

    Devolve apenas os mais externos (se 'a' e 'a/b' estiverem vazios, devolve
    so 'a'), para nao listar pastas aninhadas como itens separados.
    """
    vazios = set()
    for root, dirs, files in os.walk(ts_path, topdown=False):
        if root == ts_path:
            continue
        if not files and all(os.path.join(root, d) in vazios for d in dirs):
            vazios.add(root)
    return sorted(d for d in vazios if os.path.dirname(d) not in vazios)

_CACHE_LIXEIRA = {}
_CACHE_LIXEIRA_TRAVA = threading.Lock()
_LIXEIRA_EM_SAIDA = set()

def esquecer_cache_lixeira(lixeira_raiz=""):
    with _CACHE_LIXEIRA_TRAVA:
        if lixeira_raiz:
            _CACHE_LIXEIRA.pop(os.path.normcase(os.path.abspath(lixeira_raiz)), None)
        else:
            _CACHE_LIXEIRA.clear()

def listar_lixeira():
    lixeira_raiz = raiz_lixeira()
    if not lixeira_raiz:
        return []
    chave = os.path.normcase(os.path.abspath(lixeira_raiz))
    agora = time.time()
    with _CACHE_LIXEIRA_TRAVA:
        guardado = _CACHE_LIXEIRA.get(chave)
    if guardado and agora - guardado[0] < 0.5:
        return list(guardado[1])
    itens = _listar_lixeira_bruto()
    with _CACHE_LIXEIRA_TRAVA:
        _CACHE_LIXEIRA[chave] = (agora, itens)
    return list(itens)

def _listar_lixeira_bruto():
    lixeira_raiz = raiz_lixeira()
    if not lixeira_raiz or not os.path.isdir(lixeira_raiz):
        return []
    itens = []
    for ts_dir in sorted(os.listdir(lixeira_raiz), reverse=True):
        ts_path = os.path.join(lixeira_raiz, ts_dir)
        if not os.path.isdir(ts_path) or ts_path in _LIXEIRA_EM_SAIDA:
            continue
        try:
            ts = int(ts_dir)
        except ValueError:
            ts = 0
        rel_meta = ""
        tipo_meta = ""
        meta = _ler_meta_lixeira(lixeira_raiz, ts_dir)
        if meta:
            rel_meta = (meta.get("caminho") or "").replace(os.sep, "/")
            tipo_meta = meta.get("tipo") or ""
        if rel_meta:
            nome = os.path.basename(rel_meta.rstrip("/"))
            if os.path.exists(os.path.join(ts_path, nome)):
                itens.append({
                    "id": ts_dir + "/" + nome,
                    "nome": nome,
                    "original": rel_meta,
                    "ts": ts,
                    "tipo": tipo_meta or ("dir" if os.path.isdir(os.path.join(ts_path, nome)) else "file"),
                })
            continue
        for root, _dirs, files in os.walk(ts_path):
            for nome in files:
                full = os.path.join(root, nome)
                rel_lixeira = os.path.relpath(full, lixeira_raiz)
                rel_original = os.path.relpath(full, ts_path)
                itens.append({
                    "id": rel_lixeira.replace(os.sep, "/"),
                    "nome": nome,
                    "original": rel_original.replace(os.sep, "/"),
                    "ts": ts,
                    "tipo": "file",
                })
        for pasta in _dirs_vazios_lixeira(ts_path):
            rel_lixeira = os.path.relpath(pasta, lixeira_raiz)
            rel_original = os.path.relpath(pasta, ts_path)
            itens.append({
                "id": rel_lixeira.replace(os.sep, "/"),
                "nome": os.path.basename(pasta),
                "original": rel_original.replace(os.sep, "/"),
                "ts": ts,
                "tipo": "dir",
            })
    itens.sort(key=lambda x: (x["ts"], x["id"]), reverse=True)
    return itens

def caminho_original_lixeira(lixeira_raiz, item_id, origem):
    """Caminho original (relativo a raiz do projeto) de um item da lixeira.

    Com manifesto, o item de topo devolve o caminho exato que foi apagado e um
    descendente devolve caminho_original + subcaminho. Sem manifesto (operacoes
    antigas) cai no calculo pelo layout achatado.
    """
    ts_dir = item_id.split("/")[0]
    ts_path = os.path.join(lixeira_raiz, ts_dir)
    meta = _ler_meta_lixeira(lixeira_raiz, ts_dir)
    if not meta:
        return os.path.relpath(origem, ts_path).replace(os.sep, "/")
    base = (meta.get("caminho") or "").replace(os.sep, "/").rstrip("/")
    if not base:
        return os.path.relpath(origem, ts_path).replace(os.sep, "/")
    raiz_item = os.path.join(ts_path, os.path.basename(base))
    if not caminho_contido(origem, raiz_item):
        return base
    resto = os.path.relpath(origem, raiz_item).replace(os.sep, "/")
    if resto in (".", ""):
        return base
    return base + "/" + resto

def resolver_item_lixeira(item_id):
    """Resolve um id da lixeira para o caminho absoluto do item guardado.

    Devolve (origem, erro): origem e None quando ha erro, erro e None quando
    corre bem. O item pode ser um arquivo ou um diretorio. E a fonte unica da
    validacao, usada pela rota HTTP e pelas ferramentas de lixeira.
    """
    lixeira_raiz = raiz_lixeira()
    if not lixeira_raiz:
        return None, MSG_SEM_PASTA
    if not item_id:
        return None, "ERRO: item nao informado."
    origem = os.path.abspath(os.path.join(lixeira_raiz, item_id.replace("/", os.sep)))
    if not caminho_contido(origem, lixeira_raiz):
        return None, "ERRO: caminho invalido da lixeira."
    if not os.path.exists(origem):
        return None, "ERRO: item nao encontrado na lixeira."
    return origem, None

def restaurar_item_lixeira(item_id, destino_rel=""):
    """Restaura um item da lixeira para dentro da pasta do projeto.

    Sem `destino_rel`, devolve o item ao caminho original gravado no manifesto.
    Com `destino_rel`, restaura para esse caminho - util quando o original
    voltou a estar ocupado. Devolve (caminho_relativo, erro).
    """
    origem, erro = resolver_item_lixeira(item_id)
    if erro:
        return None, erro
    lixeira_raiz = raiz_lixeira()
    rel_original = (destino_rel or "").strip().replace("\\", "/")
    if not rel_original:
        rel_original = caminho_original_lixeira(lixeira_raiz, item_id, origem)
    if not rel_original:
        return None, "ERRO: nao foi possivel determinar o caminho original."
    destino = os.path.abspath(os.path.join(raiz_abs(), rel_original.replace("/", os.sep)))
    if not caminho_contido(destino, raiz_abs()):
        return None, "ERRO: destino escapa da pasta do projeto."
    if os.path.exists(destino):
        return None, "ERRO: ja existe um item em '" + rel_original + "'."
    ts_dir = item_id.split("/")[0]
    try:
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        shutil.move(origem, destino)
        limpar_dirs_vazios(os.path.dirname(origem), os.path.join(lixeira_raiz, ts_dir))
        limpar_item_lixeira_vazio(lixeira_raiz, ts_dir)
    except OSError as e:
        return None, str(e)
    return rel_original, None

def listar_conteudo_lixeira(rel):
    """Lista o conteudo de uma pasta dentro da lixeira (navegacao na interface)."""
    lixeira_raiz = raiz_lixeira()
    if not lixeira_raiz or not rel:
        return []
    alvo = os.path.abspath(os.path.join(lixeira_raiz, rel.replace("/", os.sep)))
    if not caminho_contido(alvo, lixeira_raiz) or not os.path.isdir(alvo):
        return []
    itens = []
    for nome in os.listdir(alvo):
        full = os.path.join(alvo, nome)
        e_dir = os.path.isdir(full)
        itens.append({
            "id": os.path.relpath(full, lixeira_raiz).replace(os.sep, "/"),
            "nome": nome,
            "original": nome,
            "tipo": "dir" if e_dir else "file",
        })
    itens.sort(key=lambda x: (not x["tipo"] == "dir", x["nome"].lower()))
    return itens

def limpar_dirs_vazios(caminho, limite):
    while caminho and caminho != limite and os.path.isdir(caminho) and not os.listdir(caminho):
        os.rmdir(caminho)
        caminho = os.path.dirname(caminho)

def limpar_item_lixeira_vazio(lixeira_raiz, ts_dir):
    """Remove o diretorio de uma operacao da lixeira quando fica sem conteudo.

    Chamada apos restaurar ou excluir definitivamente o ultimo item de uma
    operacao: apaga tambem o manifesto, que deixaria de ter dono.
    """
    ts_path = os.path.join(lixeira_raiz, ts_dir)
    if os.path.isdir(ts_path):
        if os.listdir(ts_path):
            return
        try:
            os.rmdir(ts_path)
        except OSError:
            return
    meta = _meta_lixeira_path(lixeira_raiz, ts_dir)
    if os.path.isfile(meta):
        try:
            os.remove(meta)
        except OSError:
            pass
    esquecer_cache_lixeira(lixeira_raiz)

def mover_para_lixeira(alvo):
    """Move um item removido para a lixeira do projeto em vez de apaga-lo.

    Cada exclusao ganha um diretorio proprio (timestamp) com apenas o item
    apagado, sob o nome original, e um manifesto com o caminho de origem. Assim
    uma pasta apagada continua a ser UMA pasta recuperavel na interface, em vez
    de aparecer como os seus arquivos soltos.
    """
    pasta_raiz = estado.get("pasta_raiz", "")
    if not pasta_raiz:
        return
    try:
        alvo = os.path.abspath(alvo)
        if not os.path.exists(alvo):
            return
        lixeira_raiz = raiz_lixeira()
        if not lixeira_raiz:
            return
        rel = os.path.relpath(alvo, pasta_raiz).replace(os.sep, "/")
        ts_dir = str(int(time.time() * 1000))
        while os.path.exists(os.path.join(lixeira_raiz, ts_dir)):
            ts_dir = str(int(ts_dir) + 1)
        tipo = "dir" if os.path.isdir(alvo) else "file"
        destino = os.path.join(lixeira_raiz, ts_dir, os.path.basename(rel))
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        shutil.move(alvo, destino)
        _gravar_meta_lixeira(lixeira_raiz, ts_dir, rel, tipo)
        esquecer_cache_lixeira(lixeira_raiz)
    except OSError as e:
        print(f"Erro ao mover para lixeira {alvo}: {e}")

def _shfileoperation_lote(caminhos):
    """Manda a lista para a Lixeira do Windows numa chamada nativa (ctypes).

    Usa SHFileOperationW com FO_DELETE|FOF_ALLOWUNDO: todos os caminhos vao num
    so buffer duplo-nulo, sem processo externo (o PowerShell levava segundos).
    Retorna True quando o Windows aceitou a operacao inteira.
    """
    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", ctypes.c_void_p),
            ("wFunc", ctypes.c_uint),
            ("pFrom", ctypes.c_wchar_p),
            ("pTo", ctypes.c_wchar_p),
            ("fFlags", ctypes.c_uint),
            ("fAnyOperationsAborted", ctypes.c_int),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", ctypes.c_wchar_p),
        ]

    FO_DELETE = 3
    FOF_ALLOWUNDO = 0x40
    FOF_NOCONFIRMATION = 0x10
    FOF_NOERRORUI = 0x0400
    FOF_SILENT = 0x0004
    origem = "\0".join(os.path.abspath(c) for c in caminhos) + "\0\0"
    operacao = SHFILEOPSTRUCTW()
    operacao.hwnd = 0
    operacao.wFunc = FO_DELETE
    operacao.pFrom = origem
    operacao.pTo = None
    operacao.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_NOERRORUI | FOF_SILENT
    operacao.hNameMappings = None
    operacao.lpszProgressTitle = None
    retorno = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(operacao))
    return retorno == 0 and not operacao.fAnyOperationsAborted


def _enviar_lote_lixeira_sistema(caminhos):
    """Envia uma lista de caminhos para a Lixeira do sistema numa so chamada.

    No Windows usa a API nativa (SHFileOperationW) e, se ela recusar, cai para
    o PowerShell do VisualBasic como antes; em outros sistemas remove
    diretamente. Retorna True quando todos os caminhos deixaram de existir.
    """
    caminhos = [os.path.abspath(c) for c in caminhos if os.path.exists(c)]
    if not caminhos:
        return True
    if sys.platform == "win32":
        try:
            if _shfileoperation_lote(caminhos):
                return all(not os.path.exists(c) for c in caminhos)
        except Exception as e:
            print(f"Erro no SHFileOperationW: {e}")
        try:
            partes = ["Add-Type -AssemblyName Microsoft.VisualBasic;"]
            for caminho in caminhos:
                metodo = "DeleteDirectory" if os.path.isdir(caminho) else "DeleteFile"
                partes.append(
                    "[Microsoft.VisualBasic.FileIO.FileSystem]::{metodo}('{p}',"
                    "'OnlyErrorDialogs','SendToRecycleBin');".format(
                        metodo=metodo, p=caminho.replace("'", "''")
                    )
                )
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", "".join(partes)],
                check=False,
                timeout=180,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return all(not os.path.exists(c) for c in caminhos)
        except Exception as e:
            print(f"Erro ao enviar para lixeira do sistema: {e}")
            return False
    ok = True
    for caminho in caminhos:
        try:
            if os.path.isdir(caminho):
                shutil.rmtree(caminho)
            else:
                os.remove(caminho)
        except OSError as e:
            print(f"Erro ao remover {caminho}: {e}")
            ok = False
    return ok

def enviar_para_lixeira_sistema(caminho):
    """Envia um item da lixeira do projeto para a Lixeira do sistema operacional.

    No Windows usa a API do VisualBasic (Shell) via PowerShell; em outros
    sistemas remove diretamente (fallback). Retorna True se o item sumiu.
    """
    return _enviar_lote_lixeira_sistema([caminho])

def limpar_lixeira(em_segundo_plano=False):
    """Esvazia a lixeira do projeto enviando tudo para a Lixeira do sistema.

    As operacoes ficam marcadas como em saida (deixam de aparecer na listagem
    no mesmo instante) e, com em_segundo_plano, o trabalho pesado do Windows
    corre numa thread: a janela nao espera por ele. Devolve o numero de
    operacoes.
    """
    lixeira_raiz = raiz_lixeira()
    if not lixeira_raiz or not os.path.isdir(lixeira_raiz):
        return 0
    operacoes = []
    alvos = []
    for ts_dir in sorted(os.listdir(lixeira_raiz)):
        ts_path = os.path.join(lixeira_raiz, ts_dir)
        if not os.path.isdir(ts_path) or ts_path in _LIXEIRA_EM_SAIDA:
            continue
        operacoes.append(ts_dir)
        alvos.extend(os.path.join(ts_path, nome) for nome in sorted(os.listdir(ts_path)))
    if not operacoes:
        return 0
    em_saida = [os.path.join(lixeira_raiz, ts_dir) for ts_dir in operacoes]
    _LIXEIRA_EM_SAIDA.update(em_saida)
    esquecer_cache_lixeira(lixeira_raiz)

    def _enviar():
        try:
            if alvos:
                _enviar_lote_lixeira_sistema(alvos)
            for ts_dir in operacoes:
                limpar_item_lixeira_vazio(lixeira_raiz, ts_dir)
        finally:
            for caminho in em_saida:
                _LIXEIRA_EM_SAIDA.discard(caminho)
            esquecer_cache_lixeira(lixeira_raiz)

    if em_segundo_plano:
        threading.Thread(target=_enviar, daemon=True).start()
    else:
        _enviar()
    return len(operacoes)
def arquivos_recursivos(pasta, extensao):
    """Lista recursivamente os ficheiros de uma extensao, ignorando venv/caches/build.

    Ponto unico da varredura por extensao: o auditor de Python (.py) e o de
    JavaScript (.js) varrem a pasta INTEIRA, nao apenas o primeiro nivel.
    """
    if not os.path.isdir(pasta):
        return [pasta] if pasta.endswith(extensao) else []
    ignorar = {'.venv', 'venv', '__pycache__', '.git', 'node_modules', 'build', 'dist', '.vs', 'site-packages'}
    saida = []
    for dirpath, dirnames, filenames in os.walk(pasta):
        dirnames[:] = [d for d in dirnames if d not in ignorar and not d.startswith('.')]
        saida.extend(os.path.join(dirpath, f) for f in filenames if f.endswith(extensao))
    return sorted(saida)
