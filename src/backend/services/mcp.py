import json
import os
import shlex
import time
import urllib.parse
import urllib.request

from src.backend.config import caminho_data
from src.backend.services.mcp_cliente import achar_executavel
from src.backend.state import nome_do_projeto_atual

REGISTRO = "https://registry.modelcontextprotocol.io"
PAGINA_PADRAO = 30
VALIDADE_DO_CACHE = 300
TEMPO_LIMITE = 20

_RUNTIME_POR_TIPO = {"npm": "npx", "pypi": "uvx", "oci": "docker"}

_EXECUTAVEIS = (
    "npx", "uvx", "docker", "python", "python3", "node", "deno", "bun",
    "cmd", "powershell", "pwsh",
)

_cache = {}
_runtimes = (0.0, {})


def _ficheiro():
    from src.backend.state import caminho_estado_projeto, no_diretorio_do_axio
    if no_diretorio_do_axio():
        return caminho_data("mcp.json")
    return caminho_estado_projeto("mcp.json") or caminho_data("mcp.json")


def caminho_do_mcp():
    return _ficheiro()


def _vazio():
    return {"travada": False, "servidores": []}


def _ler():
    caminho = _ficheiro()
    if not os.path.isfile(caminho):
        return _vazio()
    try:
        with open(caminho, "r", encoding="utf-8") as fh:
            dados = json.load(fh)
    except (OSError, ValueError):
        return _vazio()
    if not isinstance(dados, dict):
        return _vazio()
    dados.setdefault("travada", False)
    dados.setdefault("servidores", [])
    return dados


def _gravar(dados):
    caminho = _ficheiro()
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as fh:
        json.dump(dados, fh, ensure_ascii=False, indent=2)


def esta_travada():
    return bool(_ler().get("travada"))


def definir_travada(travada):
    dados = _ler()
    dados["travada"] = bool(travada)
    _gravar(dados)
    return dados["travada"]


def runtimes_disponiveis():
    global _runtimes
    agora = time.time()
    if not _runtimes[1] or agora - _runtimes[0] > 60:
        _runtimes = (agora, {nome: bool(achar_executavel(nome)) for nome in ("npx", "uvx", "docker")})
    return dict(_runtimes[1])


def _pedir(parametros):
    endereco = REGISTRO + "/v0.1/servers?" + urllib.parse.urlencode(parametros)
    pedido = urllib.request.Request(
        endereco,
        headers={"User-Agent": "axio-mcp/1.0", "Accept": "application/json"},
    )
    with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
        return json.loads(resposta.read().decode("utf-8"))


def _comando_do_pacote(pacote, tipo, runtime):
    identificador = pacote.get("identifier") or ""
    versao = pacote.get("version") or ""
    if not identificador:
        return []
    if tipo == "npm":
        alvo = f"{identificador}@{versao}" if versao else identificador
        base = [runtime or "npx", "-y", alvo]
    elif tipo == "pypi":
        base = [runtime or "uvx", identificador]
    elif tipo == "oci":
        imagem = identificador + (f":{versao}" if versao else "")
        base = [runtime or "docker", "run", "-i", "--rm", imagem]
    else:
        return []
    for argumento in (pacote.get("packageArguments") or []) + (pacote.get("runtimeArguments") or []):
        if argumento.get("type") == "named":
            base.extend([str(argumento.get("name") or ""), str(argumento.get("value") or "")])
            continue
        valor = argumento.get("value")
        if valor not in (None, ""):
            base.append(str(valor))
    return base


def _ambiente_do_pacote(pacote):
    saida = []
    for variavel in pacote.get("environmentVariables") or []:
        nome = variavel.get("name")
        if not nome:
            continue
        saida.append({
            "nome": nome,
            "descricao": variavel.get("description") or "",
            "obrigatoria": bool(variavel.get("isRequired")),
            "secreta": bool(variavel.get("isSecret")),
            "valor": variavel.get("default") or "",
        })
    return saida


