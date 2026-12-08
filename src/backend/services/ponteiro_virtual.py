"""O ponteiro virtual: a seta que o Axio desenha para si, sem arrastar o rato de quem trabalha.

PORQUE ESTE MODULO EXISTE
    tool_operar_janela injecta input a serio: o mouse do pywinauto faz SetCursorPos + mouse_event.
    Isso move o cursor REAL do Windows - enquanto o Axio clica no Bloco de notas, quem esta a
    escrever no Word ve o rato saltar pelo ecra. Este modulo desenha uma seta PROPRIA numa janela
    overlay que segue o ponto que a automacao vai accionar.

DOIS MODOS (o pedido do utilizador, 2026-12-08)
    independente=True (o PADRAO): a seta e do agente e o cursor do utilizador NUNCA e tocado -
    nem escondido, nem movido, nem reposto. Os dois convivem no ecra e ele pode trabalhar enquanto
    o Axio age. Nos alvos que recusam input sintetico (canvas, o Slate do Unreal) o cursor e
    emprestado em volta do clique e devolvido no mesmo instante (emprestar_cursor).
    independente=False (o modo antigo, mantido para quem precise de silencio total no rato):
    esconde a seta do sistema durante o gesto e repoe no fim - ver o bloco abaixo.

COMO O CURSOR REAL E ESCONDIDO NO MODO ANTIGO (e porque)
    O Windows nao tem uma chamada segura para esconder o cursor do sistema:
      * ShowCursor(False) mexe apenas no CONTADOR DE VISIBILIDADE DA THREAD que chama. O cursor
        que esta em cima das janelas de OUTROS processos - o caso normal - nao desaparece. E a
        razao principal de nao ser este o caminho.
      * SetCursor(NULL) troca o cursor da thread. A mesma limitacao, ainda menos alcance.
      * SetCursorPos para um canto escondido e exactamente o salto que se quer evitar.
    O que resta, e o que aqui se usa: SetSystemCursor(OCR_NORMAL) com um cursor TRANSPARENTE
    construido em MEMORIA (CreateIconIndirect sobre uma mascara monocromatica toda a 1 = "deixa
    ver o ecra"). Nao escreve nada no disco nem no registo e desfaz-se com UMA chamada -
    SystemParametersInfo(SPI_SETCURSORS), que rele os cursores do esquema do utilizador.
    O RISCO desta via e o pior de todos: se o processo morrer entre esconder e repor, o utilizador
    fica sem seta. Por isso ha TRES redes, todas curtas e explicitas:
      1. __exit__ repoe SEMPRE (mesmo que o gesto levante uma excepcao - o `with` garante-o);
      2. um Timer de seguranca que repoe ao fim de TETO_SEGUNDOS se um gesto encravar;
      3. atexit, para o caso de o backend terminar a meio do trabalho.
    Se SetSystemCursor falhar (sessao sem desktop interactivo, politica de seguranca, Windows a
    recusar), esconder_cursor devolve False e o gesto corre na mesma: fica-se com a seta desenhada
    e com o cursor real a vista - pior esteticamente, NUNCA pior para quem esta a trabalhar.
    So a SETA (OCR_NORMAL) e trocada. O I-beam e a mao ficam de fora de proposito: sao mais
    cursores para repor e o ganho de os esconder dura instantes.

O DESENHO
    O poligono da seta classica do Windows (ponta + cauda, PONTOS_DA_SETA), branco com contorno
    escuro, ~20 px de altura, num Canvas Tkinter. A janela e overrideredirect (sem barra), topmost,
    com -transparentcolor no fundo, e recebe WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE |
    WS_EX_TOOLWINDOW: os cliques ATRAVESSAM-NA (o gesto cai na janela de baixo), ela nunca apanha o
    foco (senao o texto que o Axio escreve a seguir ia para o vazio), nao aparece na barra de
    tarefas nem no Alt+Tab, e fica SEM TITULO para nao entrar no censo de janelas do
    tool_operar_janela.

AS COORDENADAS
    As mesmas do resto da ferramenta: pixeis fisicos do ecra, com a PONTA da seta no ponto.

PROVAS (medido neste PC, com o proprio Windows a responder)
    * A troca da seta pega MESMO, e pega logo: com o cursor em uso, GetIconInfo devolve mascara
      32x32 + cor 32x32 (a seta classica); depois de esconder_cursor devolve mascara 32x64 e
      nenhuma cor (o nosso cursor transparente, ja em uso); depois de repor_cursor volta a 32x32
      + cor. O SetSystemCursor troca o CONTEUDO da seta do sistema - por isso vale de imediato,
      mesmo para as janelas que ja a tinham carregada.
    * A janela sai com 21x22 px (seta de 20 px + contorno), com o canto 1 px antes do ponto (a
      PONTA fica no ponto), WS_EX_LAYERED | TRANSPARENT | NOACTIVATE | TOOLWINDOW e ZERO
      caracteres de titulo.
    * Entra e sai sem deixar nada: nenhuma janela do ponteiro a vista e nenhuma thread viva
      depois do `with`, mesmo quando o gesto rebenta.
    * Custo por gesto: ~150 ms, que e o Tk a criar um interpretador por janela. Num roteiro de
      muitos gestos isto soma. Se um dia pesar, o caminho e manter UM interpretador vivo e so
      trocar a janela por gesto - ficou de fora porque "fechar no fim" tem de ser literal: uma
      janela escondida a espera do gesto seguinte ainda e uma janela.

O QUE ESTE MODULO NAO FAZ
    Nao desenha rasto e nao interfere com o rato de quem trabalha: em modo independente nem o
    toca, e no modo antigo devolve-o ao pixel onde estava.
"""

