"""Auditoria numerica de movimento e camera a partir de um log por quadro (Unreal PIE)."""

import csv
import json
import math
import os

from src.backend.services.file_service import resolver_caminho
from src.backend.state import emit_event
from src.backend.tools import telemetria_marcha
from src.backend.tools.registry import register

LIMIARES_PADRAO = {"deslize": 15.0, "zigzag": 2.0, "reversao": 6.0, "jerk": 1500.0, "roll": 2.0, "folga": 3.0}
PES = ("leftfoot", "rightfoot", "lefttoebase", "righttoebase", "foot_l", "foot_r", "foot_left", "foot_right")
POSICAO_NA_COLUNA = {
    "pelvis": 0, "hips": 0,
    "spine01": 1, "spine_01": 1, "spine1": 1,
    "spine02": 2, "spine_02": 2, "spine2": 2,
    "spine": 3, "spine03": 4, "spine_03": 4, "spine3": 4, "chest": 5,
    "neck": 6, "head": 7,
}
CAMPOS_DE_FOLGA = ("clearances", "clearance", "folgas", "distancias")
CAMPOS_DE_PENETRACAO = ("penetrations", "penetration", "penetracoes")
CAMPOS_CONHECIDOS = {"t", "time", "tempo", "bones", "ossos", "camera", "cam", "fps", "ator", "cenario", "fonte"}
TAMANHO_DA_JANELA = 0.5
MINIMO_DE_QUADROS = 3


@register(
    "tool_telemetria_unreal",
    "Audita animacao e camera de um log por quadro (JSON ou CSV) do Unreal sem depender de print: mede deslize do pe, coluna em S, jerk angular, roll da camera, folga mao-objeto e penetracao, e devolve so as janelas de anomalia. Com 'comparar_com' da o delta A->B. LEIA O MANUAL: tool_manual('tool_telemetria_unreal').",
    {
        "log": {
            "tipo": "STRING",
            "obrig": True,
            "padrao": "",
            "desc": "O log de telemetria (JSON ou CSV), no projeto ou fora dele.",
        },
        "comparar_com": {
            "tipo": "STRING",
            "padrao": "",
            "desc": "Um segundo log (depois do ajuste) para comparar A->B com delta percentual de cada metrica.",
        },
        "limiares": {
            "tipo": "STRING",
            "padrao": "",
            "desc": "Limiares que mudam do padrao: 'deslize=15,zigzag=2,reversao=6,jerk=1500,roll=2,folga=3'.",
        },
        "janelas": {
            "tipo": "INTEGER",
            "padrao": 5,
            "desc": "Quantas janelas de anomalia mostrar (ordenadas pela pior).",
        },
    },
    familia="unreal",
)
def tool_telemetria_unreal(log, comparar_com="", limiares="", janelas=5):
    """Audita um log de telemetria de movimento e devolve metricas e janelas de anomalia."""
    emit_event("executing", function=f"Telemetria de movimento: {log}")
    caminho, erro = resolver_caminho(log, permitir_extra=True)
    if erro:
        return erro
    if not os.path.isfile(caminho):
        return f"ERRO: arquivo nao encontrado: {log}"
    try:
        frames, meta = _ler_log(caminho)
    except (OSError, ValueError) as falha:
        return f"ERRO: nao consegui ler '{log}' ({falha})."
    if len(frames) < MINIMO_DE_QUADROS:
        return f"ERRO: '{log}' tem {len(frames)} quadro(s); preciso de pelo menos {MINIMO_DE_QUADROS}."
    limites = _limiares(limiares)
    metricas, anomalias = _analisar(frames, limites)
    relato = _relatorio(metricas, anomalias, limites, meta, int(janelas), os.path.basename(caminho))
    if comparar_com:
        outro_caminho, erro2 = resolver_caminho(comparar_com, permitir_extra=True)
        if erro2:
            return relato + "\n\n" + erro2
        if not os.path.isfile(outro_caminho):
            return relato + f"\n\nERRO: arquivo de comparacao nao encontrado: {comparar_com}"
        try:
            frames_b, _ = _ler_log(outro_caminho)
        except (OSError, ValueError) as falha:
            return relato + f"\n\nERRO: nao consegui ler '{comparar_com}' ({falha})."
        if len(frames_b) < MINIMO_DE_QUADROS:
            return relato + f"\n\nERRO: '{comparar_com}' tem quadros de menos para comparar."
        metricas_b, _ = _analisar(frames_b, limites)
        relato += "\n\n" + _comparacao(metricas, metricas_b, os.path.basename(caminho), os.path.basename(comparar_com))
    return relato


