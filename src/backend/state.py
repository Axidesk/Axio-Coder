import json
import os
import queue
import threading
import time

from src.backend.config import APP_ROOT

ARRANQUE = time.time()

CHAVE_DO_PRINCIPAL = "principal"

TURNO_PARADO_SEGUNDOS = 30 * 60


def _estado_novo():
    """Um estado de trabalho em branco - a copia de partida de cada workspace."""
    return {
        "pasta_raiz": "",
        "projeto_material": "",
        "stats": {"rpd": 0},
        "uso_minuto": [],
        "historico_chat": [],
        "file_history": {},
        "arquivos_tocados": set(),
        "edicoes_rodada": [],
        "memorias_injetadas": {},
        "session_id_atual": "",
        "bloquear_edicao": False,
        "processos": {},
        "compactacoes_contexto": 0,
        "consumo_da_rodada": 0,
        "chamadas_da_rodada": 0,
        "resumos_do_historico": {},
        "cwd_terminal": "",
        "terminal_shell": "",
        "projeto_planejado": False,
        "urls_navegadas_turno": set(),
        "vetor_ocupado": {},
        "turno_ocupado": False,
        "turno_turn_id": "",
        "turno_inicio": 0.0,
        "turno_sinal": 0.0,
        "etiquetando": False,
        "etiquetando_progresso": "",
        "traducao": {"estado": "livre", "texto": "", "erro": ""},
        "instrucoes_ao_vivo": [],
        "pedidos_ao_vivo": [],
        "pedidos_respondidos": {},
    }


class Workspace:
    """Uma area de trabalho: a pasta do projeto e a conversa DELA.

    Duas areas abertas ao mesmo tempo nao se veem: o que muda de uma para outra
    e a pasta, o historico do chat, a sessao, os processos e o cwd do terminal.
    """

    def __init__(self, chave, nome=""):
        self.chave = chave
        self.nome = nome
        self.dados = _estado_novo()

    def retrato(self):
        return {
            "chave": self.chave,
            "nome": self.nome or os.path.basename(os.path.normpath(self.dados.get("pasta_raiz") or "")) or "",
            "pasta": self.dados.get("pasta_raiz") or "",
            "ocupado": self.turno_esta_ocupado(),
        }

    def turno_esta_ocupado(self):
        """O turno esta ocupado E deu sinal de vida recentemente.

        Uma rodada que encrava (chamada de API sem resposta) nunca chega ao
        finally, e a marca ficava ligada para sempre: a area aparecia ocupada
        sem nada a correr e nenhum turno novo podia arrancar la.
        """
        if not self.dados.get("turno_ocupado"):
            return False
        sinal = self.dados.get("turno_sinal") or self.dados.get("turno_inicio") or 0.0
        if sinal and (time.time() - sinal) > TURNO_PARADO_SEGUNDOS:
            self.dados["turno_ocupado"] = False
            self.dados["turno_inicio"] = 0.0
            self.dados["turno_sinal"] = 0.0
            return False
        return True


_workspaces = {}
_workspaces_lock = threading.Lock()
_ws_local = threading.local()


def _criar_workspace(chave, nome=""):
    ws = Workspace(chave, nome)
    with _workspaces_lock:
        _workspaces[chave] = ws
    return ws


_criar_workspace(CHAVE_DO_PRINCIPAL)


def ligar_area_da_thread(chave):
    """Prende esta thread a uma area SEM mexer na area do turno em curso.

    Existe separado de ligar_workspace() porque as threads de fundo (o vigia
    das ferramentas, os leitores de saida) precisam de saber a que area
    pertencem, mas nao sao um turno: se escrevessem na area do turno, um evento
    do coder emitido a seguir ia parar ao chat do vendas (e vice-versa).
    """
    chave = chave or CHAVE_DO_PRINCIPAL
    with _workspaces_lock:
        ws = _workspaces.get(chave)
    if ws is None:
        ws = _criar_workspace(chave)
    _ws_local.workspace = ws
    return ws


def ligar_workspace(chave):
    """Prende esta thread a um workspace - tudo o que ela ler/escrever e dele.

    Um turno corre na propria thread e chama isto ao comecar. Sem isto, dois
    pedidos simultaneos de projetos diferentes escreviam no mesmo estado (a
    pasta, o historico e a sessao de um atropelavam os do outro).
    """
    return ligar_area_da_thread(chave)


def desligar_workspace():
    _ws_local.workspace = None


