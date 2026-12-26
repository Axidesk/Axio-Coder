"""Subagentes: varios raciocinios em paralelo, cada um com o seu contexto.

O que vem dos grandes (Claude Code, Codex, CrewAI): um subagente tem janela de
contexto propria, ferramentas restritas ao papel dele e devolve ao pai SO o
resumo - nunca a conversa inteira. O que entupiria a conversa principal (varrer
dezenas de arquivos, ler logs enormes) fica do lado de la.

O que acrescentamos: a divisa de escrita e imposta pelo codigo (territorio.py),
nao pedida ao modelo; e os recursos unicos do programa (terminal, preview,
janelas, git, MCP) nunca entram no conjunto de um subagente.
"""

import contextvars
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from google.genai import types

from src.backend.ai import modelos, territorio
from src.backend.ai.base import chamar_api_com_retry
from src.backend.ai.paralelo import disponivel_para_subagente
from src.backend.ai.turno import (config_do_turno, extrair_pensamentos_e_textos,
                                  partes_das_imagens, separar_imagem_do_resultado)
from src.backend.services import cena
from src.backend.state import (desligar_workspace, emit_event, estado,
                               ligar_workspace, chave_do_workspace, set_turn_id,
                               turn_id_atual, registar_verificador_de_trabalho)
from src.backend.tools.registry import dispatch, tool_names

TETO_DE_AGENTES = 4
TETO_DE_TAREFAS = 16
LIMITE_DE_PASSOS = 200          # orcamento inicial de voltas por agente
LIMITE_DA_RENOVACAO = 80        # voltas que ele ganha quando o orcamento acaba
RENOVACOES_DE_PASSOS = 2        # vezes que o orcamento se renova com a ordem de concluir
TETO_DO_RESUMO = 3500
ESPERA_PELO_TURNO = 600.0        # quanto tempo a leva espera o turno em curso largar a fila
TETO_DE_RODADAS_DE_ENTREGA = 6   # rodadas seguidas que a cadeia de entregas pode abrir sozinha

# Registo das levas em curso - a unica resposta a "ainda ha agentes a trabalhar?".
# Sem ele o turno fechava sem saber que ficava trabalho a correr: o resumo da leva caia
# na fila de um turno que ja nao existia (o unico dreno e o do while do loop, entao o
# item so era lido se o utilizador escrevesse outra vez, e o podador apagava-o aos 30 min).
_trava_das_levas = threading.Lock()
_levas_em_curso = {}
_rodadas_de_entrega = 0


def levas_vivas():
    """Quantas levas de subagentes estao a correr AGORA - o estado que o fecho consulta."""
    with _trava_das_levas:
        return len(_levas_em_curso)


def retrato_das_levas():
    """As levas vivas, com agentes e tempo decorrido: o que o fecho do turno diz ao utilizador."""
    agora = time.time()
    with _trava_das_levas:
        return [{"leva": leva,
                 "segundos": round(agora - float(dados.get("inicio") or agora), 1),
                 "objetivo": dados.get("objetivo") or "",
                 "agentes": list(dados.get("agentes") or [])}
                for leva, dados in _levas_em_curso.items()]


def _registar_leva(leva, tarefas, objetivo, chave=""):
    with _trava_das_levas:
        _levas_em_curso[leva] = {"inicio": time.time(), "objetivo": objetivo or "", "chave": chave or "",
                                 "agentes": [_nome(t) for t in tarefas[:TETO_DE_TAREFAS]]}


def _levas_que_impedem_reinicio(exceto=""):
    """Levas vivas: a interface nao reinicia por cima de subagentes a trabalhar."""
    with _trava_das_levas:
        vivas = [(leva, dict(dados)) for leva, dados in _levas_em_curso.items()]
    return [f"subagentes em {dados.get('chave') or 'principal'}: "
            f"{len(dados.get('agentes') or [])} agente(s) a correr"
            for _, dados in vivas]


registar_verificador_de_trabalho(_levas_que_impedem_reinicio)


def _desregistar_leva(leva):
    with _trava_das_levas:
        _levas_em_curso.pop(leva, None)


