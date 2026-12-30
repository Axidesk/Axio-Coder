"""Publicacao de videos nas plataformas pelas APIs oficiais, com as credenciais no cofre."""

from src.backend.services import publicador
from src.backend.tools.registry import register


def _tags_do_texto(texto):
    partes = str(texto or "").replace(",", ";").split(";")
    return [parte.strip() for parte in partes if parte.strip()][:50]


@register(
    "tool_publicar_video",
    "Publica video no YouTube pela API oficial. acao='conectar' devolve a URL do consentimento (abrir no preview); 'estado' mostra se o canal esta ligado; 'enviar' sobe caminho, titulo, descricao, privacidade (private/unlisted/public) e tags; 'apagar' remove pelo video_id. LEIA O MANUAL: tool_manual('tool_publicar_video').",
    {
        "acao": {
            "tipo": "STRING",
            "desc": "conectar | estado | enviar | apagar",
            "enum": ["conectar", "estado", "enviar", "apagar"],
            "obrig": True,
        },
        "caminho": {"tipo": "STRING", "desc": "Video .mp4 a enviar (caminho relativo ao projeto ou absoluto)", "padrao": ""},
        "titulo": {"tipo": "STRING", "desc": "Titulo do video (max 100 caracteres)", "padrao": ""},
        "descricao": {"tipo": "STRING", "desc": "Descricao do video (max 5000 caracteres)", "padrao": ""},
        "privacidade": {"tipo": "STRING", "desc": "private | unlisted | public (padrao private)", "padrao": "private"},
        "tags": {"tipo": "STRING", "desc": "Etiquetas separadas por virgula ou ponto e virgula", "padrao": ""},
        "video_id": {"tipo": "STRING", "desc": "Id do video (para acao='apagar')", "padrao": ""},
    },
)
def tool_publicar_video(acao, caminho="", titulo="", descricao="", privacidade="private", tags="", video_id=""):
    acao = (acao or "").strip().lower()
    if acao == "estado":
        return publicador.estado_youtube()
    if acao == "conectar":
        dados, erro = publicador.iniciar_oauth_youtube()
        if erro:
            return erro
        return (
            "Abra esta URL no preview (numa aba nova) e autorize com a conta do canal @Axidesk:\n"
            f"{dados['url']}\n"
            "Quando a pagina disser 'Pronto!', o refresh token fica guardado no cofre (youtube_api.chave)."
        )
    if acao == "enviar":
        if not titulo.strip():
            return "ERRO: indique 'titulo'."
        if not caminho.strip():
            return "ERRO: indique 'caminho'."
        identificador, erro = publicador.enviar_youtube(
            caminho.strip(), titulo.strip(), descricao or "",
            (privacidade or "private").strip().lower(), _tags_do_texto(tags) or None,
        )
        if erro:
            return f"ERRO: o YouTube recusou o envio: {erro}"
        return (
            "Video enviado ao YouTube (API oficial).\n"
            f"  id: {identificador}\n"
            f"  link: https://youtu.be/{identificador}\n"
            f"  privacidade: {(privacidade or 'private').strip().lower()}"
        )
    if acao == "apagar":
        ok, erro = publicador.apagar_youtube(video_id)
        if erro:
            return f"ERRO: {erro}"
        return f"Video {video_id.strip()} apagado do YouTube."
    return "ERRO: acao desconhecida. Use conectar, estado, enviar ou apagar."


@register(
    "tool_publicar_instagram",
    "Publica Reels no Instagram pela API oficial (Content Publishing). acao='estado' mostra se a conta esta ligada; 'enviar' sobe o video (.mp4 vertical) com a legenda e publica; 'preparar' sobe e processa sem publicar (contentor valido 24h). LEIA O MANUAL: tool_manual('tool_publicar_instagram').",
    {
        "acao": {
            "tipo": "STRING",
            "desc": "estado | enviar | preparar",
            "enum": ["estado", "enviar", "preparar"],
            "obrig": True,
        },
        "caminho": {"tipo": "STRING", "desc": "Video .mp4 vertical (1080x1920) a subir", "padrao": ""},
        "legenda": {"tipo": "STRING", "desc": "Legenda completa do post (caption, com hashtags)", "padrao": ""},
    },
)
def tool_publicar_instagram(acao, caminho="", legenda=""):
    acao = (acao or "").strip().lower()
    if acao == "estado":
        return publicador.estado_instagram()
    if acao in ("enviar", "preparar"):
        if not caminho.strip():
            return "ERRO: indique 'caminho'."
        publicar = acao == "enviar"
        resultado, erro = publicador.enviar_instagram(caminho.strip(), legenda or "", publicar=publicar)
        if erro:
            return "ERRO: o Instagram recusou: " + erro
        if not publicar:
            return (
                "Video subido e processado (contentor pronto), SEM publicar.\n"
                f"  contentor: {resultado['contentor']} (estado {resultado['estado']}; vale 24h)"
            )
        return (
            "Reels publicado no Instagram (API oficial).\n"
            f"  id: {resultado['id']}\n"
            f"  link: {resultado.get('permalink') or '(sem permalink)'}\n"
            f"  tipo: {resultado.get('produto') or 'REELS'}"
        )
    return "ERRO: acao desconhecida. Use estado, enviar ou preparar."