def workspace_atual():
    """O workspace preso a esta thread, ou o principal quando nao ha nenhum."""
    ws = getattr(_ws_local, "workspace", None)
    if ws is not None:
        return ws
    with _workspaces_lock:
        return _workspaces.get(CHAVE_DO_PRINCIPAL)


def chave_do_workspace():
    return workspace_atual().chave


def chave_ligada():
    """A area presa a ESTA thread, ou "" quando nao ha nenhuma.

    Diferente de chave_do_workspace(), nao cai no principal: quem precisa de
    saber se a thread tem dono (o vigia das ferramentas, as threads de fundo)
    nao pode receber o principal por engano - era assim que o status de uma
    area pintava o chat de outra.
    """
    ws = getattr(_ws_local, "workspace", None)
    return ws.chave if ws is not None else ""


def nomear_workspace(chave, nome):
    with _workspaces_lock:
        ws = _workspaces.get(chave)
    if ws is not None:
        ws.nome = nome or ""
    return ws


def listar_workspaces():
    with _workspaces_lock:
        return [ws.retrato() for ws in _workspaces.values()]


def turnos_em_curso():
    """Areas com rodada a correr agora: chave, turn_id e inicio (para o cliente que reconecta)."""
    agora = []
    with _workspaces_lock:
        lista = list(_workspaces.values())
    for ws in lista:
        if not ws.turno_esta_ocupado():
            continue
        agora.append({
            "chave": ws.chave,
            "turn_id": ws.dados.get("turno_turn_id") or "",
            "inicio": ws.dados.get("turno_inicio") or 0.0,
        })
    return agora


def dados_de_todos_os_workspaces():
    """As copias do estado de todas as areas - para avisos que sao da maquina, nao de uma area."""
    with _workspaces_lock:
        return [ws.dados for ws in _workspaces.values()]


def fechar_workspace(chave):
    """Descarta um workspace. O principal fica sempre - e para onde tudo volta."""
    if not chave or chave == CHAVE_DO_PRINCIPAL:
        return False
    with _workspaces_lock:
        return _workspaces.pop(chave, None) is not None


def _ficheiro_dos_workspaces():
    return os.path.join(APP_ROOT, "data", "workspaces_abertas.json")


def guardar_workspaces_abertas(areas, ativa=""):
    """Grava em disco a lista das areas abertas (chave, nome, pasta).

    A janela guarda a mesma lista no localStorage dela, mas o Chromium ja a
    perdeu depois de um fecho a seco (2026-12-25: reabriu com uma area so).
    Esta copia fica no disco e e por onde a janela se reergue quando isso
    acontece.
    """
    limpas = []
    for area in areas or []:
        if not isinstance(area, dict):
            continue
        chave = str(area.get("chave") or "").strip()
        if not chave:
            continue
        limpas.append({
            "chave": chave[:48],
            "nome": str(area.get("nome") or "")[:120],
            "pasta": str(area.get("pasta") or ""),
        })
    if not limpas:
        return False
    try:
        tmp = _ficheiro_dos_workspaces() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"areas": limpas, "ativa": str(ativa or ""), "atualizado": time.time()},
                      fh, ensure_ascii=False, indent=1)
        os.replace(tmp, _ficheiro_dos_workspaces())
        return True
    except OSError:
        return False


def ler_workspaces_guardados():
    """As areas abertas da ultima sessao; sem o ficheiro, deduz das conversas."""
    try:
        with open(_ficheiro_dos_workspaces(), encoding="utf-8") as fh:
            dados = json.load(fh)
        if isinstance(dados, dict) and isinstance(dados.get("areas"), list):
            areas = [a for a in dados["areas"] if isinstance(a, dict) and a.get("chave")]
            if areas:
                return {"areas": areas, "ativa": dados.get("ativa") or CHAVE_DO_PRINCIPAL}
    except (OSError, ValueError):
        pass
    return _deduzir_workspaces_das_conversas()


