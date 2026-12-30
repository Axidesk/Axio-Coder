"""Gasto de tokens por projeto: a planilha que diz para onde o credito foi.

O saldo que a API devolve e GLOBAL - um numero so, igual em qualquer projeto. Esta
planilha responde a outra pergunta: quanto cada pasta ja queimou. O custo sai dos
tokens que a propria resposta traz, cobrados pela tabela oficial da DeepSeek
(api-docs.deepseek.com/quick_start/pricing), com a hora do pedido a decidir entre
pico e fora de pico - no pico a tabela cobra o dobro.

A chave de cada linha e o NOME da pasta de projeto (a ultima parte do caminho),
nunca o caminho absoluto: o mesmo projeto aberto por outro caminho - outra
unidade, outro lugar do Dropbox, a pasta copiada - continuava a ser um projeto
novo, a nascer com zero, e o acumulado ficava orfao debaixo da chave antiga. As
chaves antigas (que eram caminhos) sao MIGRADAS para o nome e somadas, em vez de
descartadas: um registo antigo nunca desaparece por o projeto mudar de sitio.

Duas regras de ouro do ficheiro, porque ja custaram um contador inteiro:
- o ficheiro NUNCA e reescrito a partir de uma leitura que falhou. Se o JSON nao
  se deixar ler (antivirus, Dropbox, ficheiro a meio), a gravacao e abortada e
  nada se perde, em vez de se publicar so o projeto do momento por cima de todos;
- ler-modificar-gravar corre dentro de um lock: duas rodadas em paralelo (os
  subagentes chamam a API ao mesmo tempo) somavam a partir do mesmo retrato e um
  dos gastos era atropelado pelo outro.
"""

import json
import os
import threading
import time
from datetime import datetime, timezone

from src.backend.config import caminho_data
from src.backend.services.formato import agora_texto
from src.backend.services.persistencia import gravar_json_atomico
from src.backend.state import estado

NOME_ARQUIVO = "creditos.json"

PROVEDORES = ("deepseek", "google")

_CHAVE_DOS_PROJETOS = {"deepseek": "projetos", "google": "projetos_google"}

SEM_PASTA = "sem-pasta"

_TENTATIVAS_DE_LEITURA = 4

_escrita_lock = threading.Lock()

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


def _caminho_da_copia():
    return _caminho() + ".bak"


def _ler_com_estado():
    """(dados, legivel). `legivel` False = o ficheiro existe mas nao se leu.

    A diferenca e o que impede um contador de ser zerado: um ficheiro ausente
    (primeira vez) da {}, mas um ficheiro PRESENTE e ilegivel nao pode dar {} -
    quem gravasse a seguir publicava so a linha do momento e apagava as outras.
    """
    caminho = _caminho()
    for tentativa in range(_TENTATIVAS_DE_LEITURA):
        try:
            with open(caminho, "r", encoding="utf-8") as arquivo:
                dados = json.load(arquivo)
        except FileNotFoundError:
            return {}, True
        except OSError:
            time.sleep(0.05 * (tentativa + 1))
            continue
        except ValueError:
            time.sleep(0.05 * (tentativa + 1))
            continue
        if isinstance(dados, dict):
            return dados, True
        return {}, False
    return {}, False


def _ler():
    return _ler_com_estado()[0]


def _gravar(dados):
    """Grava a planilha guardando a versao anterior em `.bak` antes de trocar."""
    caminho = _caminho()
    anterior, legivel = _ler_com_estado()
    if legivel and anterior.get("projetos"):
        try:
            gravar_json_atomico(_caminho_da_copia(), anterior)
        except OSError:
            pass
    gravar_json_atomico(caminho, dados or {})


def _chave_dos_projetos(provedor):
    return _CHAVE_DOS_PROJETOS.get(str(provedor or "deepseek"), "projetos")


def _projetos(dados=None, provedor="deepseek"):
    dados = dados if dados is not None else _ler()
    projetos = dados.get(_chave_dos_projetos(provedor))
    return projetos if isinstance(projetos, dict) else {}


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


_FIM_DO_PRECO_PROMOCIONAL_GOOGLE = datetime(2027, 1, 1, tzinfo=timezone.utc)


