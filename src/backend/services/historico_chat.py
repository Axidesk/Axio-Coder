"""Historico da conversa de cada area, guardado em disco.

O `historico_chat` vive na memoria do processo: cada Ctrl+Shift+B, cada fecho da
janela e cada desligar do PC levava a conversa inteira. O agente acordava do
despertador sem saber o que tinha combinado consigo proprio na vespera.

Aqui a conversa de cada area e gravada como texto (role + texto), nao como
objeto do SDK - assim sobrevive a mudanca de versao da biblioteca e o ficheiro
continua legivel a olho. A gravacao usa a escrita atomica do projeto: um kill a
meio nunca deixa o ficheiro truncado.

O que NAO entra: os anexos de imagem (vivem na pasta de imagens da sessao) e o
raciocinio (tem ficheiro proprio em data/raciocinio).
"""

import json
import os
import time

from src.backend.config import DATA_DIR
from src.backend.services.persistencia import gravar_json_atomico

PASTA_DO_HISTORICO = os.path.join(DATA_DIR, "historico_chat")

MAXIMO_DE_MENSAGENS = 2000
MAXIMO_DE_CARACTERES = 2_400_000


def _chave_segura(chave):
    limpa = "".join(c for c in (chave or "") if c.isalnum() or c in "-_")
    return limpa or "principal"


def caminho_do_historico(chave):
    return os.path.join(PASTA_DO_HISTORICO, f"{_chave_segura(chave)}.json")


def _pasta_normalizada(pasta):
    return os.path.normcase(os.path.normpath(pasta or "")).rstrip("\\/")


def _texto_da_mensagem(content):
    partes = getattr(content, "parts", None) or []
    pedacos = []
    for parte in partes:
        texto = getattr(parte, "text", "") or ""
        if texto:
            pedacos.append(texto)
    return "".join(pedacos)


def _mensagens_para_gravar(historico):
    """As ultimas mensagens que cabem no teto, da mais nova para tras.

    Corta pelo FIM porque o que interessa ao acordar e o que foi combinado por
    ultimo - o inicio de uma missao longa ja esta resumido no log e no MISSAO.md.
    """
    escolhidas = []
    total = 0
    for content in reversed(list(historico or [])):
        texto = _texto_da_mensagem(content)
        if not texto.strip():
            continue
        total += len(texto)
        if total > MAXIMO_DE_CARACTERES:
            break
        escolhidas.append({"role": getattr(content, "role", "") or "user", "text": texto})
        if len(escolhidas) >= MAXIMO_DE_MENSAGENS:
            break
    escolhidas.reverse()
    return escolhidas


def guardar(chave, pasta, historico):
    """Grava a conversa da area. Devolve quantas mensagens ficaram em disco."""
    mensagens = _mensagens_para_gravar(historico)
    dados = {
        "chave": chave,
        "pasta": pasta or "",
        "atualizado": time.time(),
        "mensagens": mensagens,
    }
    gravar_json_atomico(caminho_do_historico(chave), dados)
    try:
        os.unlink(_caminho_do_marcador(chave))
    except OSError:
        pass
    return len(mensagens)


def substituir(chave, pasta, mensagens):
    """Grava a conversa da area com as mensagens editadas a mao."""
    if not pasta:
        pasta = str((_ler_ficheiro(caminho_do_historico(chave)) or {}).get("pasta") or "")
    limpas = []
    for item in mensagens or []:
        texto = (item or {}).get("text") or ""
        if not texto.strip():
            continue
        papel = (item or {}).get("role") or "user"
        limpas.append({"role": papel, "text": texto})
    dados = {"chave": chave, "pasta": pasta or "", "atualizado": time.time(), "mensagens": limpas}
    gravar_json_atomico(caminho_do_historico(chave), dados)
    try:
        os.unlink(_caminho_do_marcador(chave))
    except OSError:
        pass
    return len(limpas)


def _ler_ficheiro(caminho):
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def carregar(chave, pasta):
    """A conversa gravada da area, ou [] quando nao ha nenhuma que sirva.

    So serve quando a pasta bate: a mesma area reaproveitada noutro projeto nao
    pode herdar a conversa do anterior.
    """
    from google.genai import types

    caminho = caminho_do_historico(chave)
    dados = _ler_ficheiro(caminho)
    if not isinstance(dados, dict):
        return []
    if _pasta_normalizada(dados.get("pasta")) != _pasta_normalizada(pasta):
        return []
    historico = []
    for item in dados.get("mensagens") or []:
        texto = (item or {}).get("text") or ""
        if not texto.strip():
            continue
        papel = (item or {}).get("role") or "user"
        historico.append(types.Content(role=papel, parts=[types.Part.from_text(text=texto)]))
    return historico


def _caminho_do_marcador(chave):
    return os.path.join(PASTA_DO_HISTORICO, f"{_chave_segura(chave)}.limpo")


def conversa_foi_limpa(chave):
    """True quando a conversa desta area foi apagada a mao e nao voltou a crescer."""
    return os.path.exists(_caminho_do_marcador(chave))


def apagar(chave):
    try:
        os.unlink(caminho_do_historico(chave))
        apagado = True
    except OSError:
        apagado = False
    try:
        with open(_caminho_do_marcador(chave), "w", encoding="utf-8") as f:
            f.write(str(time.time()))
    except OSError:
        pass
    return apagado


def guardar_da_area(chave, pasta, historico):
    """Atalho tolerante a falha: no fim de um turno ninguem pode rebentar por isto."""
    try:
        return guardar(chave, pasta, historico)
    except OSError as erro:
        print(f"[historico] nao consegui gravar a conversa da area {chave}: {erro}")
        return 0
