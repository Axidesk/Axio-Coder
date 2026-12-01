"""Le o log do Unreal Editor e devolve o que ele escreveu de novo.

Serve para ouvir o outro lado: quando uma chamada ao editor devolve um erro
seco, a razao completa costuma aparecer escrita no log dele segundos depois.
"""

import os
import re
import time

_VALIDADE_DA_PASTA = 60.0
_LINHAS_A_GUARDAR = 40
_JANELA_DA_PRIMEIRA_LEITURA = 64000
_CARACTERES_POR_LINHA = 300

_RELEVANTE = re.compile(r"\b(Error|Warning)\b")
_RUIDO = re.compile(r"LogJson:.*unhandled during Json schema generation")
_CONTINUACAO = re.compile(r"^(?:\t| {2,})\S")
_PREFIXO_DO_CANAL = re.compile(r"^Log[A-Za-z]+:\s?")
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
    """Guarda a linha do erro E o rasto que ela arrasta.

    O traceback do Python do editor vem nas linhas SEGUINTES, indentadas, e
    nenhuma delas diz 'Error': filtrar so pela palavra deixava o sintoma sem o
    'onde'. Medido a 2026-12-01 no log do Teste: num bloco de 15 linhas com
    Error/Warning, o filtro antigo guardava 1 e deitava fora 14.
    """
    guardadas = []
    dentro = False
    for linha in linhas:
        corpo = linha.rstrip()
        if not corpo.strip():
            continue
        if _RUIDO.search(corpo):
            dentro = False
            continue
        if _RELEVANTE.search(corpo):
            guardadas.append(corpo)
            dentro = True
        elif dentro and _CONTINUACAO.match(_PREFIXO_DO_CANAL.sub("", corpo)):
            guardadas.append(corpo)
        else:
            dentro = False
    return guardadas


def _ler_de(caminho, posicao):
    with open(caminho, "r", encoding="utf-8", errors="replace") as ficheiro:
        if posicao > 0:
            ficheiro.seek(posicao - 1)
            if ficheiro.read(1) != "\n":
                ficheiro.readline()
        else:
            ficheiro.seek(0)
        return ficheiro.readlines()


def marcar():
    """Poe a marca no fim do log: o que ja la estava nao volta a ser reportado.

    O `app.py` chama isto no arranque. Sem a marca, a primeira leitura de uma
    sessao devolveria o log inteiro e os erros de ontem entravam na conta de hoje.
    """
    caminho = caminho_do_log()
    if not caminho:
        return None
    try:
        _estado["log"], _estado["posicao"] = caminho, os.path.getsize(caminho)
    except OSError:
        return None
    return caminho


def novos(limite=_LINHAS_A_GUARDAR):
    """O que o editor escreveu desde a ultima leitura.

    Sem marca (o editor so abriu depois de o Axio arrancar) a leitura comeca na
    janela final do ficheiro, para o primeiro lote nao ficar cego ao que o editor
    ja tinha gritado.
    """
    caminho = caminho_do_log()
    if not caminho:
        return []
    try:
        tamanho = os.path.getsize(caminho)
    except OSError:
        return []
    anterior = _estado["posicao"]
    mesmo_ficheiro = _estado["log"] == caminho and anterior is not None and tamanho >= anterior
    inicio = anterior if mesmo_ficheiro else max(0, tamanho - _JANELA_DA_PRIMEIRA_LEITURA)
    try:
        linhas = _ler_de(caminho, inicio)
    except OSError:
        return []
    _estado["log"], _estado["posicao"] = caminho, tamanho
    return _relevantes(linhas)[-limite:]


def novos_com_espera(espera=0.3, limite=_LINHAS_A_GUARDAR, tentativas=2):
    """Le o log dando ao editor o instante de que ele precisa para escrever.

    A chamada MCP volta antes de o editor gravar a linha do erro: ler no mesmo
    instante devolvia vazio, e o erro so aparecia quando ja nao servia.
    """
    linhas = novos(limite)
    while not linhas and tentativas > 1:
        time.sleep(espera)
        tentativas -= 1
        linhas = novos(limite)
    return linhas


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


def resumo(linhas, maximo=3):
    """O log em uma frase, para colar ao lado do passo que acabou de falhar."""
    if not linhas:
        return ""
    partes = [_sem_estampado(linha)[:_CARACTERES_POR_LINHA] for linha in linhas[:maximo]]
    texto = " | ".join(partes)
    if len(linhas) > maximo:
        texto += f" (+{len(linhas) - maximo})"
    return texto


def como_texto(linhas, titulo):
    """Uma entrada por erro DISTINTO, com a conta - nao uma parede de repeticoes.

    O mesmo aviso volta a cada peca (medido: 40 linhas iguais em 3 corpos que se
    repetiam em ciclo), e agrupar so o seguido deixava a lista toda a dizer o
    mesmo. A ordem e a da primeira aparicao, que e a da construcao.
    """
    if not linhas:
        return ""
    contagem = {}
    for linha in linhas:
        corpo = _sem_estampado(linha)
        contagem[corpo] = contagem.get(corpo, 0) + 1
    saida = [f"{titulo} ({len(contagem)} distinto(s) em {len(linhas)} linha(s)):"]
    for corpo, vezes in contagem.items():
        saida.append(f"- {corpo[:_CARACTERES_POR_LINHA]}" + (f"  (x{vezes})" if vezes > 1 else ""))
    return "\n".join(saida)


def bloco_novo(espera=0.0):
    linhas = novos_com_espera() if espera else novos()
    return como_texto(linhas, "LOG DO UNREAL, NOVO")
