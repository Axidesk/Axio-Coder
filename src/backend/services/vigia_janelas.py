"""Vigia as janelas do Windows e avisa o agente quando aparece uma janela nova.

Tres caminhos, porque nem toda a janela nova e um HWND novo:
- Win32: janelas de topo novas (EnumWindows) - os dialogos classicos (#32770) e
  as janelas "owned" (com dono).
- Win32: texto e botoes de um dialogo classico (lidos dos filhos).
- UIA: dialogos desenhados DENTRO da janela (WinUI/UWP, ex.: o Bloco de notas do
  Windows 11): a arvore tem um elemento Window com is_dialog()=True. So se sonda
  janela que responde a mensagens - ler a arvore de uma janela a morrer levanta o
  COM 0x80040155 e o faulthandler despeja o terminal inteiro.

O aviso vai para TODOS os workspaces: a janela e da maquina, nao de uma area.
"""
import ctypes
import ctypes.wintypes
import logging
import threading
import time

import win32con
import win32gui
import win32process

from src.backend.state import emit_event, dados_de_todos_os_workspaces

INTERVALO = 2.5
INTERVALO_DE_VARREDURA_TOTAL = 12.0
MAX_AVISOS = 16
PROFUNDIDADE_UIA = 5
MAX_NOS_UIA = 400

TERMOS_DE_ERRO = ("crash", "fatal", "assertion", "error", "erro", "parou de responder",
                  "not responding", "exception", "falhou")
TERMOS_DE_CRASH = ("crash reporter", "crashreportclient", "unreal crash")
WM_CLOSE = 0x0010
IGNORAR = ("program manager", "default ime", "msctfime", "experiencia de entrada",
           "barra de tarefas", "nvidia", "axio coder", "axio - agentes", "raciocinio",
           "popuphost", "logioptionsplus", "alternancia de tarefas", "alternância de tarefas",
           "filmes e tv", "media player", "reprodutor multimídia", "reprodutor multimidia")