def _empacotar(servidor):
    remotos = servidor.get("remotes") or []
    if remotos:
        remoto = remotos[0]
        return {
            "transporte": remoto.get("type") or "http",
            "url": remoto.get("url") or "",
            "comando": [],
            "runtime": "",
            "ambiente": [],
            "motivo": "",
        }
    pacotes = servidor.get("packages") or []
    if not pacotes:
        return {
            "transporte": "",
            "url": "",
            "comando": [],
            "runtime": "",
            "ambiente": [],
            "motivo": "nao declara pacote nem url",
        }
    pacote = pacotes[0]
    tipo = (pacote.get("registryType") or "").lower()
    runtime = (pacote.get("runtimeHint") or "").lower() or _RUNTIME_POR_TIPO.get(tipo, "")
    transporte = (pacote.get("transport") or {}).get("type") or "stdio"
    comando = _comando_do_pacote(pacote, tipo, runtime)
    return {
        "transporte": transporte,
        "url": "",
        "comando": comando,
        "runtime": runtime,
        "ambiente": _ambiente_do_pacote(pacote),
        "motivo": "" if comando else f"formato {tipo or '?'} nao suportado daqui",
    }


def _icone(servidor):
    for icone in servidor.get("icons") or []:
        marca = ((icone or {}).get("src") or "").strip()
        if marca.startswith(("https://", "http://", "data:image/")):
            return marca
    return ""


def _normalizar(item):
    servidor = item.get("server") or {}
    nome = servidor.get("name") or ""
    if not nome:
        return None
    meta = (item.get("_meta") or {}).get("io.modelcontextprotocol.registry/official") or {}
    if meta.get("isLatest") is False:
        return None
    empacotado = _empacotar(servidor)
    return {
        "nome": nome,
        "titulo": servidor.get("title") or nome,
        "descricao": servidor.get("description") or "",
        "versao": servidor.get("version") or "",
        "website": servidor.get("websiteUrl") or "",
        "repositorio": (servidor.get("repository") or {}).get("url") or "",
        "icone": _icone(servidor),
        "publicado": meta.get("publishedAt") or "",
        "transporte": empacotado.get("transporte") or "",
        "url": empacotado.get("url") or "",
        "comando": empacotado.get("comando") or [],
        "runtime": empacotado.get("runtime") or "",
        "ambiente": empacotado.get("ambiente") or [],
        "motivo": empacotado.get("motivo") or "",
        "instalavel": bool(empacotado.get("comando") or empacotado.get("url")),
    }


def buscar(termo="", cursor="", limite=PAGINA_PADRAO):
    termo = (termo or "").strip()
    alvo = max(1, min(int(limite), 100))
    chave = (termo.lower(), cursor or "", alvo)
    agora = time.time()
    guardado = _cache.get(chave)
    if guardado and agora - guardado[0] < VALIDADE_DO_CACHE:
        return guardado[1]
    vistos = {}
    cursor_atual = cursor or ""
    proximo = ""
    while True:
        parametros = {"limit": 100}
        if termo:
            parametros["search"] = termo
        if cursor_atual:
            parametros["cursor"] = cursor_atual
        bruto = _pedir(parametros)
        for item in bruto.get("servers") or []:
            normalizado = _normalizar(item)
            if normalizado and normalizado["nome"] not in vistos:
                vistos[normalizado["nome"]] = normalizado
        proximo = (bruto.get("metadata") or {}).get("nextCursor") or ""
        if len(vistos) >= alvo or not proximo or proximo == cursor_atual:
            break
        cursor_atual = proximo
    resultado = {
        "servidores": list(vistos.values()),
        "proximo": proximo,
        "termo": termo,
    }
    _cache[chave] = (agora, resultado)
    return resultado


def _dividir(texto):
    try:
        partes = shlex.split(texto, posix=False)
    except ValueError:
        partes = texto.split()
    saida = []
    for parte in partes:
        if len(parte) > 1 and parte[0] == parte[-1] and parte[0] in "\"'":
            parte = parte[1:-1]
        if parte:
            saida.append(parte)
    return saida


def _manual(nome, titulo, descricao, transporte, url="", comando=None):
    comando = comando or []
    return {
        "nome": nome,
        "titulo": titulo,
        "descricao": descricao,
        "versao": "",
        "website": url,
        "repositorio": "",
        "icone": "",
        "publicado": "",
        "transporte": transporte,
        "url": url,
        "comando": comando,
        "runtime": comando[0] if comando else "",
        "ambiente": [],
        "motivo": "",
        "instalavel": True,
        "manual": True,
    }


def _de_url(url):
    partes = urllib.parse.urlsplit(url)
    caminho = (partes.path or "").rstrip("/")
    return _manual(
        f"url:{partes.netloc}{caminho}",
        partes.netloc + caminho,
        "Servidor MCP remoto adicionado a mao pelo endereco.",
        "streamable-http",
        url=url,
    )


