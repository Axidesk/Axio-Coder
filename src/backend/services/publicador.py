"""Publicacao de videos nas plataformas pelas APIs oficiais, com as credenciais no cofre."""

import html as _html
import json
import os
import secrets
import threading
import time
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


def _pagina_do_oauth(titulo, texto, ok=True):
    cor = "#a3b41c" if ok else "#e5484d"
    sinal = "&#10003;" if ok else "&#10005;"
    pagina = (
        '<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Axio</title>'
        '<style>html,body{height:100%}'
        'body{margin:0;background:#141414;color:#c9c9c9;font-family:\'Segoe UI\',system-ui,sans-serif;'
        'display:flex;align-items:center;justify-content:center}'
        '.cartao{max-width:380px;padding:36px 32px;text-align:center;display:flex;flex-direction:column;'
        'align-items:center;gap:14px}'
        '.selo{width:56px;height:56px;border-radius:50%;display:flex;align-items:center;justify-content:center;'
        'font-size:26px;font-weight:600;color:__COR__;background:rgba(255,255,255,.05)}'
        'h1{font-size:1.05rem;font-weight:600;color:#f1f1f1;margin:0}'
        'p{font-size:.85rem;line-height:1.5;color:#8c8c8c;margin:0}'
        '</style></head><body><div class="cartao">'
        '<div class="selo">__SINAL__</div><h1>__TITULO__</h1><p>__TEXTO__</p>'
        '</div><script>setTimeout(function(){try{window.close();}catch(e){}},1400);</script>'
        '</body></html>'
    )
    return (pagina.replace("__COR__", cor).replace("__SINAL__", sinal)
            .replace("__TITULO__", _html.escape(titulo)).replace("__TEXTO__", _html.escape(texto)))


