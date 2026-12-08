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
                               turn_id_atual)
from src.backend.tools.registry import dispatch, tool_names

TETO_DE_AGENTES = 4
TETO_DE_TAREFAS = 16
LIMITE_DE_PASSOS = 60
TETO_DO_RESUMO = 3500


def executar(tarefas, modo="auto", use_deepseek=False, ai_model="gemini", trabalhadores=None):
    """Corre as tarefas numa fila, com tantos trabalhadores quantos o maestro decidir.

    O numero de agentes ao mesmo tempo e escolha de quem chama ('trabalhadores'),
    nunca um 4 automatico: leva pequena corre com 2 ou 3 e so a grande enche o
    teto.

    Ninguem fica sozinho no fim: quem acaba pega a proxima tarefa da fila, ate
    nao restar nenhuma.
    """
    validas = [t for t in (tarefas or []) if isinstance(t, dict) and str(t.get("instrucao") or "").strip()]
    if not validas:
        return {"ok": False, "erro": "Nenhuma tarefa valida: cada item precisa de 'instrucao'.", "resultados": []}

    cortadas = max(0, len(validas) - TETO_DE_TAREFAS)
    validas = validas[:TETO_DE_TAREFAS]

    chave = chave_do_workspace()
    turno = turn_id_atual()
    leva = f"{time.time():.0f}"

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
    # O contexto tem de viajar para a thread: a chave do workspace e o turn_id sao
    # ContextVar e nascem vazios numa thread nova - sem isto a leva escrevia no
    # workspace errado (ou em nenhum) e a telemetria perdia o turno.
    contexto = contextvars.copy_context()
    fio = threading.Thread(
        target=contexto.run,
        args=(_correr_e_entregar, list(validas), modo, use_deepseek, ai_model,
              trabalhadores, objetivo),
        name="leva-de-agentes",
        daemon=True,
    )
    fio.start()
    return [_nome(t) for t in validas[:TETO_DE_TAREFAS]]


def _correr_e_entregar(tarefas, modo, use_deepseek, ai_model, trabalhadores, objetivo):
    """Corre a leva inteira e deixa o resultado na fila do agente principal."""
    try:
        resultado = executar(tarefas, modo, use_deepseek, ai_model, trabalhadores)
    except Exception as erro:
        resultado = {"ok": False, "resultados": [],
                     "erro": f"a leva rebentou: {type(erro).__name__}: {erro}"}
    _entregar_ao_pai(resultado, objetivo)


def _entregar_ao_pai(resultado, objetivo=""):
    """Poe o resumo da leva na fila que o loop drena a cada chamada ao modelo.

    O item leva origem='agentes' para o loop o apresentar como resultado dos
    subagentes, e nao como instrucao do utilizador - sao coisas diferentes e o
    check da instrucao ao vivo nao pode acender por causa disto.
    """
    corpo = descrever(resultado)
    if objetivo:
        corpo = f"Objetivo do conjunto: {objetivo}\n\n{corpo}"
    fila = estado.get("instrucoes_ao_vivo")
    if not isinstance(fila, list):
        fila = []
        estado["instrucoes_ao_vivo"] = fila
    fila.append({
        "id": "",
        "texto": corpo,
        "hora": time.strftime("%H:%M:%S"),
        "ts": time.time(),
        "imagens": [],
        "origem": "agentes",
    })
    try:
        emit_event("agentes_entregues", quantos=len(resultado.get("resultados") or []),
                   resumo=corpo[:600])
    except Exception:
        pass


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

    for _passo in range(LIMITE_DE_PASSOS):
        resposta = chamar_api_com_retry(historico, config, use_deepseek=use_deepseek, ai_model=ai_model, pensar=pensar)
        if resposta is None:
            resumo = "A API nao devolveu resposta."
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
        break
    else:
        resumo = f"Parou no limite de {LIMITE_DE_PASSOS} passos sem fechar a tarefa."

    if not resumo:
        resumo = "Terminou sem escrever resumo."

    _avisar(nome, "concluiu", "", etiqueta, leva)
    return {"nome": nome, "ok": True, "resumo": resumo[:TETO_DO_RESUMO], "passos": passos, "modelo": etiqueta}
