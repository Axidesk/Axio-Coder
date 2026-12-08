"""Controla o editor do Unreal ao vivo: dar play, parar, ver o estado e olhar para a cena com visao de modelo."""
import base64

from src.backend.services import cena
from src.backend.state import emit_event
from src.backend.tools import vision
from src.backend.tools.registry import register
from src.backend.tools.visao_modelo import _perguntar_ao_modelo

PERGUNTA_DA_CENA = (
    "Isto e o viewport do Unreal Engine a correr o jogo. Descreve o que se ve, em pontos curtos, "
    "e diz o que esta visivelmente errado: escala, objetos a flutuar ou enterrados, encaixe entre "
    "personagem e objetos, iluminacao, vazio na cena. Termina com a primeira coisa a corrigir."
)


def _captura(janela):
    resultado = vision._print_de_janela(janela or "Unreal Editor", "")
    if not isinstance(resultado, dict):
        return None, "nao consegui capturar o editor"
    codificado = (resultado.get("imagem") or {}).get("base64") or ""
    if not codificado:
        return None, str(resultado.get("texto") or resultado)[:300]
    return base64.b64decode(codificado), ""


def _estado():
    linhas = []
    try:
        a_correr = (cena._chamar(cena.APP, "IsPIERunning", {}) or {}).get("returnValue")
        linhas.append("play a correr: " + ("sim" if a_correr else "nao"))
    except Exception as falha:  # noqa: BLE001 - o editor pode estar fechado
        return "ERRO: o editor do Unreal nao respondeu (" + str(falha)[:200] + ")"
    try:
        nivel = (cena._chamar(cena.CENA, "get_current_level", {}) or {}).get("returnValue")
        linhas.append(f"nivel aberto: {nivel}")
    except Exception as falha:  # noqa: BLE001
        linhas.append("nivel: nao consegui ler (" + str(falha)[:120] + ")")
    try:
        visiveis = (cena._chamar(cena.APP, "GetVisibleActors", {}) or {}).get("returnValue") or []
        linhas.append(f"atores no enquadramento: {len(visiveis)}")
    except Exception:  # noqa: BLE001
        pass
    return "\n".join(linhas)


@register(
    "tool_editor_do_unreal",
    "Controla o editor do Unreal ao vivo: acao='estado' (play a correr? nivel? atores a vista), 'play', 'parar' ou 'olhar' (captura o viewport e um modelo de visao descreve o que esta errado). LEIA O MANUAL: tool_manual('tool_editor_do_unreal').",
    {
        "acao": {"tipo": "STRING", "obrig": True,
                 "desc": "'estado', 'play', 'parar' ou 'olhar'."},
        "pergunta": {"tipo": "STRING", "obrig": False, "padrao": "",
                     "desc": "Com acao='olhar': o que quer saber da cena. Vazio faz a critica de cena padrao."},
        "janela": {"tipo": "STRING", "obrig": False, "padrao": "",
                   "desc": "Titulo da janela do editor quando ha mais de um projeto aberto (ex: 'Teste'). Vazio procura 'Unreal Editor'."},
    },
)
def tool_editor_do_unreal(acao, pergunta="", janela=""):
    escolha = str(acao or "").strip().lower()
    emit_event("executing", function=f"Unreal: {escolha}")
    if escolha in ("estado", "status"):
        return _estado()
    if escolha in ("play", "jogar", "iniciar"):
        try:
            cena._chamar(cena.APP, "StartPIE", {})
        except Exception as falha:  # noqa: BLE001
            return "ERRO ao dar play: " + str(falha)[:300]
        return "Play dado no editor.\n" + _estado()
    if escolha in ("parar", "stop", "pausar"):
        try:
            cena._chamar(cena.APP, "StopPIE", {})
        except Exception as falha:  # noqa: BLE001
            return "ERRO ao parar: " + str(falha)[:300]
        return "Play parado no editor.\n" + _estado()
    if escolha in ("olhar", "ver", "analisar"):
        dados, erro = _captura(janela)
        if dados is None:
            return "ERRO: " + erro
        texto, falha = _perguntar_ao_modelo(dados, "image/png",
                                            str(pergunta or "").strip() or PERGUNTA_DA_CENA, "")
        if texto is None:
            return "ERRO: a visao do modelo falhou: " + falha
        return texto + "\n\n(estado do editor)\n" + _estado()
    return "ERRO: acao desconhecida '" + escolha + "'. Usa 'estado', 'play', 'parar' ou 'olhar'."
