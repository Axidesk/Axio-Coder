import base64
import hashlib
import html
import json
import os
import re
import secrets
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TEMPO_LIMITE = 20
PORTAS = (33418, 33419, 33420, 33421, 33422, 33423)
CLIENTE_CIMD = (
    "https://cdn.jsdelivr.net/gh/Axidesk/Axio-Coder@mcp-cliente/docs/mcp-cliente-axio.json"
)

_fluxos = {}


class ErroOauth(Exception):
    pass


def _json(endereco):
    pedido = urllib.request.Request(
        endereco,
        headers={"Accept": "application/json", "User-Agent": "axio-mcp/1.0"},
    )
    with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
        return json.loads(resposta.read().decode("utf-8"))


def _json_post(endereco, corpo):
    pedido = urllib.request.Request(
        endereco,
        data=json.dumps(corpo).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "axio-mcp/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
        return json.loads(resposta.read().decode("utf-8"))


def _tentar_json(endereco):
    try:
        return _json(endereco)
    except Exception:
        return None


def _do_desafio(desafio):
    achado = re.search(r'resource_metadata="([^"]+)"', desafio or "")
    return achado.group(1) if achado else ""


def desafio_do_servidor(url_servidor):
    corpo = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "axio", "version": "1.0"},
        },
    }).encode("utf-8")
    pedido = urllib.request.Request(
        url_servidor,
        data=corpo,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
    )
    try:
        with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
            return resposta.status == 401, resposta.headers.get("WWW-Authenticate") or ""
    except urllib.error.HTTPError as e:
        return e.code == 401, e.headers.get("WWW-Authenticate") or ""
    except urllib.error.URLError as e:
        raise ErroOauth(f"nao alcancei {url_servidor}: {e.reason}")


def metadados_do_recurso(url_servidor):
    _, desafio = desafio_do_servidor(url_servidor)
    partes = urllib.parse.urlsplit(url_servidor)
    raiz = f"{partes.scheme}://{partes.netloc}"
    caminho = partes.path.rstrip("/")
    candidatos = []
    direto = _do_desafio(desafio)
    if direto:
        candidatos.append(direto)
    if caminho:
        candidatos.append(raiz + "/.well-known/oauth-protected-resource" + caminho)
    candidatos.append(raiz + "/.well-known/oauth-protected-resource")
    for endereco in candidatos:
        meta = _tentar_json(endereco)
        if isinstance(meta, dict) and meta.get("authorization_servers"):
            return meta
    raise ErroOauth(
        "este servidor nao publica os metadados OAuth (nao da para entrar pelo navegador); "
        "se ele tiver uma chave de API, cola-a em Configurar"
    )


def metadados_da_autorizacao(emissor):
    partes = urllib.parse.urlsplit(emissor)
    raiz = f"{partes.scheme}://{partes.netloc}"
    caminho = partes.path.rstrip("/")
    tentativas = []
    if caminho:
        tentativas.append(raiz + "/.well-known/oauth-authorization-server" + caminho)
        tentativas.append(raiz + "/.well-known/openid-configuration" + caminho)
        tentativas.append(raiz + caminho + "/.well-known/openid-configuration")
    tentativas.append(raiz + "/.well-known/oauth-authorization-server")
    tentativas.append(raiz + "/.well-known/openid-configuration")
    for endereco in tentativas:
        meta = _tentar_json(endereco)
        if isinstance(meta, dict) and meta.get("authorization_endpoint"):
            meta["_emissor"] = emissor
            return meta
    raise ErroOauth("nao encontrei os endpoints OAuth de " + emissor)


def _pkce():
    verificador = base64.urlsafe_b64encode(secrets.token_bytes(48)).decode().rstrip("=")
    resumo = hashlib.sha256(verificador.encode("ascii")).digest()
    return verificador, base64.urlsafe_b64encode(resumo).decode().rstrip("=")


def registrar(meta, redirecionar):
    endereco = meta.get("registration_endpoint")
    if not endereco:
        if meta.get("client_id_metadata_document_supported"):
            return {"client_id": CLIENTE_CIMD}
        raise ErroOauth(
            "este servidor nao aceita registo automatico de cliente; "
            "cola a chave em Configurar"
        )
    corpo = {
        "client_name": "Axio",
        "redirect_uris": [redirecionar],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
    }
    try:
        registo = _json_post(endereco, corpo)
    except urllib.error.HTTPError as e:
        detalhe = e.read().decode("utf-8", "replace")[:200]
        raise ErroOauth(f"o registo do cliente falhou (HTTP {e.code}): {detalhe}")
    if not registo.get("client_id"):
        raise ErroOauth("o registo do cliente nao devolveu client_id")
    return registo


