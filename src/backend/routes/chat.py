import json
import os
import subprocess
import time
import threading
import queue
import uuid

from flask import Blueprint, request, jsonify, Response

from src.backend.state import (estado, emit_event, caminho_estado_projeto, registrar_subscriber,
                               remover_subscriber, limpar_eventos, registar_projeto_aberto,
                               ligar_workspace, desligar_workspace, chave_do_workspace,
                               listar_workspaces, fechar_workspace, nomear_workspace,
                               guardar_workspaces_abertas, ler_workspaces_guardados,
                               turnos_em_curso, CHAVE_DO_PRINCIPAL)
from src.backend.services.process_manager import pty_lock, pty_kill_locked
from src.backend.tools.process import parar_processo_reg
from src.backend.services.session import criar_sessao_vazia, migrar_session_logs_antigos
from src.backend.services.historico_chat import (carregar as carregar_conversa_da_area,
                                                 apagar as apagar_conversa_da_area,
                                                 conversa_foi_limpa)
from src.backend.services.session_index import preaquecer_indices_de_sessao
from src.backend.ai.context import apagar_resumos_do_disco, medir_contexto, truncar_mensagem_historico
from src.backend.services.envio_automatico import agendar_envio
from src.backend.services.file_watcher import iniciar_watcher, parar_watcher
from src.backend.services.settings import atualizar_settings, load_settings
from src.backend.tools.pedidos import listar_pedidos, fechar_pedido

chat_bp = Blueprint("chat", __name__)
@chat_bp.route('/api/stream')
def stream():
    def event_stream():
        fila = registrar_subscriber()
        try:
            medir_contexto()
            for em_curso in turnos_em_curso():
                if em_curso.get("turn_id"):
                    yield "data: " + json.dumps({
                        "type": "turno_em_curso",
                        "turn_id": em_curso["turn_id"],
                        "workspace": em_curso["chave"],
                    }) + "\n\n"
            while True:
                try:
                    yield fila.get(timeout=1)
                except queue.Empty:
                    yield ":\n\n"
        except (GeneratorExit, ConnectionError, BrokenPipeError, OSError):
            return
        finally:
            remover_subscriber(fila)
    return Response(event_stream(), mimetype="text/event-stream")

