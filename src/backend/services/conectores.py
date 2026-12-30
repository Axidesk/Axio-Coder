"""Catalogo de conectores da aba Configuracoes -> Conectores."""

import time

from src.backend.services import cofre, publicador

ID_TIKTOK = "tiktok_app"
_VALIDADE_EM_SEGUNDOS = 8.0
_carimbo = {"quando": 0.0, "dados": None}
_contas = {}

_GOOGLE = {
    "gmail": {
        "cofre": "google_gmail",
        "titulo": "Gmail (Axio Conectores)",
        "rotulo": "Gmail",
        "nome": "Gmail",
        "categoria": "Google",
        "descricao": "Encontre e leia os seus e-mails pelo login do Google.",
        "escopo": "https://www.googleapis.com/auth/gmail.readonly",
    },
    "agenda": {
        "cofre": "google_agenda",
        "titulo": "Google Agenda (Axio Conectores)",
        "rotulo": "Google Agenda",
        "nome": "Google Agenda",
        "categoria": "Google",
        "descricao": "Consulte os seus compromissos e eventos.",
        "escopo": "https://www.googleapis.com/auth/calendar.readonly",
    },
    "drive": {
        "cofre": "google_drive",
        "titulo": "Google Drive (Axio Conectores)",
        "rotulo": "Google Drive",
        "nome": "Google Drive",
        "categoria": "Google",
        "descricao": "Encontre e leia os seus ficheiros no Drive.",
        "escopo": "https://www.googleapis.com/auth/drive.readonly",
    },
}
ESCOPO_CONTA = "https://www.googleapis.com/auth/userinfo.email"


def _youtube():
    cred = publicador.credenciais_youtube()
    tem_cliente = bool(cred["client_id"] and cred["client_secret"])
    conectado = bool(tem_cliente and cred["refresh_token"])
    conta = ""
    detalhe = "Canal n\u00e3o conectado"
    if conectado:
        try:
            titulo, erro = publicador.nome_do_canal()
            conta = titulo or ""
            if conta:
                detalhe = "Canal conectado"
            elif erro:
                detalhe = "Conectado (aviso: %s)" % erro
        except Exception as falha:
            detalhe = "Conectado (n\u00e3o confirmei a conta: %s)" % falha
    return {
        "id": "youtube",
        "nome": "YouTube",
        "categoria": "Publica\u00e7\u00e3o",
        "descricao": "Publique Shorts no seu canal pelo login do Google.",
        "destaque": True,
        "conectado": conectado,
        "conta": conta,
        "detalhe": detalhe,
        "pode_conectar": tem_cliente,
        "nota": "" if tem_cliente else "Faltam as credenciais do cliente OAuth no cofre youtube_api.",
    }


def _instagram():
    cred = publicador.credenciais_instagram()
    conectado = False
    conta = ""
    detalhe = "Conta n\u00e3o conectada"
    if cred["token"] and cred["ig_user_id"]:
        dados, erro = publicador.perfil_instagram()
        if dados and not erro:
            conectado = True
            conta = "@" + str(dados.get("username") or "")
            detalhe = "%s seguidores \u00b7 %s posts" % (
                dados.get("followers_count"), dados.get("media_count"))
        else:
            detalhe = "Token guardado, a API recusou: " + str(erro or "sem resposta")[:140]
    return {
        "id": "instagram",
        "nome": "Instagram",
        "categoria": "Publica\u00e7\u00e3o",
        "descricao": "Publique Reels pelo login da conta profissional.",
        "destaque": True,
        "conectado": conectado,
        "conta": conta,
        "detalhe": detalhe,
        "pode_conectar": False,
        "nota": ("A conex\u00e3o usa o app Meta \"Axio Publicador\" e o token gerado no console "
                 "(cofre meta_app.chave). Para outra conta, gere um token novo no console da Meta."),
    }


def _tiktok():
    tem_app = bool(cofre.obter(ID_TIKTOK, revelar=True, campo="client_key"))
    return {
        "id": "tiktok",
        "nome": "TikTok",
        "categoria": "Publica\u00e7\u00e3o",
        "descricao": "Publique v\u00eddeos pela API oficial depois da auditoria do app.",
        "destaque": True,
        "conectado": False,
        "conta": "",
        "detalhe": ("App Axidesk criado \u00b7 falta o v\u00eddeo demonstrativo e a auditoria"
                    if tem_app else "App do TikTok ainda n\u00e3o cadastrado"),
        "pode_conectar": False,
        "nota": ("A Content Posting API s\u00f3 publica em p\u00fablico depois da auditoria do app. "
                 "At\u00e9 l\u00e1, o TikTok publica pelo preview, pela conta j\u00e1 logada."),
    }


def _conta_google(chave):
    agora = time.time()
    guardado = _contas.get(chave)
    if guardado and (agora - guardado[0]) < 60:
        return guardado[1]
    resultado = publicador.conta_google(_GOOGLE[chave]["cofre"])
    _contas[chave] = (agora, resultado)
    return resultado


def _conector_google(chave):
    dados = _GOOGLE[chave]
    token = cofre.obter(dados["cofre"], revelar=True, campo="chave") or ""
    conectado = False
    conta = ""
    detalhe = "N\u00e3o conectado"
    if token:
        email, erro = _conta_google(chave)
        if email:
            conectado = True
            conta = email
            detalhe = "Conta Google conectada"
        else:
            detalhe = "Token guardado, o Google recusou: " + str(erro)[:140]
    return {
        "id": chave,
        "nome": dados["nome"],
        "categoria": dados["categoria"],
        "descricao": dados["descricao"],
        "destaque": False,
        "conectado": conectado,
        "conta": conta,
        "detalhe": detalhe,
        "pode_conectar": bool(publicador.credenciais_youtube()["client_id"]),
        "nota": "",
    }


def retrato(forcar=False):
    agora = time.time()
    guardado = _carimbo["dados"]
    if not forcar and guardado is not None and (agora - _carimbo["quando"]) < _VALIDADE_EM_SEGUNDOS:
        return guardado
    lista = [_youtube(), _instagram(), _tiktok()]
    for chave in _GOOGLE:
        lista.append(_conector_google(chave))
    dados = {"ok": True, "conectores": lista}
    _carimbo["quando"] = agora
    _carimbo["dados"] = dados
    return dados


def conectar_youtube():
    dados, erro = publicador.iniciar_oauth_youtube()
    if erro or not dados:
        return {"ok": False, "erro": erro or "n\u00e3o consegui iniciar o OAuth do YouTube"}
    _carimbo["dados"] = None
    return {"ok": True, "url": dados.get("url", ""), "porta": dados.get("porta")}


def conectar(conector_id):
    if conector_id == "youtube":
        return conectar_youtube()
    dados = _GOOGLE.get(conector_id)
    if not dados:
        return {"ok": False, "erro": "conector desconhecido: %s" % conector_id}
    escopos = [dados["escopo"], ESCOPO_CONTA]
    url, erro = publicador.iniciar_oauth_google(dados["cofre"], dados["titulo"], escopos, dados["rotulo"])
    if erro or not url:
        return {"ok": False, "erro": erro or "n\u00e3o consegui iniciar o OAuth do Google"}
    _contas.pop(conector_id, None)
    _carimbo["dados"] = None
    return {"ok": True, "url": url.get("url", ""), "porta": url.get("porta")}
