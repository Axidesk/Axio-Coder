"""Modo persistente: a missao que atravessa voltas e sobrevive a reinicio.

O estado vive em data/persistente.json, fora da conversa, e e SEPARADO POR
WORKSPACE: cada area de trabalho tem a sua missao (ou nenhuma) e o modo
ligado numa nao liga nem interfere nas outras. A conversa e compactada quando
enche e o processo morre num reinicio, mas a missao (objetivo, criterio de
fim, plano, volta atual) tem de continuar de onde estava.
"""

import glob
import json
import os
import re
import threading
import time

from src.backend.config import APP_ROOT, caminho_data
from src.backend.services import despertador
from src.backend.services.orcamento import saldo_api
from src.backend.services.persistencia import gravar_json_atomico
from src.backend.state import chave_do_workspace, emit_event, estado

NOME_ARQUIVO = "persistente.json"
AVISO_SALDO_PADRAO = 0.30
PISO_SALDO_PADRAO = 0.05
VOLTAS_ATE_AVISO = 3
VOLTAS_ATE_PAUSA = 8
PERIODO_DO_SALDO = 120.0

_trava = threading.Lock()
_SALDO_EM_MEMORIA = {"quando": 0.0, "resultado": None}


def _caminho():
    return caminho_data(NOME_ARQUIVO)