def _limiares(texto):
    limites = dict(LIMIARES_PADRAO)
    for pedaco in str(texto or "").replace(";", ",").split(","):
        if "=" not in pedaco:
            continue
        chave, valor = pedaco.split("=", 1)
        chave = chave.strip().lower()
        try:
            numero = float(valor.strip())
        except ValueError:
            continue
        if chave in limites and numero > 0:
            limites[chave] = numero
    return limites


def _ler_log(caminho):
    with open(caminho, "r", encoding="utf-8", errors="replace") as arquivo:
        texto = arquivo.read()
    if caminho.lower().endswith(".csv"):
        return _ler_csv(texto)
    dados = json.loads(texto)
    meta = {}
    if isinstance(dados, dict):
        meta = {chave: dados[chave] for chave in ("fps", "ator", "cenario", "fonte") if chave in dados}
        bruto = dados.get("frames") or dados.get("quadros") or dados.get("amostras") or []
    elif isinstance(dados, list):
        bruto = dados
    else:
        raise ValueError("o JSON nao e uma lista de quadros nem um objeto com 'frames'")
    frames = []
    for indice, item in enumerate(bruto):
        quadro = _normalizar_quadro(item, indice)
        if quadro is not None:
            frames.append(quadro)
    return frames, meta


def _normalizar_quadro(item, indice):
    if not isinstance(item, dict):
        return None
    tempo = item.get("t", item.get("time", item.get("tempo")))
    if tempo is None:
        return None
    quadro = {"t": float(tempo), "bones": {}, "camera": None, "clearances": {}, "penetrations": {}}
    ossos = item.get("bones") if isinstance(item.get("bones"), dict) else item.get("ossos")
    if isinstance(ossos, dict):
        for nome, valor in ossos.items():
            convertido = _osso(valor)
            if convertido:
                quadro["bones"][str(nome)] = convertido
    for nome, valor in item.items():
        if nome in CAMPOS_CONHECIDOS or nome in quadro["bones"]:
            continue
        convertido = _osso(valor)
        if convertido:
            quadro["bones"][str(nome)] = convertido
    camera = item.get("camera", item.get("cam"))
    if camera is not None:
        quadro["camera"] = _camera(camera)
    for chave in CAMPOS_DE_FOLGA:
        if isinstance(item.get(chave), dict):
            quadro["clearances"].update(_pares_numericos(item[chave]))
    for chave in CAMPOS_DE_PENETRACAO:
        if isinstance(item.get(chave), dict):
            quadro["penetrations"].update(_pares_numericos(item[chave]))
    return quadro


def _pares_numericos(dicionario):
    saida = {}
    for chave, valor in dicionario.items():
        try:
            saida[str(chave)] = float(valor)
        except (TypeError, ValueError):
            continue
    return saida


def _osso(valor):
    if isinstance(valor, dict):
        loc = valor.get("loc") or valor.get("location") or valor.get("pos") or valor.get("posicao") or []
        rot = valor.get("rot") or valor.get("rotation") or valor.get("rotacao") or []
        if not loc and not rot:
            return None
        return {"loc": _numeros(loc, 3), "rot": _numeros(rot, 3)}
    if isinstance(valor, (list, tuple)):
        numeros = _numeros(valor, 6)
        if len(numeros) >= 6:
            return {"loc": numeros[:3], "rot": numeros[3:6]}
        if len(numeros) >= 3:
            return {"loc": numeros[:3], "rot": []}
    return None


def _numeros(valores, limite):
    saida = []
    for valor in list(valores)[:limite]:
        try:
            saida.append(float(valor))
        except (TypeError, ValueError):
            saida.append(0.0)
    return saida


def _camera(valor):
    if isinstance(valor, dict):
        rot = valor.get("rot") or valor.get("rotation") or valor.get("rotacao") or valor.get("rpy") or []
        if rot:
            return {"rot": _numeros(rot, 3)}
        return None
    numeros = _numeros(valor, 6)
    if len(numeros) >= 6:
        return {"rot": numeros[3:6]}
    if len(numeros) >= 3:
        return {"rot": numeros[:3]}
    return None