def _pagina(titulo, texto):
    return (
        "<!doctype html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
        f"<title>{html.escape(titulo)}</title><style>"
        "body{margin:0;height:100vh;display:grid;place-items:center;background:#0f1115;"
        "color:#e9edf2;font:16px/1.5 system-ui,Segoe UI,sans-serif}"
        "div{max-width:460px;padding:36px;text-align:center}"
        "h1{font-size:1.15rem;font-weight:600;margin:0 0 10px}"
        "p{margin:0;color:#9aa4b2;font-size:.92rem}"
        "</style></head><body><div>"
        f"<h1>{html.escape(titulo)}</h1><p>{html.escape(texto)}</p>"
        "</div></body></html>"
    )


class _Receptor(BaseHTTPRequestHandler):
    def do_GET(self):
        partes = urllib.parse.urlsplit(self.path)
        if partes.path != "/callback":
            self.send_response(404)
            self.end_headers()
            return
        consulta = urllib.parse.parse_qs(partes.query)
        codigo = (consulta.get("code") or [""])[0]
        erro = (consulta.get("error") or [""])[0]
        descricao = (consulta.get("error_description") or [""])[0]
        estado = (consulta.get("state") or [""])[0]
        self.server.guardar(codigo, erro, descricao, estado)
        if erro:
            corpo = _pagina("Login recusado", descricao or erro)
        else:
            corpo = _pagina("Login concluido", "Pode voltar ao Axio. Esta janela ja pode ser fechada.")
        dados = corpo.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def log_message(self, *args):
        return None