def _deduzir_workspaces_das_conversas():
    """Reconstroi a lista pelas conversas gravadas em data/historico_chat."""
    pasta = os.path.join(APP_ROOT, "data", "historico_chat")
    try:
        nomes = os.listdir(pasta)
    except OSError:
        nomes = []
    achados = []
    for nome in nomes:
        if not nome.endswith(".json"):
            continue
        try:
            with open(os.path.join(pasta, nome), encoding="utf-8") as fh:
                conversa = json.load(fh)
        except (OSError, ValueError):
            continue
        chave = str(conversa.get("chave") or "").strip()
        senda = str(conversa.get("pasta") or "").strip()
        if not chave or not senda or not os.path.isdir(senda):
            continue
        achados.append((float(conversa.get("atualizado") or 0),
                        {"chave": chave, "nome": os.path.basename(os.path.normpath(senda)), "pasta": senda}))
    if not achados:
        return {"areas": [], "ativa": CHAVE_DO_PRINCIPAL}
    achados.sort(key=lambda par: -par[0])
    areas = [a for _, a in achados]
    areas.sort(key=lambda a: 0 if a["chave"] == CHAVE_DO_PRINCIPAL else 1)
    pasta_do_principal = ""
    for area in areas:
        if area["chave"] == CHAVE_DO_PRINCIPAL:
            pasta_do_principal = os.path.normcase(os.path.normpath(area["pasta"]))
            break
    vistas = set()
    limpas = []
    for area in areas:
        alvo = os.path.normcase(os.path.normpath(area["pasta"]))
        if area["chave"] != CHAVE_DO_PRINCIPAL and (alvo == pasta_do_principal or alvo in vistas):
            continue
        vistas.add(alvo)
        limpas.append(area)
    return {"areas": limpas, "ativa": CHAVE_DO_PRINCIPAL}


class _Estado:
    """O `estado` de sempre, agora resolvido para o workspace desta thread.

    A interface e a de um dicionario (leitura, escrita, get, setdefault, pop,
    update, items...) e por isso as centenas de chamadas espalhadas pelo
    backend nao mudam: quem decide de que projeto e o estado e a thread.
    """

    @staticmethod
    def _alvo():
        return workspace_atual().dados

    def __getitem__(self, chave):
        return self._alvo()[chave]

    def __setitem__(self, chave, valor):
        self._alvo()[chave] = valor

    def __delitem__(self, chave):
        del self._alvo()[chave]

    def __contains__(self, chave):
        return chave in self._alvo()

    def __len__(self):
        return len(self._alvo())

    def __iter__(self):
        return iter(self._alvo())

    def get(self, chave, padrao=None):
        return self._alvo().get(chave, padrao)

    def setdefault(self, chave, padrao=None):
        return self._alvo().setdefault(chave, padrao)

    def pop(self, chave, *args):
        return self._alvo().pop(chave, *args)

    def update(self, *args, **kwargs):
        return self._alvo().update(*args, **kwargs)

    def clear(self):
        return self._alvo().clear()

    def keys(self):
        return self._alvo().keys()

    def values(self):
        return self._alvo().values()

    def items(self):
        return self._alvo().items()


estado = _Estado()

MSG_SEM_PASTA = "ERRO: Nenhuma pasta de projeto selecionada."

MAX_UNDO = 100

memoria_lock = threading.Lock()

mineracao_em_andamento = threading.Event()

_turn_local = threading.local()

_event_subscribers = set()
_subscribers_lock = threading.Lock()

def registrar_subscriber():
    """Cria e registra a fila de eventos de uma conexao SSE."""
    fila = queue.Queue()
    with _subscribers_lock:
        _event_subscribers.add(fila)
    return fila

def remover_subscriber(fila):
    """Desregistra a fila de uma conexao SSE encerrada (evita consumidor zumbi)."""
    with _subscribers_lock:
        _event_subscribers.discard(fila)

def limpar_eventos():
    """Descarta os eventos pendentes de todas as conexoes conectadas."""
    with _subscribers_lock:
        filas = list(_event_subscribers)
    for fila in filas:
        while not fila.empty():
            try:
                fila.get_nowait()
            except queue.Empty:
                break

def set_turn_id(turn_id):
    _turn_local.turn_id = turn_id

def turn_id_atual():
    """O turno desta thread - o vigia das ferramentas corre noutra e precisa dele."""
    return getattr(_turn_local, "turn_id", None)

def silenciar_eventos_desta_thread(ativo=True):
    """Suspende os eventos emitidos por ESTA thread.

    A traducao das notas consulta o codigo com as ferramentas de leitura em
    segundo plano: os "executing"/"Pesquisando: ..." dessas chamadas nao podem
    chegar a barra de status, que pertence ao agente principal.
    """
    _turn_local.silencioso = bool(ativo)

def _marcar_sinal_do_turno():
    """Cada evento prova que o turno desta thread esta vivo.

    Sem isto, um turno que encrava numa chamada de API e um turno que trabalha
    ha duas horas parecem iguais: os dois deixam a marca de ocupado ligada.
    """
    ws = getattr(_ws_local, "workspace", None)
    if ws is not None and ws.dados.get("turno_ocupado"):
        ws.dados["turno_sinal"] = time.time()


