import os
import codecs
import base64
import threading
import time

from flask import Blueprint, request, jsonify
from src.backend.state import estado, MSG_SEM_PASTA, registar_aviso_de_mudanca
from src.backend.services.file_service import (
    resolver_caminho,
    resolver_caminho_arquivo,
    entradas_diretorio,
    raiz_abs,
    calcular_posicao_relativa,
    desfazer_edicao,
    refazer_edicao,
    registrar_edicao_para_contexto,
)
from src.backend.services.busca_texto import buscar_no_projeto
from src.backend.services import anexos
from src.backend.builds import arvore

editor_bp = Blueprint("editor", __name__)
@editor_bp.route('/api/undo_redo_status', methods=['GET'])
def undo_redo_status():
    files = []
    pasta_raiz = estado.get("pasta_raiz", "")
    for caminho, hist in estado["file_history"].items():
        if hist["undo"] or hist["redo"]:
            files.append({
                "caminho": caminho,
                "nome": os.path.basename(caminho),
                "caminho_relativo": (os.path.relpath(caminho, pasta_raiz).replace("\\", "/") if pasta_raiz else caminho.replace("\\", "/")),
                "can_undo": len(hist["undo"]) > 0,
                "can_redo": len(hist["redo"]) > 0,
                "undo_count": len(hist["undo"]),
                "redo_count": len(hist["redo"]),
            })
    files.sort(key=lambda f: f["nome"].lower())
    return jsonify({"files": files})

def _undo_redo(aplicar):
    """Corpo unico de /api/undo e /api/redo: aplica a acao ao caminho do pedido."""
    caminho = (request.json or {}).get("caminho")
    resultado = aplicar(caminho)
    if resultado.get("status") == "error":
        return jsonify(resultado), 500
    return jsonify(resultado)


@editor_bp.route('/api/undo', methods=['POST'])
def undo():
    return _undo_redo(desfazer_edicao)


@editor_bp.route('/api/redo', methods=['POST'])
def redo():
    return _undo_redo(refazer_edicao)

_ORDEM_DE_ENTRADAS = {"dir": 0}

# A arvore virtual do projeto (o no que o CMake/.vcxproj declara) tem de ser
# recalculada a cada pedido a raiz: `arvore.entradas_raiz` chama `_nos`, que monta a
# chave de cache com `_marca` - listdir + mtime de todas as pastas ate 3 niveis. MEDIDO
# neste projeto, sob 4 ferramentas pesadas a correr: /api/explorer na raiz gastava
# 2220-3886 ms (contra 34-64 ms sem carga), e cada gravacao de ficheiro provoca um
# /api/explorer - a interface ficava segundos a abrir uma pasta. Guarda-se o resultado
# por uma janela curta e o aviso de mudanca do projeto limpa-o, para a arvore continuar
# a acompanhar o disco.
_JANELA_DA_ARVORE_MS = 3000

_arvore_cache = {}
_arvore_lock = threading.Lock()
_arvore_a_refrescar = set()
# Teto de UMA varredura da arvore a correr (ver _recalcular_em_segundo_plano).
_trava_da_varredura = threading.Lock()

def _do_cache_da_arvore(chave, calcular):
    """Devolve a arvore JA calculada; recalcular passa a correr de fundo.

    O pedido nunca paga a varredura: se o valor guardado esta velho (ou o disco
    mudou), serve-se o que ha e manda-se um fio recalcular para o pedido seguinte.
    Sem isto a janela expirava de 3 em 3 segundos e um pedido em cada dez voltava a
    pagar os 2-4 s da varredura sob carga - medido: medianas de 115-287 ms com
    picos de 2610 e 4104 ms. O que a arvore virtual descreve e o AGRUPAMENTO do
    projeto; a lista de ficheiros da pasta continua a vir do disco em cada pedido.
    """
    with _arvore_lock:
        guardado = _arvore_cache.get(chave)
        fresco = bool(guardado) and not guardado["sujo"] and (
            time.monotonic() * 1000 - guardado["ts"]) < _JANELA_DA_ARVORE_MS
    if fresco:
        return guardado["valor"]
    if guardado is not None:
        _recalcular_em_segundo_plano(chave, calcular)
        return guardado["valor"]
    valor = calcular()
    _guardar_na_arvore(chave, valor)
    return valor