@chat_bp.route('/api/set_folder', methods=['POST'])
def set_folder():
    from google.genai import types
    from src.backend.services.git_projeto import preparar_ao_abrir
    from src.backend.services.aquecimento import aquecer_contexto_do_turno
    from src.backend.tools.projeto_info import preaquecer_info_projeto
    data = request.json
    pasta = data.get("folder")
    if pasta:
        pasta_anterior = estado.get("pasta_raiz", "")
        if chave_do_workspace() == CHAVE_DO_PRINCIPAL:
            try:
                atualizar_settings({"projeto": {"ultima_pasta": pasta, "pasta_anexada": True}})
            except OSError as erro:
                # Gravar a ultima pasta e' utilidade, nao requisito para abrir o
                # projeto: um settings.json preso por outro leitor (Windows) ja
                # nao pode impedir o utilizador de abrir a pasta que escolheu.
                print(f"[projeto] ultima pasta nao gravada em settings: {erro}")
        registar_projeto_aberto(pasta)
        if pasta == pasta_anterior:
            preaquecer_info_projeto(pasta)
            return jsonify({"folder": pasta, "status": "ready"})
        estado["pasta_raiz"] = pasta
        nomear_workspace(chave_do_workspace(), os.path.basename(os.path.normpath(pasta)))
        for linha in preparar_ao_abrir(pasta):
            print(f"[projeto] {linha}")
        agendar_envio()
        migrar_session_logs_antigos()
        _limpar_estado_do_projeto()
        iniciar_watcher()
        with pty_lock:
            pty_kill_locked()
        parados, arvore_morta, sobreviventes = _encerrar_processos_da_pasta()
        estado["session_id_atual"] = str(int(time.time() * 1000))
        criar_sessao_vazia(pasta, estado["session_id_atual"])
        
        estado["historico_chat"] = carregar_conversa_da_area(chave_do_workspace(), pasta)
        pasta_chats = caminho_estado_projeto("chats")
        if (not estado["historico_chat"] and not conversa_foi_limpa(chave_do_workspace())
                and os.path.exists(pasta_chats)):
            arquivos_chat = [f for f in os.listdir(pasta_chats) if f.startswith("sessao_") and f.endswith(".txt")]
            if arquivos_chat:
                arquivos_chat.sort()
                arquivos_recentes = arquivos_chat[-5:]
                for arq in arquivos_recentes:
                    arquivo_path = os.path.join(pasta_chats, arq)
                    try:
                        with open(arquivo_path, "r", encoding="utf-8") as f:
                            conteudo = f.read()
                            partes = conteudo.split("Humano: ")
                            for parte in partes:
                                if not parte.strip(): continue
                                if "\nIA: " in parte:
                                    msg_humano, msg_ia = parte.split("\nIA: ", 1)
                                    msg_humano = truncar_mensagem_historico(msg_humano.strip())
                                    msg_ia = truncar_mensagem_historico(msg_ia.strip())
                                    estado["historico_chat"].append(types.Content(role="user", parts=[types.Part.from_text(text=msg_humano)]))
                                    estado["historico_chat"].append(types.Content(role="model", parts=[types.Part.from_text(text=msg_ia)]))
                    except Exception as e:
                        print(f"Erro ao carregar histórico {arq}: {e}")

        if chave_do_workspace() == CHAVE_DO_PRINCIPAL:
            limpar_eventos()
        preaquecer_info_projeto(pasta)
        preaquecer_indices_de_sessao()
        aquecer_contexto_do_turno()
        return jsonify({"folder": pasta, "status": "ready", "processos_parados": parados,
                        "arvore_morta": arvore_morta, "sobreviventes": sobreviventes})
    return jsonify({"error": "Nenhuma pasta fornecida"}), 400

def _encerrar_processos_da_pasta():
    parados = 0
    arvore_morta = 0
    sobreviventes = []
    for pid, reg in list(estado.get("processos", {}).items()):
        try:
            resultado = parar_processo_reg(pid, reg)
        except Exception:
            continue
        alvos = [item for item in resultado.get("alvos", []) if item.get("existe")]
        if alvos:
            parados += 1
            arvore_morta += len(alvos)
        sobreviventes.extend(resultado.get("sobraram", []))
    estado["processos"] = {}
    return parados, arvore_morta, sobreviventes

def _limpar_estado_do_projeto():
    estado["cwd_terminal"] = ""
    estado["projeto_material"] = ""
    estado["projeto_planejado"] = False
    estado["historico_chat"] = []
    estado["file_history"] = {}
    estado["arquivos_tocados"] = set()
    estado["edicoes_rodada"] = []
    estado["memorias_injetadas"] = {}
    estado["compactacoes_contexto"] = 0
    estado["consumo_da_rodada"] = 0
    estado["chamadas_da_rodada"] = 0
    estado["resumos_do_historico"] = {}

@chat_bp.route('/api/desanexar_pasta', methods=['POST'])
def desanexar_pasta():
    if chave_do_workspace() == CHAVE_DO_PRINCIPAL:
        try:
            atualizar_settings({"projeto": {"pasta_anexada": False}})
        except OSError as erro:
            print(f"[projeto] estado de anexo nao gravado em settings: {erro}")
    if not estado.get("pasta_raiz"):
        return jsonify({"folder": "", "status": "sem_pasta"})
    estado["pasta_raiz"] = ""
    parar_watcher()
    parados, arvore_morta, sobreviventes = _encerrar_processos_da_pasta()
    with pty_lock:
        pty_kill_locked()
    _limpar_estado_do_projeto()
    estado["session_id_atual"] = ""
    if chave_do_workspace() == CHAVE_DO_PRINCIPAL:
        limpar_eventos()
    return jsonify({"folder": "", "status": "desanexado", "processos_parados": parados,
                    "arvore_morta": arvore_morta, "sobreviventes": sobreviventes})