def registar_inicio_de_rodada():
    """Um turno arrancou (chamado do loop): so o pedido do UTILIZADOR recomeca a cadeia.

    A cadeia de entregas (`_rodadas_de_entrega`) existe para uma leva que se entrega a
    si propria nao abrir rodadas sem fim. Uma rodada que nos abrimos traz a marca
    `rodada_de_entrega` e nao a recomeca; a que o utilizador pede recomeca-a.
    """
    global _rodadas_de_entrega
    if estado.get("rodada_de_entrega"):
        estado["rodada_de_entrega"] = False
        return False
    with _trava_das_levas:
        _rodadas_de_entrega = 0
    return True


def fechar_turno():
    """Fecho do turno: diz o que fica a correr e nao deixa o resumo das levas cair.

    Chamado do ponto unico de saida do loop (loop.py). Trata duas coisas:
      - ha levas vivas: o resumo delas chega DEPOIS deste turno, e o aviso devolvido
        prepara o utilizador para a rodada que se abre sozinha quando elas acabarem;
      - ha entregas na fila por ler (a leva entregou durante a ultima chamada ao modelo,
        ou seja depois do dreno): fica um fio a abrir a rodada que as le assim que este
        turno largar a marca de ocupado.
    Devolve o texto do aviso ("" quando nao ha nada pendente).
    """
    vivas = retrato_das_levas()
    por_ler = _entregas_por_ler()
    if not vivas and not por_ler:
        return ""
    if por_ler:
        _em_fio_proprio(_garantir_que_a_entrega_e_lida, por_ler[-1], nome="entrega-pos-fecho")
    if vivas:
        quem = ", ".join(a for leva in vivas for a in (leva["agentes"] or [])) or "agentes"
        return (f"{len(vivas)} leva(s) de subagentes ainda a correr ({quem}): o resumo delas chega "
                "numa rodada nova que se abre sozinha quando terminarem.")
    return ""


def executar(tarefas, modo="auto", use_deepseek=False, ai_model="gemini", trabalhadores=None,
             leva=None, chave=None):
    """Corre as tarefas numa fila, com tantos trabalhadores quantos o maestro decidir.

    O numero de agentes ao mesmo tempo e escolha de quem chama ('trabalhadores'),
    nunca um 4 automatico: leva pequena corre com 2 ou 3 e so a grande enche o
    teto.

    Ninguem fica sozinho no fim: quem acaba pega a proxima tarefa da fila, ate
    nao restar nenhuma.

    `chave` e o workspace dono da leva, capturado ANTES de a thread nascer: a
    area mora num threading.local, que nao viaja para a thread nova (o ContextVar
    viaja) - sem isso a leva achava que estava no workspace principal e os
    eventos e o resumo dos agentes caiam no chat do coder, mesmo lancados do
    vendas.
    """
    validas = [t for t in (tarefas or []) if isinstance(t, dict) and str(t.get("instrucao") or "").strip()]
    if not validas:
        return {"ok": False, "erro": "Nenhuma tarefa valida: cada item precisa de 'instrucao'.", "resultados": []}

    cortadas = max(0, len(validas) - TETO_DE_TAREFAS)
    validas = validas[:TETO_DE_TAREFAS]

    chave = chave or chave_do_workspace()
    turno = turn_id_atual()
    leva = leva or f"{time.time():.0f}"

    try:
        cena.aquecer_a_cena()
    except Exception:
        pass

    quantos = _quantos_trabalhadores(trabalhadores, len(validas))
    with ThreadPoolExecutor(max_workers=quantos) as pool:
        futuros = [pool.submit(_correr_um, t, modo, use_deepseek, ai_model, chave, turno, leva) for t in validas]
        resultados = []
        for tarefa, futuro in zip(validas, futuros):
            try:
                resultados.append(futuro.result())
            except Exception as erro:
                resultados.append({
                    "nome": _nome(tarefa),
                    "ok": False,
                    "resumo": f"falhou: {type(erro).__name__}: {erro}",
                })
    return {"ok": True, "resultados": resultados, "cortadas": cortadas,
            "tarefas": len(validas), "simultaneos": quantos}