def _de_comando(texto):
    comando = _dividir(texto)
    if not comando:
        return None
    return _manual(
        "comando:" + " ".join(comando[:2]),
        " ".join(comando[:3]),
        "Servidor MCP local adicionado a mao pelo comando.",
        "stdio",
        comando=comando,
    )


def interpretar(termo):
    termo = (termo or "").strip()
    if not termo or len(termo) < 4:
        return []
    if termo.startswith(("http://", "https://")):
        partes = urllib.parse.urlsplit(termo)
        if not partes.netloc:
            return []
        return [_de_url(termo)]
    if " " in termo and termo.split()[0].lower() in _EXECUTAVEIS:
        achado = _de_comando(termo)
        return [achado] if achado else []
    if termo.startswith("@") and "/" in termo and " " not in termo:
        achado = _de_comando("npx -y " + termo)
        return [achado] if achado else []
    return []


def procurar(nome):
    nome = (nome or "").strip()
    if not nome:
        return None
    achados = buscar(nome, limite=100).get("servidores") or []
    for item in achados:
        if item["nome"] == nome:
            return item
    for item in achados:
        if item["nome"].lower() == nome.lower():
            return item
    return None


def listar_instalados():
    return _ler().get("servidores") or []


def obter(nome):
    for servidor in listar_instalados():
        if servidor.get("nome") == (nome or "").strip():
            return servidor
    return None


def _fundir_ambiente(antigo, novo):
    valores = {v.get("nome"): v.get("valor") for v in (antigo or []) if v.get("nome")}
    saida = []
    for variavel in novo or []:
        copia = dict(variavel)
        guardado = valores.get(variavel.get("nome"))
        if guardado:
            copia["valor"] = guardado
        saida.append(copia)
    return saida


def instalar(servidor):
    nome = (servidor or {}).get("nome") or ""
    if not nome:
        raise ValueError("servidor sem nome")
    if not servidor.get("instalavel"):
        raise ValueError(f"{nome} nao declara comando nem url de instalacao")
    dados = _ler()
    anterior = next((s for s in dados["servidores"] if s.get("nome") == nome), None)
    novo = dict(servidor)
    novo["ligado"] = True if anterior is None else bool(anterior.get("ligado", True))
    novo["ambiente"] = _fundir_ambiente((anterior or {}).get("ambiente"), servidor.get("ambiente"))
    novo["argumentos"] = (anterior or {}).get("argumentos") or servidor.get("argumentos") or []
    novo["token"] = (anterior or {}).get("token") or servidor.get("token") or ""
    novo["oauth"] = (anterior or {}).get("oauth") or servidor.get("oauth") or None
    novo["projeto"] = (anterior or {}).get("projeto") or nome_do_projeto_atual()
    novo["instalado_em"] = time.strftime("%Y-%m-%d %H:%M:%S")
    restantes = [s for s in dados["servidores"] if s.get("nome") != nome]
    restantes.append(novo)
    dados["servidores"] = sorted(
        restantes,
        key=lambda s: (s.get("titulo") or s.get("nome") or "").lower(),
    )
    _gravar(dados)
    return novo


def remover(nome):
    nome = (nome or "").strip()
    dados = _ler()
    antes = len(dados["servidores"])
    dados["servidores"] = [s for s in dados["servidores"] if s.get("nome") != nome]
    if len(dados["servidores"]) == antes:
        return False
    _gravar(dados)
    return True


def definir_ligado(nome, ligado):
    dados = _ler()
    for servidor in dados["servidores"]:
        if servidor.get("nome") == (nome or "").strip():
            servidor["ligado"] = bool(ligado)
            _gravar(dados)
            return bool(ligado)
    raise ValueError(f"mcp nao instalado: {nome}")


def definir_configuracao(nome, argumentos, valores):
    dados = _ler()
    for servidor in dados["servidores"]:
        if servidor.get("nome") != (nome or "").strip():
            continue
        if argumentos is not None:
            servidor["argumentos"] = [str(a) for a in argumentos if str(a).strip()]
        for variavel in servidor.get("ambiente") or []:
            if variavel.get("nome") in (valores or {}):
                variavel["valor"] = valores[variavel["nome"]]
        _gravar(dados)
        return servidor
    raise ValueError(f"mcp nao instalado: {nome}")


