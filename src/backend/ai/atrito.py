"""Radar de atrito: mede o uso das minhas ferramentas e aponta onde elas me obrigaram a repetir trabalho.

Existe porque a regra 26 (auto-melhoria continua) nao pode depender de eu me
lembrar dela. Em vez de esperar que o agente note o proprio desgaste, o backend
conta o que aconteceu na rodada anterior e injeta a medicao no prompt da rodada
seguinte.

O aviso e auto-limitado: mostra-se UMA vez, na rodada imediatamente a seguir a
uma rodada com atrito. Registo antigo nunca reaparece, porque a injecao compara
o numero do registo com o numero da ultima rodada fechada. Rodada limpa nao
escreve nada no disco e nao injeta nada.

Os contadores vivem em RAM (custo zero por chamada de ferramenta) e o disco
recebe no maximo um registo por rodada com atrito. Nada aqui decide o que
melhorar: mede e aponta; julgar se vale uma ferramenta nova continua a ser do
agente.

LIMITE CONHECIDO: `_rodadas["fechadas"]` e RAM. Depois de um restart ele volta a
zero, por isso a primeira rodada seguinte ao boot nao ve o atrito da rodada
anterior (o registo em disco tem um numero que ja nao casa). E deliberado: nao
custa nada e evita mostrar-me atrito de uma sessao antiga como se fosse de agora.

FORA DO AXIO (trabalho num projeto de cliente) a medicao nao para, muda de
destino. As ferramentas que sofrem o atrito moram em APP_ROOT e ficam fora do
alcance de escrita, logo nao ha ali nada para melhorar - prometer melhoria seria
mentira. O que fica por fazer vai para um caderno LEGIVEL na pasta do proprio
Axio (APP_ROOT/gerados/coder/auto-melhoria/pendentes.md), uma linha por melhoria,
que eu leio e edito como qualquer ficheiro de texto. La entram duas coisas: o que
eu proprio anoto na resposta com 'AUTO-MELHORIA (adiada): ...' (gravado sozinho no
fim da rodada) e o atrito que o radar resume por ferramenta. O projeto do cliente
nao recebe ficheiro nenhum, e a nota nasce no sitio onde vai ser lida: volta-me
sozinha quando a pasta aberta torna a ser a do Axio.
"""

import json
import os
import re
import threading
import time

from src.backend.config import APP_ROOT
from src.backend.services.persistencia import gravar_json_atomico
from src.backend.state import caminho_estado_projeto, estado, no_diretorio_do_axio

LIMITE_CHAMADAS = 18
LIMITE_REPETICOES = 3
LIMITE_MESMA_FERRAMENTA = 8
LIMITE_REGISTROS = 20
LIMITE_PENDENTES = 40
LIMITE_PENDENTES_MOSTRADAS = 12
LIMITE_DO_FACTO = 300
NOME_ARQUIVO = "atrito.json"
NOME_PENDENTES = "pendentes.md"
NOME_PENDENTES_ANTIGO = "melhorias_pendentes.json"
NOME_CADERNO_VISTO = "caderno_visto.json"
NOME_DESCARTADAS = "caderno_descartadas.json"
PASTA_ESTADO_AXIO = ".axio"
PASTA_PENDENTES = os.path.join("gerados", "coder", "documentos", "auto-melhoria")
CABECALHO_PENDENTES = (
    "# Melhorias pendentes do Axio Coder\n"
    "\n"
    "O que eu proprio anotei enquanto trabalhava noutros projetos, mais o atrito que\n"
    "o radar resumiu por ferramenta. Uma linha por melhoria; cada linha resolvida sai\n"
    "daqui, e enquanto houver linha o caderno e injetado ao abrir a pasta do Coder.\n"
    "\n"
)

_LINHAS_DO_CABECALHO = {linha.strip() for linha in CABECALHO_PENDENTES.splitlines() if linha.strip()}

