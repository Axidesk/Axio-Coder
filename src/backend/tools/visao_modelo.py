"""Olhos emprestados: um modelo com visao nativa olha a imagem ou a janela e devolve a critica em texto."""
import base64
import mimetypes
import os

from src.backend.services import creditos
from src.backend.services.file_service import resolver_caminho
from src.backend.state import emit_event
from src.backend.tools import vision
from src.backend.tools.registry import register

MODELOS_DE_VISAO = ("gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite")
PERGUNTA_PADRAO = (
    "Olhe para esta imagem como um diretor de arte e um tecnico de cena. Diga o que esta errado, "
    "em pontos concretos: proporcoes e escala, objetos a flutuar ou enterrados, alinhamento, "
    "iluminacao, qualidade dos materiais e o que um olho humano nota primeiro. Termine com as tres "
    "correcoes que mudam mais o resultado, por ordem."
)
LIMITE_BYTES = 18_000_000


def _bytes_da_janela(janela):
    if janela:
        resultado = vision._print_de_janela(janela, "")
    else:
        resultado = vision._captura_unica("", "", "unico", "")
    if not isinstance(resultado, dict):
        return None, "nao consegui capturar a imagem da tela"
    codificado = (resultado.get("imagem") or {}).get("base64") or ""
    if not codificado:
        return None, str(resultado.get("texto") or resultado)[:400]
    return base64.b64decode(codificado), "image/png"


def _bytes_do_ficheiro(caminho):
    alvo, erro = resolver_caminho(caminho)
    if erro:
        return None, erro, ""
    if not os.path.isfile(alvo):
        return None, f"nao existe o ficheiro {caminho}", ""
    if os.path.getsize(alvo) > LIMITE_BYTES:
        return None, f"a imagem tem {os.path.getsize(alvo) / 1e6:.0f} MB e o envio aceita ate 18 MB", ""
    tipo = mimetypes.guess_type(alvo)[0] or "image/png"
    with open(alvo, "rb") as ficheiro:
        return ficheiro.read(), tipo, alvo


def perguntar_ao_modelo(dados, tipo, pergunta, modelo):
    from google.genai import types

    from src.backend.ai.gemini import get_gemini_client_estudio

    try:
        cliente = get_gemini_client_estudio()
    except RuntimeError as falha:
        return None, str(falha)
    partes = [
        types.Part.from_bytes(data=dados, mime_type=tipo),
        types.Part.from_text(text=pergunta),
    ]
    ordem = [modelo] if modelo else []
    ordem += [m for m in MODELOS_DE_VISAO if m not in ordem]
    ultimo = ""
    for nome in ordem:
        try:
            resposta = cliente.models.generate_content(
                model=nome,
                contents=partes,
                config=types.GenerateContentConfig(
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)
                ),
            )
        except Exception as falha:  # noqa: BLE001 - a cadeia cobre qualquer falha do provedor
            ultimo = f"{type(falha).__name__}: {str(falha)[:200]}"
            if "UNAVAILABLE" in str(falha) or "overloaded" in str(falha).lower():
                continue
            return None, ultimo
        creditos.registar_google(resposta, nome)
        texto = (getattr(resposta, "text", "") or "").strip()
        if texto:
            return f"[{nome}]\n{texto}", ""
        ultimo = f"{nome} respondeu sem texto"
    return None, ultimo


@register(
    "tool_ver_com_visao",
    "Olha com os olhos de um modelo de visao nativa (Gemini) uma imagem do projeto ou a tela/janela e devolve a critica em texto: proporcao, objetos a flutuar ou enterrados, alinhamento, luz, material. E o olho que falta ao OCR. LEIA O MANUAL: tool_manual('tool_ver_com_visao').",
    {
        "caminho": {"tipo": "STRING", "obrig": False, "padrao": "",
                    "desc": "Imagem do projeto a analisar (ex: gerados/coder/imagens/cena.png). Vazio usa a tela ou a janela de 'janela'."},
        "janela": {"tipo": "STRING", "obrig": False, "padrao": "",
                   "desc": "Titulo, hwnd ou 'pid:<n>' de uma janela do Windows: tira print dela e analisa. Ignorado quando ha 'caminho'."},
        "pergunta": {"tipo": "STRING", "obrig": False, "padrao": "",
                     "desc": "O que quer saber da imagem, em linguagem natural. Vazio usa a critica de cena padrao."},
        "modelo": {"tipo": "STRING", "obrig": False, "padrao": "",
                   "desc": "Forca um modelo de visao (ex: 'gemini-3.8-flash'). Vazio percorre a cadeia."},
    },
)
def tool_ver_com_visao(caminho="", janela="", pergunta="", modelo=""):
    emit_event("executing", function="Olhando com visao de modelo")
    if str(caminho or "").strip():
        dados, tipo, rotulo = _bytes_do_ficheiro(str(caminho).strip())
        if dados is None:
            return "ERRO: " + str(tipo)
        origem = rotulo
    else:
        dados, tipo = _bytes_da_janela(str(janela or "").strip())
        if dados is None:
            return "ERRO: " + str(tipo)
        origem = f"captura da janela '{janela}'" if janela else "captura da tela"
    texto, erro = perguntar_ao_modelo(dados, tipo, str(pergunta or "").strip() or PERGUNTA_PADRAO,
                                       str(modelo or "").strip())
    if texto is None:
        return f"ERRO: a visao do modelo falhou: {erro}"
    return f"{texto}\n\n(origem: {origem})"