def _guardar_na_arvore(chave, valor):
    with _arvore_lock:
        _arvore_cache[chave] = {"ts": time.monotonic() * 1000, "valor": valor, "sujo": False}
        if len(_arvore_cache) > 32:
            _arvore_cache.pop(next(iter(_arvore_cache)))

def _recalcular_em_segundo_plano(chave, calcular):
    """Um so fio por chave - e UMA so varredura em todo o processo.

    A trava por chave sozinha nao chegava: a arvore tem varias chaves (a raiz, os
    ficheiros agrupados, as entradas de cada pasta aberta) e cada uma abria o SEU
    fio. Com 3+ subagentes a escrever o aviso de mudanca suja o cache de meio em
    meio segundo, e tres ou quatro varreduras (30-40 ms de listdir+stat cada, a
    segurar o GIL) passavam a correr ao mesmo tempo que os pedidos da interface -
    trabalho de fundo a competir com o clique do utilizador, e a crescer com o
    numero de agentes. A trava global poe o teto em UMA: quem nao a apanha desiste
    sem custo e o pedido seguinte volta a agendar. O valor velho continua a ser
    servido, por isso desistir nao tira nada ao utilizador.
    """
    with _arvore_lock:
        if chave in _arvore_a_refrescar:
            return
        _arvore_a_refrescar.add(chave)

    def _correr():
        conseguiu = _trava_da_varredura.acquire(blocking=False)
        try:
            if conseguiu:
                _guardar_na_arvore(chave, calcular())
        except Exception:
            pass
        finally:
            if conseguiu:
                _trava_da_varredura.release()
            with _arvore_lock:
                _arvore_a_refrescar.discard(chave)

    threading.Thread(target=_correr, name="arvore-do-explorer", daemon=True).start()

def _limpar_cache_da_arvore():
    """O disco mudou: marca o que esta guardado para ser refeito (sem o deitar fora).

    Marcar em vez de apagar e o que deixa o pedido seguinte ser servido na hora com
    o valor anterior, e a actualizacao correr atras dele.
    """
    with _arvore_lock:
        for entrada in _arvore_cache.values():
            entrada["sujo"] = True

registar_aviso_de_mudanca(_limpar_cache_da_arvore)


@editor_bp.route('/api/explorer', methods=['GET'])
def explorer():
    caminho_rel = request.args.get("path", "") or ""
    if not estado.get("pasta_raiz"):
        return jsonify({
            "root": "",
            "path": caminho_rel,
            "cwd": "",
            "relativo": "",
            "dentro_da_raiz": False,
            "raiz_nome": "",
            "entries": [],
            "sem_raiz": True
        })
    raiz = estado.get("pasta_raiz", "")
    if arvore.e_no_virtual(caminho_rel):
        filhos = _do_cache_da_arvore(
            ("entradas", raiz, caminho_rel), lambda: arvore.entradas(raiz, caminho_rel)
        )
        return jsonify(_resposta_explorer(
            raiz, caminho_rel, raiz_abs(), "", True, filhos
        ))
    caminho_alvo, erro = resolver_caminho(caminho_rel, permitir_extra=True)
    if erro:
        return jsonify({"error": erro}), 400
    if not os.path.isdir(caminho_alvo):
        return jsonify({"error": "não é uma pasta"}), 404
    items = []
    for e in entradas_diretorio(caminho_alvo, True):
        item = {
            "nome": e["nome"],
            "tipo": e["tipo"],
            "path": (caminho_rel + "/" + e["nome"]) if caminho_rel else e["nome"],
        }
        if e["tipo"] == "file":
            item["ext"] = os.path.splitext(e["nome"])[1].lstrip('.').lower()
        if e.get("oculto"):
            item["oculto"] = True
        items.append(item)
    items.sort(key=lambda x: (_ORDEM_DE_ENTRADAS.get(x["tipo"], 1), x["nome"].lower()))
    agrupada = None
    if not caminho_rel:
        # Uma varredura da arvore virtual por janela, e nao por pedido (ver _JANELA_DA_ARVORE_MS).
        # Copia-se o no de topo em cada pedido: o mesmo dict devolvido duas vezes sairia
        # duas vezes no JSON e qualquer escrita futura num deles contaminava o cache.
        nos = [dict(no) for no in _do_cache_da_arvore(
            ("raiz", raiz), lambda: arvore.entradas_raiz(raiz))]
        agrupada = bool(nos)
        if nos:
            agrupados = _do_cache_da_arvore(
                ("agrupados", raiz), lambda: arvore.ficheiros_agrupados(raiz))
            items = nos + [i for i in items if i["path"] not in agrupados]
        anexadas = [
            {"nome": os.path.basename(os.path.normpath(p)) or p, "tipo": "dir",
             "path": p, "anexada": True}
            for p in anexos.listar()
        ]
        if anexadas:
            items = anexadas + items
    cwd = caminho_alvo
    relativo, dentro = calcular_posicao_relativa(cwd, raiz_abs())
    resposta = _resposta_explorer(raiz, caminho_rel, cwd, relativo, dentro, items, agrupada)
    if not dentro:
        anexo_raiz = anexos.pasta_anexada_de(cwd)
        if anexo_raiz:
            resposta["anexo_raiz"] = anexo_raiz
    return jsonify(resposta)


