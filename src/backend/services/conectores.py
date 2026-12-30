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
    detalhe = "Canal não conectado"
    if conectado:
        try:
            titulo, erro = publicador.nome_do_canal()
            conta = titulo or ""
            if conta:
                detalhe = "Canal conectado"
            elif erro:
                detalhe = "Conectado (aviso: %s)" % erro
        except Exception as falha:
            detalhe = "Conectado (não confirmei a conta: %s)" % falha
    return {
        "id": "youtube",
        "nome": "YouTube",
        "categoria": "Publicação",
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
    config_id = cofre.obter(publicador.ID_INSTAGRAM, revelar=True, campo="config_id") or ""
    segredo = cofre.obter(publicador.ID_INSTAGRAM, revelar=True, campo="senha") or ""
    conectado = False
    conta = ""
    detalhe = "Conta não conectada"
    if cred["token"] and cred["ig_user_id"]:
        dados, erro = publicador.perfil_instagram()
        if dados and not erro:
            conectado = True
            conta = "@" + str(dados.get("username") or "")
            detalhe = "%s seguidores · %s posts" % (
                dados.get("followers_count"), dados.get("media_count"))
        else:
            detalhe = "Token guardado, a API recusou: " + str(erro or "sem resposta")[:140]
    return {
        "id": "instagram",
        "nome": "Instagram",
        "categoria": "Publicação",
        "descricao": "Publique Reels pelo login da conta profissional.",
        "destaque": True,
        "conectado": conectado,
        "conta": conta,
        "detalhe": detalhe,
        "pode_conectar": bool(cred["app_id"] and segredo and config_id),
        "nota": "" if (cred["app_id"] and segredo and config_id) else
                "Faltam as credenciais do app Meta no cofre meta_app (usuario, senha, config_id).",
    }


def _tiktok():
    tem_app = bool(cofre.obter(ID_TIKTOK, revelar=True, campo="client_key"))
    return {
        "id": "tiktok",
        "nome": "TikTok",
        "categoria": "Publicação",
        "descricao": "Publique vídeos pela API oficial depois da auditoria do app.",
        "destaque": True,
        "conectado": False,
        "conta": "",
        "detalhe": ("App Axidesk criado · falta o vídeo demonstrativo e a auditoria"
                    if tem_app else "App do TikTok ainda não cadastrado"),
        "pode_conectar": False,
        "nota": ("A Content Posting API só publica em público depois da auditoria do app. "
                 "Até lá, o TikTok publica pelo preview, pela conta já logada."),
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
    detalhe = "Não conectado"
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
        return {"ok": False, "erro": erro or "não consegui iniciar o OAuth do YouTube"}
    _carimbo["dados"] = None
    return {"ok": True, "url": dados.get("url", ""), "porta": dados.get("porta")}


def conectar(conector_id):
    if conector_id == "youtube":
        return conectar_youtube()
    if conector_id == "instagram":
        dados, erro = publicador.iniciar_oauth_instagram()
        if erro or not dados:
            return {"ok": False, "erro": erro or "não consegui iniciar o OAuth do Instagram"}
        _carimbo["dados"] = None
        return {"ok": True, "url": dados.get("url", ""), "porta": dados.get("porta")}
    dados = _GOOGLE.get(conector_id)
    if not dados:
        return {"ok": False, "erro": "conector desconhecido: %s" % conector_id}
    escopos = [dados["escopo"], ESCOPO_CONTA]
    url, erro = publicador.iniciar_oauth_google(dados["cofre"], dados["titulo"], escopos, dados["rotulo"])
    if erro or not url:
        return {"ok": False, "erro": erro or "não consegui iniciar o OAuth do Google"}
    _contas.pop(conector_id, None)
    _carimbo["dados"] = None
    return {"ok": True, "url": url.get("url", ""), "porta": url.get("porta")}


def _esquecer_campo(id_no_cofre, campo):
    entradas = cofre.carregar().get("entradas") or []
    entrada = next((e for e in entradas if e.get("id") == id_no_cofre), None)
    if not entrada:
        return
    cofre.definir({
        "id": id_no_cofre,
        "titulo": entrada.get("titulo") or id_no_cofre,
        "categoria": entrada.get("categoria") or "api",
        "campos": {campo: ""},
    })


def resultado_oauth(conector_id):
    if conector_id == "instagram":
        return publicador.estado_oauth_instagram()
    if conector_id == "youtube" or conector_id in _GOOGLE:
        return publicador.estado_oauth_google()
    return {"ok": False, "estado": "desconhecido", "erro": "conector desconhecido: %s" % conector_id}


def cancelar(conector_id):
    if conector_id == "instagram":
        publicador.parar_oauth_instagram()
    elif conector_id == "youtube" or conector_id in _GOOGLE:
        publicador.parar_oauth_youtube()
    else:
        return {"ok": False, "erro": "conector desconhecido: %s" % conector_id}
    _carimbo["dados"] = None
    return {"ok": True, "conector": conector_id}


_DETALHE_DESCONECTADO = {
    "youtube": "Canal não conectado",
    "instagram": "Conta não conectada",
}


def _marcar_desconectado_no_cache(conector_id):
    dados = _carimbo.get("dados")
    if not dados:
        return None
    for conector in dados.get("conectores") or []:
        if conector.get("id") == conector_id:
            conector["conectado"] = False
            conector["conta"] = ""
            conector["detalhe"] = _DETALHE_DESCONECTADO.get(conector_id, "Não conectado")
    _carimbo["quando"] = time.time()
    return dados


def desconectar(conector_id):
    if conector_id == "youtube":
        _esquecer_campo(publicador.ID_NO_COFRE, "chave")
    elif conector_id == "instagram":
        _esquecer_campo(publicador.ID_INSTAGRAM, "chave")
    elif conector_id in _GOOGLE:
        _esquecer_campo(_GOOGLE[conector_id]["cofre"], "chave")
        _contas.pop(conector_id, None)
    else:
        return {"ok": False, "erro": "conector desconhecido: %s" % conector_id}
    atual = _marcar_desconectado_no_cache(conector_id)
    resposta = {"ok": True, "conector": conector_id}
    if atual:
        resposta["dados"] = atual
    return resposta