def _ler_csv(texto):
    leitor = csv.DictReader(texto.splitlines())
    por_tempo = {}
    for linha in leitor:
        bruto_t = linha.get("t") or linha.get("time") or linha.get("tempo")
        if bruto_t is None or not str(bruto_t).strip():
            continue
        try:
            tempo = float(bruto_t)
        except ValueError:
            continue
        quadro = por_tempo.setdefault(tempo, {"t": tempo, "bones": {}, "camera": None, "clearances": {}, "penetrations": {}})
        nome = (linha.get("bone") or linha.get("osso") or linha.get("nome") or "").strip()
        if not nome:
            continue
        loc = _trio(linha, "x", "y", "z")
        rot = _trio(linha, "pitch", "yaw", "roll") or _trio(linha, "rx", "ry", "rz")
        if nome.lower() in ("camera", "cam", "camara"):
            if rot:
                quadro["camera"] = {"rot": rot}
            continue
        if loc or rot:
            quadro["bones"][nome] = {"loc": loc or [], "rot": rot or []}
    return [por_tempo[chave] for chave in sorted(por_tempo)], {}


def _trio(linha, primeiro, segundo, terceiro):
    try:
        return [float(linha[primeiro]), float(linha[segundo]), float(linha[terceiro])]
    except (KeyError, TypeError, ValueError):
        return []


def _dif_angulo(anterior, novo):
    return (novo - anterior + 180.0) % 360.0 - 180.0


def _analisar(frames, limites):
    metricas = {"amostras": len(frames), "duracao": frames[-1]["t"] - frames[0]["t"], "t0": frames[0]["t"]}
    anomalias = []
    _analisar_pes(frames, limites, anomalias, metricas)
    _analisar_coluna(frames, limites, anomalias, metricas)
    _analisar_jerk(frames, limites, anomalias, metricas)
    _analisar_camera(frames, limites, anomalias, metricas)
    _analisar_folgas(frames, limites, anomalias, metricas)
    metricas["marcha"] = telemetria_marcha.medir(frames)
    return metricas, anomalias


def _analisar_pes(frames, limites, anomalias, metricas):
    nomes = sorted({nome for quadro in frames for nome in quadro["bones"] if nome.lower() in PES})
    pior_medio = 0.0
    for nome in nomes:
        serie = []
        for quadro in frames:
            osso = quadro["bones"].get(nome)
            quadril = None
            for chave in ("Hips", "hips", "Pelvis", "pelvis"):
                if chave in quadro["bones"] and len(quadro["bones"][chave]["loc"]) >= 3:
                    quadril = quadro["bones"][chave]["loc"]
                    break
            if osso is None or len(osso["loc"]) < 3 or quadril is None:
                continue
            serie.append((quadro["t"], osso["loc"], osso["loc"][2] - quadril[2]))
        if len(serie) < MINIMO_DE_QUADROS:
            continue
        alturas = [rel for _, _, rel in serie]
        minimo, maximo = min(alturas), max(alturas)
        faixa = max(maximo - minimo, 1e-6)
        altura_de_apoio = minimo + max(0.2 * faixa, 0.5)
        velocidades = []
        salto_anterior = False
        for (t0, p0, r0), (t1, p1, r1) in zip(serie, serie[1:]):
            intervalo = t1 - t0
            if intervalo <= 0:
                continue
            salto = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) > 40.0 * intervalo
            if r0 > altura_de_apoio or r1 > altura_de_apoio or salto or salto_anterior:
                salto_anterior = salto
                continue
            velocidade = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / intervalo
            velocidades.append((t1, velocidade))
            if velocidade > limites["deslize"]:
                anomalias.append({"t": t1, "tipo": "deslize_pe", "valor": velocidade,
                                  "limiar": limites["deslize"], "detalhe": nome})
        if not velocidades:
            continue
        medio = sum(v for _, v in velocidades) / len(velocidades)
        pior_medio = max(pior_medio, medio)
        chave = f"deslize_{nome.lower()}"
        metricas[chave] = medio
        metricas.setdefault("_piores", {})[chave] = max(velocidades, key=lambda item: item[1])
    metricas["deslize_pe"] = pior_medio


def _ordem_da_coluna(quadro):
    candidatos = []
    for nome, osso in quadro["bones"].items():
        if nome.lower() in POSICAO_NA_COLUNA and len(osso["loc"]) >= 3:
            candidatos.append((nome, osso))
    if len(candidatos) < 2:
        return []
    pelvis = None
    for nome, osso in candidatos:
        if nome.lower() in ("hips", "pelvis"):
            pelvis = osso
            break
    if pelvis is not None:
        base = pelvis["loc"]
        candidatos.sort(key=lambda item: sum((item[1]["loc"][e] - base[e]) ** 2 for e in range(3)))
    else:
        candidatos.sort(key=lambda item: POSICAO_NA_COLUNA[item[0].lower()])
    return [nome for nome, _ in candidatos]