from __future__ import annotations

import atexit
import contextlib
import ctypes
import math
import threading
import time

from ctypes import wintypes

TAMANHO_SETA = 18
SM_CYCURSOR = 12
COR_TRANSPARENTE = "#ff00fe"
COR_DA_SETA = "#ffffff"
COR_DO_CONTORNO = "#1a1a1a"
MARGEM = 1

PONTOS_DA_SETA = (
    (0.00, 0.00),
    (0.00, 0.89),
    (0.33, 0.68),
    (0.58, 1.00),
    (0.75, 0.95),
    (0.50, 0.63),
    (0.92, 0.63),
)
LARGURA_DA_SETA = max(ponto[0] for ponto in PONTOS_DA_SETA)

ESPERA_DO_PAINEL = 5.0
ESPERA_DO_MOVER = 0.05
ESPERA_DO_FECHO = 1.0
PAUSA_DO_PAINEL = 0.012
TETO_SEGUNDOS = 180.0

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
OCR_NORMAL = 32512
SPI_SETCURSORS = 0x0057
SPIF_SENDCHANGE = 0x02
IDC_ARROW = 32512


class _ICONINFO(ctypes.Structure):
    _fields_ = [
        ("fIcon", wintypes.BOOL),
        ("xHotspot", wintypes.DWORD),
        ("yHotspot", wintypes.DWORD),
        ("hbmMask", wintypes.HBITMAP),
        ("hbmColor", wintypes.HBITMAP),
    ]


_DLLS = {}
_TRAVA_DE_CARGA = threading.Lock()


