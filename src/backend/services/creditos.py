"""Gasto de tokens por projeto: a planilha que diz para onde o credito foi.

O saldo que a API devolve e GLOBAL - um numero so, igual em qualquer projeto. Esta
planilha responde a outra pergunta: quanto cada pasta ja queimou. O custo sai dos
tokens que a propria resposta traz, cobrados pela tabela oficial da DeepSeek
(api-docs.deepseek.com/quick_start/pricing), com a hora do pedido a decidir entre
pico e fora de pico - no pico a tabela cobra o dobro.
"""

import json
import os
from datetime import datetime, timezone

from src.backend.config import caminho_data
from src.backend.services.persistencia import gravar_json_atomico
from src.backend.state import estado

NOME_ARQUIVO = "creditos.json"

_PRECOS = {
    "deepseek-flash": {
        "hit": (0.003, 0.006),
        "miss": (0.15, 0.30),
        "saida": (0.60, 1.20),
    },
    "deepseek-v4-pro": {
        "hit": (0.022, 0.044),
        "miss": (0.66, 1.32),
        "saida": (1.98, 3.96),
    },
}


def _caminho():
    return caminho_data(NOME_ARQUIVO)


def _ler():
    try:
        with open(_caminho(), "r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar(dados):
    gravar_json_atomico(_caminho(), dados or {})


def _projetos(dados=None):
    dados = dados if dados is not None else _ler()
    projetos = dados.get("projetos")
    return projetos if isinstance(projetos, dict) else {}


def _agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def e_pico(instante=None):
    """Horario de pico da DeepSeek: 01-04 e 06-10 UTC, de segunda a sexta."""
    instante = instante or datetime.now(timezone.utc)
    if instante.weekday() >= 5:
        return False
    hora = instante.hour
    return 1 <= hora < 4 or 6 <= hora < 10


def custo(modelo, hit, miss, saida, instante=None):
    """Dolares gastos por um turno, pela tabela oficial por 1M de tokens."""
    tabela = _PRECOS.get(str(modelo or "")) or _PRECOS["deepseek-flash"]
    faixa = 1 if e_pico(instante) else 0
    total = (
        int(hit or 0) * tabela["hit"][faixa]
        + int(miss or 0) * tabela["miss"][faixa]
        + int(saida or 0) * tabela["saida"][faixa]
    ) / 1_000_000
    return round(total, 6)


def _tokens_da_resposta(resposta):
    uso = getattr(resposta, "usage", None)
    if uso is None:
        return None
    hit = int(getattr(uso, "prompt_cache_hit_tokens", 0) or 0)
    miss = int(getattr(uso, "prompt_cache_miss_tokens", 0) or 0)
    entrada = int(getattr(uso, "prompt_tokens", 0) or 0)
    saida = int(getattr(uso, "completion_tokens", 0) or 0)
    if hit + miss < entrada:
        miss = max(miss, entrada - hit)
    if hit + miss + saida <= 0:
        return None
    return hit, miss, saida


def _chave_do_projeto():
    raiz = str(estado.get("pasta_raiz") or "").strip()
    if not raiz:
        return "sem-pasta", "sem pasta"
    absoluto = os.path.normpath(os.path.abspath(raiz))
    nome = os.path.basename(absoluto) or absoluto
    return os.path.normcase(absoluto), nome


def registar(resposta, modelo):
    """Soma o custo deste turno ao projeto aberto. Nunca levanta excecao."""
    try:
        tokens = _tokens_da_resposta(resposta)
        if not tokens:
            return None
        hit, miss, saida = tokens
        valor = custo(modelo, hit, miss, saida)
        if valor <= 0:
            return None
        chave, nome = _chave_do_projeto()
        dados = _ler()
        projetos = _projetos(dados)
        linha = projetos.get(chave) or {"nome": nome, "valor": 0.0, "entrada": 0, "saida": 0}
        linha["nome"] = nome
        linha["valor"] = round(float(linha.get("valor") or 0) + valor, 6)
        linha["entrada"] = int(linha.get("entrada") or 0) + hit + miss
        linha["saida"] = int(linha.get("saida") or 0) + saida
        linha["atualizado"] = _agora()
        projetos[chave] = linha
        dados["projetos"] = projetos
        _gravar(dados)
        return linha
    except Exception:
        return None


def listar():
    """As linhas da planilha, da que mais gastou para a que menos gastou."""
    linhas = []
    for chave, linha in _projetos().items():
        if not isinstance(linha, dict):
            continue
        linhas.append({
            "chave": chave,
            "nome": linha.get("nome") or chave,
            "valor": round(float(linha.get("valor") or 0), 6),
            "entrada": int(linha.get("entrada") or 0),
            "saida": int(linha.get("saida") or 0),
            "atualizado": linha.get("atualizado") or "",
        })
    linhas.sort(key=lambda item: item["valor"], reverse=True)
    return linhas


def total():
    return round(sum(linha["valor"] for linha in listar()), 6)


def apagar(chave):
    """Apaga a linha da planilha. O projeto no disco nao e tocado."""
    dados = _ler()
    projetos = _projetos(dados)
    alvo = str(chave or "")
    removida = False
    for existente in list(projetos.keys()):
        linha = projetos[existente] if isinstance(projetos[existente], dict) else {}
        if existente == alvo or linha.get("nome") == alvo:
            projetos.pop(existente, None)
            removida = True
    if not removida:
        return {"ok": False, "erro": f"Nao ha linha para '{alvo}'."}
    dados["projetos"] = projetos
    _gravar(dados)
    return {"ok": True, "chave": alvo}