def arrancar(tarefas, modo="auto", use_deepseek=False, ai_model="gemini",
             trabalhadores=None, objetivo=""):
    """Lanca a leva em segundo plano e devolve ja a lista de nomes.

    A chamada bloqueante deixava o agente principal parado a olhar para os
    subagentes enquanto eles corriam - tempo em que podia estar a trabalhar. Agora
    o resumo deles cai na fila de instrucoes ao vivo e ele le-o entre duas
    chamadas ao modelo, como qualquer recado do utilizador.

    Devolve None quando nao ha tarefa valida: quem chama responde o erro normal.
    """
    validas = [t for t in (tarefas or [])
               if isinstance(t, dict) and str(t.get("instrucao") or "").strip()]
    if not validas:
        return None
    leva = f"{time.time() * 1000:.0f}"
    nomes = [_nome(t) for t in validas[:TETO_DE_TAREFAS]]
    # A area e o turno desta thread sao threading.local: NAO viajam para a thread
    # nova (so o ContextVar viaja). Sao apanhados aqui, enquanto esta thread ainda
    # e a do turno, e passados a mao - sem isto a leva caia no workspace principal.
    chave = chave_do_workspace()
    # O registo acontece ANTES de a thread nascer: quem perguntar "ainda ha agentes a
    # trabalhar?" no instante seguinte ao recibo tem de ouvir a verdade.
    _registar_leva(leva, validas, objetivo, chave)
    turno = turn_id_atual()
    contexto = contextvars.copy_context()
    fio = threading.Thread(
        target=contexto.run,
        args=(_correr_e_entregar, list(validas), modo, use_deepseek, ai_model,
              trabalhadores, objetivo, leva, chave, turno),
        name=f"leva-de-agentes-{leva}",
        daemon=True,
    )
    try:
        fio.start()
    except Exception:
        _desregistar_leva(leva)
        raise
    return nomes


def _correr_e_entregar(tarefas, modo, use_deepseek, ai_model, trabalhadores, objetivo, leva=None,
                       chave=None, turno=None):
    """Corre a leva inteira, entrega o resultado na fila e garante que ele e lido."""
    chave = chave or chave_do_workspace()
    ligar_workspace(chave)
    if turno:
        set_turn_id(turno)
    item = None
    try:
        try:
            resultado = executar(tarefas, modo, use_deepseek, ai_model, trabalhadores, leva=leva, chave=chave)
        except Exception as erro:
            resultado = {"ok": False, "resultados": [],
                         "erro": f"a leva rebentou: {type(erro).__name__}: {erro}"}
        item = _entregar_ao_pai(resultado, objetivo)
    finally:
        # Sai do registo ANTES de esperar: o fecho do turno ja nao conta esta leva como
        # viva, e o que falta fazer aqui e so esperar que o turno a leia (ou abrir a
        # rodada que a le, quando ele ja fechou).
        _desregistar_leva(leva)
    _garantir_que_a_entrega_e_lida(item)


def _em_fio_proprio(funcao, *args, nome="entrega-de-agentes"):
    """Corre a funcao noutro fio com o MESMO workspace - sem isto ela cai no principal."""
    contexto = contextvars.copy_context()
    fio = threading.Thread(target=contexto.run, args=(funcao, *args), name=nome, daemon=True)
    fio.start()
    return fio


def _a_fila_tem(item):
    """O item ainda esta na fila? Comparado por identidade: o texto pode repetir-se."""
    fila = estado.get("instrucoes_ao_vivo")
    if not isinstance(fila, list):
        return False
    return any(algo is item for algo in fila)


def _entregas_por_ler():
    """Resumos de levas que estao na fila e que ninguem leu ainda."""
    fila = estado.get("instrucoes_ao_vivo")
    if not isinstance(fila, list):
        return []
    return [algo for algo in fila if isinstance(algo, dict) and algo.get("origem") == "agentes"]


