import os
import threading
import time

from src.backend.memory.store import garantir_pasta_knowledge, nome_arquivo_seguro

_CACHE = {"pasta": "", "quando": 0.0, "notas": None}
_CACHE_SEGUNDOS = 5.0
_CACHE_TRAVA = threading.Lock()
_CACHE_LIDAS = {}
_CACHE_LIDAS_MAX = 300


def invalidar_cache():
    with _CACHE_TRAVA:
        _CACHE["notas"] = None


def _pasta():
    return garantir_pasta_knowledge()


def _caminho(titulo):
    pasta = _pasta()
    if not pasta:
        raise ValueError("nenhum projeto aberto")
    return os.path.join(pasta, nome_arquivo_seguro(str(titulo or "")) + ".md")


def listar(forcar=False):
    pasta = _pasta()
    if not pasta or not os.path.isdir(pasta):
        return []
    agora = time.time()
    with _CACHE_TRAVA:
        guardadas = _CACHE["notas"]
        if (not forcar and guardadas is not None and _CACHE["pasta"] == pasta
                and agora - _CACHE["quando"] < _CACHE_SEGUNDOS):
            return guardadas
    notas = []
    try:
        entradas = list(os.scandir(pasta))
    except OSError:
        return []
    for entrada in entradas:
        if not entrada.name.endswith(".md"):
            continue
        try:
            info = entrada.stat()
        except OSError:
            continue
        notas.append({
            "titulo": entrada.name[:-3],
            "data": time.strftime("%d/%m/%Y", time.localtime(info.st_mtime)),
            "quando": info.st_mtime,
            "kb": round(info.st_size / 1024, 1),
        })
    notas.sort(key=lambda n: n["quando"], reverse=True)
    with _CACHE_TRAVA:
        _CACHE.update({"pasta": pasta, "quando": agora, "notas": notas})
    return notas


def resumo():
    notas = listar()
    return {
        "notas": len(notas),
        "kb": round(sum(n["kb"] for n in notas), 1),
        "descricao": "Notas que eu escrevo sobre o projeto, lembradas nas conversas seguintes.",
        "caminho": _pasta(),
    }


def ler(titulo):
    caminho = _caminho(titulo)
    try:
        st = os.stat(caminho)
    except OSError:
        raise FileNotFoundError("nota nao encontrada")
    assinatura = (st.st_mtime_ns, st.st_size)
    guardada = _CACHE_LIDAS.get(caminho)
    if guardada is not None and guardada[0] == assinatura:
        return guardada[1]
    with open(caminho, "r", encoding="utf-8") as f:
        texto = f.read()
    if len(_CACHE_LIDAS) >= _CACHE_LIDAS_MAX:
        _CACHE_LIDAS.clear()
    _CACHE_LIDAS[caminho] = (assinatura, texto)
    return texto


def gravar(titulo, conteudo):
    titulo = str(titulo or "").strip()
    if not titulo:
        raise ValueError("titulo vazio")
    caminho = _caminho(titulo)
    texto = str(conteudo if conteudo is not None else "")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)
    invalidar_cache()
    from src.backend.memory.vector import salvar_memoria_no_vetor
    return {"vetor": str(salvar_memoria_no_vetor(titulo, texto))}