def correr_loop(mensagem, modo, imagens_b64, use_deepseek, turn_id, ai_model="gemini", chave_ws=CHAVE_DO_PRINCIPAL, multi_agentes=False, persistente=False):
    """Corre o loop do turno com a marca de ocupacao, limpa em QUALQUER saida.

    O loop tem varios returns antecipados (cancelamento) e pode estourar excecao:
    marcar o fim dentro dele exigiria tocar em todos esses caminhos. Envolver a
    chamada aqui garante que a marca cai sempre, sem mexer no motor da IA.
    """
    from src.backend.ai.loop import loop_raciocinio_ia
    from src.backend.services import cena

    ligar_workspace(chave_ws)
    estado["turno_ocupado"] = True
    estado["turno_turn_id"] = str(turn_id or "")
    estado["turno_inicio"] = time.time()
    estado["turno_sinal"] = time.time()
    inicio = time.time()
    try:
        emit_event("status", message="A chamar o modelo...", workspace=chave_ws)
        loop_raciocinio_ia(mensagem, modo, imagens_b64, use_deepseek, turn_id, ai_model, multi_agentes, persistente)
    except Exception as erro:
        falha = f"A rodada nao chegou ao fim: {erro}"
        try:
            emit_event("status", message=falha, workspace=chave_ws)
        except Exception:
            pass
        try:
            from src.backend.ai.loop import gravar_rodada_de_fundo
            gravar_rodada_de_fundo(mensagem, falha, [], [], inicio)
        except Exception:
            pass
    finally:
        try:
            estado["turno_ocupado"] = False
            estado["turno_turn_id"] = ""
            estado["turno_inicio"] = 0.0
            estado["turno_sinal"] = 0.0
        finally:
            try:
                cena.dispersar()
            except Exception:
                pass
            desligar_workspace()


JANELA_DE_DEDUPLICACAO = 20.0
MAXIMO_NA_FILA = 30
MAXIMO_NO_TEXTO = 2000
# O front generoso: quando a espera de 15 s rebenta, o pedido PODE ter chegado (o
# abort so mata a espera do lado do browser). Por isso o front reenvia com o MESMO
# `cliente_id`; guardar o id e o que deixa a segunda tentativa CONFIRMAR a entrega em
# vez de enfiar o mesmo pedido duas vezes na fila do agente.
VALIDADE_DO_ID_DO_ENVIO = 120.0
MAXIMO_DE_ENVIOS_CONHECIDOS = 200


def _registos_de_envio():
    """O mapa cliente_id -> item da fila, criado a pedido (nao existe em _estado_novo)."""
    registos = estado.get("instrucoes_por_envio")
    if not isinstance(registos, dict):
        registos = {}
        estado["instrucoes_por_envio"] = registos
    return registos


