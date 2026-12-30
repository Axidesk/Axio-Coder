"""Publicacao de videos nas plataformas pelas APIs oficiais, com as credenciais no cofre."""

import json
import os
import secrets
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from src.backend.services import cofre

ID_NO_COFRE = "youtube_api"
ESCOPOS_YOUTUBE = (
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
)
_URL_TOKEN = "https://oauth2.googleapis.com/token"
_URL_AUTORIZACAO = "https://accounts.google.com/o/oauth2/v2/auth"

_oauth = {"servidor": None, "resultado": None, "endereco": ""}


def credenciais_youtube():
    """Le do cofre o cliente OAuth (conta/senha) e o refresh token (chave) do canal."""
    return {
        "client_id": cofre.obter(ID_NO_COFRE, revelar=True, campo="conta") or "",
        "client_secret": cofre.obter(ID_NO_COFRE, revelar=True, campo="senha") or "",
        "refresh_token": cofre.obter(ID_NO_COFRE, revelar=True, campo="chave") or "",
        "conta": cofre.obter(ID_NO_COFRE, revelar=True, campo="usuario") or "",
    }


def _post_formulario(url, campos, timeout=30):
    corpo = urllib.parse.urlencode(campos).encode("utf-8")
    pedido = urllib.request.Request(
        url,
        data=corpo,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "axio"},
    )
    try:
        with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
            return json.loads(resposta.read().decode("utf-8") or "{}"), ""
    except urllib.error.HTTPError as erro:
        texto = erro.read().decode("utf-8", "replace")
        try:
            dados = json.loads(texto)
            return None, f"{dados.get('error')}: {dados.get('error_description') or texto[:200]}"
        except ValueError:
            return None, texto[:300]
    except Exception as erro:
        return None, str(erro)


def _guardar_tokens(dados):
    escopo = dados.get("scope") or "youtube.upload youtube.readonly"
    cofre.definir({
        "id": ID_NO_COFRE,
        "titulo": "YouTube Data API (Axio Publicador)",
        "categoria": "api",
        "campos": {
            "chave": dados.get("refresh_token") or "",
            "notas": ("Refresh token do canal @Axidesk. Escopos concedidos: %s. "
                      "Renovacao automatica pelo Axio a cada envio." % escopo),
        },
    })


def _trocar_codigo(endereco, codigo):
    cred = credenciais_youtube()
    return _post_formulario(_URL_TOKEN, {
        "client_id": cred["client_id"],
        "client_secret": cred["client_secret"],
        "code": codigo,
        "grant_type": "authorization_code",
        "redirect_uri": endereco,
    })


def _fazer_tratador(estado, caixa, resultado):
    class Tratador(BaseHTTPRequestHandler):
        def log_message(self, formato, *args):
            return

        def _responder(self, status, texto):
            corpo = texto.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def do_GET(self):
            consulta = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if consulta.get("error"):
                resultado["erro"] = consulta["error"][0]
                resultado["pronto"].set()
                self._responder(400, "<h1>Autorizacao recusada</h1><p>Volte ao Axio e tente de novo.</p>")
                return
            if (consulta.get("state") or [""])[0] != estado:
                self._responder(400, "<h1>Pedido invalido</h1>")
                return
            codigo = (consulta.get("code") or [""])[0]
            if not codigo:
                self._responder(400, "<h1>Faltou o codigo de autorizacao</h1>")
                return
            dados, erro = _trocar_codigo(caixa["endereco"], codigo)
            if erro or not dados or not dados.get("refresh_token"):
                resultado["erro"] = erro or "o Google nao devolveu refresh_token"
            else:
                try:
                    _guardar_tokens(dados)
                    resultado["ok"] = True
                except Exception as falha:
                    resultado["erro"] = str(falha)
            resultado["pronto"].set()
            if resultado["ok"]:
                self._responder(200, "<h1>Pronto!</h1><p>O Axio foi autorizado no YouTube. Pode fechar esta aba.</p>")
            else:
                self._responder(500, "<h1>Falhou</h1><p>%s</p>" % str(resultado["erro"])[:200])

    return Tratador


def parar_oauth_youtube():
    servidor = _oauth.get("servidor")
    _oauth["servidor"] = None
    _oauth["resultado"] = None
    _oauth["endereco"] = ""
    if servidor is not None:
        try:
            servidor.shutdown()
            servidor.server_close()
        except Exception:
            pass


def iniciar_oauth_youtube():
    """Sobe o servidor local de retorno e devolve (dados_da_url, erro)."""
    cred = credenciais_youtube()
    if not cred["client_id"] or not cred["client_secret"]:
        return None, ("ERRO: faltam as credenciais do cliente OAuth no cofre '%s' "
                      "(conta=client_id, senha=client_secret)." % ID_NO_COFRE)
    parar_oauth_youtube()
    estado = secrets.token_urlsafe(18)
    resultado = {"pronto": threading.Event(), "ok": False, "erro": ""}
    caixa = {"endereco": ""}
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), _fazer_tratador(estado, caixa, resultado))
    except OSError as erro:
        return None, f"ERRO: nao consegui abrir a porta local: {erro}"
    caixa["endereco"] = f"http://127.0.0.1:{servidor.server_address[1]}/"
    linha = threading.Thread(target=servidor.serve_forever, daemon=True, name="oauth-youtube")
    linha.start()
    _oauth["servidor"] = servidor
    _oauth["resultado"] = resultado
    _oauth["endereco"] = caixa["endereco"]
    parametros = urllib.parse.urlencode({
        "client_id": cred["client_id"],
        "redirect_uri": caixa["endereco"],
        "response_type": "code",
        "scope": " ".join(ESCOPOS_YOUTUBE),
        "access_type": "offline",
        "prompt": "consent",
        "state": estado,
    })
    return {
        "url": _URL_AUTORIZACAO + "?" + parametros,
        "porta": servidor.server_address[1],
        "redirect": caixa["endereco"],
    }, ""