def _resposta_explorer(raiz, caminho_rel, cwd, relativo, dentro, items, agrupada=None):
    resposta = {
        "root": raiz,
        "path": caminho_rel,
        "cwd": cwd,
        "relativo": relativo,
        "dentro_da_raiz": dentro,
        "raiz_nome": os.path.basename(raiz_abs()) if raiz_abs() else "",
        "entries": items,
    }
    if agrupada is not None:
        resposta["agrupada"] = agrupada
    return resposta


@editor_bp.route('/api/explorer/anexar', methods=['POST'])
def explorer_anexar():
    dados = request.json or {}
    pasta, erro = anexos.anexar(dados.get("caminho") or "")
    if erro:
        return jsonify({"error": erro}), 400
    return jsonify({"ok": True, "caminho": pasta, "pastas": anexos.listar()})


@editor_bp.route('/api/explorer/desanexar', methods=['POST'])
def explorer_desanexar():
    dados = request.json or {}
    anexos.desanexar(dados.get("caminho") or "")
    return jsonify({"ok": True, "pastas": anexos.listar()})

TETO_TEXTO_BYTES = 4 * 1024 * 1024
AMOSTRA_TEXTO_BYTES = 65536
MIME_POR_EXTENSAO = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.gif': 'image/gif',
    '.webp': 'image/webp',
    '.bmp': 'image/bmp',
    '.ico': 'image/x-icon',
}

def _parece_texto(caminho):
    with open(caminho, 'rb') as f:
        amostra = f.read(AMOSTRA_TEXTO_BYTES)
    if b'\x00' in amostra:
        return False
    for codificacao in ('utf-8', 'cp1252'):
        decodificador = codecs.getincrementaldecoder(codificacao)()
        try:
            decodificador.decode(amostra, False)
            return True
        except UnicodeDecodeError:
            continue
    return False

def _aviso_nao_textual(alvo):
    """Por que o arquivo nao pode ser mostrado como codigo; None quando e texto."""
    if os.path.splitext(alvo)[1].lower() in MIME_POR_EXTENSAO:
        return {"tipo": "imagem", "mensagem": "Isto e uma imagem.\nClique-a no explorador para a ver no editor."}
    try:
        tamanho = os.path.getsize(alvo)
    except OSError:
        return None
    if tamanho > TETO_TEXTO_BYTES:
        return {"tipo": "binario", "mensagem": f"Arquivo com {tamanho / 1048576:.1f} MB.\nDemasiado grande para exibir como codigo."}
    try:
        if _parece_texto(alvo):
            return None
    except OSError:
        return None
    return {"tipo": "binario", "mensagem": "Arquivo binario.\nNao e possivel exibi-lo como codigo."}

