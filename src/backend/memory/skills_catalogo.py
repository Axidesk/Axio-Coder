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

from src.backend.memory import skills_dependencias
from src.backend.memory.skills import _separar_cabecalho, importar_skill, nome_de_skill, pasta_skills

BASE = "https://agentskills.codes/api/v1/skills"
DESCARGA = "https://agentskills.codes/api/skills/download/{id}"
CACHE_SEGUNDOS = 300

_cache = {}

_RE_NAME = re.compile(r"^name:\s*(.+)$", re.M)
_RE_LINK = re.compile(r"^https?://", re.I)
_RE_GITHUB = re.compile(r"^https?://(?:www\.)?github\.com/([^/]+)/([^/#?]+)", re.I)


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


def _importar_com_colisao(pasta, sufixo="", autor=""):
    try:
        return importar_skill(pasta, autor=autor)
    except ValueError as erro:
        if "ja existe" not in str(erro) or not sufixo:
            raise
        if not _renomear(pasta, sufixo):
            raise
        return importar_skill(pasta, autor=autor)


def instalar_dependencias(nome):
    """Instala as bibliotecas que os scripts da skill pedem; nunca levanta."""
    return skills_dependencias.instalar_da_skill(os.path.join(pasta_skills(criar=False) or "", str(nome or "")))


def _juntar_notas(*notas):
    return " | ".join(nota for nota in notas if nota)


def instalar_do_catalogo(id_skill, autor=""):
    try:
        identidade = int(id_skill)
    except (TypeError, ValueError):
        raise ValueError("id de skill invalido")
    conteudo = _pedir(DESCARGA.format(id=identidade), bruto=True)
    temporaria = tempfile.mkdtemp(prefix="axio-skill-")
    try:
        _extrair_seguro(conteudo, temporaria)
        relatorio = _completar_do_repositorio(temporaria, _campos_da_skill(temporaria))
        nome = _importar_com_colisao(temporaria, nome_de_skill(autor) or "catalogo", autor)
        dependencias = instalar_dependencias(nome)
        return {"nome": nome, "ficheiros": relatorio["ficheiros"],
                "nota": _juntar_notas(relatorio["nota"], dependencias["nota"])}
    finally:
        shutil.rmtree(temporaria, ignore_errors=True)


def _nome_do_link(url):
    caminho = urllib.parse.urlparse(url).path
    partes = [parte for parte in caminho.split("/") if parte]
    base = partes[-1] if partes else ""
    if base.lower().endswith(".md"):
        base = base[:-3]
        if base.strip().lower() == "skill" and len(partes) > 1:
            base = partes[-2]
    return nome_de_skill(base or "skill")


def _achar_skill(raiz):
    achados = []
    for actual, pastas, ficheiros in os.walk(raiz):
        pastas[:] = [p for p in pastas if p not in (".git", "node_modules", "__pycache__")]
        if "SKILL.md" in ficheiros:
            achados.append(actual)
    if not achados:
        raise ValueError("o link nao traz nenhum SKILL.md")
    achados.sort(key=lambda caminho: (caminho.count(os.sep), len(caminho)))
    return achados[0]


def _baixar_github(dono, repositorio):
    repositorio = repositorio[:-4] if repositorio.lower().endswith(".git") else repositorio
    ramo = "main"
    try:
        ramo = _pedir("https://api.github.com/repos/%s/%s" % (dono, repositorio)).get("default_branch") or "main"
    except Exception:
        pass
    return _pedir(
        "https://codeload.github.com/%s/%s/zip/refs/heads/%s" % (dono, repositorio, ramo),
        bruto=True,
    )