def _guardar_tokens(dados, id_no_cofre=None, titulo=None, rotulo="YouTube"):
    escopo = dados.get("scope") or "youtube.upload youtube.readonly"
    cofre.definir({
        "id": id_no_cofre or ID_NO_COFRE,
        "titulo": titulo or "YouTube Data API (Axio Publicador)",
        "categoria": "api",
        "campos": {
            "chave": dados.get("refresh_token") or "",
            "notas": ("Refresh token do conector %s. Escopos concedidos: %s. "
                      "Renovacao automatica pelo Axio." % (rotulo, escopo)),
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
                self._responder(400, _pagina_do_oauth(
                    "Autorização cancelada", "Volte ao Axio e tente de novo.", ok=False))
                return
            if (consulta.get("state") or [""])[0] != estado:
                self._responder(400, _pagina_do_oauth(
                    "Pedido inválido", "O pedido não partiu deste Axio. Volte ao Axio e tente de novo.", ok=False))
                return
            codigo = (consulta.get("code") or [""])[0]
            if not codigo:
                self._responder(400, _pagina_do_oauth(
                    "Faltou o código de autorização", "Volte ao Axio e tente de novo.", ok=False))
                return
            dados, erro = _trocar_codigo(caixa["endereco"], codigo)
            if erro or not dados or not dados.get("refresh_token"):
                resultado["erro"] = erro or "o Google nao devolveu refresh_token"
            else:
                try:
                    _guardar_tokens(dados, caixa.get("id_no_cofre"), caixa.get("titulo"), caixa.get("rotulo", "YouTube"))
                    resultado["ok"] = True
                except Exception as falha:
                    resultado["erro"] = str(falha)
            resultado["pronto"].set()
            if resultado["ok"]:
                self._responder(200, _pagina_do_oauth(
                    "Conectado ao Axio",
                    "O Axio foi autorizado no %s. Esta janela fecha sozinha." % caixa.get("rotulo", "YouTube")))
            else:
                self._responder(500, _pagina_do_oauth(
                    "Não foi possível concluir", str(resultado["erro"])[:200], ok=False))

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


def _iniciar_oauth_google(id_no_cofre, titulo, escopos, rotulo):
    cred = credenciais_youtube()
    if not cred["client_id"] or not cred["client_secret"]:
        return None, ("ERRO: faltam as credenciais do cliente OAuth no cofre '%s' "
                      "(conta=client_id, senha=client_secret)." % ID_NO_COFRE)
    parar_oauth_youtube()
    estado = secrets.token_urlsafe(18)
    resultado = {"pronto": threading.Event(), "ok": False, "erro": ""}
    caixa = {"endereco": "", "id_no_cofre": id_no_cofre, "titulo": titulo, "rotulo": rotulo}
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), _fazer_tratador(estado, caixa, resultado))
    except OSError as erro:
        return None, f"ERRO: nao consegui abrir a porta local: {erro}"
    caixa["endereco"] = f"http://127.0.0.1:{servidor.server_address[1]}/"
    linha = threading.Thread(target=servidor.serve_forever, daemon=True, name="oauth-google")
    linha.start()
    _oauth["servidor"] = servidor
    _oauth["resultado"] = resultado
    _oauth["endereco"] = caixa["endereco"]
    parametros = urllib.parse.urlencode({
        "client_id": cred["client_id"],
        "redirect_uri": caixa["endereco"],
        "response_type": "code",
        "scope": " ".join(escopos),
        "access_type": "offline",
        "prompt": "consent",
        "state": estado,
    })
    return {
        "url": _URL_AUTORIZACAO + "?" + parametros,
        "porta": servidor.server_address[1],
        "redirect": caixa["endereco"],
    }, ""


def iniciar_oauth_youtube():
    return _iniciar_oauth_google(ID_NO_COFRE, "YouTube Data API (Axio Publicador)", ESCOPOS_YOUTUBE, "YouTube")


def iniciar_oauth_google(id_no_cofre, titulo, escopos, rotulo):
    return _iniciar_oauth_google(id_no_cofre, titulo, escopos, rotulo)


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


def conta_google(id_no_cofre):
    """Devolve (email, erro) da conta Google autorizada num conector do cofre."""
    chave = cofre.obter(id_no_cofre, revelar=True, campo="chave") or ""
    if not chave:
        return "", "sem autorizacao"
    cred = credenciais_youtube()
    dados, erro = _post_formulario(_URL_TOKEN, {
        "client_id": cred["client_id"],
        "client_secret": cred["client_secret"],
        "refresh_token": chave,
        "grant_type": "refresh_token",
    })
    if erro or not dados.get("access_token"):
        return "", "o Google recusou o token: %s" % (erro or "sem access_token")
    pedido = urllib.request.Request(
        "https://www.googleapis.com/oauth2/v3/userinfo",
        headers={"Authorization": "Bearer " + dados["access_token"], "User-Agent": "axio"},
    )
    try:
        with urllib.request.urlopen(pedido, timeout=20) as resposta:
            perfil = json.loads(resposta.read().decode("utf-8") or "{}")
    except Exception as falha:
        return "", str(falha)
    return perfil.get("email") or perfil.get("name") or "", ""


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


ID_INSTAGRAM = "meta_app"
VERSAO_INSTAGRAM = "v21.0"
_RAIZ_INSTAGRAM = "https://graph.facebook.com/" + VERSAO_INSTAGRAM
_RUPLOAD_INSTAGRAM = "https://rupload.facebook.com/ig-api-upload/" + VERSAO_INSTAGRAM


def credenciais_instagram():
    """Le do cofre o token (chave), o ig_user_id e o app id do Instagram."""
    return {
        "token": cofre.obter(ID_INSTAGRAM, revelar=True, campo="chave") or "",
        "ig_user_id": cofre.obter(ID_INSTAGRAM, revelar=True, campo="ig_user_id") or "",
        "app_id": cofre.obter(ID_INSTAGRAM, revelar=True, campo="usuario") or "",
    }


def _grafo_json(metodo, url, campos=None, timeout=60):
    corpo = None
    cabecalhos = {"User-Agent": "axio"}
    if campos is not None:
        corpo = urllib.parse.urlencode(campos).encode("utf-8")
        cabecalhos["Content-Type"] = "application/x-www-form-urlencoded"
    pedido = urllib.request.Request(url, data=corpo, method=metodo, headers=cabecalhos)
    try:
        with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
            texto = resposta.read().decode("utf-8", "replace")
            return json.loads(texto or "{}"), ""
    except urllib.error.HTTPError as erro:
        texto = erro.read().decode("utf-8", "replace")
        try:
            detalhe = json.loads(texto).get("error") or {}
            return None, "%s (codigo %s, subcodigo %s)" % (
                detalhe.get("message") or texto[:300],
                detalhe.get("code"),
                detalhe.get("error_subcode"),
            )
        except ValueError:
            return None, texto[:300]
    except Exception as erro:
        return None, str(erro)


def estado_instagram():
    cred = credenciais_instagram()
    if not cred["token"]:
        return ("Instagram API: FALTA o token - o campo chave do cofre 'meta_app' esta vazio. "
                "Gere o token no console (API setup with Unified login > Generate access tokens) "
                "e guarde-o com tool_gerenciar_cofre.")
    if not cred["ig_user_id"]:
        return "Instagram API: falta o campo ig_user_id no cofre 'meta_app'."
    query = urllib.parse.urlencode({
        "fields": "username,name,followers_count,media_count",
        "access_token": cred["token"],
    })
    dados, erro = _grafo_json("GET", "%s/%s?%s" % (_RAIZ_INSTAGRAM, cred["ig_user_id"], query))
    if erro:
        return "Instagram API: o token nao respondeu bem: " + erro
    return (
        "Instagram API ligada.\n"
        "  conta: @%s (%s)\n"
        "  ig_user_id: %s\n"
        "  seguidores: %s | posts: %s\n"
        "  token: guardado no cofre meta_app.chave"
        % (
            dados.get("username", "?"), dados.get("name", ""),
            cred["ig_user_id"], dados.get("followers_count"), dados.get("media_count"),
        )
    )


def perfil_instagram():
    """Devolve (dados_da_conta, erro) da conta autorizada."""
    cred = credenciais_instagram()
    if not cred["token"] or not cred["ig_user_id"]:
        return None, "falta o token (meta_app.chave) ou o ig_user_id no cofre meta_app"
    query = urllib.parse.urlencode({
        "fields": "username,name,followers_count,media_count",
        "access_token": cred["token"],
    })
    return _grafo_json("GET", "%s/%s?%s" % (_RAIZ_INSTAGRAM, cred["ig_user_id"], query))


_URL_AUTORIZACAO_INSTAGRAM = "https://www.facebook.com/v27.0/dialog/oauth"
_URL_TOKEN_INSTAGRAM = _RAIZ_INSTAGRAM + "/oauth/access_token"
_URL_CONTAS_INSTAGRAM = _RAIZ_INSTAGRAM + "/me/assigned_instagram_accounts"
RETORNO_INSTAGRAM = "https://axidesk.com/oauth/instagram"
_oauth_instagram = {"servidor": None, "resultado": None}


def _trocar_codigo_instagram(codigo):
    cred = credenciais_instagram()
    segredo = cofre.obter(ID_INSTAGRAM, revelar=True, campo="senha") or ""
    query = urllib.parse.urlencode({
        "client_id": cred["app_id"],
        "client_secret": segredo,
        "code": codigo,
        "redirect_uri": RETORNO_INSTAGRAM,
    })
    return _grafo_json("GET", _URL_TOKEN_INSTAGRAM + "?" + query)


def _contas_do_token_instagram(token):
    query = urllib.parse.urlencode({"fields": "id,username", "access_token": token})
    dados, erro = _grafo_json("GET", _URL_CONTAS_INSTAGRAM + "?" + query)
    if erro:
        return [], erro
    return dados.get("data") or [], ""


def _escolher_conta_instagram(contas):
    if not contas:
        return None
    atual = cofre.obter(ID_INSTAGRAM, revelar=True, campo="ig_user_id") or ""
    for conta in contas:
        if str(conta.get("id")) == atual:
            return conta
    for conta in contas:
        if (conta.get("username") or "").lower() == "axidesk":
            return conta
    return contas[0]


def _guardar_token_instagram(token, conta):
    campos = {"chave": token}
    if conta and conta.get("id"):
        campos["ig_user_id"] = str(conta["id"])
    cofre.definir({
        "id": ID_INSTAGRAM,
        "titulo": "Meta (Instagram API) - App Axio Publicador",
        "categoria": "api",
        "campos": campos,
    })


def _fazer_tratador_instagram(estado, resultado):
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
                resultado["erro"] = consulta["error"][0] + (
                    " - " + consulta["error_description"][0] if consulta.get("error_description") else "")
                resultado["pronto"].set()
                self._responder(400, _pagina_do_oauth(
                    "Autorização cancelada", "Volte ao Axio e tente de novo.", ok=False))
                return
            if (consulta.get("state") or [""])[0] != estado["valor"]:
                self._responder(400, _pagina_do_oauth(
                    "Pedido inválido", "O pedido não partiu deste Axio. Volte ao Axio e tente de novo.", ok=False))
                return
            codigo = (consulta.get("code") or [""])[0]
            if not codigo:
                self._responder(400, _pagina_do_oauth(
                    "Faltou o código de autorização", "Volte ao Axio e tente de novo.", ok=False))
                return
            dados, erro = _trocar_codigo_instagram(codigo)
            token = (dados or {}).get("access_token") or ""
            if erro or not token:
                resultado["erro"] = erro or "a Meta nao devolveu o token"
                resultado["pronto"].set()
                self._responder(500, _pagina_do_oauth(
                    "Não foi possível concluir", str(resultado["erro"])[:300], ok=False))
                return
            contas, erro_conta = _contas_do_token_instagram(token)
            if erro_conta:
                resultado["erro"] = "token recebido, mas a lista de contas falhou: " + erro_conta
                resultado["pronto"].set()
                self._responder(500, _pagina_do_oauth(
                    "Não foi possível concluir", str(resultado["erro"])[:300], ok=False))
                return
            conta = _escolher_conta_instagram(contas)
            if not conta:
                guardado = cofre.obter(ID_INSTAGRAM, revelar=True, campo="ig_user_id") or ""
                if guardado:
                    conta = {"id": guardado, "username": ""}
            try:
                _guardar_token_instagram(token, conta or {})
                resultado["ok"] = True
                resultado["conta"] = (conta or {}).get("username") or (conta or {}).get("id") or ""
            except Exception as falha:
                resultado["erro"] = str(falha)
            resultado["pronto"].set()
            if resultado["ok"]:
                self._responder(200, _pagina_do_oauth(
                    "Instagram conectado ao Axio",
                    "A conta %s está ligada. Esta janela fecha sozinha." % (resultado["conta"] or "do Instagram")))
            else:
                self._responder(500, _pagina_do_oauth(
                    "Não foi possível concluir", str(resultado["erro"])[:300], ok=False))

    return Tratador


def estado_oauth_google():
    resultado = _oauth.get("resultado")
    if not resultado:
        return {"ok": False, "estado": "nenhum"}
    if not resultado.get("pronto") or not resultado["pronto"].is_set():
        return {"ok": False, "estado": "aguardando"}
    if resultado.get("ok"):
        return {"ok": True, "estado": "ok"}
    return {"ok": False, "estado": "erro", "erro": resultado.get("erro") or "a autorização falhou"}


def estado_oauth_instagram():
    resultado = _oauth_instagram.get("resultado")
    if not resultado:
        return {"ok": False, "estado": "nenhum"}
    if not resultado.get("pronto") or not resultado["pronto"].is_set():
        return {"ok": False, "estado": "aguardando"}
    if resultado.get("ok"):
        return {"ok": True, "estado": "ok", "conta": resultado.get("conta") or ""}
    return {"ok": False, "estado": "erro", "erro": resultado.get("erro") or "a autorização falhou"}


def parar_oauth_instagram():
    servidor = _oauth_instagram.get("servidor")
    _oauth_instagram["servidor"] = None
    _oauth_instagram["resultado"] = None
    if servidor is not None:
        try:
            servidor.shutdown()
            servidor.server_close()
        except Exception:
            pass


def iniciar_oauth_instagram():
    cred = credenciais_instagram()
    config_id = cofre.obter(ID_INSTAGRAM, revelar=True, campo="config_id") or ""
    segredo = cofre.obter(ID_INSTAGRAM, revelar=True, campo="senha") or ""
    if not (cred["app_id"] and segredo and config_id):
        return None, ("ERRO: faltam app_id (usuario), app_secret (senha) e config_id no cofre '%s'."
                      % ID_INSTAGRAM)
    parar_oauth_instagram()
    estado = {"valor": ""}
    resultado = {"pronto": threading.Event(), "ok": False, "erro": "", "conta": ""}
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), _fazer_tratador_instagram(estado, resultado))
    except OSError as erro:
        return None, f"ERRO: nao consegui abrir a porta local: {erro}"
    porta = servidor.server_address[1]
    estado["valor"] = "p%d.%s" % (porta, secrets.token_urlsafe(12))
    linha = threading.Thread(target=servidor.serve_forever, daemon=True, name="oauth-instagram")
    linha.start()
    _oauth_instagram["servidor"] = servidor
    _oauth_instagram["resultado"] = resultado
    parametros = urllib.parse.urlencode({
        "client_id": cred["app_id"],
        "config_id": config_id,
        "redirect_uri": RETORNO_INSTAGRAM,
        "response_type": "code",
        "state": estado["valor"],
    })
    return {"url": _URL_AUTORIZACAO_INSTAGRAM + "?" + parametros, "porta": porta}, ""