def _servico_youtube():
    cred = credenciais_youtube()
    if not cred["refresh_token"]:
        raise RuntimeError("YouTube sem autorizacao - use acao='conectar' primeiro.")
    dados, erro = _post_formulario(_URL_TOKEN, {
        "client_id": cred["client_id"],
        "client_secret": cred["client_secret"],
        "refresh_token": cred["refresh_token"],
        "grant_type": "refresh_token",
    })
    if erro or not dados.get("access_token"):
        raise RuntimeError(
            "o Google recusou o refresh token: %s - refaca acao='conectar'." % (erro or "sem access_token")
        )
    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
    except ImportError as falha:
        raise RuntimeError("biblioteca google-api-python-client em falta: %s" % falha)
    return build("youtube", "v3", credentials=Credentials(token=dados["access_token"]), cache_discovery=False)


def nome_do_canal():
    """Devolve (titulo_do_canal, erro) da conta autorizada."""
    servico = _servico_youtube()
    resposta = servico.channels().list(part="snippet", mine=True).execute()
    itens = resposta.get("items") or []
    if not itens:
        return "", "a conta autorizada nao tem canal do YouTube"
    return itens[0]["snippet"]["title"], ""


def estado_youtube():
    cred = credenciais_youtube()
    linhas = ["Cliente OAuth: " + (
        "configurado (projeto axio-baa0d, cofre '%s')" % ID_NO_COFRE
        if cred["client_id"] and cred["client_secret"]
        else "FALTA (cofre '%s': conta=client_id, senha=client_secret)" % ID_NO_COFRE
    )]
    if cred["refresh_token"]:
        linhas.append("Canal autorizado: refresh token guardado no cofre (youtube_api.chave).")
        try:
            titulo, erro = nome_do_canal()
            if titulo:
                linhas.append(f"Conta autorizada: {titulo}")
            elif erro:
                linhas.append(f"AVISO: {erro}")
        except Exception as falha:
            linhas.append(f"AVISO: nao consegui confirmar a conta: {falha}")
    else:
        linhas.append("Ainda sem autorizacao: use acao='conectar', abra a URL no preview e permita com a conta do canal @Axidesk.")
    pendente = _oauth.get("resultado")
    if pendente is not None:
        if pendente["pronto"].is_set():
            linhas.append("Ultimo consentimento: " + ("concluido" if pendente["ok"] else "falhou (" + pendente["erro"] + ")"))
        else:
            linhas.append("Consentimento em espera: abra a URL devolvida por acao='conectar'.")
    return "\n".join(linhas)


def enviar_youtube(caminho, titulo, descricao="", privacidade="private", tags=None, categoria="27", notificar=False):
    """Envia um video ao YouTube pela API oficial; devolve (video_id, erro)."""
    privacidade = (privacidade or "private").strip().lower()
    if privacidade not in ("private", "unlisted", "public"):
        return None, "privacidade invalida (use private, unlisted ou public)"
    if not os.path.isfile(caminho):
        return None, f"o ficheiro nao existe: {caminho}"
    try:
        servico = _servico_youtube()
        from googleapiclient.http import MediaFileUpload
    except Exception as erro:
        return None, str(erro)
    corpo = {
        "snippet": {
            "title": (titulo or "")[:100],
            "description": (descricao or "")[:5000],
            "categoryId": str(categoria),
        },
        "status": {"privacyStatus": privacidade, "selfDeclaredMadeForKids": False},
    }
    if tags:
        corpo["snippet"]["tags"] = list(tags)[:50]
    media = MediaFileUpload(caminho, chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    try:
        pedido = servico.videos().insert(
            part="snippet,status",
            body=corpo,
            media_body=media,
            notifySubscribers=bool(notificar),
        )
        resposta = None
        while resposta is None:
            _, resposta = pedido.next_chunk()
        return resposta.get("id"), ""
    except Exception as erro:
        detalhe = getattr(erro, "content", b"")
        texto = detalhe.decode("utf-8", "replace") if isinstance(detalhe, bytes) else ""
        return None, str(erro) + ((" | " + texto[:300]) if texto else "")


def apagar_youtube(video_id):
    if not (video_id or "").strip():
        return False, "indique o video_id"
    try:
        servico = _servico_youtube()
        servico.videos().delete(id=video_id.strip()).execute()
        return True, ""
    except Exception as erro:
        texto = str(erro)
        if "insufficient" in texto.lower():
            return False, (
                "o escopo atual (youtube.upload + youtube.readonly) nao permite apagar pela API "
                "- o console nao ofereceu o escopo youtube completo. Apague no YouTube Studio: "
                "Detalhes do video > Opcoes (3 pontinhos) > Excluir > marcar a caixa > Excluir para sempre."
            )
        return False, texto