def _analisar_coluna(frames, limites, anomalias, metricas):
    cadeias = []
    medias = {}
    for quadro in frames:
        nomes = _ordem_da_coluna(quadro)
        yaws = []
        for nome in nomes:
            osso = quadro["bones"][nome]
            if len(osso["rot"]) >= 2:
                yaws.append((nome, osso["rot"][1]))
        if len(yaws) < 2:
            continue
        base = yaws[0][1]
        relativos = [(nome, _dif_angulo(base, yaw)) for nome, yaw in yaws]
        cadeias.append((quadro["t"], relativos))
        for nome, valor in relativos:
            soma = medias.setdefault(nome, [0.0, 0])
            soma[0] += valor
            soma[1] += 1
    if not cadeias:
        return
    offset = {nome: soma[0] / soma[1] for nome, soma in medias.items()}
    zigzags = []
    acumulados = []
    for tempo, relativos in cadeias:
        ajustados = [valor - offset[nome] for nome, valor in relativos]
        deltas = [_dif_angulo(ajustados[i], ajustados[i + 1]) for i in range(len(ajustados) - 1)]
        zig = 0.0
        for indice in range(1, len(deltas)):
            if deltas[indice] * deltas[indice - 1] < 0:
                zig += abs(deltas[indice])
        zigzags.append((tempo, zig))
        acumulados.append((tempo, sum(ajustados)))
        if zig > limites["zigzag"]:
            anomalias.append({"t": tempo, "tipo": "coluna_s", "valor": zig,
                              "limiar": limites["zigzag"], "detalhe": "cadeia da coluna"})
    duracao = max(zigzags[-1][0] - zigzags[0][0], 1e-6)
    metricas["zigzag"] = sum(z for _, z in zigzags) / len(zigzags)
    metricas["zigzag_max"] = max(z for _, z in zigzags)
    reversoes = 0
    derivada_anterior = None
    for (t0, c0), (t1, c1) in zip(acumulados, acumulados[1:]):
        intervalo = t1 - t0
        if intervalo <= 0:
            continue
        derivada = _dif_angulo(c0, c1) / intervalo
        if abs(derivada) < 0.5:
            continue
        if derivada_anterior is not None and derivada * derivada_anterior < 0:
            reversoes += 1
            if anomalias is not None and duracao > 0:
                taxa = reversoes / duracao
                if taxa > limites["reversao"]:
                    anomalias.append({"t": t1, "tipo": "reversao_coluna", "valor": taxa,
                                      "limiar": limites["reversao"], "detalhe": "torcao acumulada"})
        derivada_anterior = derivada
    metricas["reversao"] = reversoes / duracao


def _analisar_jerk(frames, limites, anomalias, metricas):
    pior = {"valor": 0.0, "t": 0.0, "detalhe": ""}
    nomes = sorted({nome for quadro in frames for nome in quadro["bones"]})
    for nome in nomes:
        serie = [(quadro["t"], quadro["bones"][nome]["rot"]) for quadro in frames
                 if nome in quadro["bones"] and len(quadro["bones"][nome]["rot"]) >= 3]
        if len(serie) < MINIMO_DE_QUADROS:
            continue
        velocidade_anterior = None
        aceleracao_anterior = None
        for (t0, r0), (t1, r1) in zip(serie, serie[1:]):
            intervalo = t1 - t0
            if intervalo <= 0:
                continue
            bruto = [_dif_angulo(r0[eixo], r1[eixo]) for eixo in range(3)]
            if max(abs(x) for x in bruto) > 60.0:
                velocidade_anterior = None
                aceleracao_anterior = None
                continue
            velocidade = [valor / intervalo for valor in bruto]
            if velocidade_anterior is not None:
                aceleracao = [(velocidade[eixo] - velocidade_anterior[eixo]) / intervalo for eixo in range(3)]
                if aceleracao_anterior is not None:
                    jerk = max(abs((aceleracao[eixo] - aceleracao_anterior[eixo]) / intervalo) for eixo in range(3))
                    if jerk > pior["valor"]:
                        pior = {"valor": jerk, "t": t1, "detalhe": nome}
                    if jerk > limites["jerk"]:
                        anomalias.append({"t": t1, "tipo": "jerk", "valor": jerk,
                                          "limiar": limites["jerk"], "detalhe": nome})
                aceleracao_anterior = aceleracao
            velocidade_anterior = velocidade
    metricas["jerk_max"] = pior