def enviar_instagram(caminho, legenda="", publicar=True, espera_max=420):
    """Publica um Reels no Instagram pela API oficial; devolve (resultado, erro)."""
    cred = credenciais_instagram()
    if not cred["token"] or not cred["ig_user_id"]:
        return None, "falta o token (meta_app.chave) ou o ig_user_id no cofre meta_app"
    if not os.path.isfile(caminho):
        return None, "o ficheiro nao existe: " + caminho
    ig = cred["ig_user_id"]

    dados, erro = _grafo_json("POST", "%s/%s/media" % (_RAIZ_INSTAGRAM, ig), {
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": legenda or "",
        "access_token": cred["token"],
    })
    if erro or not dados.get("id"):
        return None, "criar o contentor falhou: " + (erro or str(dados))
    contentor = dados["id"]

    with open(caminho, "rb") as ficheiro:
        conteudo = ficheiro.read()
    pedido = urllib.request.Request(
        "%s/%s" % (_RUPLOAD_INSTAGRAM, contentor),
        data=conteudo,
        method="POST",
        headers={
            "Authorization": "OAuth " + cred["token"],
            "offset": "0",
            "file_size": str(len(conteudo)),
            "Content-Type": "application/octet-stream",
            "User-Agent": "axio",
        },
    )
    try:
        with urllib.request.urlopen(pedido, timeout=600) as resposta:
            enviado = json.loads(resposta.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as erro:
        return None, "o upload para rupload.facebook.com falhou: " + erro.read().decode("utf-8", "replace")[:400]
    except Exception as erro:
        return None, "o upload para rupload.facebook.com falhou: " + str(erro)
    if not enviado.get("success"):
        return None, "o upload nao confirmou: " + json.dumps(enviado)[:300]

    inicio = time.time()
    status = ""
    while time.time() - inicio < espera_max:
        query = urllib.parse.urlencode({"fields": "status_code", "access_token": cred["token"]})
        d, _ = _grafo_json("GET", "%s/%s?%s" % (_RAIZ_INSTAGRAM, contentor, query))
        status = (d or {}).get("status_code", "")
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            return None, "o contentor %s terminou em %s" % (contentor, status)
        time.sleep(4)
    else:
        return None, "tempo esgotado a esperar o processamento do video (estado: %s)" % status

    if not publicar:
        return {"contentor": contentor, "estado": status}, ""

    publicado, erro = _grafo_json("POST", "%s/%s/media_publish" % (_RAIZ_INSTAGRAM, ig), {
        "creation_id": contentor,
        "access_token": cred["token"],
    })
    if erro or not publicado.get("id"):
        return None, "media_publish falhou: " + (erro or str(publicado))
    media_id = publicado["id"]
    query = urllib.parse.urlencode({"fields": "permalink,media_product_type", "access_token": cred["token"]})
    info, _ = _grafo_json("GET", "%s/%s?%s" % (_RAIZ_INSTAGRAM, media_id, query))
    return {
        "id": media_id,
        "permalink": (info or {}).get("permalink", ""),
        "produto": (info or {}).get("media_product_type", ""),
    }, ""
