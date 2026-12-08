"""Vigia as janelas do Windows e avisa o agente quando aparece uma nova.

Uma janela de crash, um dialogo de erro ou um aviso de firewall nascem por cima do
trabalho e podem parar o programa que eu estou a conduzir: sem este vigia eu so
descubro quando o alvo deixa de responder. O aviso entra na fila que o loop le
entre duas chamadas ao modelo, ao lado das instrucoes ao vivo.
"""
import threading
import time

import win32gui

from src.backend.state import estado, emit_event

INTERVALO = 4.0
TERMOS_DE_ERRO = ("crash", "fatal", "assertion", "error", "erro", "parou de responder",
                  "not responding", "exception", "falhou")
TERMOS_DE_CRASH = ("crash reporter", "crashreportclient", "unreal crash")
WM_CLOSE = 0x0010
IGNORAR = ("program manager", "default ime", "msctfime", "experiencia de entrada",
           "barra de tarefas", "nvidia", "axio coder", "axio - agentes", "raciocinio")

_iniciado = False
_lock = threading.Lock()


def _janelas():
    achadas = {}

    def visitar(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        titulo = (win32gui.GetWindowText(hwnd) or "").strip()
        if len(titulo) < 2:
            return
        achadas[hwnd] = titulo

    win32gui.EnumWindows(visitar, None)
    return achadas


def _e_ecra_de_crash(titulo):
    baixo = (titulo or "").lower()
    return any(termo in baixo for termo in TERMOS_DE_CRASH)


def _fechar_ecra_de_crash(hwnd):
    try:
        win32gui.PostMessage(hwnd, WM_CLOSE, 0, 0)
        return True
    except Exception:
        return False


def _registar(novas):
    fila = estado.get("avisos_de_janela")
    if not isinstance(fila, list):
        fila = []
        estado["avisos_de_janela"] = fila
    for janela in novas:
        fila.append(janela)
    del fila[:-12]
    for janela in novas:
        if janela.get("fechada_sozinha"):
            emit_event("status",
                       message=f"Fechei o ecra de crash '{janela['titulo']}' (sem enviar nada)")
        elif janela["urgente"]:
            emit_event("status", message=f"Janela nova pede atencao: {janela['titulo']}")


def _vigiar():
    conhecidas = None
    while True:
        try:
            atuais = _janelas()
            if conhecidas is None:
                conhecidas = atuais
            else:
                novas = []
                for hwnd, titulo in atuais.items():
                    if hwnd in conhecidas:
                        continue
                    baixo = titulo.lower()
                    if any(termo in baixo for termo in IGNORAR):
                        continue
                    crash = _e_ecra_de_crash(titulo)
                    if crash and _fechar_ecra_de_crash(hwnd):
                        novas.append({"titulo": titulo,
                                      "urgente": True,
                                      "fechada_sozinha": True,
                                      "hora": time.strftime("%H:%M:%S")})
                        continue
                    novas.append({"titulo": titulo,
                                  "urgente": any(termo in baixo for termo in TERMOS_DE_ERRO),
                                  "hora": time.strftime("%H:%M:%S")})
                if novas:
                    _registar(novas)
                conhecidas = atuais
        except Exception:
            pass
        time.sleep(INTERVALO)


def iniciar_vigia():
    global _iniciado
    with _lock:
        if _iniciado:
            return
        _iniciado = True
    threading.Thread(target=_vigiar, daemon=True).start()