def _enfileirar_instrucao(texto, imagens, cliente_id=""):
    """Ponho a instrucao na fila sem duplicar o que ja la esta.

    Medido a 2026-12-08: um Enter que "nao respondeu" (o front achava o turno livre e
    mandava por /api/chat) era enfileirado a cada toque; o agente recebeu doze copias
    iguais de uma vez. O mesmo texto dentro de 20 segundos e a mesma instrucao.
    Devolve (item, criado): criado=False quando ja estava la.

    `cliente_id` e a marca do ENVIO (nao do texto): o front reenvia com o mesmo id
    depois de abortar a espera, e e assim que ele fica a saber se a primeira
    tentativa entrou. Sem isto, um abort de 15 s era lido como falha e o mesmo
    pedido entrava duas vezes - e o front dizia ao utilizador que nao tinha ido.
    """
    limpo = (texto or "").strip()[:MAXIMO_NO_TEXTO]
    quantas = len(imagens or [])
    registos = _registos_de_envio()
    agora = time.time()
    if cliente_id:
        anterior = registos.get(cliente_id)
        if (isinstance(anterior, dict)
                and agora - float(anterior.get("ts") or 0) <= VALIDADE_DO_ID_DO_ENVIO):
            return anterior["item"], False
    fila = estado.get("instrucoes_ao_vivo")
    if not isinstance(fila, list):
        fila = []
        estado["instrucoes_ao_vivo"] = fila
    recentes = estado.get("instrucoes_recentes")
    if not isinstance(recentes, list):
        recentes = []
        estado["instrucoes_recentes"] = recentes
    # O corte acontece ANTES da comparacao: o item e guardado cortado, por isso um
    # texto com mais de 2000 caracteres ficava com o original na comparacao e o
    # cortado na fila - a repeticao seguinte parecia outra instrucao e entrava.
    # (limpo/quantas/agora sao calculados uma vez, no topo da funcao.)

    def _mesma_instrucao(item):
        return ((item.get("texto") or "").strip() == limpo
                and len(item.get("imagens") or []) == quantas)

    for item in fila:
        if not isinstance(item, dict):
            continue
        if agora - float(item.get("ts") or 0) > JANELA_DE_DEDUPLICACAO:
            continue
        if _mesma_instrucao(item):
            return item, False

    # A fila esvazia no instante em que o agente a le (_drenar_instrucoes_ao_vivo),
    # por isso comparar so contra a fila deixava passar o pior caso: o segundo Enter
    # chegava 0,2 s depois da leitura, entrava como instrucao nova e o agente obedecia
    # duas vezes ao mesmo pedido. A memoria curta cobre essa janela.
    for item in list(recentes):
        if not isinstance(item, dict) or agora - float(item.get("ts") or 0) > JANELA_DE_DEDUPLICACAO:
            recentes.remove(item)
            continue
        if _mesma_instrucao(item):
            return item, False

    item = {"id": uuid.uuid4().hex[:8], "cliente_id": cliente_id, "texto": limpo,
            "hora": time.strftime("%H:%M:%S"), "ts": agora, "imagens": imagens or []}
    fila.append(item)
    recentes.append(item)
    if cliente_id:
        registos[cliente_id] = {"item": item, "ts": agora}
        if len(registos) > MAXIMO_DE_ENVIOS_CONHECIDOS:
            for chave in [k for k, v in registos.items()
                          if not isinstance(v, dict)
                          or agora - float(v.get("ts") or 0) > VALIDADE_DO_ID_DO_ENVIO]:
                registos.pop(chave, None)
        if len(registos) > MAXIMO_DE_ENVIOS_CONHECIDOS:
            for chave in list(registos)[:len(registos) - MAXIMO_DE_ENVIOS_CONHECIDOS]:
                registos.pop(chave, None)
    # Teto na fila: sem isto, uma fila que ninguem le (rodada morta) crescia sem fim.
    if len(fila) > MAXIMO_NA_FILA:
        del fila[:len(fila) - MAXIMO_NA_FILA]
    if len(recentes) > 60:
        del recentes[:len(recentes) - 60]
    return item, True


