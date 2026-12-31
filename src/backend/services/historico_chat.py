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

import bisect
import json
import os
import time

from src.backend.config import DATA_DIR
from src.backend.services.persistencia import gravar_json_atomico
from src.backend.services.session import epoch_de_id_grupo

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


def _todas_as_mensagens(historico):
    mensagens = []
    for content in list(historico or []):
        texto = _texto_da_mensagem(content)
        if not texto.strip():
            continue
        mensagens.append({"role": getattr(content, "role", "") or "user", "text": texto})
    return mensagens


def _cortar_no_teto(mensagens):
    """As ultimas mensagens que cabem no teto, da mais nova para tras.

    Corta pelo FIM porque o que interessa ao acordar e o que foi combinado por
    ultimo - o inicio de uma missao longa ja esta resumido no log e no MISSAO.md.
    """
    escolhidas = []
    total = 0
    for item in reversed(mensagens):
        total += len(item["text"])
        if total > MAXIMO_DE_CARACTERES:
            break
        escolhidas.append(item)
        if len(escolhidas) >= MAXIMO_DE_MENSAGENS:
            break
    escolhidas.reverse()
    return escolhidas


def _primeira_linha(texto, limite=70):
    for linha in str(texto or "").splitlines():
        limpa = linha.strip()
        if limpa:
            return limpa[:limite]
    return ""


def nome_da_tarefa(turno_id, quando=None, tarefas=None):
    """O nome que o painel do historico da a este turno ('Tarefa N' do dia).

    A numeracao e a MESMA do painel: ordem cronologica dos turnos do dia nos
    logs da sessao (indices leves), contando 1 no mais antigo do dia.
    """
    quando = quando if quando is not None else time.time()
    dia = time.strftime("%d/%m/%Y", time.localtime(quando))
    epoca = epoch_de_id_grupo(turno_id)
    lista = []
    if epoca:
        try:
            from src.backend.services.session_index import turnos_do_dia
            lista = turnos_do_dia(dia)
        except Exception:
            lista = []
    if epoca and lista:
        return "Tarefa " + str(bisect.bisect_left(lista, epoca) + 1)
    quantas = sum(1 for t in (tarefas or []) if str((t or {}).get("data") or "") == dia)
    return "Tarefa " + str(quantas + 1)


def _ajustar_tarefas(tarefas, cortadas):
    """Desloca as tarefas guardadas quando o teto corta mensagens pelo inicio."""
    lista = [dict(t) for t in (tarefas or []) if isinstance(t, dict)]
    if cortadas <= 0:
        return lista
    saida = []
    for item in lista:
        ate = int(item.get("ate") or 0) - cortadas
        if ate <= 0:
            continue
        item["de"] = max(0, int(item.get("de") or 0) - cortadas)
        item["ate"] = ate
        saida.append(item)
    return saida


def guardar(chave, pasta, historico, turno_id="", titulo="", commit="", commit_nome=""):
    """Grava a conversa da area. Devolve quantas mensagens ficaram em disco."""
    todas = _todas_as_mensagens(historico)
    mensagens = _cortar_no_teto(todas)
    caminho = caminho_do_historico(chave)
    anterior = _ler_ficheiro(caminho)
    if not isinstance(anterior, dict):
        anterior = {}
    total_antes = len(anterior.get("mensagens") or [])
    cortadas = max(0, len(todas) - len(mensagens))
    tarefas = _ajustar_tarefas(anterior.get("tarefas"), cortadas)
    novas = (len(todas) - total_antes) if anterior else min(len(todas), 2)
    if turno_id and novas > 0:
        tarefas = [t for t in tarefas if str(t.get("id") or "") != str(turno_id)]
        quando = time.time()
        tarefas.append({
            "id": str(turno_id),
            "nome": nome_da_tarefa(turno_id, quando, tarefas),
            "data": time.strftime("%d/%m/%Y", time.localtime(quando)),
            "quando": quando,
            "titulo": _primeira_linha(titulo),
            "commit": commit or "",
            "commit_nome": (commit_nome or "").strip(),
            "de": max(0, len(mensagens) - min(novas, len(mensagens))),
            "ate": len(mensagens),
        })
    dados = {
        "chave": chave,
        "pasta": pasta or "",
        "atualizado": time.time(),
        "mensagens": mensagens,
        "tarefas": tarefas,
        "tarefas_retroativas": bool(anterior.get("tarefas_retroativas")),
    }
    gravar_json_atomico(caminho, dados)
    try:
        os.unlink(_caminho_do_marcador(chave))
    except OSError:
        pass
    return len(mensagens)