def _analisar_camera(frames, limites, anomalias, metricas):
    rolos = []
    for quadro in frames:
        camera = quadro.get("camera")
        if not camera or len(camera.get("rot", [])) < 3:
            continue
        rolo = abs(camera["rot"][2])
        rolos.append(rolo)
        if rolo > limites["roll"]:
            anomalias.append({"t": quadro["t"], "tipo": "roll_camera", "valor": rolo,
                              "limiar": limites["roll"], "detalhe": "camera"})
    if rolos:
        metricas["roll_max"] = max(rolos)


def _analisar_folgas(frames, limites, anomalias, metricas):
    minimas = {}
    penetracoes = 0
    for quadro in frames:
        for par, valor in quadro["clearances"].items():
            atual = minimas.get(par)
            if atual is None or valor < atual["valor"]:
                minimas[par] = {"valor": valor, "t": quadro["t"]}
            if valor < limites["folga"]:
                anomalias.append({"t": quadro["t"], "tipo": "folga", "valor": valor,
                                  "limiar": limites["folga"], "detalhe": par})
        houve = False
        for par, valor in quadro["penetrations"].items():
            if valor > 0:
                houve = True
                anomalias.append({"t": quadro["t"], "tipo": "penetracao", "valor": valor,
                                  "limiar": 0.0, "detalhe": par})
        if houve:
            penetracoes += 1
    metricas["folgas"] = minimas
    metricas["penetracao_quadros"] = penetracoes
    if minimas:
        metricas["folga_min"] = min(item["valor"] for item in minimas.values())


def _janelas_de_anomalia(anomalias, quantas, tamanho=TAMANHO_DA_JANELA):
    grupos = {}
    for anomalia in anomalias:
        chave = math.floor(anomalia["t"] / tamanho)
        grupo = grupos.setdefault(chave, {"inicio": chave * tamanho, "fim": (chave + 1) * tamanho,
                                          "gravidade": 0.0, "tipos": {}, "piores": []})
        referencia = anomalia["limiar"] if anomalia["limiar"] else max(abs(anomalia["valor"]), 1e-6)
        excesso = anomalia["valor"] / referencia if referencia else anomalia["valor"]
        grupo["gravidade"] += abs(excesso)
        tipo = grupo["tipos"].setdefault(anomalia["tipo"], {"n": 0, "pior": anomalia})
        tipo["n"] += 1
        if abs(anomalia["valor"]) > abs(tipo["pior"]["valor"]):
            tipo["pior"] = anomalia
        grupo["piores"].append(anomalia)
    ordenadas = sorted(grupos.values(), key=lambda item: -item["gravidade"])
    return ordenadas[:max(int(quantas), 0)]


