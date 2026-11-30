"""Le o log do Unreal Editor e devolve o que ele escreveu de novo.

Serve para ouvir o outro lado: quando uma chamada ao editor devolve um erro
seco, a razao completa costuma aparecer escrita no log dele segundos depois.
"""

import os
import re
import time

_VALIDADE_DA_PASTA = 60.0
_LINHAS_A_GUARDAR = 40

_RELEVANTE = re.compile(r"\b(Error|Warning)\b")
_ESTAMPADO = re.compile(r"^(?:\[[^\]]*\]\s*)+")

_estado = {"pasta": None, "quando": 0.0, "log": None, "posicao": None}


def pasta_do_projeto():
    agora = time.time()
    if _estado["pasta"] and agora - _estado["quando"] < _VALIDADE_DA_PASTA:
        return _estado["pasta"]
    pasta = None
    try:
        import psutil

        for processo in psutil.process_iter(["name", "cmdline"]):
            if "unrealeditor" not in (processo.info.get("name") or "").lower():
                continue
            for parte in processo.info.get("cmdline") or []:
                if str(parte).lower().endswith(".uproject"):
                    pasta = os.path.dirname(str(parte))
                    break
            if pasta:
                break
    except Exception:
        return _estado["pasta"]
    _estado["pasta"], _estado["quando"] = pasta, agora
    return pasta


def caminho_do_log():
    pasta = pasta_do_projeto()
    if not pasta:
        return None
    raiz = os.path.join(pasta, "Saved", "Logs")
    if not os.path.isdir(raiz):
        return None
    candidatos = []
    for nome in os.listdir(raiz):
        minusculo = nome.lower()
        if not minusculo.endswith(".log") or "backup" in minusculo:
            continue
        caminho = os.path.join(raiz, nome)
        try:
            candidatos.append((os.path.getmtime(caminho), caminho))
        except OSError:
            continue
    return max(candidatos)[1] if candidatos else None


def _relevantes(linhas):
    return [linha.rstrip() for linha in linhas if _RELEVANTE.search(linha)]


def _ler_de(caminho, posicao):
    with open(caminho, "r", encoding="utf-8", errors="replace") as ficheiro:
        ficheiro.seek(posicao)
        return ficheiro.readlines()


def marcar():
    caminho = caminho_do_log()
    if not caminho:
        return None
    try:
        _estado["log"], _estado["posicao"] = caminho, os.path.getsize(caminho)
    except OSError:
        return None
    return caminho


def novos(limite=_LINHAS_A_GUARDAR):
    caminho = caminho_do_log()
    if not caminho:
        return []
    try:
        tamanho = os.path.getsize(caminho)
    except OSError:
        return []
    anterior = _estado["posicao"]
    if _estado["log"] != caminho or anterior is None or tamanho < anterior:
        _estado["log"], _estado["posicao"] = caminho, tamanho
        return []
    try:
        linhas = _ler_de(caminho, anterior)
    except OSError:
        return []
    _estado["posicao"] = tamanho
    return _relevantes(linhas)[-limite:]


def ultimos(limite=_LINHAS_A_GUARDAR):
    caminho = caminho_do_log()
    if not caminho:
        return []
    try:
        with open(caminho, "r", encoding="utf-8", errors="replace") as ficheiro:
            linhas = ficheiro.readlines()
    except OSError:
        return []
    return _relevantes(linhas)[-limite:]


def _sem_estampado(linha):
    return _ESTAMPADO.sub("", linha).strip()


def como_texto(linhas, titulo):
    if not linhas:
        return ""
    agrupadas = []
    for linha in linhas:
        corpo = _sem_estampado(linha)
        if agrupadas and agrupadas[-1][0] == corpo:
            agrupadas[-1][1] += 1
        else:
            agrupadas.append([corpo, 1])
    saida = [f"{titulo} ({len(linhas)} linha(s)):"]
    for corpo, vezes in agrupadas:
        saida.append(f"- {corpo[:220]}" + (f"  (x{vezes})" if vezes > 1 else ""))
    return "\n".join(saida)


def bloco_novo():
    return como_texto(novos(), "LOG DO UNREAL, NOVO")