def _ler():
    try:
        with open(_caminho(), "r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
    except (OSError, ValueError):
        return {"workspaces": {}}
    if not isinstance(dados, dict):
        return {"workspaces": {}}
    if not isinstance(dados.get("workspaces"), dict):
        dados = {"workspaces": {}}
    return dados


def _gravar(dados):
    gravar_json_atomico(_caminho(), dados or {"workspaces": {}})


def _agora():
    return time.time()


def _relogio(ts=None):
    return time.strftime("%H:%M:%S", time.localtime(ts or _agora()))


def _hora_curta(ts=None):
    return time.strftime("%H:%M", time.localtime(ts or _agora()))


def _duracao(segundos):
    segundos = max(0, int(segundos))
    horas, resto = divmod(segundos, 3600)
    minutos, seg = divmod(resto, 60)
    if horas:
        return f"{horas}h{minutos:02d}min"
    return f"{minutos}min{seg:02d}s"


def _chave(workspace=None):
    return str(workspace or chave_do_workspace() or "principal")


def estado_atual(workspace=None):
    return dict(_ler()["workspaces"].get(_chave(workspace)) or {})


def _epoca_do_grupo(id_grupo):
    encontro = re.search(r"(\d+)$", str(id_grupo or ""))
    return int(encontro.group(1)) if encontro else 0


def numero_da_tarefa(pasta_raiz="", workspace=None):
    """Numero da tarefa de hoje no workspace, na mesma contagem dos cartoes do historico."""
    from src.backend.services.session import pasta_session_logs_em
    from src.backend.services.session_index import indice_de_log
    raiz = str(pasta_raiz or "").strip() or str(estado.get("pasta_raiz") or "")
    pasta = pasta_session_logs_em(raiz)
    if not pasta or not os.path.isdir(pasta):
        return 0
    hoje = time.strftime("%d/%m/%Y")
    try:
        nomes = os.listdir(pasta)
    except OSError:
        return 0
    epocas = []
    for nome in nomes:
        if not (nome.startswith("sessionlog_") and nome.endswith(".json")):
            continue
        indice = indice_de_log(os.path.join(pasta, nome))
        if not indice:
            continue
        dia = str(indice.get("datetime") or "").split(" ")[0]
        if dia != hoje:
            continue
        for rodada in indice.get("rounds") or []:
            if rodada.get("id"):
                epocas.append(_epoca_do_grupo(rodada.get("id")))
    if not epocas:
        return 1
    total = len(epocas)
    ocupado = bool(estado.get("turno_ocupado"))
    inicio_ms = int(float(estado.get("turno_inicio") or 0) * 1000)
    if ocupado and inicio_ms and max(epocas) < inicio_ms - 2000:
        return total + 1
    return total


def publicar_estado(workspace=None):
    """Manda o retrato da missao para o chat (pill e card do contexto)."""
    chave = _chave(workspace)
    dados = _ler()["workspaces"].get(chave) or {}
    if not dados.get("ativo"):
        emit_event("persistente", workspace=chave, ativo=False, situacao="vazia")
        return
    situacao = "concluida" if dados.get("concluido") else ("pausada" if dados.get("pausado") else "ativa")
    saldo = _SALDO_EM_MEMORIA.get("resultado") or {}
    emit_event(
        "persistente",
        workspace=chave,
        ativo=(situacao == "ativa"),
        situacao=situacao,
        volta=int(dados.get("voltas") or 0) + 1,
        tarefa=numero_da_tarefa(dados.get("pasta") or "", chave),
        inicio=dados.get("inicio") or 0,
        fim=dados.get("fim") or 0,
        desde=(_hora_curta(dados.get("inicio")) if dados.get("inicio") else ""),
        objetivo=dados.get("objetivo") or "",
        plano=dados.get("plano") or "",
        motivo_pausa=dados.get("motivo_pausa") or "",
        saldo=(float(saldo.get("saldo")) if saldo.get("ok") else None),
        saldo_texto=(texto_do_saldo(saldo) if saldo.get("ok") else ""),
    )


def ativo(workspace=None):
    dados = estado_atual(workspace)
    return bool(dados.get("ativo")) and not dados.get("concluido") and not dados.get("pausado")


def todos_ativos():
    """[(chave_do_workspace, dados)] das missoes ativas - para retomar no arranque."""
    return [(chave, dict(dados)) for chave, dados in _ler()["workspaces"].items()
            if isinstance(dados, dict) and dados.get("ativo")
            and not dados.get("concluido") and not dados.get("pausado")]


def _guardar_ws(dados_ws, workspace=None):
    chave = _chave(workspace)
    dados = _ler()
    if dados_ws:
        dados["workspaces"][chave] = dados_ws
    else:
        dados["workspaces"].pop(chave, None)
    _gravar(dados)


def iniciar(objetivo, criterio_fim, plano, pasta="", modelo=None, workspace=""):
    objetivo = str(objetivo or "").strip()
    criterio_fim = str(criterio_fim or "").strip()
    plano = str(plano or "").strip()
    if not objetivo:
        return {"ok": False, "erro": "Falta o objetivo da missao."}
    if not criterio_fim:
        return {"ok": False, "erro": ("Falta o criterio de fim: escreva em uma frase o que tem de ser verdade, "
                                      "e como se prova, para a missao valer como concluida.")}
    if not plano:
        return {"ok": False, "erro": "Falta o plano: crie-o com tool_iniciar_plano e passe o nome do ficheiro."}
    caminho_plano = localizar_plano(plano)
    if not caminho_plano:
        return {"ok": False, "erro": (f"O plano '{plano}' nao foi encontrado. Crie o plano primeiro com "
                                      "tool_iniciar_plano e passe o nome do ficheiro dele.")}
    chave = _chave(workspace)
    with _trava:
        dados = dict(_ler()["workspaces"].get(chave) or {})
        dados.update({
            "ativo": True,
            "objetivo": objetivo,
            "criterio_fim": criterio_fim,
            "plano": caminho_plano,
            "inicio": _agora(),
            "voltas": 0,
            "sem_progresso": 0,
            "concluido": False,
            "motivo_fim": "",
            "pausado": False,
            "motivo_pausa": "",
            "prova_final": "",
            "ultima_volta_em": 0,
            "aviso_saldo_em": 0,
            "aviso_piso_em": 0,
            "workspace": chave,
            "pasta": pasta or "",
            "modelo": modelo or {},
        })
        _guardar_ws(dados, chave)
    publicar_estado(chave)
    return {"ok": True, "estado": dados}


def concluir(prova, workspace=None):
    prova = str(prova or "").strip()
    if not prova:
        return {"ok": False, "erro": "Concluir exige prova: o que foi entregue e como se verifica."}
    with _trava:
        dados = estado_atual(workspace)
        if not dados.get("ativo"):
            return {"ok": False, "erro": "Nao ha missao persistente ativa."}
        dados["concluido"] = True
        dados["motivo_fim"] = "concluido"
        dados["prova_final"] = prova
        dados["fim"] = _agora()
        _guardar_ws(dados, workspace)
    publicar_estado(workspace)
    return {"ok": True, "estado": dados}


def pausar(motivo="", workspace=None):
    with _trava:
        dados = estado_atual(workspace)
        if not dados.get("ativo"):
            return {"ok": False, "erro": "Nao ha missao persistente ativa."}
        dados["pausado"] = True
        dados["motivo_pausa"] = str(motivo or "")
        _guardar_ws(dados, workspace)
    publicar_estado(workspace)
    return {"ok": True, "estado": dados}


def retomar(workspace=None):
    with _trava:
        dados = estado_atual(workspace)
        if not dados.get("ativo"):
            return {"ok": False, "erro": "Nao ha missao persistente para retomar."}
        if dados.get("concluido"):
            return {"ok": False, "erro": "A missao ja foi concluida."}
        dados["pausado"] = False
        dados["motivo_pausa"] = ""
        dados["sem_progresso"] = 0
        _guardar_ws(dados, workspace)
    publicar_estado(workspace)
    return {"ok": True, "estado": dados}


def retomar_no_arranque(porta=0):
    """Ao arrancar o Axio, reabre a rodada de cada missao persistente em curso.

    Cada workspace com missao ativa (nao concluida nem pausada) arranca a sua
    rodada - o estado e por workspace, entao uma area parada nao puxa as outras.
    """
    ativos = todos_ativos()
    if not ativos:
        return 0
    arrancadas = 0
    for chave, dados in ativos:
        nota = "[RETOMADA APOS REINICIO DO PROGRAMA]\n" + mensagem_de_continuacao(dados.get("ultimo_texto") or "", chave)
        modelo = dados.get("modelo") or {}
        escolha = (bool(modelo.get("use_deepseek", True)), modelo.get("ai_model") or "deepseek")
        turn_id = f"persistente-{int(time.time())}-{arrancadas}"
        try:
            iniciou = despertador._arrancar_rodada(
                nota, turn_id, area=chave, pasta=dados.get("pasta") or "", escolha=escolha)
        except Exception:
            iniciou = False
        if iniciou:
            arrancadas += 1
    return arrancadas


def proxima_volta(workspace=None, ultimo_texto=""):
    with _trava:
        dados = estado_atual(workspace)
        dados["voltas"] = int(dados.get("voltas") or 0) + 1
        dados["ultima_volta_em"] = _agora()
        if str(ultimo_texto or "").strip():
            dados["ultimo_texto"] = str(ultimo_texto).strip()[:700]
        _guardar_ws(dados, workspace)
    publicar_estado(workspace)
    return dados["voltas"]


def registar_progresso(houve_progresso, workspace=None):
    """Atualiza a guarda de estagnacao. Devolve (voltas_em_serie, aviso, pausar)."""
    with _trava:
        dados = estado_atual(workspace)
        serie = 0 if houve_progresso else int(dados.get("sem_progresso") or 0) + 1
        dados["sem_progresso"] = serie
        _guardar_ws(dados, workspace)
    return serie, (serie >= VOLTAS_ATE_AVISO), (serie >= VOLTAS_ATE_PAUSA)


def localizar_plano(nome):
    nome = str(nome or "").strip().strip('"')
    if not nome:
        return ""
    if os.path.isfile(nome):
        return nome
    candidatos = [nome, nome + ".md"]
    pastas = glob.glob(os.path.join(APP_ROOT, "gerados", "*", "planos"))
    for pasta in pastas:
        for candidato in candidatos:
            caminho = os.path.join(pasta, os.path.basename(candidato))
            if os.path.isfile(caminho):
                return caminho
    return ""


def _limites_de_saldo(dados=None):
    dados = dados if dados is not None else estado_atual()
    try:
        aviso = float(dados.get("aviso_saldo") or AVISO_SALDO_PADRAO)
    except (TypeError, ValueError):
        aviso = AVISO_SALDO_PADRAO
    try:
        piso = float(dados.get("piso_saldo") or PISO_SALDO_PADRAO)
    except (TypeError, ValueError):
        piso = PISO_SALDO_PADRAO
    return aviso, piso


def ler_saldo(recarregar=False):
    """Saldo da API em USD, com cache parametrizado: nunca prende o turno.

    Usa orcamento.saldo_api(esperar=False): quando o valor esta velho a leitura
    vai para segundo plano e esta chamada devolve o ultimo conhecido.
    """
    agora = _agora()
    if not recarregar and _SALDO_EM_MEMORIA["resultado"] is not None:
        if (agora - _SALDO_EM_MEMORIA["quando"]) < PERIODO_DO_SALDO:
            return _SALDO_EM_MEMORIA["resultado"]
    try:
        resultado = saldo_api(esperar=False)
    except Exception as erro:
        resultado = {"ok": False, "erro": str(erro)}
    _SALDO_EM_MEMORIA["resultado"] = resultado
    _SALDO_EM_MEMORIA["quando"] = agora
    return resultado


def avaliar_saldo(resultado=None, workspace=None):
    """'ok' | 'aviso' | 'piso' | 'desconhecido' conforme o credito lido."""
    resultado = resultado if resultado is not None else ler_saldo()
    if not resultado or not resultado.get("ok"):
        return "desconhecido", None
    saldo = float(resultado.get("saldo") or 0)
    aviso, piso = _limites_de_saldo(estado_atual(workspace))
    if saldo <= piso:
        return "piso", saldo
    if saldo <= aviso:
        return "aviso", saldo
    return "ok", saldo


def marcar_aviso_de_saldo(workspace=None):
    with _trava:
        dados = estado_atual(workspace)
        dados["aviso_saldo_em"] = _agora()
        _guardar_ws(dados, workspace)


def marcar_aviso_de_piso(workspace=None):
    with _trava:
        dados = estado_atual(workspace)
        dados["aviso_piso_em"] = _agora()
        _guardar_ws(dados, workspace)


def aviso_de_piso_ja_dado(workspace=None):
    return bool(estado_atual(workspace).get("aviso_piso_em"))


def texto_do_saldo(resultado=None):
    resultado = resultado if resultado is not None else ler_saldo()
    if not resultado or not resultado.get("ok"):
        return "nao medido agora"
    moeda = resultado.get("moeda") or "USD"
    return f"US$ {float(resultado.get('saldo') or 0):.2f} ({moeda})"


def resumo_curto(workspace=None):
    dados = estado_atual(workspace)
    if not dados.get("ativo"):
        return ""
    volta = int(dados.get("voltas") or 0) + 1
    desde = _hora_curta(dados.get("inicio")) if dados.get("inicio") else "--:--"
    texto = f"Modo persistente: volta {volta} . desde {desde}"
    if dados.get("concluido"):
        texto += " . concluido"
    elif dados.get("pausado"):
        texto += " . pausado"
    saldo = _SALDO_EM_MEMORIA.get("resultado")
    if saldo and saldo.get("ok"):
        texto += f" . saldo US$ {float(saldo.get('saldo') or 0):.2f}"
    return texto


def mensagem_de_continuacao(ultimo_texto="", workspace=None):
    dados = estado_atual(workspace)
    volta = int(dados.get("voltas") or 0) + 1
    inicio = float(dados.get("inicio") or _agora())
    decorrido = _duracao(_agora() - inicio)
    saldo_txt = texto_do_saldo()
    serie = int(dados.get("sem_progresso") or 0)
    partes = [
        f"[MODO PERSISTENTE - volta {volta} | missao iniciada em {_relogio(inicio)} | decorrido {decorrido}]",
        "Voce tentou fechar a rodada, mas a missao NAO terminou. Continue de onde parou, sem recomecar o que ja esta feito.",
        f"Objetivo: {dados.get('objetivo', '')}",
        f"Criterio de fim (so vale quando for verdade E estiver provado): {dados.get('criterio_fim', '')}",
        f"Plano: {dados.get('plano', '')} - releia o plano, siga a proxima tarefa e va marcando as caixas com tool_atualizar_plano.",
    ]
    if str(ultimo_texto or "").strip():
        recorte = str(ultimo_texto).strip()[:700]
        partes.append(f"Ultimo trecho que voce escreveu antes de tentar fechar: {recorte}")
    partes.extend([
        "Regras da volta:",
        "- Avance no que FALTA; nao repita etapas ja concluidas: confie no plano marcado e no disco, nao na lembranca.",
        "- PLANO: releia o plano na fonte antes de escolher o proximo passo e marque cada tarefa concluida com tool_atualizar_plano.",
        "- MEMORIA: o disco e a verdade. Antes de afirmar o estado de algo, leia o arquivo ou rode a medicao. Se perceber que esta a esquecer ou a inventar detalhes, pare, releia o plano/notas e grave um checkpoint (tool_gerenciar_memoria) com o que ficou feito, os numeros medidos e o proximo passo.",
        "- Prove cada passo com evidencia (rodou, mediu, olhou o resultado). A entrega e o resultado final, nunca a de teste.",
        "- ANTI-LOOP: duas tentativas falhas na MESMA estrategia = pare e troque de abordagem (tool_buscar_web em fonte oficial, outra ferramenta, outra parte do plano). Nunca repita a mesma chamada com os mesmos argumentos a esperar outro resultado.",
        "- A entrega final tem de ser fiel ao pedido e com a qualidade pedida; otimize o que for preciso.",
        f"- Saldo da API: {saldo_txt}.",
        "- So encerre de verdade quando o criterio de fim estiver cumprido: chame tool_modo_persistente(acao='concluir', prova='<o que foi entregue e como se verifica>').",
        "- Se faltar uma decisao que so o utilizador pode dar, chame tool_pedir_ao_utilizador; se ele nao responder, siga com o que der.",
    ])
    nivel_saldo, valor_saldo = avaliar_saldo()
    if nivel_saldo == "aviso" and valor_saldo is not None:
        partes.append(
            f"[SALDO BAIXO: restam US$ {valor_saldo:.2f} na API. Evita desperdicio, consolida o que der e entrega "
            "o mais solido possivel antes que o credito acabe.]"
        )
    if serie >= VOLTAS_ATE_AVISO:
        partes.append(
            f"[ALERTA DE ESTAGNACAO: {serie} voltas seguidas sem alteracao no projeto. "
            "Mude de abordagem de verdade: outra ferramenta, outra fonte, outra parte do plano ou peca o que falta ao utilizador.]"
        )
    return "\n".join(partes)


def bloco_para_prompt(workspace=None):
    """Bloco que entra no system prompt quando ha missao persistente ativa."""
    if not ativo(workspace):
        return ""
    dados = estado_atual(workspace)
    return (
        "=== MODO PERSISTENTE ATIVO ===\n"
        f"Objetivo: {dados.get('objetivo', '')}\n"
        f"Criterio de fim: {dados.get('criterio_fim', '')}\n"
        f"Plano: {dados.get('plano', '')}\n"
        f"Volta atual: {int(dados.get('voltas') or 0) + 1} | decorrido: {_duracao(_agora() - float(dados.get('inicio') or _agora()))}\n"
        "Modo persistente: o tempo e o gasto nao sao a tua preocupacao enquanto houver saldo - foco na entrega final "
        "fiel ao pedido. Voce so termina de verdade quando o criterio de fim estiver cumprido e provado; para encerrar "
        "chame tool_modo_persistente(acao='concluir', prova='...'). Se tentar fechar sem isso, o sistema devolve-te "
        "uma mensagem de continuacao no mesmo turno. Quando faltar uma decisao que so o utilizador pode dar, pergunte "
        "com tool_pedir_ao_utilizador e siga com o que nao dependa dela.\n"
        "Disciplina da missao longa:\n"
        "- PLANO: releia o plano na fonte (.md) antes de escolher o proximo passo e marque cada tarefa concluida com "
        "tool_atualizar_plano; etapa nova entra no plano. O plano e a memoria de fora: nao decidas de cabeca o que "
        "ja foi feito.\n"
        "- MEMORIA: o disco e a verdade, nao a lembranca. Antes de afirmar o estado de algo, leia o arquivo ou rode a "
        "medicao. De volta em volta grave um checkpoint curto em nota (tool_gerenciar_memoria): o que ficou feito, os "
        "numeros/decisoes medidos e o proximo passo - reinicio ou compactacao de contexto nao podem apagar o essencial. "
        "Se perceber que esta a repetir leituras ou a inventar detalhes, pare, releia a fonte e as notas.\n"
        "- ANTI-LOOP: duas tentativas falhas na MESMA estrategia = pare e troque de abordagem (tool_buscar_web em fonte "
        "oficial, outra ferramenta, outra parte do plano). Nunca repita a mesma chamada com os mesmos argumentos a "
        "esperar outro resultado, nem gaste voltas a rodar o mesmo teste que ja falhou.\n"
        "- QUALIDADE: a entrega e o resultado final, nunca a de teste; prove com evidencia (rodou, mediu, olhou). "
        "Otimize e evite desperdicio: cada volta tem de deixar o projeto mais perto do criterio de fim.\n"
        "- SEM PENDENCIAS PARA A PROXIMA ETAPA: enquanto o modo persistente estiver ativo NAO se entrega com "
        "'limites', 'proxima etapa', 'ficou para depois' nem lista de trabalho que cabia nesta rodada. O que o "
        "utilizador pediu e o criterio de fim tem de sair feito e provado NESTA missao; se algo e mesmo impossivel "
        "sem uma decisao dele ou sem algo externo, diz-se em uma linha o que e e porque, e faz-se todo o resto.\n"
    )


def bloco_armado(workspace=None):
    """Aviso quando o interruptor esta LIGADO mas ainda nao existe missao neste workspace."""
    if ativo(workspace):
        return ""
    return (
        "=== MODO PERSISTENTE LIGADO (ainda sem missao) ===\n"
        "O utilizador ligou o Modo Persistente neste workspace e ainda nao ha missao iniciada. "
        "O pedido que ele mandar agora E a missao: antes de executar, crie o plano com tool_iniciar_plano "
        "(etapas, tarefas e como se prova) e chame tool_modo_persistente(acao='iniciar', objetivo=..., "
        "criterio_fim=..., plano='<ficheiro>.md'). A partir dai trabalhe ate cumprir o criterio de fim e "
        "conclua com tool_modo_persistente(acao='concluir', prova=...). Se o pedido for so uma conversa ou "
        "uma pergunta sem tarefa a executar, responda normal e nao inicie missao.\n"
    )