def _garantir_que_a_entrega_e_lida(item):
    """A leva entregou depois do ultimo dreno? Entao a rodada que le o resumo abre-se aqui.

    O unico dreno da fila e o do loop (loop.py, dentro do while do turno). Uma leva que
    entrega depois desse ponto - o turno ja acabou, ou a entrega caiu durante a ultima
    chamada ao modelo - deixava o resumo na fila ate o utilizador escrever outra vez.
    Aqui espera-se que o turno em curso o leia (sai-se mal o item sai da fila); se ele
    fechar sem o ler, abre-se a rodada que o le. Quem espera e este fio, que ja nao tem
    trabalho nenhum: o turno nunca fica preso a espera de um subagente.
    """
    if not isinstance(item, dict):
        return None
    prazo = time.time() + ESPERA_PELO_TURNO
    while time.time() < prazo:
        if not _a_fila_tem(item):
            return None                     # o turno em curso leu-o: nada a fazer
        if not estado.get("turno_ocupado"):
            return _arrancar_rodada_da_entrega()
        time.sleep(0.4)
    return None


def _pedido_da_entrega():
    """O pedido da rodada que nos abrimos: curto, porque o relatorio vem no bloco seguinte."""
    return (
        "[A leva de subagentes que lancaste em segundo plano terminou DEPOIS de a rodada anterior "
        "fechar. O relatorio deles chega no bloco seguinte, lido da fila ao vivo, e e TEU: confere "
        "contra o disco o que eles dizem ter feito (um resumo sem prova e palpite), aplica o que "
        "faltar e responde ao utilizador o que interessa do resultado. Nao repitas trabalho que ja "
        "esteja feito nem recomeces a tarefa do zero.]"
    )


def _arrancar_rodada_da_entrega():
    """Abre a rodada que le o resumo deixado na fila por um turno ja fechado.

    Nao inventa canal: o item ja esta em `instrucoes_ao_vivo` com origem='agentes' e o
    dreno do loop injeta-o como [RESULTADO DOS SUBAGENTES]. Falta so um turno a correr -
    e o turno e reservado aqui, antes de a thread nascer, para nao nascerem dois.
    """
    global _rodadas_de_entrega
    with _trava_das_levas:
        if estado.get("turno_ocupado"):
            return None                     # ha um turno a caminho: e ele que le a fila
        if _rodadas_de_entrega >= TETO_DE_RODADAS_DE_ENTREGA:
            emit_event("status", message=(
                f"Resumo de subagentes na fila, mas ja abri {_rodadas_de_entrega} rodadas seguidas "
                "para o ler - paro aqui para nao andar em circulo. Diz-me o que fazer com ele."))
            return None
        estado["turno_ocupado"] = True
        estado["turno_inicio"] = time.time()
        estado["turno_sinal"] = time.time()
        estado["rodada_de_entrega"] = True
        _rodadas_de_entrega += 1
    modelo = dict(estado.get("modelo_do_turno") or {})
    try:
        emit_event("status", message=("A rodada anterior fechou com um resumo de subagentes por ler - "
                                      "a abrir a rodada que o le."))
        _em_fio_proprio(_rodada_da_entrega, modelo, chave_do_workspace(), nome="rodada-da-entrega")
    except Exception as erro:
        estado["turno_ocupado"] = False
        estado["rodada_de_entrega"] = False
        emit_event("status", message=f"Nao consegui abrir a rodada do resumo dos subagentes: {erro}")
        return None
    return "aberta"


def _rodada_da_entrega(modelo, chave):
    """Corre a rodada automatica: e o mesmo loop do turno, com o pedido da entrega."""
    from src.backend.routes.chat import _correr_loop   # import-local: routes.chat importa este modulo
    try:
        _correr_loop(_pedido_da_entrega(), "auto", [], bool(modelo.get("use_deepseek")),
                     f"leva-{int(time.time() * 1000)}", modelo.get("ai_model") or "gemini",
                     chave, bool(estado.get("multi_agentes")))
    except Exception as erro:
        emit_event("status", message=f"A rodada que ia ler o resumo dos subagentes falhou: {erro}")
    finally:
        # O _correr_loop larga a area no finally dele: sem voltar a prender esta thread,
        # estas escritas caíam no workspace principal e a marca ficava la.
        try:
            ligar_workspace(chave)
            estado["rodada_de_entrega"] = False
            estado["turno_ocupado"] = False
            estado["turno_inicio"] = 0.0
            estado["turno_sinal"] = 0.0
        except Exception:
            pass


