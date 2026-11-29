import io
import json
import os
import re
import shutil
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile

from src.backend.memory.skills import importar_skill, nome_de_skill

BASE = "https://agentskills.codes/api/v1/skills"
DESCARGA = "https://agentskills.codes/api/skills/download/{id}"
CACHE_SEGUNDOS = 300

_cache = {}

_RE_NAME = re.compile(r"^name:\s*(.+)$", re.M)


def _pedir(url, bruto=False):
    pedido = urllib.request.Request(
        url,
        headers={"User-Agent": "Axio/1.0", "Accept": "application/json"},
    )
    with urllib.request.urlopen(pedido, timeout=25) as resposta:
        conteudo = resposta.read()
    if bruto:
        return conteudo
    return json.loads(conteudo.decode("utf-8", "replace"))


def _normalizar(item):
    return {
        "id": item.get("id"),
        "slug": item.get("slug") or "",
        "nome": nome_de_skill(item.get("name") or item.get("slug") or ""),
        "titulo": item.get("name") or item.get("slug") or "",
        "autor": item.get("author") or "",
        "descricao": item.get("description") or "",
        "categoria": item.get("category") or "",
        "instalacoes": item.get("installs") or 0,
    }


def buscar(termo="", categoria="", limite=30, offset=0):
    termo = (termo or "").strip()
    limite = max(1, min(int(limite or 30), 100))
    offset = max(0, int(offset or 0))
    chave = (termo.lower(), categoria or "", limite, offset)
    agora = time.time()
    guardado = _cache.get(chave)
    if guardado and agora - guardado[0] < CACHE_SEGUNDOS:
        return guardado[1]

    parametros = {"limit": str(limite), "offset": str(offset)}
    if termo:
        parametros["q"] = termo
    if categoria:
        parametros["cat"] = categoria
    dados = _pedir(BASE + "?" + urllib.parse.urlencode(parametros))
    skills = [_normalizar(item) for item in (dados.get("skills") or [])]
    total = int(dados.get("total") or 0)
    seguinte = offset + len(skills)
    resultado = {
        "skills": skills,
        "total": total,
        "proximo": seguinte if (skills and seguinte < total) else 0,
    }
    _cache[chave] = (agora, resultado)
    return resultado


def _extrair_seguro(conteudo, destino):
    raiz = os.path.realpath(destino)
    with zipfile.ZipFile(io.BytesIO(conteudo)) as pacote:
        for info in pacote.infolist():
            partes = [
                parte for parte in info.filename.replace("\\", "/").split("/")
                if parte not in ("", ".", "..")
            ]
            if not partes:
                continue
            alvo = os.path.realpath(os.path.join(raiz, *partes))
            if not alvo.startswith(raiz + os.sep):
                continue
            if info.is_dir():
                os.makedirs(alvo, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(alvo), exist_ok=True)
            with pacote.open(info) as origem, open(alvo, "wb") as saida:
                shutil.copyfileobj(origem, saida)


def _renomear(destino, sufixo):
    caminho = os.path.join(destino, "SKILL.md")
    if not os.path.isfile(caminho):
        return False
    with open(caminho, "r", encoding="utf-8") as fh:
        texto = fh.read()
    casamento = _RE_NAME.search(texto)
    if not casamento:
        return False
    atual = casamento.group(1).strip().strip('"').strip("'")
    novo = nome_de_skill(f"{atual}-{sufixo}")
    with open(caminho, "w", encoding="utf-8") as fh:
        fh.write(texto[:casamento.start(1)] + novo + texto[casamento.end(1):])
    return True


def instalar_do_catalogo(id_skill, sufixo=""):
    try:
        identidade = int(id_skill)
    except (TypeError, ValueError):
        raise ValueError("id de skill invalido")
    conteudo = _pedir(DESCARGA.format(id=identidade), bruto=True)
    temporaria = tempfile.mkdtemp(prefix="axio-skill-")
    try:
        _extrair_seguro(conteudo, temporaria)
        try:
            return importar_skill(temporaria, ligada=False)
        except ValueError as erro:
            if "ja existe" not in str(erro) or not sufixo:
                raise
            if not _renomear(temporaria, sufixo):
                raise
            return importar_skill(temporaria, ligada=False)
    finally:
        shutil.rmtree(temporaria, ignore_errors=True)