class _ServidorLocal(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        exclusivo = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
        if exclusivo is not None:
            self.socket.setsockopt(socket.SOL_SOCKET, exclusivo, 1)
        super().server_bind()

    def __init__(self, endereco, fluxo):
        super().__init__(endereco, _Receptor)
        self.fluxo = fluxo

    def guardar(self, codigo, erro, descricao, estado):
        self.fluxo.guardar(codigo, erro, descricao, estado)


class Fluxo:
    def __init__(self, nome, url_servidor):
        self.nome = nome
        self.url_servidor = url_servidor
        self.estado = secrets.token_urlsafe(24)
        self.pronto = threading.Event()
        self.travado = threading.Lock()
        self.codigo = ""
        self.erro = ""
        self.url = ""
        self.porta = 0
        self.redirecionar = ""
        self.verificador = ""
        self.meta = None
        self.registo = None
        self.servidor = None

    def fechar(self):
        servidor = self.servidor
        self.servidor = None
        if not servidor:
            return
        try:
            servidor.shutdown()
            servidor.server_close()
        except Exception:
            pass

    def guardar(self, codigo, erro, descricao, estado):
        with self.travado:
            if estado != self.estado:
                self.erro = "o estado devolvido nao confere com o pedido"
            elif erro:
                self.erro = descricao or erro
            elif not codigo:
                self.erro = "o servidor nao devolveu codigo"
            else:
                self.codigo = codigo
            self.pronto.set()


def _abrir_receptor(fluxo):
    for porta in PORTAS:
        try:
            servidor = _ServidorLocal(("127.0.0.1", porta), fluxo)
        except OSError:
            continue
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        return servidor
    raise ErroOauth("nenhuma porta livre para receber o regresso do login")


def iniciar(nome, url_servidor):
    nome = (nome or "").strip()
    if not nome:
        raise ErroOauth("servidor sem nome")
    url_servidor = (url_servidor or "").strip()
    if not url_servidor.startswith(("http://", "https://")):
        raise ErroOauth("este MCP nao e remoto; nao tem login OAuth")
    recurso = metadados_do_recurso(url_servidor)
    emissores = recurso.get("authorization_servers") or []
    if not emissores:
        raise ErroOauth("os metadados do servidor nao apontam um servidor de autorizacao")
    meta = metadados_da_autorizacao(emissores[0])
    metodos = meta.get("code_challenge_methods_supported") or []
    if "S256" not in metodos:
        raise ErroOauth(
            "o servidor de autorizacao nao declara PKCE S256 e a spec do MCP obriga a recusar"
        )
    fluxo = Fluxo(nome, url_servidor)
    fluxo.meta = meta
    fluxo.verificador, desafio = _pkce()
    servidor = _abrir_receptor(fluxo)
    fluxo.servidor = servidor
    fluxo.porta = servidor.server_address[1]
    fluxo.redirecionar = f"http://127.0.0.1:{fluxo.porta}/callback"
    try:
        fluxo.registo = registrar(meta, fluxo.redirecionar)
    except Exception:
        fluxo.fechar()
        raise
    alcances = recurso.get("scopes_supported") or meta.get("scopes_supported") or []
    parametros = {
        "response_type": "code",
        "client_id": fluxo.registo["client_id"],
        "redirect_uri": fluxo.redirecionar,
        "code_challenge": desafio,
        "code_challenge_method": "S256",
        "state": fluxo.estado,
        "resource": url_servidor,
    }
    if alcances:
        parametros["scope"] = " ".join(alcances)
    separador = "&" if "?" in meta["authorization_endpoint"] else "?"
    fluxo.url = meta["authorization_endpoint"] + separador + urllib.parse.urlencode(parametros)
    _fluxos[nome] = fluxo
    return {
        "endereco": fluxo.url,
        "porta": fluxo.porta,
        "emissor": meta.get("_emissor") or "",
        "alcances": alcances,
    }


def _trocar(fluxo):
    corpo = {
        "grant_type": "authorization_code",
        "code": fluxo.codigo,
        "redirect_uri": fluxo.redirecionar,
        "client_id": fluxo.registo["client_id"],
        "code_verifier": fluxo.verificador,
        "resource": fluxo.url_servidor,
    }
    if fluxo.registo.get("client_secret"):
        corpo["client_secret"] = fluxo.registo["client_secret"]
    pedido = urllib.request.Request(
        fluxo.meta["token_endpoint"],
        data=urllib.parse.urlencode(corpo).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "User-Agent": "axio-mcp/1.0",
        },
    )
    try:
        with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
            dados = json.loads(resposta.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detalhe = e.read().decode("utf-8", "replace")[:200]
        raise ErroOauth(f"a troca do codigo pelo token falhou (HTTP {e.code}): {detalhe}")
    if not dados.get("access_token"):
        raise ErroOauth("o servidor nao devolveu access_token")
    validade = dados.get("expires_in")
    return {
        "token": dados["access_token"],
        "refresh": dados.get("refresh_token") or "",
        "expira_em": (time.time() + float(validade)) if validade else 0,
        "token_endpoint": fluxo.meta["token_endpoint"],
        "client_id": fluxo.registo["client_id"],
        "client_secret": fluxo.registo.get("client_secret") or "",
        "alcances": dados.get("scope") or "",
    }


def renovar(credencial):
    corpo = {
        "grant_type": "refresh_token",
        "refresh_token": credencial.get("refresh") or "",
        "client_id": credencial.get("client_id") or "",
    }
    if credencial.get("client_secret"):
        corpo["client_secret"] = credencial["client_secret"]
    pedido = urllib.request.Request(
        credencial["token_endpoint"],
        data=urllib.parse.urlencode(corpo).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "User-Agent": "axio-mcp/1.0",
        },
    )
    try:
        with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
            dados = json.loads(resposta.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detalhe = e.read().decode("utf-8", "replace")[:200]
        raise ErroOauth(f"a renovacao do login falhou (HTTP {e.code}): {detalhe}")
    if not dados.get("access_token"):
        raise ErroOauth("o servidor nao devolveu um token novo")
    validade = dados.get("expires_in")
    return {
        "token": dados["access_token"],
        "refresh": dados.get("refresh_token") or credencial.get("refresh") or "",
        "expira_em": (time.time() + float(validade)) if validade else 0,
        "token_endpoint": credencial.get("token_endpoint") or "",
        "client_id": credencial.get("client_id") or "",
        "client_secret": credencial.get("client_secret") or "",
        "alcances": dados.get("scope") or credencial.get("alcances") or "",
    }


def concluir(nome, segundos=180):
    fluxo = _fluxos.get((nome or "").strip())
    if not fluxo:
        raise ErroOauth("nao ha login em curso para " + (nome or ""))
    try:
        if not fluxo.pronto.wait(segundos):
            raise ErroOauth("o login nao voltou a tempo")
        if fluxo.erro:
            raise ErroOauth(fluxo.erro)
        return _trocar(fluxo)
    finally:
        _fluxos.pop((nome or "").strip(), None)
        fluxo.fechar()


def situacao(nome):
    fluxo = _fluxos.get((nome or "").strip())
    if not fluxo:
        return {"em_curso": False, "chegou": False, "erro": ""}
    return {"em_curso": True, "chegou": fluxo.pronto.is_set(), "erro": fluxo.erro}


def cancelar(nome):
    fluxo = _fluxos.pop((nome or "").strip(), None)
    if not fluxo:
        return False
    fluxo.fechar()
    return True