def _definir_prototipos(user32, gdi32):
    """Assina as funcoes que este modulo usa.

    Isto faz-se numa instancia PROPRIA do ctypes.WinDLL: o ctypes.windll e partilhado por todo o
    processo, e mudar argtypes ali contaminaria as chamadas que o resto do Axio ja faz.
    """
    try:
        user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        user32.GetCursorPos.restype = wintypes.BOOL
        user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
        user32.SetCursorPos.restype = wintypes.BOOL
        user32.CreateIconIndirect.argtypes = [ctypes.POINTER(_ICONINFO)]
        user32.CreateIconIndirect.restype = wintypes.HICON
        user32.SetSystemCursor.argtypes = [wintypes.HICON, wintypes.DWORD]
        user32.SetSystemCursor.restype = wintypes.BOOL
        user32.DestroyCursor.argtypes = [wintypes.HICON]
        user32.DestroyCursor.restype = wintypes.BOOL
        user32.SystemParametersInfoW.argtypes = [
            wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT,
        ]
        user32.SystemParametersInfoW.restype = wintypes.BOOL
        user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
        user32.LoadCursorW.restype = wintypes.HANDLE
        user32.SetCursor.argtypes = [wintypes.HANDLE]
        user32.SetCursor.restype = wintypes.HANDLE
        user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.GetWindowLongW.restype = ctypes.c_long
        user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
        user32.SetWindowLongW.restype = ctypes.c_long
        user32.SetWindowPos.argtypes = [
            wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, wintypes.UINT,
        ]
        user32.SetWindowPos.restype = wintypes.BOOL
        user32.SetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
        user32.SetWindowTextW.restype = wintypes.BOOL
        user32.GetParent.argtypes = [wintypes.HWND]
        user32.GetParent.restype = wintypes.HWND
        gdi32.CreateBitmap.argtypes = [
            ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p,
        ]
        gdi32.CreateBitmap.restype = wintypes.HBITMAP
        gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        gdi32.DeleteObject.restype = wintypes.BOOL
    except Exception:
        pass


def _dlls():
    """(user32, gdi32) privados deste modulo, ou (None, None) fora do Windows."""
    with _TRAVA_DE_CARGA:
        if "user32" not in _DLLS:
            try:
                user32 = ctypes.WinDLL("user32", use_last_error=True)
                gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
                _definir_prototipos(user32, gdi32)
                _DLLS["user32"] = user32
                _DLLS["gdi32"] = gdi32
            except Exception:
                _DLLS["user32"] = None
                _DLLS["gdi32"] = None
        return _DLLS["user32"], _DLLS["gdi32"]