@chat_bp.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    mensagem = data.get("message", "")
    modo = data.get("mode", "auto")
    use_deepseek = data.get("use_deepseek", False)
    ai_model = data.get("ai_model", "gemini")
    imagens_b64 = data.get("images", [])
    multi_agentes = bool(data.get("multi_agentes", False))
    persistente = bool(data.get("persistente", False))
    turn_id = data.get("turn_id") or str(int(time.time() * 1000))
    if not estado.get("pasta_raiz"):
        emit_event("status", message="Sem pasta de projeto: o Axio vai perguntar onde criar.")

    if estado.get("etiquetando"):
        return jsonify({"error": "Aguarde a conclusao da etiquetagem do projeto."}), 409

    if estado.get("turno_ocupado"):
        fila = estado.get("instrucoes_ao_vivo")
        if not isinstance(fila, list):
            fila = []
            estado["instrucoes_ao_vivo"] = fila
        guardadas = []
        for img in (imagens_b64 or [])[:4]:
            if not isinstance(img, dict):
                continue
            b64 = (img.get("base64") or "").strip()
            if not b64 and img.get("dataUrl"):
                b64 = str(img["dataUrl"]).split(",", 1)[-1]
            if b64:
                guardadas.append({"base64": b64, "mime": img.get("mime") or "image/png",
                                  "nome": img.get("name") or img.get("nome") or ""})
        item, criado = _enfileirar_instrucao(mensagem, guardadas)
        return jsonify({"status": "guardada", "ao_vivo": True, "duplicada": not criado,
                        "id": item["id"], "pendentes": len(fila)})

    s = load_settings()
    if use_deepseek:
        if not (s.get("deepseek") or {}).get("api_key", "").strip():
            return jsonify({"error": "Defina a chave do modelo nas Configurações."}), 400
    else:
        gemini = s.get("gemini") or {}
        tem_studio = bool((gemini.get("studio_api_key") or "").strip())
        tem_vertex = gemini.get("mode") == "vertex" and bool(gemini.get("vertex_json"))
        if not tem_studio and not tem_vertex:
            return jsonify({"error": "Defina a chave do modelo nas Configurações."}), 400

    estado["ultimo_modelo"] = {"use_deepseek": bool(use_deepseek), "ai_model": ai_model}
    chave_ws = chave_do_workspace()
    threading.Thread(target=correr_loop,
                     args=(mensagem, modo, imagens_b64, use_deepseek, turn_id, ai_model, chave_ws, multi_agentes, persistente),
                     daemon=True).start()
    return jsonify({"status": "processing", "turn_id": turn_id})

@chat_bp.route('/api/cancel', methods=['POST'])
def cancel():
    estado["cancel_requested"] = True
    return jsonify({"status": "cancelled"})


@chat_bp.route('/api/instrucao', methods=['POST'])
def instrucao_ao_vivo():
    """Guarda o que o utilizador escreve ENQUANTO a rodada corre.

    O agente le esta fila entre duas chamadas ao modelo, na mesma rodada: e o
    canal para o corrigir a meio do trabalho sem ter de esperar que ele acabe.

    CONTRATO DE TEMPO desta rota: responde em milissegundos e nao tem NADA que
    possa bloquear - sem disco, sem rede, sem emit_event, sem esperar pelo agente
    e sem lock partilhado com o turno. So escreve em memoria (a fila e o registo
    do id do envio) e devolve. Medido a 2026-12-08 com um turno a correr no
    workspace principal ("ocupado": true): 5 a 12 ms por pedido. Qualquer coisa
    pesada que entre aqui (gravar historico, avisar o front por socket, decodificar
    imagem, esperar pelo modelo) passa a ser a causa de o front abortar aos 15 s e
    de a instrucao ser mandada duas vezes.
    """
    data = request.get_json(silent=True) or {}
    texto = (data.get("texto") or "").strip()
    cliente_id = str(data.get("cliente_id") or "")[:64]
    guardadas = []
    for img in (data.get("imagens") or data.get("images") or [])[:4]:
        if not isinstance(img, dict):
            continue
        # Sem .strip() no base64: o print de um ecra sao megabytes e copiar a
        # cadeia toda (quatro vezes) so para tirar espacos e trabalho pago no
        # tempo de resposta. O front ja manda o base64 sem margem.
        b64 = img.get("base64")
        if not isinstance(b64, str) or not b64:
            continue
        guardadas.append({
            "base64": b64,
            "mime": img.get("mime") or "image/png",
            "nome": img.get("name") or "",
        })
    if not texto and not guardadas:
        return jsonify({"error": "Escreva a instrucao (ou anexe uma imagem) antes de enviar."}), 400
    item, criado = _enfileirar_instrucao(texto, guardadas, cliente_id)
    return jsonify({"status": "guardada", "id": item["id"], "duplicada": not criado,
                    "pendentes": len(estado.get("instrucoes_ao_vivo") or []),
                    "imagens": len(guardadas),
                    "fora_de_turno": not estado.get("turno_ocupado")})