@editor_bp.route('/api/file_content', methods=['GET'])
def file_content():
    caminho = request.args.get("caminho")
    alvo, erro = resolver_caminho_arquivo(caminho)
    if erro:
        return jsonify({"error": erro}), 400
    try:
        tamanho = os.path.getsize(alvo)
    except Exception as e:
        return jsonify({"error": str(e)}), 404

    ext = os.path.splitext(alvo)[1].lower()
    if ext in MIME_POR_EXTENSAO:
        try:
            with open(alvo, 'rb') as f:
                raw = f.read()
        except Exception as e:
            return jsonify({"error": str(e)}), 404
        mime = MIME_POR_EXTENSAO[ext]
        return jsonify({
            "caminho": alvo,
            "tipo": "imagem",
            "mime": mime,
            "data": base64.b64encode(raw).decode('ascii'),
        })

    if tamanho > TETO_TEXTO_BYTES:
        return jsonify({
            "caminho": alvo,
            "tipo": "binario",
            "mensagem": f"Arquivo com {tamanho / 1048576:.1f} MB.\nDemasiado grande para exibir como código.",
        })

    if not _parece_texto(alvo):
        return jsonify({
            "caminho": alvo,
            "tipo": "binario",
            "mensagem": "Arquivo binário.\nNão é possível exibi-lo como código.",
        })

    try:
        with open(alvo, 'rb') as f:
            raw = f.read()
    except OSError:
        return jsonify({
            "caminho": alvo,
            "tipo": "binario",
            "mensagem": "Arquivo binário.\nNão é possível exibi-lo como código.",
        })
    conteudo = None
    if b'\x00' not in raw:
        for codificacao in ('utf-8', 'cp1252'):
            try:
                conteudo = raw.decode(codificacao)
                break
            except UnicodeDecodeError:
                continue
    if conteudo is None:
        return jsonify({
            "caminho": alvo,
            "tipo": "binario",
            "mensagem": "Arquivo binário.\nNão é possível exibi-lo como código.",
        })
    return jsonify({"caminho": alvo, "conteudo": conteudo, "tipo": "texto"})

@editor_bp.route('/api/search_files', methods=['GET'])
def search_files():
    termo = (request.args.get("termo") or "").strip()
    raiz = raiz_abs()
    if not raiz:
        return jsonify({"error": MSG_SEM_PASTA}), 400
    if not termo:
        return jsonify({"results": []})
    return jsonify({"results": buscar_no_projeto(raiz, termo), "termo": termo})

@editor_bp.route('/api/file_original', methods=['GET'])
def file_original():
    """Retorna o conteúdo original (antes da primeira edição registrada) do arquivo.

    Usado pela coluna 3 para exibir o estado inicial na ordem cronológica das
    edições da pilha. Se o arquivo foi criado na sessão, retorna criado=True.
    """
    caminho = request.args.get("caminho")
    alvo, erro = resolver_caminho_arquivo(caminho)
    if erro:
        return jsonify({"error": erro}), 400

    hist = estado["file_history"].get(alvo)
    original = None
    criado = False

    if hist and hist["undo"]:
        primeira = hist["undo"][0]
        original = primeira.get("antes")
        criado = original is None
    elif hist and hist["redo"]:
        primeira = hist["redo"][-1]
        original = primeira.get("antes")
        criado = original is None

    if original is None:
        if criado:
            original = ""
        else:
            try:
                with open(alvo, 'r', encoding='utf-8') as f:
                    original = f.read()
            except (OSError, UnicodeDecodeError):
                aviso = _aviso_nao_textual(alvo)
                if aviso:
                    return jsonify({"caminho": alvo, "conteudo": "", "criado": False, **aviso})
                original = ""

    return jsonify({"caminho": alvo, "conteudo": original, "criado": criado})

@editor_bp.route('/api/file_save', methods=['POST'])
def file_save():
    dados = request.get_json(silent=True) or {}
    caminho = dados.get("caminho") or ""
    conteudo = dados.get("conteudo") or ""
    alvo, erro = resolver_caminho(caminho, permitir_extra=False, permitir_escrita=True)
    if erro:
        return jsonify({"error": erro}), 400
    try:
        eol = "\n"
        try:
            with open(alvo, 'rb') as f_orig:
                amostra = f_orig.read(8192)
            idx = amostra.find(b"\n")
            if idx > 0 and amostra[idx - 1:idx] == b"\r":
                eol = "\r\n"
        except Exception:
            pass
        texto_antigo = None
        try:
            with open(alvo, 'r', encoding='utf-8') as f_antes:
                texto_antigo = f_antes.read()
        except Exception:
            texto_antigo = None
        texto = (conteudo or "").replace("\r\n", "\n").replace("\r", "\n")
        if eol == "\r\n":
            texto = texto.replace("\n", "\r\n")
        with open(alvo, 'w', encoding='utf-8', newline='') as f:
            f.write(texto)
        registrar_edicao_para_contexto(alvo, texto_antigo, texto)
        return jsonify({"caminho": alvo, "status": "salvo"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