def _entregar_ao_pai(resultado, objetivo=""):
    """Poe o resumo da leva na fila que o loop drena a cada chamada ao modelo.

    O item leva origem='agentes' para o loop o apresentar como resultado dos
    subagentes, e nao como instrucao do utilizador - sao coisas diferentes e o
    check da instrucao ao vivo nao pode acender por causa disto.
    """
    corpo = descrever(resultado)
    if objetivo:
        corpo = f"Objetivo do conjunto: {objetivo}\n\n{corpo}"
    item = {
        "id": "",
        "texto": corpo,
        "hora": time.strftime("%H:%M:%S"),
        "ts": time.time(),
        "imagens": [],
        "origem": "agentes",
    }
    # Duas levas entregam quase ao mesmo tempo: sem a trava, uma escrevia a fila que a
    # outra tinha acabado de criar e o resumo de uma delas desaparecia.
    with _trava_das_levas:
        fila = estado.get("instrucoes_ao_vivo")
        if not isinstance(fila, list):
            fila = []
            estado["instrucoes_ao_vivo"] = fila
        fila.append(item)
    try:
        emit_event("agentes_entregues", quantos=len(resultado.get("resultados") or []),
                   resumo=corpo[:600])
    except Exception:
        pass
    return item


def _quantos_trabalhadores(pedido, total):
    """Quantos agentes trabalham ao mesmo tempo: o pedido do maestro, dentro dos limites."""
    if total <= 0:
        return 0
    try:
        quantos = int(pedido)
    except (TypeError, ValueError):
        quantos = total
    return max(1, min(quantos, TETO_DE_AGENTES, total))