def substituir(chave, pasta, mensagens, tarefas=None):
    """Grava a conversa da area com as mensagens editadas a mao."""
    caminho = caminho_do_historico(chave)
    anterior = _ler_ficheiro(caminho)
    if not isinstance(anterior, dict):
        anterior = {}
    if not pasta:
        pasta = str(anterior.get("pasta") or "")
    limpas = []
    for item in mensagens or []:
        texto = (item or {}).get("text") or ""
        if not texto.strip():
            continue
        papel = (item or {}).get("role") or "user"
        limpas.append({"role": papel, "text": texto})
    if tarefas is None:
        tarefas = anterior.get("tarefas") or []
    validas = []
    for item in tarefas or []:
        if not isinstance(item, dict):
            continue
        de = int(item.get("de") or 0)
        ate = int(item.get("ate") or 0)
        if de < 0 or ate > len(limpas) or ate <= de:
            continue
        validas.append(item)
    dados = {"chave": chave, "pasta": pasta or "", "atualizado": time.time(),
             "mensagens": limpas, "tarefas": validas,
             "tarefas_retroativas": bool(anterior.get("tarefas_retroativas"))}
    gravar_json_atomico(caminho, dados)
    try:
        os.unlink(_caminho_do_marcador(chave))
    except OSError:
        pass
    return len(limpas)


def preencher_tarefas(chave):
    """Nomeia as tarefas das mensagens ja gravadas casando-as com as rodadas dos logs."""
    from src.backend.services.session_index import rodadas_dos_indices

    caminho = caminho_do_historico(chave)
    dados = _ler_ficheiro(caminho)
    if not isinstance(dados, dict):
        return 0
    mensagens = dados.get("mensagens") or []
    tarefas = [t for t in (dados.get("tarefas") or []) if isinstance(t, dict)]
    tarefas.sort(key=lambda t: int(t.get("de") or 0))
    menor_de = int(tarefas[0].get("de") or 0) if tarefas else len(mensagens)
    rodadas = rodadas_dos_indices() if mensagens and menor_de > 0 else []
    rodadas.sort(key=lambda r: r[0])
    cursor = len(mensagens) - 1
    novas = []
    for epoca, rodada, _dia in reversed(rodadas):
        if cursor < 1:
            break
        resposta = str((rodada or {}).get("aiResponse") or "").strip()
        if not resposta:
            continue
        inicio = resposta[:60]
        achado = None
        for j in range(cursor, max(-1, cursor - 10), -1):
            m = mensagens[j] or {}
            if m.get("role") == "model" and inicio in str(m.get("text") or ""):
                achado = j
                break
        if achado is None or achado < 1:
            break
        if (mensagens[achado - 1] or {}).get("role") != "user":
            break
        de, ate = achado - 1, achado + 1
        cursor = achado - 1
        if ate > menor_de:
            if de < menor_de:
                break
            continue
        if ate < menor_de:
            break
        novas.append((de, ate, epoca, rodada))
        menor_de = de
    for de, ate, epoca, rodada in novas:
        quando = epoca / 1000.0
        turno = str(rodada.get("turnId") or rodada.get("id") or "")
        tarefas.append({
            "id": turno,
            "nome": nome_da_tarefa(turno, quando),
            "data": time.strftime("%d/%m/%Y", time.localtime(quando)),
            "quando": quando,
            "titulo": _primeira_linha((mensagens[de] or {}).get("text") or ""),
            "commit": str(rodada.get("commit") or ""),
            "commit_nome": str(rodada.get("commit_nome") or ""),
            "de": de,
            "ate": ate,
        })
    tarefas.sort(key=lambda t: int(t.get("de") or 0))
    dados["tarefas"] = tarefas
    dados["tarefas_retroativas"] = True
    try:
        gravar_json_atomico(caminho, dados)
    except OSError:
        return 0
    return len(novas)


def anotar_commit(turno_id, hash_commit, mensagem="", chave=None):
    """Guarda o commit do git na tarefa do historico que corresponde ao turno."""
    if not turno_id or not hash_commit:
        return False
    if chave is None:
        try:
            from src.backend.state import chave_do_workspace
            chave = chave_do_workspace()
        except Exception:
            chave = "principal"
    caminho = caminho_do_historico(chave)
    dados = _ler_ficheiro(caminho)
    if not isinstance(dados, dict):
        return False
    alvo = None
    for item in dados.get("tarefas") or []:
        if isinstance(item, dict) and str(item.get("id") or "") == str(turno_id):
            alvo = item
            break
    if alvo is None:
        return False
    alvo["commit"] = hash_commit
    alvo["commit_nome"] = (mensagem or "").strip()
    try:
        gravar_json_atomico(caminho, dados)
    except OSError:
        return False
    return True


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


def guardar_da_area(chave, pasta, historico, turno_id="", titulo="", commit="", commit_nome=""):
    """Atalho tolerante a falha: no fim de um turno ninguem pode rebentar por isto."""
    try:
        return guardar(chave, pasta, historico, turno_id=turno_id, titulo=titulo,
                       commit=commit, commit_nome=commit_nome)
    except OSError as erro:
        print(f"[historico] nao consegui gravar a conversa da area {chave}: {erro}")
        return 0