def definir_ambiente(nome, valores):
    dados = _ler()
    for servidor in dados["servidores"]:
        if servidor.get("nome") != (nome or "").strip():
            continue
        for variavel in servidor.get("ambiente") or []:
            if variavel.get("nome") in (valores or {}):
                variavel["valor"] = valores[variavel["nome"]]
        _gravar(dados)
        return servidor
    raise ValueError(f"mcp nao instalado: {nome}")


def definir_credencial(nome, token=None, oauth=None):
    dados = _ler()
    for servidor in dados["servidores"]:
        if servidor.get("nome") != (nome or "").strip():
            continue
        if token is not None:
            servidor["token"] = str(token or "").strip()
        if oauth is not None:
            servidor["oauth"] = oauth
        _gravar(dados)
        return servidor
    raise ValueError(f"mcp nao instalado: {nome}")


def _servidores_ligados_de_uma_pasta(pasta):
    caminho = os.path.join(pasta, ".axio", "mcp.json")
    try:
        with open(caminho, "r", encoding="utf-8") as fh:
            dados = json.load(fh)
    except (OSError, ValueError):
        return []
    servidores = dados.get("servidores") if isinstance(dados, dict) else None
    saida = []
    for servidor in servidores or []:
        if not isinstance(servidor, dict) or not servidor.get("ligado"):
            continue
        saida.append({
            "nome": servidor.get("nome") or "",
            "titulo": servidor.get("titulo") or servidor.get("nome") or "",
            "transporte": servidor.get("transporte") or "?",
        })
    return saida


def mcps_dos_outros_projetos():
    """MCPs ligados nas pastas dos outros projetos - visiveis no Axio, so para saber que existem."""
    from src.backend.config import APP_ROOT
    from src.backend.state import projetos_ja_abertos, no_diretorio_do_axio
    if not no_diretorio_do_axio():
        return []
    aqui = os.path.normcase(os.path.abspath(APP_ROOT))
    grupos = []
    for pasta in projetos_ja_abertos():
        if os.path.normcase(os.path.abspath(pasta)) == aqui:
            continue
        itens = _servidores_ligados_de_uma_pasta(pasta)
        if itens:
            grupos.append((
                os.path.basename(pasta.rstrip("\\/")),
                itens,
                os.path.join(pasta, ".axio", "mcp.json"),
            ))
    return grupos


def bloco():
    servidores = listar_instalados()
    cadeado = "FECHADO - a biblioteca e decisao do utilizador" if esta_travada() else "ABERTO - posso instalar e remover sozinho"
    linhas = [
        f"MCPs INSTALADOS: {len(servidores)}. Cadeado {cadeado}.",
        "USO: quando o pedido envolver um servico ou programa desta lista (ex.: ElevenLabs, Blender, Unreal, "
        "Upload-Post), use-o ANTES de escrever automacao propria: tool_mcp(servidor=...) sem 'ferramenta' "
        "lista as ferramentas dele; com 'ferramenta' chama. Se faltar o MCP do programa, procurar e "
        "instalar (tool_buscar_mcp / tool_instalar_mcp) antes de automatizar por conta propria.",
    ]
    for servidor in servidores[:12]:
        estado = "ligado" if servidor.get("ligado") else "desligado"
        marca = ""
        if servidor.get("url") and not servidor.get("token"):
            marca = ", SEM LOGIN (responde 401 ate entrar)"
        linhas.append(
            f"- {servidor.get('titulo') or servidor.get('nome')} [{servidor.get('nome')}] {estado}, "
            f"{servidor.get('transporte') or '?'}{marca}"
        )
    if len(servidores) > 12:
        linhas.append(f"- (+{len(servidores) - 12} nao listados)")
    outros = mcps_dos_outros_projetos()
    if outros:
        linhas.append(
            "MCPs LIGADOS NOUTROS PROJETOS (existem e podem ser chamados com tool_mcp quando o pedido for "
            "daquele assunto; cada um vive no mcp.json do seu projeto):"
        )
        for projeto, itens, caminho in outros:
            nomes = ", ".join(
                f"{i['titulo']} [{i['nome']}] ({i['transporte']})" for i in itens
            )
            linhas.append(f"- [{projeto}] {nomes} | {caminho}")
    return "\n".join(linhas)