def _empacaram(resultado):
    """Os agentes que demoraram o dobro dos outros - quem eu vou olhar primeiro."""
    duracoes = [(str(i.get("nome") or "agente"), float(i.get("duracao") or 0))
                for i in resultado.get("resultados", [])]
    duracoes = [(nome, segundos) for nome, segundos in duracoes if segundos > 0]
    if len(duracoes) < 3:
        return []
    ordenadas = sorted(segundos for _, segundos in duracoes)
    limite = max(ordenadas[len(ordenadas) // 2] * 1.5, 30.0)
    return [nome for nome, segundos in duracoes if segundos >= limite]


def descrever(resultado):
    """Texto que o agente principal recebe de volta: um bloco por subagente."""
    if not resultado.get("ok"):
        return resultado.get("erro", "Falha ao executar os subagentes.")

    linhas = []
    for item in resultado.get("resultados", []):
        estado_txt = "concluiu" if item.get("ok") else "falhou"
        modelo_txt = f" ({item['modelo']})" if item.get("modelo") else ""
        linhas.append(f"### {item.get('nome', 'agente')} - {estado_txt}{modelo_txt}")
        linhas.append(item.get("resumo") or "(sem resumo)")
        marcas = []
        if item.get("duracao"):
            marcas.append(f"{float(item['duracao']):.0f}s")
        if item.get("passos"):
            marcas.append(f"{item['passos']} passo(s) de ferramenta")
        if marcas:
            linhas.append(f"_({', '.join(marcas)})_")
        linhas.append("")
    if resultado.get("cortadas"):
        linhas.append(
            f"({resultado['cortadas']} tarefa(s) ficaram de fora: o teto e {TETO_DE_TAREFAS} tarefas por chamada.)"
        )
    tarefas = int(resultado.get("tarefas") or 0)
    simultaneos = int(resultado.get("simultaneos") or 0)
    if tarefas > simultaneos > 0:
        linhas.append(
            f"_({tarefas} tarefas por {simultaneos} agentes: cada um pegou a proxima da fila assim que acabou.)_"
        )
    lentos = _empacaram(resultado)
    if lentos:
        linhas.append(
            f"_(demoraram o dobro dos outros: {', '.join(lentos)} - olha o rastreio antes de os repetir.)_"
        )
    return "\n".join(linhas).strip()


def _nome(tarefa):
    return str(tarefa.get("nome") or "agente").strip()[:40] or "agente"


def _avisar(nome, estado, acao, etiqueta, leva=None):
    """Publica o estado no chat e no marcador do agente na cena, quando existe."""
    emit_event("agente", nome=nome, estado=estado, acao=acao, modelo=etiqueta, leva=leva)
    try:
        cena.espelhar(nome, estado, acao)
    except Exception:
        return


def _instrucao_do_agente(tarefa, permitidas):
    papel = str(tarefa.get("papel") or "engenheiro de software senior").strip()
    divisa = ", ".join(tarefa.get("territorio") or []) or "(nenhum arquivo)"
    pedidas = [str(p).strip() for p in (tarefa.get("ferramentas") or []) if str(p).strip()]
    faltando = [p for p in pedidas if p not in set(permitidas)]
    aviso = ""
    if faltando:
        aviso = (
            "Pedidas e NAO disponiveis neste agente: " + ", ".join(faltando) + ". "
            "Sao recursos unicos do agente principal (terminal, navegador, janelas, git, "
            "memoria, cofre e busca na web). Nao contes com elas nem prometas o que dependa "
            "delas: faz o que der com as tuas e diz no resumo o que ficou por fazer por isso.\n"
        )
    return (
        f"Voce e o subagente '{_nome(tarefa)}' do Axio, no papel de {papel}.\n"
        "Trabalha sozinho: nao fala com o usuario, nao pede aprovacao e nao espera resposta.\n"
        f"Os arquivos em que podes escrever sao apenas: {divisa}. "
        "Qualquer escrita fora disso e bloqueada pelo programa - se precisares de mexer "
        "fora, descreve no resumo o que era preciso e deixa para quem e dono.\n"
        f"Ferramentas disponiveis: {', '.join(permitidas) or '(nenhuma)'}.\n"
        f"{aviso}"
        "Nao explores antes de agir: a tua PRIMEIRA chamada de ferramenta deve ser a acao pedida, "
        "e nao uma leitura para confirmar o que ja sabes.\n"
        "Num programa de fora (Unreal, Blender) cada chamada bloqueia o editor enquanto corre: "
        "quando a tarefa tiver varios passos no mesmo programa, manda-os de uma vez num so "
        "execute_tool_script em vez de uma chamada por passo - escrito como uma sequencia de "
        "execute_tool(...) uma por linha, com o nome e o JSON por extenso, sem loops nem "
        "variaveis: e nesse formato que o Axio executa os passos um a um e o cursor do agente "
        "acompanha cada peca. Um script com contas pelo meio corre de uma vez e o movimento "
        "nao chega a ser visto.\n"
        "O teu resultado e um RESUMO curto e factual para o agente principal: o que fizeste, "
        "o que encontraste (com caminho e linha quando for codigo) e o que ficou pendente. "
        "Sem narrar o processo, sem repetir a instrucao, sem pedir desculpa."
    )


def _ferramentas_do_agente(tarefa):
    """As ferramentas de um subagente: todas as que nao disputam estado partilhado."""
    disponiveis = [n for n in tool_names() if disponivel_para_subagente(n)]
    pedidas = [str(p).strip() for p in (tarefa.get("ferramentas") or []) if str(p).strip()]
    if not pedidas:
        return disponiveis
    return [n for n in disponiveis if n in set(pedidas)]


def _correr_um(tarefa, modo, use_deepseek, ai_model, chave, turno, leva=None):
    nome = _nome(tarefa)
    inicio = time.time()
    proprio_ds, proprio_modelo, pensar = modelos.escolher(tarefa, use_deepseek, ai_model)
    etiqueta = modelos.rotulo(proprio_ds, proprio_modelo)
    ligar_workspace(chave)
    set_turn_id(turno)
    territorio.definir(tarefa.get("territorio") or [])
    cena.definir_agente(nome)
    try:
        _avisar(nome, "a comecar", "", etiqueta, leva)
        saida = _raciocinar(tarefa, modo, proprio_ds, proprio_modelo, pensar, etiqueta, leva)
    except Exception as erro:
        _avisar(nome, "falhou", str(erro)[:160], etiqueta, leva)
        saida = {"nome": nome, "ok": False, "resumo": f"falhou: {type(erro).__name__}: {erro}", "modelo": etiqueta}
    finally:
        cena.definir_agente(None)
        territorio.limpar()
        desligar_workspace()
    if isinstance(saida, dict):
        saida.setdefault("duracao", round(time.time() - inicio, 1))
    return saida


def _raciocinar(tarefa, modo, use_deepseek, ai_model, pensar, etiqueta, leva=None):
    nome = _nome(tarefa)
    permitidas = _ferramentas_do_agente(tarefa)
    instrucao = _instrucao_do_agente(tarefa, permitidas)
    _declaracoes, config = config_do_turno(instrucao, modo, use_deepseek, ai_model, apenas=permitidas)

    historico = [types.Content(role="user", parts=[types.Part.from_text(text=str(tarefa["instrucao"]))])]
    resumo = ""
    passos = 0

    _concluiu = False
    _voltas = 0
    _teto = LIMITE_DE_PASSOS
    _renovacoes = RENOVACOES_DE_PASSOS

    while not _concluiu:
        _esgotou = True
        for _passo in range(_teto):
            _voltas += 1
            resposta = chamar_api_com_retry(historico, config, use_deepseek=use_deepseek, ai_model=ai_model, pensar=pensar)
            if resposta is None:
                resumo = "A API nao devolveu resposta."
                _esgotou = False
                break

            chamadas = list(getattr(resposta, "function_calls", None) or [])
            conteudo = resposta.candidates[0].content if resposta.candidates else None

            if chamadas and conteudo is not None:
                historico.append(conteudo)
                partes_resposta = []
                imagens = []
                for chamada in chamadas:
                    passos += 1
                    nome_func = chamada.name
                    args = chamada.args if chamada.args else {}
                    args_dict = {k: v for k, v in args.items()} if hasattr(args, "items") else args
                    _avisar(nome, "a trabalhar", nome_func, etiqueta, leva)
                    resultado, conhecida = dispatch(nome_func, args_dict)
                    if not conhecida:
                        resultado = "Ferramenta indisponivel para este subagente."
                    texto_resultado, imagens_resultado = separar_imagem_do_resultado(resultado)
                    imagens.extend(imagens_resultado)
                    partes_resposta.append(types.Part(
                        function_response=types.FunctionResponse(
                            name=nome_func,
                            response={"result": texto_resultado},
                            id=getattr(chamada, "id", None),
                        )
                    ))
                historico.append(types.Content(role="user", parts=partes_resposta))
                if imagens:
                    partes_visao = partes_das_imagens(imagens)
                    if partes_visao:
                        historico.append(types.Content(role="user", parts=partes_visao))
                continue

            _pensamentos, textos = extrair_pensamentos_e_textos(conteudo.parts if conteudo else [], False)
            resumo = "\n".join(textos).strip()
            _concluiu = True
            _esgotou = False
            break

        if _concluiu or not _esgotou:
            break

        if _renovacoes <= 0:
            resumo = (f"PAROU ANTES DE CONCLUIR: gastou {_voltas} voltas e {passos} ferramentas "
                      "sem escrever o resumo. O trabalho pode estar incompleto.")
            break

        _renovacoes -= 1
        _teto = LIMITE_DA_RENOVACAO
        historico.append(types.Content(role="user", parts=[types.Part.from_text(
            text=("O orcamento de passos acabou. NAO abras trabalho novo: conclui AGORA o que "
                  "falta, em poucos passos, e escreve o resumo do que ficou feito e do que ficou "
                  "pendente. Se nao conseguires concluir, escreve o resumo a dizer exatamente "
                  "o que falta e por que paraste."))]))

    if not resumo:
        resumo = "Terminou sem escrever resumo."

    _avisar(nome, "concluiu", "", etiqueta, leva)
    return {"nome": nome, "ok": True, "resumo": resumo[:TETO_DO_RESUMO], "passos": passos, "modelo": etiqueta}