class _ApiDoWindows:
    """O sistema, em quatro metodos pequenos: e esta a superficie que um teste substitui."""

    def __init__(self):
        self.user32, self.gdi32 = _dlls()

    def posicao(self):
        """(x, y) do cursor real, ou None quando nao se consegue ler."""
        if self.user32 is None:
            return None
        ponto = wintypes.POINT()
        try:
            if not self.user32.GetCursorPos(ctypes.byref(ponto)):
                return None
        except Exception:
            return None
        return int(ponto.x), int(ponto.y)

    def mover_real(self, x, y):
        """Poe o cursor real em (x, y) - o regresso ao lugar onde estava."""
        if self.user32 is None:
            return False
        try:
            return bool(self.user32.SetCursorPos(int(x), int(y)))
        except Exception:
            return False

    def esconder_cursor(self):
        """Troca a seta do sistema por uma invisivel. True quando a troca pegou."""
        if self.user32 is None or self.gdi32 is None:
            return False
        cursor = self._cursor_invisivel()
        if not cursor:
            return False
        try:
            if not self.user32.SetSystemCursor(cursor, OCR_NORMAL):
                self.user32.DestroyCursor(cursor)
                return False
        except Exception:
            return False
        return True

    def repor_cursor(self):
        """Devolve ao sistema os cursores do esquema do utilizador."""
        if self.user32 is None:
            return False
        try:
            self.user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, SPIF_SENDCHANGE)
            self.user32.SetCursor(self.user32.LoadCursorW(None, IDC_ARROW))
        except Exception:
            return False
        return True

    def _cursor_invisivel(self):
        """Uma seta 32x32 que existe e nao se ve, construida em memoria (nenhum ficheiro .cur).

        Mascara monocromatica de altura dupla com todos os bits a 1: o AND=1 manda "deixa ver o
        ecra" e o XOR (metade de baixo) nao pinta nada. O resultado e um cursor totalmente
        transparente, sem tocar no disco.
        """
        largura = 32
        tamanho = (largura // 8) * largura * 2
        dados = ctypes.create_string_buffer(b"\xff" * tamanho)
        mascara = self.gdi32.CreateBitmap(
            largura, largura * 2, 1, 1, ctypes.cast(dados, ctypes.c_void_p)
        )
        if not mascara:
            return None
        try:
            info = _ICONINFO()
            info.fIcon = False
            info.xHotspot = 0
            info.yHotspot = 0
            info.hbmMask = mascara
            info.hbmColor = None
            return self.user32.CreateIconIndirect(ctypes.byref(info))
        except Exception:
            return None
        finally:
            try:
                self.gdi32.DeleteObject(mascara)
            except Exception:
                pass


def _hwnd_da_janela(raiz):
    """O HWND verdadeiro do toplevel (o winfo_id devolve a janela interna do Tk, nao a moldura)."""
    try:
        return int(raiz.wm_frame(), 16)
    except Exception:
        pass
    user32, _ = _dlls()
    if user32 is not None:
        try:
            return int(user32.GetParent(raiz.winfo_id()) or 0)
        except Exception:
            return 0
    return 0


def _estilo_de_painel(hwnd):
    """Camada + clique atraves + sem foco + fora da barra de tarefas, e sem titulo nenhum."""
    user32, _ = _dlls()
    if user32 is None or not hwnd:
        return False
    try:
        estilo = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(
            hwnd,
            GWL_EXSTYLE,
            estilo | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW,
        )
        user32.SetWindowTextW(hwnd, "")
    except Exception:
        return False
    return True


def _posicionar(hwnd, raiz, x, y):
    """Poe a janela com a PONTA da seta no ponto (x, y) do ecra."""
    destino_x = int(x) - MARGEM
    destino_y = int(y) - MARGEM
    user32, _ = _dlls()
    if user32 is not None and hwnd:
        try:
            if user32.SetWindowPos(
                hwnd,
                wintypes.HWND(HWND_TOPMOST),
                destino_x,
                destino_y,
                0,
                0,
                SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
            ):
                return True
        except Exception:
            pass
    try:
        raiz.geometry(f"+{destino_x}+{destino_y}")
        return True
    except Exception:
        return False


def _tamanho_do_cursor_do_sistema():
    """A altura do cursor que o Windows esta mesmo a usar, para a seta nascer do tamanho dele.

    A escala do ecra muda o cursor (100%, 125%, 150%): num 4K a 150% o cursor do sistema tem 48
    pixeis. Uma seta de tamanho fixo aparece gigante num ecra e invisivel no outro - foi a queixa
    do utilizador ("o ponteiro aparece mas ta imenso"). GetSystemMetrics(SM_CYCURSOR) devolve o
    valor do esquema em vigor, que e o unico numero que acompanha a escala do dono.
    """
    try:
        user32, _ = _dlls()
        if user32 is not None:
            alto = int(user32.GetSystemMetrics(SM_CYCURSOR))
            if 8 <= alto <= 128:
                # O SM_CYCURSOR e a CAIXA do cursor (32 px no esquema classico), com folga
                # transparente em volta: a seta desenhada ocupa ~66% dela. Usar a caixa inteira
                # fazia a seta do agente parecer o dobro da do sistema ("ta imenso").
                return max(10, int(round(alto * 0.66)))
    except Exception:
        pass
    return TAMANHO_SETA


class _PainelSeta:
    """A janela overlay, numa thread propria: o Tk tem de ser criado e usado na MESMA thread."""

    def __init__(self, tamanho=None):
        self.tamanho = max(8, int(tamanho if tamanho else _tamanho_do_cursor_do_sistema()))
        self.largura = int(math.ceil(LARGURA_DA_SETA * self.tamanho)) + MARGEM * 2
        self.altura = self.tamanho + MARGEM * 2
        self._trava = threading.Lock()
        self._alvo = None
        self._chegou = threading.Event()
        self._parar = threading.Event()
        self._pronto = threading.Event()
        self._erro = ""
        self._activo = False
        self._fio = None

    @property
    def erro(self):
        return self._erro

    def _pontos(self):
        """O poligono achatado em [x1, y1, x2, y2, ...], com a ponta em (MARGEM, MARGEM)."""
        lista = []
        for fracao_x, fracao_y in PONTOS_DA_SETA:
            lista.append(MARGEM + fracao_x * self.tamanho)
            lista.append(MARGEM + fracao_y * self.tamanho)
        return lista

    def _ler_alvo(self):
        with self._trava:
            return self._alvo

    def _marcar_chegou(self):
        with self._trava:
            chegou = self._chegou
        chegou.set()

    def abrir(self, x, y):
        """Arranca a janela ja no ponto (x, y). False quando nao ha Tk ou o ecra recusa."""
        with self._trava:
            self._alvo = (int(x), int(y))
        try:
            self._fio = threading.Thread(target=self._correr, name="ponteiro-virtual", daemon=True)
            self._fio.start()
        except Exception as exc:
            self._erro = f"nao consegui arrancar a thread do ponteiro ({type(exc).__name__}: {exc})"
            return False
        self._pronto.wait(ESPERA_DO_PAINEL)
        return self._activo

    def mover(self, x, y):
        """Aponta a seta para (x, y) e espera - no maximo ESPERA_DO_MOVER - que ela la chegue."""
        with self._trava:
            self._chegou.set()
            self._alvo = (int(x), int(y))
            chegou = threading.Event()
            self._chegou = chegou
        if self._activo:
            chegou.wait(ESPERA_DO_MOVER)

    def fechar(self):
        """Para a thread e destroi a janela: nenhuma janela orfa fica no ecra."""
        self._parar.set()
        with self._trava:
            self._alvo = None
        fio = self._fio
        self._fio = None
        if fio is not None and fio.is_alive():
            fio.join(ESPERA_DO_FECHO)
        self._activo = False
        return not (fio is not None and fio.is_alive())

    def _correr(self):
        raiz = None
        if self._parar.is_set():
            self._pronto.set()
            return
        try:
            import tkinter  # import-local: sem Tcl/Tk o modulo tem de carregar de qualquer forma
        except Exception as exc:
            self._erro = f"o tkinter nao esta disponivel ({type(exc).__name__}: {exc})"
            self._pronto.set()
            return
        try:
            raiz = tkinter.Tk()
            raiz.overrideredirect(True)
            raiz.wm_title("")
            raiz.config(bg=COR_TRANSPARENTE)
            raiz.wm_attributes("-topmost", True)
            raiz.wm_attributes("-transparentcolor", COR_TRANSPARENTE)
            tela = tkinter.Canvas(
                raiz,
                width=self.largura,
                height=self.altura,
                bg=COR_TRANSPARENTE,
                highlightthickness=0,
                borderwidth=0,
            )
            tela.pack()
            tela.create_polygon(
                *self._pontos(), fill=COR_DA_SETA, outline=COR_DO_CONTORNO, width=1
            )
            alvo = self._ler_alvo()
            if alvo is not None:
                # A posicao pedida ANTES de a janela aparecer, para a seta nao nascer no canto
                # do ecra e saltar depois para o sitio.
                raiz.geometry(f"+{int(alvo[0]) - MARGEM}+{int(alvo[1]) - MARGEM}")
            raiz.update()
            # MEDIDO: o HWND verdadeiro so existe DEPOIS de a janela aparecer - o Tk troca o
            # handle ao mapear, e um handle lido antes disso (com withdraw) recebe os estilos e a
            # posicao para dentro do vazio, deixando a seta opaca, no canto, a apanhar cliques.
            hwnd = _hwnd_da_janela(raiz)
            _estilo_de_painel(hwnd)
            if alvo is not None:
                _posicionar(hwnd, raiz, *alvo)
            raiz.update()
            self._activo = True
            self._pronto.set()
            ultimo = alvo
            while not self._parar.is_set():
                alvo = self._ler_alvo()
                if alvo is not None and alvo != ultimo:
                    _posicionar(hwnd, raiz, *alvo)
                    ultimo = alvo
                    self._marcar_chegou()
                raiz.update()
                time.sleep(PAUSA_DO_PAINEL)
        except Exception as exc:
            self._erro = f"nao consegui criar a janela do ponteiro ({type(exc).__name__}: {exc})"
        finally:
            self._activo = False
            self._pronto.set()
            if raiz is not None:
                try:
                    raiz.destroy()
                except Exception:
                    pass


_TRAVA = threading.RLock()
_ESTADO = {"usos": 0, "posicao": None, "escondido": False, "painel": None, "vigia": None}
_ATEXIT = False


def _restaurar_de_emergencia():
    """A rede que fica: se um gesto encravar ou o processo morrer, a seta do utilizador volta.

    Um cursor invisivel sem dono deixa a pessoa as escuras - pior do que o salto que se corrige.
    """
    with _TRAVA:
        escondido = bool(_ESTADO["escondido"])
        _ESTADO["escondido"] = False
    if not escondido:
        return False
    try:
        return _ApiDoWindows().repor_cursor()
    except Exception:
        return False


class PonteiroVirtual:
    """A seta que desenha o gesto, com o rato do utilizador devolvido ao lugar no fim.

        with PonteiroVirtual() as ponteiro:
            ponteiro.mover(640, 480)   # a seta vai para o ponto que a automacao vai accionar
        # aqui o cursor real esta outra vez onde estava, e a janela ja nao existe

    Reentrante: um roteiro abre um ponteiro e os gestos que corre dentro dele somam usos em vez de
    esconder/repor o cursor a cada passo (a seta e uma so, continuam a move-la e so a ultima saida
    devolve o rato ao lugar). Nunca levanta excepcao no __enter__, no mover ou no __exit__: um
    ponteiro decorativo nao pode derrubar o gesto que esta a decorar.
    """

    def __init__(self, tamanho=None, api=None, usar_painel=True, independente=True):
        self.tamanho = tamanho or _tamanho_do_cursor_do_sistema()
        self._api = api
        self._usar_painel = bool(usar_painel)
        self.independente = bool(independente)
        self._posicao = None
        self._ultimo = None
        self._painel = None
        self._externo = True
        self._activo = False
        self._motivo = ""

    @property
    def api(self):
        if self._api is None:
            self._api = _ApiDoWindows()
        return self._api

    @property
    def posicao(self):
        """A posicao do cursor real que este ponteiro guardou (None se nao a conseguiu ler)."""
        return self._posicao

    @property
    def motivo(self):
        """Porque e que a janela nao apareceu, quando nao apareceu."""
        return self._motivo

    def __enter__(self):
        try:
            posicao = self.api.posicao()
        except Exception:
            posicao = None
        painel = None
        with _TRAVA:
            self._externo = _ESTADO["usos"] == 0
            if self._externo:
                _ESTADO["posicao"] = None if self.independente else posicao
                _ESTADO["escondido"] = False
                if not self.independente:
                    try:
                        _ESTADO["escondido"] = bool(self.api.esconder_cursor())
                    except Exception:
                        _ESTADO["escondido"] = False
                if self._usar_painel:
                    painel = self._abrir_painel(posicao)
                    _ESTADO["painel"] = painel
                else:
                    _ESTADO["painel"] = None
                self._armar_redes()
            _ESTADO["usos"] += 1
            if painel is None:
                painel = _ESTADO["painel"]
        self._posicao = posicao
        self._painel = painel
        self._activo = True
        return self

    def mover(self, x, y):
        """Leva a seta ao ponto (x, y) do ecra. Nunca levanta."""
        ponto = _ponto(x, y)
        if ponto is None:
            return False
        self._ultimo = ponto
        painel = self._painel
        if painel is None:
            return False
        try:
            painel.mover(*ponto)
        except Exception:
            return False
        return True

    def __exit__(self, tipo, erro, rasto):
        self._activo = False
        painel = None
        posicao = None
        escondido = False
        externo = False
        vigia = None
        with _TRAVA:
            if _ESTADO["usos"] > 0:
                _ESTADO["usos"] -= 1
            if self._externo and _ESTADO["usos"] == 0:
                externo = True
                painel = _ESTADO["painel"]
                _ESTADO["painel"] = None
                posicao = _ESTADO["posicao"]
                _ESTADO["posicao"] = None
                escondido = _ESTADO["escondido"]
                _ESTADO["escondido"] = False
                vigia = _ESTADO["vigia"]
                _ESTADO["vigia"] = None
        if vigia is not None:
            try:
                vigia.cancel()
            except Exception:
                pass
        if painel is not None:
            painel.fechar()
        if externo and not self.independente:
            if escondido:
                try:
                    self.api.repor_cursor()
                except Exception:
                    pass
            if posicao is not None:
                try:
                    self.api.mover_real(*posicao)
                except Exception:
                    pass
        return False

    @contextlib.contextmanager
    def emprestar_cursor(self):
        """Cede o cursor do sistema ao gesto pelo tempo MINIMO e devolve-o logo a seguir.

        O ponteiro virtual e independente: a seta do agente desenha-se sem tocar no rato de quem
        esta a trabalhar. Mas ha alvos que so aceitam input a serio (canvas, o Slate do Unreal):
        nesses, o clique tem de passar pelo cursor do sistema. Aqui ele e emprestado e devolvido no
        mesmo instante, em vez de ficar escondido durante todo o gesto - o utilizador ve, no
        maximo, um piscar de poucos milissegundos.
        """
        posicao = None
        try:
            posicao = self.api.posicao()
        except Exception:
            posicao = None
        try:
            yield self
        finally:
            if posicao is not None:
                try:
                    self.api.mover_real(*posicao)
                except Exception:
                    pass

    def _abrir_painel(self, posicao):
        painel = _PainelSeta(self.tamanho)
        arranque = posicao if posicao is not None else (0, 0)
        try:
            if painel.abrir(*arranque):
                return painel
            self._motivo = painel.erro or "a janela do ponteiro nao ficou pronta a tempo"
        except Exception as exc:
            self._motivo = f"nao consegui abrir a janela do ponteiro ({type(exc).__name__}: {exc})"
        # Se a janela nao ficou pronta, a thread dela TEM de ser parada aqui: uma janela que
        # aparece depois de se perder o rasto dela e exactamente a janela orfa que nao se quer.
        painel.fechar()
        return None

    def _armar_redes(self):
        """O timer de seguranca e o atexit: as duas redes que nao dependem de o gesto terminar bem."""
        try:
            vigia = threading.Timer(TETO_SEGUNDOS, _restaurar_de_emergencia)
            vigia.daemon = True
            _ESTADO["vigia"] = vigia
            vigia.start()
        except Exception:
            _ESTADO["vigia"] = None
        global _ATEXIT
        if _ATEXIT:
            return
        try:
            atexit.register(_restaurar_de_emergencia)
            _ATEXIT = True
        except Exception:
            pass


def _ponto(x, y):
    """(x, y) inteiros, ou None quando o que veio nao serve - para o mover ser a prova de tudo."""
    try:
        return int(x), int(y)
    except (TypeError, ValueError):
        return None
