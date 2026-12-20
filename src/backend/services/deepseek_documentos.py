"""OCR e File Parsing da API DeepSeek: /v1/tools/ocr e /files (medido a 2026-12-20)."""

import os
import time

import requests

from src.backend.services.busca_deepseek import ErroDoProvedor, chave_api, pedido_a_api

BASE = "https://api.deepseek.com"
MODELO_DOS_FICHEIROS = "deepseek-flash"
TEMPO_DO_OCR = 200
TEMPO_DO_ENVIO = 250
TEMPO_DA_RESPOSTA = 300
EXPIRACAO_PADRAO = 3600
_RECUPERAVEIS = (408, 429, 500, 503)


def _cabecalho():
    chave = chave_api()
    if not chave:
        raise ErroDoProvedor("chave da DeepSeek ausente", 401)
    return {"Authorization": f"Bearer {chave}"}


def _erro(resposta, contexto):
    try:
        dados = resposta.json() or {}
    except ValueError:
        dados = {}
    erro = dados.get("error") if isinstance(dados, dict) else None
    if isinstance(erro, dict) and erro.get("message"):
        return ErroDoProvedor(str(erro["message"]), resposta.status_code)
    return ErroDoProvedor(f"{contexto} (HTTP {resposta.status_code})", resposta.status_code)


def _post_multipart(caminho_api, campos, caminho, tempo, contexto, tentativas=2):
    with open(caminho, "rb") as ficheiro:
        for tentativa in range(tentativas):
            ficheiro.seek(0)
            partes = [(nome, (None, valor)) for nome, valor in campos]
            partes.append(("file", (os.path.basename(caminho), ficheiro, "application/octet-stream")))
            resposta = requests.post(BASE + caminho_api, headers=_cabecalho(), files=partes, timeout=tempo)
            if resposta.status_code == 200:
                return resposta
            if resposta.status_code in _RECUPERAVEIS and tentativa + 1 < tentativas:
                time.sleep(2.0 if resposta.status_code == 429 else 1.0)
                continue
            raise _erro(resposta, contexto)
    raise ErroDoProvedor(f"{contexto}: a DeepSeek nao respondeu", 0)


def ocr(caminho, purpose="text_recognition"):
    """OCR da API: o texto por pagina com os tokens de caixa (<|ref|> e <|box|>)."""
    if purpose not in ("text_recognition", "rich_layout_recognition"):
        raise ValueError("purpose tem de ser 'text_recognition' ou 'rich_layout_recognition'.")
    if not os.path.isfile(caminho):
        raise FileNotFoundError(caminho)
    resposta = _post_multipart(
        "/v1/tools/ocr", [("purpose", purpose)], caminho, TEMPO_DO_OCR,
        "o OCR da DeepSeek recusou o pedido",
    )
    dados = resposta.json() or {}
    if isinstance(dados, dict) and dados.get("error"):
        erro = dados["error"] if isinstance(dados["error"], dict) else {}
        raise ErroDoProvedor(str(erro.get("message") or "o OCR nao terminou"), resposta.status_code)
    return dados


def enviar(caminho, purpose="text_recognition", expira_segundos=EXPIRACAO_PADRAO):
    """Sobe o ficheiro para POST /files e devolve o file_id que o chat referencia."""
    if purpose not in ("user_data", "text_recognition", "rich_layout_recognition"):
        raise ValueError("purpose tem de ser 'user_data', 'text_recognition' ou 'rich_layout_recognition'.")
    if not os.path.isfile(caminho):
        raise FileNotFoundError(caminho)
    segundos = max(3600, min(int(expira_segundos or EXPIRACAO_PADRAO), 2592000))
    campos = [
        ("purpose", purpose),
        ("expires_after[anchor]", "created_at"),
        ("expires_after[seconds]", str(segundos)),
    ]
    resposta = _post_multipart(
        "/files", campos, caminho, TEMPO_DO_ENVIO,
        "o Files API da DeepSeek recusou o ficheiro",
    )
    return resposta.json() or {}


def listar(purpose=""):
    """Os ficheiros guardados na conta (GET /files)."""
    parametros = {"limit": 100, "order": "desc"}
    if purpose:
        parametros["purpose"] = purpose
    resposta = requests.get(BASE + "/files", headers=_cabecalho(), params=parametros, timeout=60)
    if resposta.status_code != 200:
        raise _erro(resposta, "nao foi possivel listar os ficheiros")
    return (resposta.json() or {}).get("data") or []


def apagar(file_id):
    """Apaga um ficheiro da conta (DELETE /files/{id}); True quando a API confirma."""
    resposta = requests.delete(BASE + f"/files/{file_id}", headers=_cabecalho(), timeout=60)
    if resposta.status_code != 200:
        raise _erro(resposta, "nao foi possivel apagar o ficheiro")
    return bool((resposta.json() or {}).get("deleted"))


def perguntar(file_id, pergunta, modelo=MODELO_DOS_FICHEIROS):
    """Manda o file_id numa mensagem de chat e devolve a resposta do modelo."""
    corpo = {
        "model": modelo,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "file", "file_id": file_id},
                {"type": "text", "text": pergunta},
            ],
        }],
    }
    dados = pedido_a_api("/chat/completions", corpo, TEMPO_DA_RESPOSTA)
    escolhas = dados.get("choices") or []
    if not escolhas:
        raise ErroDoProvedor("a resposta do modelo veio vazia")
    return ((escolhas[0].get("message") or {}).get("content") or "").strip()