def dono_do_processo(pid):
    """A area de trabalho a que um processo pertence, ou "" quando nao e de nenhuma.

    Os leitores de saida correm em threads proprias e nem sempre sabem de que area
    sao; o pid e a unica marca que atravessa todas elas. Sem isto a saida de um
    processo de uma area pintava o cartao da outra.
    """
    if not pid:
        return ""
    with _workspaces_lock:
        for ws in _workspaces.values():
            if pid in (ws.dados.get("processos") or {}):
                return ws.chave
    return ""

def emit_event(event_type, **kwargs):
    if getattr(_turn_local, "silencioso", False):
        return
    _marcar_sinal_do_turno()
    data = {"type": event_type}
    data.update(kwargs)
    turn_id = getattr(_turn_local, "turn_id", None)
    if "turn_id" in kwargs:
        data["turn_id"] = kwargs["turn_id"]
    elif turn_id is not None:
        data["turn_id"] = turn_id
    if "workspace" in kwargs:
        data["workspace"] = kwargs["workspace"] or ""
    else:
        dono = dono_do_processo(data.get("pid"))
        if dono:
            data["workspace"] = dono
        else:
            data["workspace"] = chave_ligada()
    msg = f"data: {json.dumps(data)}\n\n"
    with _subscribers_lock:
        filas = list(_event_subscribers)
    for fila in filas:
        fila.put(msg)

_pedido_de_reinicio = False
_lock_do_reinicio = threading.Lock()

def pedir_reinicio_da_interface():
    """Marca que a janela e o servidor devem reiniciar no FIM da rodada.

    O pedido nunca se executa a meio: quem reinicia e a janela, quando a rodada
    ja acabou e a resposta esta entregue - por isso o sinal vai agarrado ao
    evento 'done' e nao a uma accao imediata.
    """
    global _pedido_de_reinicio
    with _lock_do_reinicio:
        _pedido_de_reinicio = True

def consumir_pedido_de_reinicio():
    """Devolve se houve pedido e limpa-o - cada pedido vale por uma rodada so."""
    global _pedido_de_reinicio
    with _lock_do_reinicio:
        pedido = _pedido_de_reinicio
        _pedido_de_reinicio = False
    return pedido


def ha_pedido_de_reinicio():
    with _lock_do_reinicio:
        return _pedido_de_reinicio


_verificadores_de_trabalho = []
_vigia_do_reinicio = False


def registar_verificador_de_trabalho(fn):
    """Quem sabe de trabalho que o state nao ve (levas de subagentes) registra aqui."""
    if fn not in _verificadores_de_trabalho:
        _verificadores_de_trabalho.append(fn)


def trabalho_que_impede_reinicio(exceto=""):
    """O que ainda esta a trabalhar e faz o reinicio esperar (um texto por item).

    Reiniciar a meio matava a rodada ou os subagentes de OUTRA area de trabalho:
    por isso o pedido de reinicio so se executa quando nada esta ativo.
    """
    impede = []
    with _workspaces_lock:
        areas = list(_workspaces.values())
    for ws in areas:
        if exceto and ws.chave == exceto:
            continue
        if ws.turno_esta_ocupado():
            impede.append(f"{ws.nome or ws.chave}: rodada em curso")
    for verificar in list(_verificadores_de_trabalho):
        try:
            for item in (verificar(exceto) or []):
                if item and item not in impede:
                    impede.append(item)
        except Exception:
            pass
    return impede


def reinicio_pendente_para_fechar_rodada(chave=""):
    """Consome o pedido de reinicio e diz se a interface pode reiniciar JA.

    Com outra area (ou subagentes) a trabalhar, o pedido fica pendente e um fio
    vigia solta o reinicio quando tudo acabar - a interface nunca fecha por
    cima de trabalho em curso.
    """
    if not consumir_pedido_de_reinicio():
        return False
    if not trabalho_que_impede_reinicio(chave):
        return True
    pedir_reinicio_da_interface()
    agendar_reinicio_quando_livre()
    return False


def agendar_reinicio_quando_livre():
    global _vigia_do_reinicio
    with _lock_do_reinicio:
        if _vigia_do_reinicio:
            return
        _vigia_do_reinicio = True
    threading.Thread(target=_vigiar_reinicio_adiado, name="reinicio-adiado", daemon=True).start()


def _vigiar_reinicio_adiado():
    global _vigia_do_reinicio
    try:
        while True:
            time.sleep(1.0)
            if not ha_pedido_de_reinicio():
                return
            if trabalho_que_impede_reinicio(""):
                continue
            consumir_pedido_de_reinicio()
            emit_event("reinicio_da_interface", motivo="trabalho terminou")
            return
    finally:
        with _lock_do_reinicio:
            _vigia_do_reinicio = False