def instalar_de_link(texto):
    """Instala uma skill a partir de um link: SKILL.md solto, .zip ou repositorio do GitHub. Devolve {nome, nota}."""
    url = (texto or "").strip()
    if not _RE_LINK.match(url):
        raise ValueError("nao e um link http(s)")
    partes_url = urllib.parse.urlparse(url)
    caminho = partes_url.path.lower()
    autor = partes_url.hostname or ""
    temporaria = tempfile.mkdtemp(prefix="axio-skill-")
    try:
        if caminho.endswith(".md"):
            bruto = _pedir(url, bruto=True).decode("utf-8", "replace")
            if not bruto.strip():
                raise ValueError("o link veio vazio")
            campos, _corpo = _separar_cabecalho(bruto)
            if not (campos.get("name") or "").strip():
                bruto = (
                    "---\nname: %s\ndescription: Importada do link %s\n---\n\n" % (_nome_do_link(url), url)
                    + bruto
                )
            with open(os.path.join(temporaria, "SKILL.md"), "w", encoding="utf-8") as fh:
                fh.write(bruto)
            nome = _importar_com_colisao(temporaria, "link", autor)
            return {"nome": nome, "nota": instalar_dependencias(nome)["nota"]}
        casamento = _RE_GITHUB.match(url)
        if casamento:
            bruto = _baixar_github(casamento.group(1), casamento.group(2))
            sufixo = nome_de_skill(casamento.group(1))
        elif caminho.endswith(".zip"):
            bruto = _pedir(url, bruto=True)
            sufixo = _nome_do_link(url)
        else:
            raise ValueError("so sei instalar de um SKILL.md, de um .zip ou de um repositorio do GitHub")
        _extrair_seguro(bruto, temporaria)
        nome = _importar_com_colisao(_achar_skill(temporaria), sufixo, autor)
        return {"nome": nome, "nota": instalar_dependencias(nome)["nota"]}
    finally:
        shutil.rmtree(temporaria, ignore_errors=True)


def _campos_da_skill(pasta):
    caminho = os.path.join(pasta, "SKILL.md")
    if not os.path.isfile(caminho):
        return {}
    with open(caminho, "r", encoding="utf-8") as fh:
        campos, _corpo = _separar_cabecalho(fh.read())
    return campos


def _subpasta_do_repositorio(extraida, caminho):
    procurado = [p for p in caminho.split("/") if p]
    if procurado:
        for atual, pastas, ficheiros in os.walk(extraida):
            pastas[:] = [p for p in pastas if p not in (".git", "node_modules", "__pycache__")]
            relativo = os.path.relpath(atual, extraida).replace(os.sep, "/").split("/")
            if relativo[-len(procurado):] == procurado and "SKILL.md" in ficheiros:
                return atual
    return _achar_skill(extraida)


def _copiar_sem_skill(origem, destino):
    copiados = []
    for atual, pastas, ficheiros in os.walk(origem):
        pastas[:] = [p for p in pastas if p not in (".git", "__pycache__", "node_modules")]
        relativo = os.path.relpath(atual, origem)
        pasta_alvo = destino if relativo == "." else os.path.join(destino, relativo)
        for nome in ficheiros:
            if relativo == "." and nome == "SKILL.md":
                continue
            os.makedirs(pasta_alvo, exist_ok=True)
            shutil.copy2(os.path.join(atual, nome), os.path.join(pasta_alvo, nome))
            copiados.append(nome if relativo == "." else os.path.join(relativo, nome))
    return copiados


def _completar_do_repositorio(pasta, campos):
    """O catalogo entrega o SKILL.md sozinho; a receita costuma viver em scripts/ ao lado."""
    nada = {"ficheiros": 0, "nota": ""}
    if [n for n in os.listdir(pasta) if n != "SKILL.md"]:
        return nada
    fonte = str(campos.get("source") or "")
    casamento = _RE_GITHUB.match(fonte)
    if not casamento:
        return nada
    partes = urllib.parse.urlparse(fonte).path.strip("/").split("/")
    caminho = "/".join(partes[4:]) if len(partes) >= 5 and partes[2] == "tree" else ""
    extraida = tempfile.mkdtemp(prefix="axio-skill-repo-")
    try:
        conteudo = _baixar_github(casamento.group(1), casamento.group(2))
        _extrair_seguro(conteudo, extraida)
        copiados = _copiar_sem_skill(_subpasta_do_repositorio(extraida, caminho), pasta)
        if not copiados:
            return {"ficheiros": 0, "nota": "o repositorio de origem nao trouxe ficheiros ao lado do SKILL.md"}
        return {"ficheiros": len(copiados), "nota": ""}
    except Exception as erro:
        return {"ficheiros": 0, "nota": "nao consegui buscar os scripts ao repositorio de origem (%s)" % erro}
    finally:
        shutil.rmtree(extraida, ignore_errors=True)