CLASSES_SEM_UIA = ("TibiaClient",)
CLASSES_FORA = ("tooltips_class32", "#32768", "#32771", "DummyDWMListenerWindow",
                "ThumbnailDeviceHelperWnd", "EdgeUiInputTopWndClass", "Progman",
                "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                "InputNonClientPointerSource")

_iniciado = False
_lock = threading.Lock()
_retrato_lock = threading.Lock()
_retrato = {"quando": 0.0, "janelas": {}, "dialogos": {}}

EVENTO_OBJETO_CRIADO = 0x8000
EVENTO_OBJETO_MOSTRADO = 0x8002
HOOK_FORA_DE_CONTEXTO = 0x0000
ESPIA_EM_SEGUNDOS = 0.004

_acordar = threading.Event()
_gancho = {}


def _acordou_janela(hook, evento, hwnd, id_objeto, id_filho, thread_id, quando_ms):
    """Evento do Windows (SetWinEventHook): so acorda o vigia - ler a janela aqui atrasaria o sistema."""
    if hwnd and id_filho == 0:
        _acordar.set()


def _ouvir_janelas():
    """Escuta as janelas criadas/mostradas pelo hook de eventos do Win32, numa thread so para isso.

    O hook entrega o evento em milissegundos; a varredura (EnumWindows) continua a ser a rede de
    seguranca, so que deixa de ser ela a decidir quando olhar.
    """
    try:
        user32 = ctypes.windll.user32
        tipo = ctypes.WINFUNCTYPE(
            None, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_long,
            ctypes.c_long, ctypes.c_uint, ctypes.c_uint)
        user32.SetWinEventHook.restype = ctypes.c_void_p
        user32.SetWinEventHook.argtypes = [
            ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, tipo,
            ctypes.c_uint, ctypes.c_uint, ctypes.c_uint]
        _gancho["retorno"] = tipo(_acordou_janela)
        _gancho["handle"] = user32.SetWinEventHook(
            EVENTO_OBJETO_CRIADO, EVENTO_OBJETO_MOSTRADO, None, _gancho["retorno"],
            0, 0, HOOK_FORA_DE_CONTEXTO)
    except Exception:
        return
    if not _gancho.get("handle"):
        return
    msg = ctypes.wintypes.MSG()
    while True:
        if user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        else:
            time.sleep(ESPIA_EM_SEGUNDOS)


def _classe(hwnd):
    try:
        return win32gui.GetClassName(hwnd) or ""
    except Exception:
        return ""


def _responde(hwnd, prazo_ms=300):
    """True se a janela ainda atende mensagens (o teste de "janela pendurada" do Windows)."""
    if not hwnd:
        return False
    user32 = ctypes.windll.user32
    resposta = ctypes.c_size_t()
    try:
        user32.SendMessageTimeoutW.restype = ctypes.c_size_t
        user32.SendMessageTimeoutW.argtypes = [
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t,
            ctypes.c_uint, ctypes.c_uint, ctypes.POINTER(ctypes.c_size_t),
        ]
        atendida = user32.SendMessageTimeoutW(
            ctypes.c_void_p(hwnd), 0, 0, 0, 0x0002, prazo_ms, ctypes.byref(resposta)
        )
    except Exception:
        return False
    return bool(atendida)


def _processo(hwnd):
    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        import psutil
        return psutil.Process(pid).name()
    except Exception:
        return ""


def _varrer():
    achadas = {}

    def visitar(hwnd, _):
        try:
            if not win32gui.IsWindowVisible(hwnd):
                return
            classe = _classe(hwnd)
            if classe in CLASSES_FORA:
                return
            titulo = (win32gui.GetWindowText(hwnd) or "").strip()
            dono = win32gui.GetWindow(hwnd, win32con.GW_OWNER)
            if not titulo and classe != "#32770" and not dono:
                return
            achadas[hwnd] = {"titulo": titulo, "classe": classe, "dono": dono}
        except Exception:
            return

    try:
        win32gui.EnumWindows(visitar, None)
    except Exception:
        pass
    return achadas


def _e_dialogo(info):
    if info.get("classe") == "#32770":
        return True
    dono = info.get("dono")
    if not dono:
        return False
    try:
        return not win32gui.IsWindowEnabled(dono)
    except Exception:
        return False


def _ignorado(titulo):
    baixo = (titulo or "").lower()
    return any(termo in baixo for termo in IGNORAR)


def _e_ecra_de_crash(titulo):
    baixo = (titulo or "").lower()
    return any(termo in baixo for termo in TERMOS_DE_CRASH)


def _fechar_ecra_de_crash(hwnd):
    try:
        win32gui.PostMessage(hwnd, WM_CLOSE, 0, 0)
        return True
    except Exception:
        return False


CLASSES_SEM_TEXTO = ("SysTreeView32", "SysListView32", "SysHeader32", "SysTabControl32",
                     "Edit", "ComboBox", "ComboBoxEx32", "msctls_progress32",
                     "ScrollBar", "SysAnimate32", "NamespaceTreeControl")


def _ler_conteudo(hwnd):
    estaticos, outros, botoes = [], [], []
    nomes_de_controle = set()

    def filho(f, _):
        try:
            classe = _classe(f)
            nome = (win32gui.GetWindowText(f) or "").strip()
        except Exception:
            return
        if not nome:
            return
        if classe == "Button":
            limpo = nome.replace("&", "").strip()
            if limpo and limpo not in botoes:
                botoes.append(limpo)
        elif classe in ("Static", "SysLink"):
            estaticos.append(nome[:240])
        else:
            nomes_de_controle.add(nome)
            if classe not in CLASSES_SEM_TEXTO and len(nome) <= 240:
                outros.append(nome)

    try:
        win32gui.EnumChildWindows(hwnd, filho, None)
    except Exception:
        pass
    estaticos = [t for t in estaticos if t not in nomes_de_controle]
    if estaticos:
        texto = max(estaticos, key=len)
    else:
        endereco = next((t for t in outros if t.startswith(("Endereço:", "Address:"))), "")
        if endereco:
            texto = "pasta: " + endereco.split(":", 1)[1].strip()
        else:
            texto = max(outros, key=len) if outros else ""
    return texto, botoes[:8]


class _OuvinteDeCom(logging.Handler):
    """Aponta quando o pywinauto engole um erro COM - a janela tem UIA quebrada."""

    def __init__(self):
        super().__init__()
        self.falhou = False

    def emit(self, record):
        try:
            if "COM error" in (record.getMessage() or ""):
                self.falhou = True
        except Exception:
            pass


def _filhos_uia(elemento):
    try:
        return list(elemento.children())
    except Exception:
        return []


def _conteudo_do_dialogo(elemento):
    textos, ids, pilha, nos = [], {}, [(elemento, 0)], 0
    while pilha and nos < MAX_NOS_UIA:
        atual, nivel = pilha.pop()
        nos += 1
        if nivel >= PROFUNDIDADE_UIA:
            continue
        for filho in _filhos_uia(atual):
            try:
                tipo = filho.element_info.control_type
                nome = (filho.window_text() or "").strip()
                aid = (filho.element_info.automation_id or "").strip()
            except Exception:
                continue
            if nome:
                if tipo == "Button":
                    if len(nome) <= 60 and nome not in ids:
                        ids[nome] = aid
                elif tipo == "Text" and len(nome) <= 240:
                    textos.append(nome)
            pilha.append((filho, nivel + 1))
    textos = [t for t in textos if t not in ids]
    texto = max(textos, key=len) if textos else ""
    botoes = [f"{nome} (#{aid})" if aid else nome for nome, aid in ids.items()]
    return {"titulo": (elemento.window_text() or "").strip(), "texto": texto, "botoes": botoes[:8]}


_desktop_uia = None


def _janela_uia(hwnd):
    """A janela pelo UIA num Desktop reutilizado: o connect de cada vez custava ~0,9 s; depois e ~10 ms."""
    global _desktop_uia
    try:
        if _desktop_uia is None:
            from pywinauto import Desktop
            _desktop_uia = Desktop(backend="uia")
        return _desktop_uia.window(handle=hwnd)
    except Exception:
        _desktop_uia = None
        from pywinauto import Application
        return Application(backend="uia").connect(handle=hwnd).window(handle=hwnd)


def _dialogo_interno(hwnd):
    """UIA: ha um dialogo desenhado DENTRO desta janela? {titulo, texto, botoes}, {'quebrada': True} ou None."""
    if not _responde(hwnd):
        return None
    try:
        from pywinauto.actionlogger import ActionLogger
    except Exception:
        return None
    ouvinte = _OuvinteDeCom()
    registador = ActionLogger().logger
    nivel_antigo = registador.level
    registador.addHandler(ouvinte)
    registador.setLevel(logging.INFO)
    try:
        raiz = _janela_uia(hwnd)
        pilha = [(raiz, 0)]
        nos = 0
        while pilha and nos < MAX_NOS_UIA:
            atual, nivel = pilha.pop()
            nos += 1
            if nivel >= PROFUNDIDADE_UIA:
                continue
            for filho in _filhos_uia(atual):
                try:
                    tipo = filho.element_info.control_type
                except Exception:
                    continue
                if tipo in ("Window", "Dialog"):
                    try:
                        if filho.is_dialog():
                            return _conteudo_do_dialogo(filho)
                    except Exception:
                        pass
                pilha.append((filho, nivel + 1))
        if ouvinte.falhou:
            return {"quebrada": True}
        return None
    except Exception:
        return None
    finally:
        try:
            registador.removeHandler(ouvinte)
            registador.setLevel(nivel_antigo)
        except Exception:
            pass


def _aviso(hwnd, info, dialogo, texto="", botoes=(), ja_aberta=False):
    titulo = info.get("titulo") or ""
    return {
        "titulo": titulo,
        "hwnd": int(hwnd),
        "processo": info.get("processo") or _processo(hwnd),
        "classe": info.get("classe") or "",
        "dialogo": bool(dialogo),
        "texto": texto,
        "botoes": list(botoes),
        "urgente": any(t in (titulo or "").lower() for t in TERMOS_DE_ERRO),
        "hora": time.strftime("%H:%M:%S"),
        "ja_aberta": bool(ja_aberta),
    }


def _registar(novas):
    for dados in dados_de_todos_os_workspaces():
        fila = dados.get("avisos_de_janela")
        if not isinstance(fila, list):
            fila = []
            dados["avisos_de_janela"] = fila
        fila.extend(novas)
        del fila[:-MAX_AVISOS]
    for janela in novas:
        if janela.get("fechada_sozinha"):
            emit_event("status", message=f"Fechei o ecra de crash '{janela['titulo']}' (sem enviar nada)")
        elif janela.get("dialogo"):
            emit_event("status", message=f"Janela pede resposta: {janela['titulo'] or janela.get('processo')}")
        elif janela.get("urgente"):
            emit_event("status", message=f"Janela nova pede atencao: {janela['titulo']}")


def _juntar_avisos(novas, dialogos, avisados, ja_aberta=False):
    for chave, info in dialogos.items():
        if chave in avisados:
            continue
        avisados.add(chave)
        aviso = _aviso(info["hwnd"], info, True, info.get("texto") or "",
                       info.get("botoes") or [], ja_aberta=ja_aberta)
        aviso["chave"] = chave
        novas.append(aviso)
    return novas


def _vigiar():
    conhecidas = None
    dialogos_avisados = set()
    while True:
        _acordar.wait(INTERVALO)
        _acordar.clear()
        try:
            atuais = _varrer()
            agora = time.time()
            novas = []
            dialogos_agora = {}

            for hwnd, info in atuais.items():
                if _ignorado(info.get("titulo")):
                    continue
                if _e_dialogo(info):
                    texto, botoes = _ler_conteudo(hwnd) if _responde(hwnd) else ("", [])
                    dialogos_agora[hwnd] = {
                        "titulo": info.get("titulo") or "",
                        "hwnd": int(hwnd),
                        "classe": info.get("classe") or "",
                        "texto": texto,
                        "botoes": botoes,
                        "processo": _processo(hwnd),
                        "interno": False,
                    }

            primeira_volta = conhecidas is None
            if primeira_volta:
                conhecidas = set(atuais)
            else:
                for hwnd, info in atuais.items():
                    if hwnd in conhecidas or _ignorado(info.get("titulo")) or hwnd in dialogos_agora:
                        continue
                    titulo = info.get("titulo") or ""
                    if _e_ecra_de_crash(titulo) and _fechar_ecra_de_crash(hwnd):
                        novas.append({"titulo": titulo, "urgente": True, "fechada_sozinha": True,
                                      "hora": time.strftime("%H:%M:%S"), "hwnd": int(hwnd)})
                        continue
                    novas.append(_aviso(hwnd, info, False))
                conhecidas = set(atuais)

            _juntar_avisos(novas, dialogos_agora, dialogos_avisados, primeira_volta)
            for chave in list(dialogos_avisados):
                if chave not in dialogos_agora:
                    dialogos_avisados.discard(chave)
            if novas:
                _registar(novas)

            with _retrato_lock:
                _retrato["quando"] = agora
                _retrato["janelas"] = {h: dict(i) for h, i in atuais.items()}
                _retrato["dialogos"] = dict(dialogos_agora)
        except Exception:
            pass


def _vigiar_uia():
    """A parte lenta: dialogos desenhados DENTRO da janela (WinUI/UWP), que so a arvore do UIA ve.

    Corre em thread propria porque cada volta custa ~1,5 s de chamadas COM - no loop principal
    atrasaria a leitura das janelas classicas, que e a que tem de ser imediata.
    """
    cache_uia = {}
    dialogos_avisados = set()
    proxima_varredura_total = 0.0
    while True:
        time.sleep(INTERVALO)
        try:
            atuais = _varrer()
            agora = time.time()
            for hwnd in list(cache_uia):
                if hwnd not in atuais:
                    cache_uia.pop(hwnd, None)
            alvos = []
            fg = win32gui.GetForegroundWindow()
            if fg in atuais:
                alvos.append(fg)
            if agora >= proxima_varredura_total:
                proxima_varredura_total = agora + INTERVALO_DE_VARREDURA_TOTAL
                alvos.extend(h for h in atuais if h != fg and h not in cache_uia)
                alvos.extend(h for h, visto in cache_uia.items()
                             if h in atuais and visto and not visto.get("quebrada") and h not in alvos)
            for hwnd in alvos:
                info = atuais.get(hwnd)
                if not info or _e_dialogo(info) or _ignorado(info.get("titulo")):
                    continue
                if info.get("classe") in CLASSES_SEM_UIA:
                    cache_uia[hwnd] = {"quebrada": True}
                    continue
                if (cache_uia.get(hwnd) or {}).get("quebrada"):
                    continue
                cache_uia[hwnd] = _dialogo_interno(hwnd)

            dialogos_uia = {}
            for hwnd, interno in cache_uia.items():
                if interno and not interno.get("quebrada") and hwnd in atuais:
                    dialogos_uia[("uia", hwnd, interno.get("texto") or "")] = {
                        "titulo": atuais[hwnd].get("titulo") or interno.get("titulo") or "",
                        "hwnd": int(hwnd),
                        "classe": atuais[hwnd].get("classe") or "",
                        "texto": interno.get("texto") or "",
                        "botoes": interno.get("botoes") or [],
                        "processo": _processo(hwnd),
                        "interno": True,
                    }

            novas = []
            _juntar_avisos(novas, dialogos_uia, dialogos_avisados, False)
            for chave in list(dialogos_avisados):
                if chave not in dialogos_uia:
                    dialogos_avisados.discard(chave)
            if novas:
                _registar(novas)
            with _retrato_lock:
                _retrato["dialogos_uia"] = dict(dialogos_uia)
        except Exception:
            pass


def dialogos_abertos():
    """Os dialogos que estao abertos segundo o ultimo retrato: {chave: info}."""
    with _retrato_lock:
        todos = dict(_retrato.get("dialogos") or {})
        todos.update(_retrato.get("dialogos_uia") or {})
        return todos


def iniciar_vigia():
    global _iniciado
    with _lock:
        if _iniciado:
            return
        _iniciado = True
    threading.Thread(target=_ouvir_janelas, daemon=True).start()
    threading.Thread(target=_vigiar, daemon=True).start()
    threading.Thread(target=_vigiar_uia, daemon=True).start()