_avisos_de_mudanca = []

def registar_aviso_de_mudanca(fn):
    """Registra quem quer ser avisado quando o projeto muda ficheiros.

    Existe para nao criar ciclo de imports: quem precisa de reagir (ex: o indice
    de basenames da memoria, que fica em memory/manutencao.py e ja importa state)
    registra aqui a sua funcao em vez de a state a importar.
    """
    if fn not in _avisos_de_mudanca:
        _avisos_de_mudanca.append(fn)

def notificar_mudanca_arquivos():
    emit_event("files_changed")
    for aviso in list(_avisos_de_mudanca):
        try:
            aviso()
        except Exception:
            pass

def caminho_estado_projeto(*partes):
    """Caminho do estado por-projeto do Axio dentro de .axio/ (ou "" sem pasta)."""
    raiz = estado.get("pasta_raiz", "")
    if not raiz:
        return ""
    return os.path.join(raiz, ".axio", *partes)

def _ficheiro_de_projetos():
    return os.path.join(APP_ROOT, "data", "projetos_abertos.json")

def _pasta_do_projeto_unreal():
    try:
        with open(os.path.join(APP_ROOT, "data", "unreal.json"), "r", encoding="utf-8") as fh:
            dados = json.load(fh)
        bruto = str((dados or {}).get("projeto") or "").strip()
    except (OSError, ValueError):
        return ""
    if not bruto:
        return ""
    pasta = os.path.dirname(bruto) if os.path.splitext(bruto)[1].lower() == ".uproject" else bruto
    return pasta if os.path.isdir(pasta) else ""


def projetos_ja_abertos():
    """As pastas de projeto que o Axio ja abriu, da mais recente para a mais antiga.

    Existe porque o material de um projeto vive no .axio DELE: com outro projeto
    aberto, o Axio precisa de saber onde estao as conversas e as notas do
    primeiro para nao as tomar por orfas e para as alcancar a partir daqui.
    So devolve pastas que ainda existem no disco.
    """
    try:
        with open(_ficheiro_de_projetos(), encoding="utf-8") as fh:
            guardadas = json.load(fh)
    except (OSError, ValueError):
        guardadas = []
    if not isinstance(guardadas, list):
        guardadas = []
    vistas = []
    for pasta in guardadas:
        if isinstance(pasta, str) and pasta and os.path.isdir(pasta):
            if os.path.normcase(pasta) not in [os.path.normcase(v) for v in vistas]:
                vistas.append(pasta)
    unreal = _pasta_do_projeto_unreal()
    if unreal and os.path.normcase(unreal) not in [os.path.normcase(v) for v in vistas]:
        vistas.append(unreal)
    return vistas

def registar_projeto_aberto(pasta):
    """Guarda a pasta de projeto aberta, para o Axio a recordar quando correr noutra."""
    if not pasta:
        return
    alvo = os.path.abspath(pasta)
    lista = [p for p in projetos_ja_abertos()
             if os.path.normcase(os.path.abspath(p)) != os.path.normcase(alvo)]
    lista.insert(0, alvo)
    try:
        with open(_ficheiro_de_projetos(), "w", encoding="utf-8") as fh:
            json.dump(lista[:20], fh, ensure_ascii=False, indent=2)
    except OSError:
        pass

def nome_do_projeto_atual():
    """Nome da pasta do projeto aberto (o ultimo segmento da raiz), ou ''."""
    raiz = estado.get("pasta_raiz", "")
    if not raiz:
        return ""
    return os.path.basename(os.path.normpath(os.path.abspath(raiz)))

def no_diretorio_do_axio():
    """True quando a pasta de projeto aberta e a raiz do proprio Axio.

    Gate da auto-melhoria (regra 26): as ferramentas do agente vivem em APP_ROOT.
    Quando o utilizador trabalha noutro projeto, elas ficam fora do alcance de
    escrita (resolver_caminho recusa caminhos fora da pasta do projeto), logo
    medir atrito ou prometer melhoria nas proprias ferramentas seria confundir o
    agente. Compara com normcase porque no Windows "D:\\Dropbox" e "d:\\dropbox"
    sao a mesma pasta.
    """
    raiz = estado.get("pasta_raiz", "")
    if not raiz:
        return False
    return os.path.normcase(os.path.normpath(os.path.abspath(raiz))) == os.path.normcase(
        os.path.normpath(os.path.abspath(APP_ROOT))
    )
