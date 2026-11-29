"""Ferramenta: espelha os subagentes na cena do Unreal e devolve o ponteiro de cada um."""

import json

from src.backend.services import cena
from src.backend.services.materiais import rotulo_de_material
from src.backend.tools.registry import register

ACOES = ("marcar", "tela", "retrato", "limpar")


@register(
    "tool_cena_do_unreal",
    "Poe na cena do Unreal um marcador com o nome de cada agente e diz onde ele cai na tela. "
    "'marcar' cria/atualiza os marcadores e enquadra a camera; 'tela' devolve a posicao "
    "normalizada (0 a 1) de cada um; 'retrato' grava um PNG com os nomes desenhados por cima "
    "do viewport; 'limpar' apaga-os. LEIA O MANUAL: tool_manual('tool_cena_do_unreal')",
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
    linhas = [f"{len(feitos)} marcador(es) na cena:"]
    for item in feitos:
        local = item["local"]
        linhas.append(f"- {item['nome']} em ({local['x']:.0f}, {local['y']:.0f}, {local['z']:.0f})")
    linhas.append("")
    linhas.append(_tela())
    return "\n".join(linhas)


def _tela():
    pontos = cena.tela()
    if not pontos:
        return "Sem marcadores na cena: chama 'marcar' primeiro."
    linhas = ["Ponteiro na tela (x e y de 0 a 1, com 0,5 no centro):"]
    for item in pontos:
        if item.get("erro"):
            linhas.append(f"- {item['nome']}: fora do enquadramento ({item['erro']})")
            continue
        marca = "visivel" if item.get("na_tela") else "fora do enquadramento"
        linhas.append(f"- {item['nome']}: x={item['x']:.3f} y={item['y']:.3f} ({marca})")
    return "\n".join(linhas)


def _retrato(destino):
    resultado = cena.retrato(destino)
    linhas = [f"Retrato gravado em {rotulo_de_material(resultado['ficheiro'])} ({resultado['bytes'] // 1024} KB)"]
    rotulados = resultado.get("rotulados") or []
    if not rotulados:
        linhas.append("Nenhum ator rotulado na imagem - chega a camera mais perto ou chama 'marcar' outra vez.")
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