@chat_bp.route('/api/pedido', methods=['GET'])
def pedidos_ao_vivo():
    return jsonify({"pedidos": listar_pedidos()})


@chat_bp.route('/api/pedido', methods=['POST'])
def criar_pedido_ao_vivo():
    data = request.get_json(silent=True) or {}
    from src.backend.tools.pedidos import criar_pedido
    pedido = criar_pedido(data.get("texto") or "", data.get("segundos") or 30, data.get("tipo") or "acao")
    if not pedido:
        return jsonify({"error": "Pedido vazio."}), 400
    return jsonify({"status": "criado", "pedido": pedido})


@chat_bp.route('/api/pedido/ok', methods=['POST'])
def atender_pedido_ao_vivo():
    data = request.get_json(silent=True) or {}
    resposta = (data.get("resposta") or "").strip()
    pedido = fechar_pedido((data.get("id") or "").strip(), resposta)
    if not pedido:
        return jsonify({"error": "Pedido nao encontrado."}), 404
    _enfileirar_instrucao(f"[utilizador atendeu o pedido] {pedido.get('texto', '')}"
                          + (f"\nResposta dele: {resposta}" if resposta else ""), [])
    return jsonify({"status": "atendido", "id": pedido["id"], "resposta": resposta})


@chat_bp.route('/api/clear_context', methods=['POST'])
def clear_context():
    estado["historico_chat"] = []
    apagar_conversa_da_area(chave_do_workspace())
    estado["memorias_injetadas"] = {}
    estado["compactacoes_contexto"] = 0
    estado["consumo_da_rodada"] = 0
    estado["chamadas_da_rodada"] = 0
    estado["resumos_do_historico"] = {}
    apagar_resumos_do_disco()
    medir_contexto()
    return jsonify({"status": "ok"})


@chat_bp.route('/api/workspaces', methods=['GET'])
def workspaces():
    return jsonify({"workspaces": listar_workspaces(), "guardado": ler_workspaces_guardados()})


@chat_bp.route('/api/workspaces/guardar', methods=['POST'])
def gravar_workspaces():
    data = request.get_json(silent=True) or {}
    areas = data.get("areas") or []
    guardado = guardar_workspaces_abertas(areas, data.get("ativa") or "")
    return jsonify({"status": "ok" if guardado else "ignorado", "areas": len(areas)})


@chat_bp.route('/api/workspaces/renomear', methods=['POST'])
def renomear_workspace():
    data = request.json or {}
    chave = data.get("chave") or chave_do_workspace()
    nomear_workspace(chave, data.get("nome") or "")
    return jsonify({"status": "ok"})


@chat_bp.route('/api/workspaces/fechar', methods=['POST'])
def encerrar_workspace():
    data = request.json or {}
    chave = data.get("chave") or ""
    if not fechar_workspace(chave):
        return jsonify({"error": "O workspace principal nao pode ser fechado."}), 400
    return jsonify({"status": "ok"})


@chat_bp.route('/api/abrir_caminho', methods=['POST'])
def abrir_caminho_no_sistema():
    data = request.get_json(silent=True) or {}
    caminho = (data.get("caminho") or "").strip().strip('"')
    if not caminho:
        return jsonify({"error": "caminho vazio"}), 400
    alvo = caminho if os.path.isabs(caminho) else os.path.abspath(caminho)
    if not os.path.exists(alvo):
        return jsonify({"error": "nao encontrado: " + alvo}), 404
    try:
        if data.get("selecionar") and os.path.isfile(alvo):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(alvo)])
        else:
            os.startfile(alvo)
    except OSError as erro:
        return jsonify({"error": str(erro)}), 500
    return jsonify({"ok": True, "caminho": alvo})
