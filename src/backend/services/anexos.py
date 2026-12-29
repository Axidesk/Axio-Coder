import json
import os

from src.backend.config import APP_ROOT
from src.backend.state import estado


def _ficheiro():
    return os.path.join(APP_ROOT, "data", "pastas_anexadas.json")


def _ler():
    try:
        with open(_ficheiro(), encoding="utf-8") as fh:
            dados = json.load(fh)
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar(dados):
    try:
        tmp = _ficheiro() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(dados, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, _ficheiro())
        return True
    except OSError:
        return False


def _chave_do_projeto():
    raiz = estado.get("pasta_raiz") or ""
    if not raiz:
        return ""
    return os.path.normcase(os.path.abspath(raiz))


def _igual(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def listar():
    chave = _chave_do_projeto()
    if not chave:
        return []
    lista = _ler().get(chave) or []
    return [p for p in lista if isinstance(p, str) and p and os.path.isdir(p)]


def anexar(caminho):
    chave = _chave_do_projeto()
    if not chave:
        return None, "nao ha pasta de projeto aberta"
    pasta = os.path.abspath(str(caminho or "").strip())
    if not os.path.isdir(pasta):
        return None, f"nao e uma pasta: {pasta}"
    dados = _ler()
    lista = dados.get(chave) or []
    if not any(isinstance(p, str) and _igual(p, pasta) for p in lista):
        lista.append(pasta)
    dados[chave] = lista
    if not _gravar(dados):
        return None, "nao foi possivel gravar data/pastas_anexadas.json"
    return pasta, None


def desanexar(caminho):
    chave = _chave_do_projeto()
    if not chave:
        return False
    pasta = str(caminho or "").strip()
    if not pasta:
        return False
    dados = _ler()
    lista = dados.get(chave) or []
    nova = [p for p in lista if not (isinstance(p, str) and _igual(p, pasta))]
    if len(nova) == len(lista):
        return False
    if nova:
        dados[chave] = nova
    else:
        dados.pop(chave, None)
    _gravar(dados)
    return True


def contida_em_anexada(alvo):
    return bool(pasta_anexada_de(alvo))


def pasta_anexada_de(alvo):
    melhor = ""
    a = os.path.normcase(os.path.abspath(alvo))
    for pasta in listar():
        try:
            b = os.path.normcase(os.path.abspath(pasta))
            if os.path.commonpath([a, b]) == b and len(b) > len(melhor):
                melhor = pasta
        except ValueError:
            continue
    return melhor