def _tabela_google(modelo, instante=None):
    instante = instante or datetime.now(timezone.utc)
    nome = str(modelo or "")
    if nome.startswith("gemini-3.5-flash-lite"):
        return {"entrada": 0.30, "cache": 0.30, "saida": 2.50}
    if nome.startswith("gemini-3.1-pro"):
        return {"entrada": 2.00, "cache": 2.00, "saida": 12.00}
    if instante < _FIM_DO_PRECO_PROMOCIONAL_GOOGLE:
        return {"entrada": 0.75, "cache": 0.075, "saida": 3.75}
    return {"entrada": 1.50, "cache": 0.15, "saida": 7.50}


def custo_google(modelo, entrada, cache, saida, instante=None):
    """Dolares gastos por uma resposta do Gemini, pela tabela oficial do Google AI."""
    tabela = _tabela_google(modelo, instante)
    total = (
        int(entrada or 0) * tabela["entrada"]
        + int(cache or 0) * tabela["cache"]
        + int(saida or 0) * tabela["saida"]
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


def _tokens_do_google(resposta):
    uso = getattr(resposta, "usage_metadata", None)
    if uso is None:
        return None
    entrada = int(getattr(uso, "prompt_token_count", 0) or 0)
    saida = (int(getattr(uso, "candidates_token_count", 0) or 0)
             + int(getattr(uso, "thoughts_token_count", 0) or 0))
    cache = min(int(getattr(uso, "cached_content_token_count", 0) or 0), entrada)
    if entrada + cache + saida <= 0:
        return None
    return max(entrada - cache, 0), cache, saida


def _chave_do_nome(nome):
    """A chave ESTAVEL de um projeto: o nome da pasta, normalizado.

    Nao leva o caminho. E o caminho que muda - outra unidade, a pasta arrastada
    para outro sitio, o projeto aberto atraves de um atalho - e cada caminho novo
    fazia nascer uma linha nova a zero, com o acumulado preso na antiga.
    """
    return os.path.normcase(str(nome or "").strip()) or SEM_PASTA


def _parece_caminho(chave):
    texto = str(chave or "")
    return "/" in texto or "\\" in texto or ":" in texto


def _chave_do_projeto():
    """(chave estavel, nome, caminho absoluto) do projeto aberto agora."""
    raiz = str(estado.get("pasta_raiz") or "").strip()
    if not raiz:
        return SEM_PASTA, "sem pasta", ""
    absoluto = os.path.abspath(raiz)
    nome = os.path.basename(os.path.normpath(absoluto)) or os.path.normpath(absoluto)
    return _chave_do_nome(nome), nome, absoluto


def _somar(primeira, segunda):
    """Duas linhas do mesmo projeto numa so: valores somados, data mais recente."""
    linha = {}
    for origem in (primeira, segunda):
        for campo, valor in (origem or {}).items():
            if campo in ("valor", "entrada", "saida", "atualizado", "nome", "caminho"):
                continue
            linha[campo] = valor
    linha["nome"] = segunda.get("nome") or primeira.get("nome") or ""
    linha["valor"] = round(float(primeira.get("valor") or 0) + float(segunda.get("valor") or 0), 6)
    linha["entrada"] = int(primeira.get("entrada") or 0) + int(segunda.get("entrada") or 0)
    linha["saida"] = int(primeira.get("saida") or 0) + int(segunda.get("saida") or 0)
    linha["atualizado"] = max(str(primeira.get("atualizado") or ""), str(segunda.get("atualizado") or ""))
    linha["caminho"] = segunda.get("caminho") or primeira.get("caminho") or ""
    return linha


def _migrar(projetos):
    """Traz as chaves antigas (caminhos) para o nome do projeto, somando.

    Devolve (projetos migrados, houve_mudanca). Nenhum registo e descartado: o
    que estava debaixo de `d:\\...\\vendas\\vendas` passa para `vendas` e, se ja
    houver la um `vendas`, os dois somam-se em vez de um apagar o outro.
    """
    migrados = {}
    alterado = False
    for chave, linha in (projetos or {}).items():
        if not isinstance(linha, dict):
            alterado = True
            continue
        nome = str(linha.get("nome") or "").strip()
        destino = str(chave)
        if _parece_caminho(chave):
            if not nome:
                nome = os.path.basename(os.path.normpath(str(chave)))
            destino = _chave_do_nome(nome)
            alterado = alterado or destino != chave
        if not nome:
            nome = destino
        limpa = {campo: valor for campo, valor in linha.items()}
        limpa["nome"] = nome
        limpa["valor"] = round(float(linha.get("valor") or 0), 6)
        limpa["entrada"] = int(linha.get("entrada") or 0)
        limpa["saida"] = int(linha.get("saida") or 0)
        limpa["atualizado"] = linha.get("atualizado") or ""
        migrados[destino] = _somar(migrados[destino], limpa) if destino in migrados else limpa
    return migrados, alterado


def _somar_no_projeto(provedor, valor, entrada, saida):
    chave, nome, caminho = _chave_do_projeto()
    with _escrita_lock:
        dados, legivel = _ler_com_estado()
        if not legivel:
            return None
        projetos, _ = _migrar(_projetos(dados, provedor))
        linha = projetos.get(chave) or {"nome": nome, "valor": 0.0, "entrada": 0, "saida": 0}
        linha["nome"] = nome
        linha["caminho"] = caminho
        linha["valor"] = round(float(linha.get("valor") or 0) + valor, 6)
        linha["entrada"] = int(linha.get("entrada") or 0) + entrada
        linha["saida"] = int(linha.get("saida") or 0) + saida
        linha["atualizado"] = agora_texto()
        projetos[chave] = linha
        dados[_chave_dos_projetos(provedor)] = projetos
        _gravar(dados)
    return linha


def registar(resposta, modelo, provedor="deepseek"):
    """Soma o custo deste turno ao projeto aberto. Nunca levanta excecao."""
    try:
        tokens = _tokens_da_resposta(resposta)
        if not tokens:
            return None
        hit, miss, saida = tokens
        valor = custo(modelo, hit, miss, saida)
        if valor <= 0:
            return None
        return _somar_no_projeto(provedor, valor, hit + miss, saida)
    except Exception:
        return None


def registar_google(resposta, modelo):
    """Soma o custo de uma resposta do Gemini ao projeto aberto. Nunca levanta excecao."""
    try:
        tokens = _tokens_do_google(resposta)
        if not tokens:
            return None
        entrada, cache, saida = tokens
        valor = custo_google(modelo, entrada, cache, saida)
        if valor <= 0:
            return None
        return _somar_no_projeto("google", valor, entrada + cache, saida)
    except Exception:
        return None


def listar(provedor="deepseek"):
    """As linhas da planilha, da que mais gastou para a que menos gastou."""
    projetos, _ = _migrar(_projetos(provedor=provedor))
    linhas = []
    for chave, linha in projetos.items():
        if not isinstance(linha, dict):
            continue
        linhas.append({
            "chave": chave,
            "nome": linha.get("nome") or chave,
            "caminho": linha.get("caminho") or "",
            "valor": round(float(linha.get("valor") or 0), 6),
            "entrada": int(linha.get("entrada") or 0),
            "saida": int(linha.get("saida") or 0),
            "atualizado": linha.get("atualizado") or "",
        })
    linhas.sort(key=lambda item: item["valor"], reverse=True)
    return linhas


def total(provedor="deepseek"):
    return round(sum(linha["valor"] for linha in listar(provedor)), 6)


def apagar(chave, provedor="deepseek"):
    """Apaga a linha da planilha. O projeto no disco nao e tocado."""
    alvo = str(chave or "")
    with _escrita_lock:
        dados, legivel = _ler_com_estado()
        if not legivel:
            return {"ok": False, "erro": "A planilha de creditos nao se deixou ler; nada foi apagado."}
        projetos, _ = _migrar(_projetos(dados, provedor))
        removida = False
        for existente in list(projetos.keys()):
            linha = projetos[existente] if isinstance(projetos[existente], dict) else {}
            if existente == alvo or linha.get("nome") == alvo:
                projetos.pop(existente, None)
                removida = True
        if not removida:
            return {"ok": False, "erro": f"Nao ha linha para '{alvo}'."}
        dados[_chave_dos_projetos(provedor)] = projetos
        _gravar(dados)
    return {"ok": True, "chave": alvo, "provedor": provedor}
