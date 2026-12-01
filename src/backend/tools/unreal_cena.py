"""Ferramenta: espelha os subagentes na cena do Unreal e devolve o ponteiro de cada um."""

import json
import time

from src.backend.services import cena
from src.backend.services.materiais import rotulo_de_material
from src.backend.tools.registry import register

ACOES = ("marcar", "tela", "retrato", "limpar")


@register(
    "tool_cena_do_unreal",
    "Poe o ponteiro 2D com o nome de cada agente por cima do viewport do Unreal - sem criar "
    "nada na cena. 'marcar' regista os agentes; 'tela' devolve a posicao normalizada (0 a 1) "
    "de cada um; 'retrato' grava um PNG do viewport; 'limpar' apaga marcadores 3D antigos. "
    "LEIA O MANUAL: tool_manual('tool_cena_do_unreal')",
    {
        "acao": {
            "tipo": "STRING",
            "desc": "marcar (padrao) | tela | retrato | limpar",
            "padrao": "marcar",
        },
        "agentes": {
            "tipo": "STRING",
            "desc": "JSON [{\"nome\": \"...\", \"x\": 0, \"y\": 0, \"z\": 100}] - as coordenadas sao opcionais",
            "padrao": "",
        },
        "destino": {
            "tipo": "STRING",
            "desc": "PNG do retrato (vazio = gerados/unreal/imagens/)",
            "padrao": "",
        },
    },
)
def tool_cena_do_unreal(acao="marcar", agentes="", destino=""):
    escolhida = str(acao or "marcar").strip().lower()
    if escolhida not in ACOES:
        return f"ERRO: 'acao' tem de ser uma de {', '.join(ACOES)}."
    try:
        if escolhida == "marcar":
            return _marcar(agentes)
        if escolhida == "retrato":
            return _retrato(destino)
        if escolhida == "limpar":
            return f"Removidos {cena.limpar()} marcador(es) da cena."
        return _tela()
    except Exception as erro:
        return f"ERRO: {erro}"


def _marcar(agentes):
    lista = _lista(agentes)
    if isinstance(lista, str):
        return lista
    feitos = cena.marcar(lista)
    if not feitos:
        return "Nenhum agente para marcar - envia 'agentes' com pelo menos um nome."
    linhas = [f"{len(feitos)} ponteiro(s) registado(s), sem nada criado na cena:"]
    for item in feitos:
        local = item["local"]
        linhas.append(f"- {item['nome']} em ({local['x']:.0f}, {local['y']:.0f}, {local['z']:.0f})")
    linhas.append("")
    linhas.append(_tela())
    return "\n".join(linhas)


def _tela():
    pontos = cena.tela()
    rodape = _rodape_da_publicacao()
    if not pontos:
        return f"Nenhum agente registado: chama 'marcar' primeiro.\n{rodape}"
    linhas = ["Ponteiro na tela (x e y de 0 a 1, com 0,5 no centro):"]
    for item in pontos:
        if item.get("erro"):
            linhas.append(f"- {item['nome']}: fora do enquadramento ({item['erro']})")
            continue
        marca = "visivel" if item.get("na_tela") else "fora do enquadramento"
        linhas.append(f"- {item['nome']}: x={item['x']:.3f} y={item['y']:.3f} ({marca})")
    linhas.append("")
    linhas.append(rodape)
    return "\n".join(linhas)


def _rodape_da_publicacao():
    try:
        ultimo = cena.estado_da_publicacao()
    except Exception as erro:
        return f"Ultima pintura: nao consegui ler o estado ({erro})."
    quando = float(ultimo.get("quando") or 0.0)
    if not quando:
        return "Ultima pintura: nenhuma ainda."
    idade = time.monotonic() - quando
    if ultimo.get("visivel"):
        linha = f"Ultima pintura: {ultimo.get('cursores')} cursor(es) desenhado(s), ha {idade:.1f}s."
    else:
        linha = f"Ultima pintura: NAO desenhou ({ultimo.get('motivo') or 'sem motivo'}), ha {idade:.1f}s."
    return linha + _estado_das_janelas()


def _estado_das_janelas():
    try:
        janelas = cena.estado_do_ponteiro_nativo()
    except Exception:
        return ""
    if not janelas:
        return "\nJanelas do ponteiro: nenhuma criada."
    linhas = ["Janelas do ponteiro (o que o Windows ve):"]
    for janela in janelas:
        caixa = janela.get("caixa")
        onde = f"em {caixa[0]},{caixa[1]} com {caixa[2]}x{caixa[3]}" if caixa else "sem caixa"
        marca = "visivel" if janela.get("visivel") else "ESCONDIDA"
        linhas.append(f"- {janela.get('nome')}: {marca}, {onde}")
    return "\n" + "\n".join(linhas)


def _retrato(destino):
    resultado = cena.retrato(destino)
    linhas = [f"Retrato gravado em {rotulo_de_material(resultado['ficheiro'])} ({resultado['bytes'] // 1024} KB)"]
    rotulados = resultado.get("rotulados") or []
    if not rotulados:
        linhas.append("Nenhum ator rotulado na imagem - o retrato so rotula atores da cena, nao os ponteiros.")
    for item in rotulados:
        ponto = item.get("screenPosition") or {}
        distancia = float(item.get("distanceCm") or 0)
        linhas.append(
            f"- {item.get('label')} em ({ponto.get('x')}, {ponto.get('y')}) px, a {distancia:.0f} cm"
        )
    return "\n".join(linhas)


def _lista(agentes):
    if isinstance(agentes, list):
        return agentes
    texto = str(agentes or "").strip()
    if not texto:
        return "ERRO: 'agentes' veio vazio. Envia o JSON com pelo menos um nome."
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as erro:
        return (
            f"ERRO: 'agentes' nao e um JSON valido ({erro.msg}, linha {erro.lineno}). "
            "Envia uma lista de objetos com 'nome'."
        )
    if isinstance(dados, dict):
        dados = dados.get("agentes") or []
    if not isinstance(dados, list) or not dados:
        return "ERRO: 'agentes' precisa de ser uma lista com pelo menos um nome."
    return dados