def _relatorio(metricas, anomalias, limites, meta, quantas_janelas, nome):
    linhas = [
        f"TELEMETRIA DE MOVIMENTO — {nome}: {metricas['amostras']} quadros, "
        f"{metricas['duracao']:.2f} s"
        + (f", {meta.get('fps')} Hz" if meta.get("fps") else "")
        + (f" | cenario: {meta.get('cenario')}" if meta.get("cenario") else ""),
        "",
        "METRICAS (limiar em parenteses; OK = dentro do limiar):",
    ]
    linhas.append(_linha_metrica("  deslize do pe (medio)", metricas.get("deslize_pe"),
                                 "unid/s", limites["deslize"]))
    if "zigzag" in metricas:
        linhas.append(_linha_metrica("  coluna em S (zigzag medio)", metricas["zigzag"],
                                     "graus", limites["zigzag"]))
        linhas.append(_linha_metrica("  coluna em S (pior quadro)", metricas.get("zigzag_max"),
                                     "graus", limites["zigzag"]))
    if "reversao" in metricas:
        linhas.append(_linha_metrica("  reversao da torcao da coluna", metricas["reversao"],
                                     "/s", limites["reversao"]))
    if "jerk_max" in metricas:
        pior = metricas["jerk_max"]
        linhas.append(_linha_metrica(
            f"  jerk angular (pior: {pior['detalhe']} @ {pior['t']:.2f}s)", pior["valor"],
            "graus/s3", limites["jerk"]))
    if "roll_max" in metricas:
        linhas.append(_linha_metrica("  roll da camera contra o horizonte", metricas["roll_max"],
                                     "graus", limites["roll"]))
    for par, item in sorted(metricas.get("folgas", {}).items()):
        linhas.append(_linha_metrica(f"  folga {par} (minimo @ {item['t']:.2f}s)", item["valor"],
                                     "unid", limites["folga"], menor_e_melhor=False))
    if metricas.get("penetracao_quadros"):
        linhas.append(f"  penetracao: {metricas['penetracao_quadros']} quadro(s) com sobreposicao (limiar 0) RUIM")
    else:
        linhas.append("  penetracao: 0 quadros NAO")
    linhas.extend(telemetria_marcha.texto(metricas.get("marcha")))
    linhas.append("")
    if not anomalias:
        linhas.append("NENHUMA ANOMALIA: todas as metricas ficaram dentro do limiar.")
        return "\n".join(linhas)
    linhas.append(f"JANELAS DE ANOMALIA ({len(anomalias)} leitura(s) fora do limiar; top {quantas_janelas}):")
    for grupo in _janelas_de_anomalia(anomalias, quantas_janelas):
        resumo = "; ".join(
            f"{tipo} x{dados['n']} (pior {dados['pior']['valor']:.2f} @ {dados['pior']['t']:.2f}s, "
            f"{dados['pior']['detalhe']})"
            for tipo, dados in sorted(grupo["tipos"].items(), key=lambda item: -item[1]["n"]))
        linhas.append(f"  t={grupo['inicio']:.1f}–{grupo['fim']:.1f}s  gravidade={grupo['gravidade']:.2f}  {resumo}")
    linhas.append("")
    linhas.append("Para corrigir: comece pela janela de maior gravidade e leia o osso/par citado;")
    linhas.append("mexa numa coisa so e repita a medicao com 'comparar_com' apontando para este log.")
    return "\n".join(linhas)


def _linha_metrica(rotulo, valor, unidade, limiar, menor_e_melhor=True):
    if valor is None:
        return f"{rotulo}: (sem dados)"
    if menor_e_melhor:
        estado = "RUIM" if valor > limiar else "OK"
    else:
        estado = "RUIM" if valor < limiar else "OK"
    return f"{rotulo}: {valor:.2f} {unidade} (limiar {limiar:g}) {estado}"


def _comparacao(metricas_a, metricas_b, nome_a, nome_b):
    linhas = [f"COMPARACAO A -> B: {nome_a} -> {nome_b}", ""]
    linhas.append(f"  {'metrica':36} {'A':>10} {'B':>10} {'delta':>9}")
    for rotulo, chave, menor_melhor in (("deslize do pe (medio)", "deslize_pe", True),
                                        ("coluna em S (zigzag medio)", "zigzag", True),
                                        ("coluna em S (pior quadro)", "zigzag_max", True),
                                        ("reversao da torcao (/s)", "reversao", True),
                                        ("roll da camera (max)", "roll_max", True),
                                        ("folga minima", "folga_min", False)):
        a, b = metricas_a.get(chave), metricas_b.get(chave)
        if a is None or b is None:
            continue
        delta = ((b - a) / abs(a) * 100.0) if a else 0.0
        melhor = (b < a) if menor_melhor else (b > a)
        pior = (b > a) if menor_melhor else (b < a)
        marca = "melhor" if melhor else ("pior" if pior else "igual")
        linhas.append(f"  {rotulo:36} {a:10.2f} {b:10.2f} {delta:+9.1f}%  {marca}")
    a, b = metricas_a.get("jerk_max", {}).get("valor"), metricas_b.get("jerk_max", {}).get("valor")
    if a is not None or b is not None:
        a = a or 0.0
        b = b or 0.0
        delta = ((b - a) / a * 100.0) if a else 0.0
        marca = "melhor" if b < a else ("pior" if b > a else "igual")
        linhas.append(f"  {'jerk angular (max)':36} {a:10.2f} {b:10.2f} {delta:+9.1f}%  {marca}")
    pa, pb = metricas_a.get("penetracao_quadros", 0), metricas_b.get("penetracao_quadros", 0)
    linhas.append(f"  {'penetracao (quadros)':36} {pa:10d} {pb:10d}   {'melhor' if pb < pa else ('pior' if pb > pa else 'igual')}")
    linhas.extend(telemetria_marcha.comparar(metricas_a.get("marcha"), metricas_b.get("marcha")))
    return "\n".join(linhas)
