"""Estado das plataformas ligadas a publicacao (aba Conectores)."""

import time

from src.backend.services import cofre, publicador

ID_TIKTOK = "tiktok_app"
_VALIDADE_EM_SEGUNDOS = 8.0
_carimbo = {"quando": 0.0, "dados": None}


def _youtube():
    cred = publicador.credenciais_youtube()
    tem_cliente = bool(cred["client_id"] and cred["client_secret"])
    conectado = bool(tem_cliente and cred["refresh_token"])
    conta = ""
    detalhe = "N\u00e3o conectado"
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
    detalhe = "N\u00e3o conectado"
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
        "conectado": False,
        "conta": "",
        "detalhe": ("App Axidesk criado \u00b7 falta o v\u00eddeo demonstrativo e a auditoria"
                    if tem_app else "App do TikTok ainda n\u00e3o cadastrado"),
        "pode_conectar": False,
        "nota": ("A Content Posting API s\u00f3 publica em p\u00fablico depois da auditoria do app. "
                 "At\u00e9 l\u00e1, o TikTok publica pelo preview, pela conta j\u00e1 logada."),
    }


def retrato(forcar=False):
    agora = time.time()
    guardado = _carimbo["dados"]
    if not forcar and guardado is not None and (agora - _carimbo["quando"]) < _VALIDADE_EM_SEGUNDOS:
        return guardado
    dados = {"ok": True, "conectores": [_youtube(), _instagram(), _tiktok()]}
    _carimbo["quando"] = agora
    _carimbo["dados"] = dados
    return dados


def conectar_youtube():
    dados, erro = publicador.iniciar_oauth_youtube()
    if erro or not dados:
        return {"ok": False, "erro": erro or "n\u00e3o consegui iniciar o OAuth do YouTube"}
    _carimbo["dados"] = None
    return {"ok": True, "url": dados.get("url", ""), "porta": dados.get("porta")}