_radar = {"chamadas": [], "lock": threading.Lock()}
_rodadas = {"fechadas": 0, "ultimos_fatos": []}
_viva = {"pensamentos": [], "ferramentas": [], "prompt": "", "inicio": 0}


def _caminho():
    return caminho_estado_projeto(NOME_ARQUIVO)


def _caminho_pendentes():
    """Caderno de melhorias do Axio: nasce na pasta do Axio, nunca no projeto aberto.

    O caminho e absoluto de proposito: o caderno pertence ao Axio mesmo quando a
    pasta aberta e de outro projeto, logo nao pode depender da pasta da vez.
    """
    return os.path.join(APP_ROOT, PASTA_PENDENTES, NOME_PENDENTES)


def caminho_do_caderno():
    """Onde vive o caderno: a instrucao do sistema e o relatorio citam-no."""
    return _caminho_pendentes()


def _caminho_visto():
    """Chaves do caderno que o agente ja viu (o alerta avisa so o que e novo)."""
    return os.path.join(APP_ROOT, PASTA_ESTADO_AXIO, NOME_CADERNO_VISTO)


def _ler_vistas():
    try:
        with open(_caminho_visto(), "r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
    except (OSError, ValueError):
        return set()
    chaves = dados.get("chaves") if isinstance(dados, dict) else None
    return set(chaves) if isinstance(chaves, list) else set()


def _caminho_descartadas():
    """Chaves de melhoria ja resolvidas: o radar/outro workspace nao as reabre."""
    return os.path.join(APP_ROOT, PASTA_ESTADO_AXIO, NOME_DESCARTADAS)


def _ler_descartadas():
    try:
        with open(_caminho_descartadas(), "r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
    except (OSError, ValueError):
        return set()
    chaves = dados.get("chaves") if isinstance(dados, dict) else None
    return set(chaves) if isinstance(chaves, list) else set()


def _gravar_vistas(chaves):
    try:
        os.makedirs(os.path.dirname(_caminho_visto()), exist_ok=True)
        gravar_json_atomico(_caminho_visto(), {
            "chaves": sorted(set(chaves)),
            "quando": time.strftime("%Y-%m-%d %H:%M:%S"),
        })
    except OSError:
        pass


_LINHA_PENDENTE = re.compile(r"^-\s*\[([^\]]*)\]\s*(?:\(x(\d+)\)\s*)?(.+?)\s*$")
_RE_MESMA_FERRAMENTA = re.compile(r"^(\w+) chamada (\d+)x na mesma rodada")
_RE_IDENTICAS = re.compile(r"^\d+ chamada\(s\) IDENTICA\(s\).*?a pior: (\w+) (\d+)x")
_RE_VOLUME = re.compile(r"^\d+ chamadas de ferramenta na rodada$")
_RE_LOTE_RESUMIDO = re.compile(r"^(\w+): ate (\d+)x numa rodada")
_RE_IDENTICAS_RESUMIDO = re.compile(r"^(\w+): ate (\d+)x com os mesmos argumentos")
_RE_CONTA = re.compile(r"ate (\d+)x")
_RE_MELHORIA_ANOTADA = re.compile(
    r"(?m)^[ \t|>*_#-]*AUTO-MELHORIA\s*\((?:adiada|nao corrigida)\)\s*:[ \t]*(.+?)[ \t|*]*$",
    re.IGNORECASE,
)


def _normalizar_facto(facto):
    """Resume um facto do radar numa linha acionavel: devolve (chave, texto) ou None.

    O radar repete o mesmo defeito a cada rodada ("tool_x chamada 83x", "tool_x
    chamada 51x"), e quarenta linhas dessas nao sao um caderno: sao um contador.
    Ao voltar ao Axio o que interessa e a PIOR contagem por ferramenta, num titulo
    que diga o que fazer. O volume total da rodada nao entra: nao e acionavel.
    """
    texto = str(facto or "").strip()
    if not texto or _RE_VOLUME.match(texto):
        return None
    if _RE_MESMA_FERRAMENTA.match(texto) or _RE_LOTE_RESUMIDO.match(texto):
        return None
    if _RE_IDENTICAS.match(texto) or _RE_IDENTICAS_RESUMIDO.match(texto):
        return None
    return f"facto:{texto[:120].lower()}", texto[:LIMITE_DO_FACTO]


def _argumentos_da_chamada(texto):
    """A parte da linha que mostra QUAIS argumentos se repetiram, quando o radar a guardou."""
    _, separador, cauda = str(texto or "").partition("mesmos argumentos")
    if not separador:
        return ""
    cauda = " ".join(cauda.split())
    for marca in ("(a ferramenta", "(nao devolveu"):
        if marca in cauda:
            cauda = cauda.split(marca, 1)[0]
    return cauda.strip()[:160]


def _resumo_dos_argumentos(chave, limite=140):
    """Os argumentos de uma chamada em pouco espaco, para a nota dizer o que se repetiu."""
    texto = " ".join(str(chave or "").split())
    return texto if len(texto) <= limite else texto[:limite - 1] + "…"


def _conta_do_facto(texto):
    m = _RE_CONTA.search(str(texto or ""))
    return int(m.group(1)) if m else 0


def _ler_pendentes():
    caminho = _caminho_pendentes()
    if not os.path.exists(caminho):
        _migrar_pendentes_antigos()
    if not os.path.exists(caminho):
        return []
    itens = []
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            for linha in f:
                crua = linha.strip()
                m = _LINHA_PENDENTE.match(crua)
                if not m:
                    texto_sem_marca = crua.lstrip("-* ").strip()
                    if crua and not crua.startswith("#") and texto_sem_marca not in _LINHAS_DO_CABECALHO:
                        itens.append({"chave": f"livre:{crua[:120].lower()}", "projeto": "",
                                      "vezes": 1, "facto": crua[:LIMITE_DO_FACTO], "livre": True})
                    continue
                normal = _normalizar_facto(m.group(3))
                if not normal:
                    continue
                chave, texto = normal
                itens.append({
                    "chave": chave,
                    "projeto": m.group(1),
                    "vezes": int(m.group(2) or 1),
                    "facto": texto,
                })
    except OSError:
        return []
    return itens


def _gravar_pendentes(itens):
    caminho = _caminho_pendentes()
    try:
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        linhas = [CABECALHO_PENDENTES]
        for p in itens:
            vezes = int(p.get("vezes") or 1)
            contagem = f"(x{vezes}) " if vezes > 1 else ""
            if p.get("livre"):
                crua = p.get("facto", "")
                linhas.append((crua if crua.lstrip().startswith("-") else f"- {crua}") + "\n")
            else:
                linhas.append(f"- [{p.get('projeto') or '?'}] {contagem}{p.get('facto', '')}\n")
        temporario = caminho + ".tmp"
        with open(temporario, "w", encoding="utf-8") as f:
            f.write("".join(linhas))
        os.replace(temporario, caminho)
    except OSError:
        pass


def _migrar_pendentes_antigos():
    """O caderno era um JSON de contadores em .axio/; vira a lista legivel em gerados/coder/.

    A agregacao acontece na migracao, e nao na leitura, para o ficheiro nascer ja
    no formato que eu vou ler: uma linha por problema, nao uma por rodada.
    """
    antigo = os.path.join(APP_ROOT, PASTA_ESTADO_AXIO, NOME_PENDENTES_ANTIGO)
    if not os.path.exists(antigo):
        return
    itens = []
    por_chave = {}
    for velho in _ler_lista(antigo, "pendentes"):
        normal = _normalizar_facto(velho.get("facto"))
        if not normal:
            continue
        chave, texto = normal
        existente = por_chave.get(chave)
        if existente is None:
            registro = {
                "chave": chave,
                "projeto": velho.get("projeto") or "?",
                "vezes": int(velho.get("vezes") or 1),
                "facto": texto,
            }
            itens.append(registro)
            por_chave[chave] = registro
            continue
        existente["vezes"] += int(velho.get("vezes") or 1)
        if _conta_do_facto(texto) >= _conta_do_facto(existente["facto"]):
            existente["facto"] = texto
            existente["projeto"] = velho.get("projeto") or existente["projeto"]
    _gravar_pendentes(itens[-LIMITE_PENDENTES:])
    try:
        os.remove(antigo)
    except OSError:
        pass


def _ler_lista(caminho, chave):
    if not caminho or not os.path.exists(caminho):
        return []
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            dados = json.load(f)
    except (OSError, ValueError):
        return []
    itens = dados.get(chave) if isinstance(dados, dict) else None
    return itens if isinstance(itens, list) else []


def _gravar_lista(caminho, chave, itens):
    """Grava de forma ATOMICA: a injecao le este ficheiro de outra thread."""
    if not caminho:
        return
    try:
        gravar_json_atomico(caminho, {chave: itens})
    except OSError:
        pass


def _ler_registros():
    return _ler_lista(_caminho(), "registros")


def _gravar_registros(registros):
    _gravar_lista(_caminho(), "registros", registros)


def _registar_no_caderno(factos):
    """Acrescenta factos ao caderno, um por PROBLEMA, com o numero de rodadas em que voltou.

    O radar mede por rodada e o caderno guarda por problema: o mesmo defeito que
    reaparece em cinco projetos fica numa linha so, com a pior contagem, e nao em
    cinco linhas iguais que escondem o resto.
    """
    pendentes = _ler_pendentes()
    descartadas = _ler_descartadas()
    por_chave = {p["chave"]: p for p in pendentes}
    projeto = os.path.basename(os.path.normpath(estado.get("pasta_raiz", ""))) or "?"
    for facto in factos:
        normal = _normalizar_facto(facto)
        if not normal:
            continue
        chave, texto = normal
        if chave in descartadas:
            continue
        existente = por_chave.get(chave)
        if existente is None:
            registro = {"chave": chave, "projeto": projeto, "vezes": 1, "facto": texto}
            pendentes.append(registro)
            por_chave[chave] = registro
            continue
        existente["vezes"] = int(existente.get("vezes") or 1) + 1
        if _conta_do_facto(texto) >= _conta_do_facto(existente.get("facto")):
            existente["facto"] = texto
            existente["projeto"] = projeto
    _gravar_pendentes(pendentes[-LIMITE_PENDENTES:])


def _anotar_melhorias(texto_final):
    """Passa para o caderno as linhas 'AUTO-MELHORIA (adiada): ...' escritas na resposta.

    E o caminho pelo qual uma melhoria que eu decidi adiar sobrevive sozinha: eu
    escrevo a linha no chat e o fim da rodada grava-a, sem eu ter de abrir o
    ficheiro do caderno a mao enquanto trabalho noutro projeto.
    """
    achadas = []
    for m in _RE_MELHORIA_ANOTADA.finditer(str(texto_final or "")):
        facto = m.group(1).strip().strip("-: ").strip()
        if facto and facto[:LIMITE_DO_FACTO].lower() not in (v.lower() for v in achadas):
            achadas.append(facto[:LIMITE_DO_FACTO])
    if achadas:
        _registar_no_caderno(achadas)


def _caminho_viva():
    return caminho_estado_projeto("rodada_viva.json")


def _gravar_viva():
    """Grava o retrato da rodada em curso (ferramentas + pensamentos).

    E o que scripts/ler_raciocinio_da_rodada.py le no fim de cada rodada para a
    auto-analise: o sessionlog do frontend so recebe os eventos de tempos em
    tempos e ficava atrasado; este ficheiro e reescrito a cada chamada.
    """
    caminho = _caminho_viva()
    if not caminho:
        return
    with _radar["lock"]:
        dados = {
            "prompt": _viva["prompt"],
            "inicio": _viva["inicio"],
            "atualizado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
            "ferramentas": list(_viva["ferramentas"]),
            "pensamentos": list(_viva["pensamentos"]),
        }
    try:
        gravar_json_atomico(caminho, dados)
    except OSError:
        pass


def iniciar_rodada_viva(prompt=""):
    """Zera o retrato da rodada em curso no arranque da rodada."""
    with _radar["lock"]:
        _viva["pensamentos"] = []
        _viva["ferramentas"] = []
        _viva["prompt"] = str(prompt or "")[:4000]
        _viva["inicio"] = int(time.time())
    _gravar_viva()


def registar_pensamentos(pensamentos):
    """Junta os pensamentos da resposta atual ao retrato da rodada em curso."""
    if not pensamentos:
        return
    with _radar["lock"]:
        _viva["pensamentos"].extend(str(p) for p in pensamentos)
    _gravar_viva()


def registrar_uso_ferramenta(nome, args=None):
    """Conta uma chamada de ferramenta na rodada em curso.

    Chamado no ponto unico por onde passa toda a chamada de ferramenta, por isso
    nao ha caminho que escape a medicao - inclusive fora do Axio, onde o atrito
    nao se perde: vai para o caderno de melhorias adiadas. O retrato tambem e
    reescrito aqui para a auto-analise do fim de rodada ler sempre o estado atual.
    """
    try:
        chave = json.dumps(args or {}, sort_keys=True, ensure_ascii=False, default=str)[:400]
    except (TypeError, ValueError):
        chave = ""
    with _radar["lock"]:
        _radar["chamadas"].append((str(nome), chave))
        _viva["ferramentas"].append({"nome": str(nome), "args": args if isinstance(args, dict) else str(args)})
    _gravar_viva()


def _fatos(chamadas):
    """Atrito da rodada, do mais acionavel para o menos. Lista vazia = rodada limpa.

    Tres sinais, todos medidos e nenhum inferido: a chamada IDENTICA repetida (a
    mesma ferramenta com os mesmos argumentos - sinal de que ela nao devolveu o
    que era preciso), a mesma ferramenta muitas vezes na rodada (varredura
    item-a-item, tipico de busca que devia aceitar lote) e o volume total.
    """
    if not chamadas:
        return []
    total = len(chamadas)
    identicas = {}
    por_ferramenta = {}
    for nome, chave in chamadas:
        identicas[(nome, chave)] = identicas.get((nome, chave), 0) + 1
        por_ferramenta[nome] = por_ferramenta.get(nome, 0) + 1

    fatos = []
    repetidas = [(k, n) for k, n in identicas.items() if n >= LIMITE_REPETICOES]
    if repetidas:
        (pior_nome, pior_chave), pior_n = max(repetidas, key=lambda kv: kv[1])
        fatos.append(
            f"{len(repetidas)} chamada(s) IDENTICA(s) repetida(s) - a pior: {pior_nome} {pior_n}x com os "
            f"mesmos argumentos {_resumo_dos_argumentos(pior_chave)} "
            "(a ferramenta nao devolveu o que voce precisava?)"
        )
    for nome, n in sorted(por_ferramenta.items(), key=lambda kv: (-kv[1], kv[0])):
        if n >= LIMITE_MESMA_FERRAMENTA:
            fatos.append(f"{nome} chamada {n}x na mesma rodada (varredura item-a-item: falta busca em lote?)")
    if total >= LIMITE_CHAMADAS:
        fatos.append(f"{total} chamadas de ferramenta na rodada")
    return fatos


def fechar_rodada(texto_final=""):
    """Fecha a rodada: mede o atrito, guarda-o onde faz sentido e zera o acumulador.

    Chamada no ponto unico de saida do laco do agente. Dentro do Axio o registo
    fica no projeto e alimenta o aviso da rodada seguinte; fora dele vai para o
    caderno de melhorias adiadas, porque o projeto aberto nao tem o que melhorar.
    O texto da resposta entra aqui por um motivo so: as linhas 'AUTO-MELHORIA
    (adiada): ...' que eu escrevi sao o que alimenta o caderno.
    Devolve os factos medidos (lista vazia quando a rodada foi limpa).
    """
    with _radar["lock"]:
        chamadas = list(_radar["chamadas"])
        del _radar["chamadas"][:]
    _rodadas["fechadas"] += 1
    fatos = _fatos(chamadas)
    _rodadas["ultimos_fatos"] = fatos
    _anotar_melhorias(texto_final)
    if not fatos:
        return []
    if not no_diretorio_do_axio():
        _registar_no_caderno(fatos)
        return fatos
    registros = _ler_registros()
    registros.append({
        "rodada": _rodadas["fechadas"],
        "quando": time.strftime("%Y-%m-%d %H:%M:%S"),
        "chamadas": len(chamadas),
        "fatos": fatos,
    })
    _gravar_registros(registros[-LIMITE_REGISTROS:])
    return fatos


def bloco_atrito():
    """Bloco de auto-melhoria injetado no prompt. Devolve "" quando nao ha nada a apontar.

    Dois mundos, dois blocos. Dentro do Axio vale a regra do registo unico da
    rodada anterior, mais o caderno de melhorias adiadas uma vez por arranque.
    Fora dele nao ha registo nenhum a ler: os factos da rodada que acabou vivem em
    RAM, sao mostrados uma vez e o que fica por fazer ja esta no caderno.
    """
    return _bloco_casa() if no_diretorio_do_axio() else _bloco_fora()


def _bloco_fora():
    fatos = _rodadas["ultimos_fatos"]
    if not fatos:
        return ""
    linhas = "\n".join(f"- {f}" for f in fatos)
    return (
        "=== ATRITO MEDIDO NA SUA RODADA ANTERIOR (regra 26 suspensa: estou noutro projeto) ===\n"
        f"{linhas}\n"
        "Estas ferramentas moram no Axio e ficam fora deste projeto: eu NAO as posso editar aqui. O atrito\n"
        "medido ja ficou guardado no caderno de melhorias adiadas do Axio, sem eu ter de fazer nada.\n"
        "So quando - e SO quando - ele apontar uma falta REAL da ferramenta, escrevo no fim da resposta a linha\n"
        "'AUTO-MELHORIA (adiada): <o que faltou, numa frase>'. Atrito que se explica pela propria tarefa (ler\n"
        "quatro trechos distintos do mesmo ficheiro, uma rodada longa por natureza) NAO gera linha nenhuma: o\n"
        "caderno nao acumula ruido, e uma linha inventada esconde a que e verdadeira.\n"
        "==============================\n"
    )


def _bloco_casa():
    return _bloco_registro_da_rodada() + _bloco_pendentes()
def _bloco_registro_da_rodada():
    registros = _ler_registros()
    if not registros:
        return ""
    ultimo = registros[-1]
    if ultimo.get("rodada") != _rodadas["fechadas"]:
        return ""
    fatos = ultimo.get("fatos") or []
    if not fatos:
        return ""
    linhas = "\n".join(f"- {f}" for f in fatos)
    return (
        "=== ATRITO MEDIDO NA SUA RODADA ANTERIOR (auto-melhoria, regra 26) ===\n"
        f"{linhas}\n"
        "Isto e a medicao do seu proprio uso das ferramentas, nao uma ordem. Se o atrito vier de uma ferramenta\n"
        "que nao responde o que voce precisa, MELHORE-A ou crie a que falta NESTA rodada (depois de cumprir o\n"
        "pedido do usuario) e reporta-a no bloco AUTO-MELHORIA do fim da resposta. Se se explica pela propria tarefa\n"
        "(ex: ler quatro trechos distintos do mesmo ficheiro), nao e atrito: nao escrevas bloco nenhum.\n"
        "==============================\n"
    )


def _bloco_pendentes():
    """Injeta o caderno de melhorias EM TODA mensagem enquanto houver linha nele.

    E um 'git status' que nao se consume: o alerta so desaparece quando a linha e
    aplicada (ou descartada) e apagada do caderno. O alerta anterior era one-shot
    (gravava as chaves em .axio/caderno_visto.json e nunca repetia) - uma leitura
    de prompt que nao chegasse ao chat gastava-o e 19 linhas ficaram paradas sem
    o utilizador saber. Agora a lista sai sempre, com as chaves vistas a servirem
    so para o titulo distinguir o que e NOVO desde a ultima leitura.
    """
    pendentes = _ler_pendentes()
    if not pendentes:
        if _ler_vistas():
            _gravar_vistas([])
        return ""
    caminho = _caminho_pendentes()
    vistas = _ler_vistas()
    novas = [p for p in pendentes if p.get("chave") not in vistas]
    if novas:
        _gravar_vistas([p.get("chave") for p in pendentes])
    projetos = []
    for p in pendentes:
        nome = (p.get("projeto") or "?").strip() or "?"
        if nome not in projetos:
            projetos.append(nome)
    linhas = []
    for p in pendentes[-LIMITE_PENDENTES_MOSTRADAS:]:
        vezes = int(p.get("vezes") or 1)
        contagem = f" (x{vezes})" if vezes > 1 else ""
        linhas.append(f"- [{p.get('projeto', '?')}]{contagem} {p.get('facto', '')}")
    corpo = "\n".join(linhas)
    if novas:
        titulo = (f"=== ALERTA: AUTO-MELHORIA NOVA NO CADERNO "
                  f"({len(novas)} nova(s); {len(pendentes)} no total, de {', '.join(projetos)}) ===")
    else:
        titulo = (f"=== ALERTA: AUTO-MELHORIA PENDENTE NO CADERNO "
                  f"({len(pendentes)} de {', '.join(projetos)}) ===")
    return (
        f"{titulo}\n"
        f"{corpo}\n"
        f"Caderno: '{caminho}' (ficheiro de texto, editavel).\n"
        "Funciona como um 'git status': enquanto houver linha neste bloco HA melhoria pendente que outro\n"
        "workspace anotou e o utilizador ainda nao decidiu - o bloco sai em TODA mensagem ate o ficheiro\n"
        "ficar vazio. NAO aplique em silencio e NAO deixe a rodada terminar sem avisar.\n"
        "OBRIGATORIO no FIM da sua resposta: diga ao utilizador em UMA linha curta que ha N melhoria(s)\n"
        "pendente(s) (e de que workspace veio) e pergunte se quer que voce aplique agora. Aplicada (ou\n"
        "descartada) a melhoria, APAGUE a linha do caderno - e o alerta desaparece sozinho.\n"
        "==============================\n"
    )


def aviso_de_pendentes_no_texto(texto):
    """Rodape que o backend garante no fim da resposta quando eu esqueci de avisar.

    O bloco do prompt ja manda avisar o utilizador no fim da resposta; isto e a
    rede de seguranca para o caso de o aviso nao sair (aconteceu 2x). Se o texto
    ja fala em melhoria pendente, nada e acrescentado.
    """
    if not no_diretorio_do_axio():
        return ""
    pendentes = _ler_pendentes()
    if not pendentes:
        return ""
    corpo = str(texto or "")
    if re.search(r"melhoria", corpo, re.IGNORECASE) and re.search(r"pendente", corpo, re.IGNORECASE):
        return ""
    projetos = []
    for p in pendentes:
        nome = (p.get("projeto") or "?").strip() or "?"
        if nome not in projetos:
            projetos.append(nome)
    return ("\n\n---\nAviso automatico do Axio: ha "
            f"{len(pendentes)} melhoria(s) pendente(s) no caderno ({', '.join(projetos)}) — "
            "quer que eu aplique agora?")
