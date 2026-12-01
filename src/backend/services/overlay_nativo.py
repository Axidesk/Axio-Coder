"""Ponteiro dos agentes pintado pelo proprio servidor, sem o Electron pelo meio.

Uma janela em camadas por agente: transparente, sempre no topo e a deixar passar
os cliques. O pino e o nome sao desenhados com PIL e enviados por
UpdateLayeredWindow, logo o desenho vive no processo do Flask e nao depende de a
janela do Axio ter sido reaberta para carregar codigo novo.
"""

import ctypes
import threading
from ctypes import wintypes

from PIL import Image, ImageDraw, ImageFont

_user32 = ctypes.windll.user32
_gdi32 = ctypes.windll.gdi32
_kernel32 = ctypes.windll.kernel32

WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOPMOST = 0x00000008

WS_POPUP = 0x80000000
SW_HIDE = 0
SW_SHOWNOACTIVATE = 4

ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
BI_RGB = 0
DIB_RGB_COLORS = 0

LARGURA = 268
ALTURA = 80
ESCALA = 2
PINO = (20, 24)
RAIO = 11
COR_DE_FUNDO = (18, 18, 18, 232)
COR_DO_TEXTO = (244, 244, 247, 255)


class _BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_ubyte),
        ("BlendFlags", ctypes.c_ubyte),
        ("SourceConstantAlpha", ctypes.c_ubyte),
        ("AlphaFormat", ctypes.c_ubyte),
    ]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", _BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


_WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT,
                              wintypes.WPARAM, wintypes.LPARAM)


class _WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", _WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


_user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
]
_user32.CreateWindowExW.restype = wintypes.HWND
_user32.UpdateLayeredWindow.argtypes = [
    wintypes.HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT), ctypes.POINTER(wintypes.SIZE),
    wintypes.HDC, ctypes.POINTER(wintypes.POINT), wintypes.DWORD,
    ctypes.POINTER(_BLENDFUNCTION), wintypes.DWORD,
]
_user32.UpdateLayeredWindow.restype = wintypes.BOOL
_user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.DefWindowProcW.restype = ctypes.c_ssize_t
_user32.RegisterClassW.argtypes = [ctypes.POINTER(_WNDCLASSW)]
_user32.RegisterClassW.restype = wintypes.ATOM
_kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
_kernel32.GetModuleHandleW.restype = ctypes.c_void_p
_user32.IsWindow.argtypes = [wintypes.HWND]
_user32.IsWindow.restype = wintypes.BOOL
_user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
_gdi32.CreateDIBSection.argtypes = [
    wintypes.HDC, ctypes.POINTER(_BITMAPINFO), wintypes.UINT,
    ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD,
]
_gdi32.CreateDIBSection.restype = wintypes.HANDLE
_gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
_gdi32.CreateCompatibleDC.restype = wintypes.HDC
_gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HANDLE]
_gdi32.SelectObject.restype = wintypes.HANDLE
_gdi32.DeleteObject.argtypes = [wintypes.HANDLE]
_gdi32.DeleteDC.argtypes = [wintypes.HDC]
_user32.GetDC.argtypes = [wintypes.HWND]
_user32.GetDC.restype = wintypes.HDC
_user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]

NOME_DA_CLASSE = "AxioCursorDosAgentes"

_trava = threading.Lock()
_janelas = {}
_classe = [None]
_fonte = [None]


_ENDERECO_DO_DEFWNDPROC = ctypes.cast(_user32.DefWindowProcW, ctypes.c_void_p).value


def _fonte_do_sistema():
    if _fonte[0] is not None:
        return _fonte[0]
    for nome in ("segoeuib.ttf", "segoeui.ttf", "arialbd.ttf", "arial.ttf"):
        try:
            _fonte[0] = ImageFont.truetype(nome, 15 * ESCALA)
            return _fonte[0]
        except Exception:
            continue
    _fonte[0] = ImageFont.load_default()
    return _fonte[0]


def _rgb(cor):
    texto = str(cor or "").strip()
    if texto.startswith("#") and len(texto) >= 7:
        try:
            return (int(texto[1:3], 16), int(texto[3:5], 16), int(texto[5:7], 16))
        except ValueError:
            pass
    return (144, 160, 21)


def _pintura(nome, cor):
    img = Image.new("RGBA", (LARGURA * ESCALA, ALTURA * ESCALA), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(img)
    centro_x = PINO[0] * ESCALA
    centro_y = PINO[1] * ESCALA
    raio = RAIO * ESCALA
    desenho.ellipse(
        [centro_x - raio - 2 * ESCALA, centro_y - raio - 2 * ESCALA,
         centro_x + raio + 2 * ESCALA, centro_y + raio + 2 * ESCALA],
        fill=(0, 0, 0, 110))
    desenho.ellipse(
        [centro_x - raio, centro_y - raio, centro_x + raio, centro_y + raio],
        fill=_rgb(cor) + (255,), outline=(255, 255, 255, 240), width=ESCALA)
    fonte = _fonte_do_sistema()
    rotulo = str(nome or "")[:24]
    esquerda, topo, direita, fundo = desenho.textbbox((0, 0), rotulo, font=fonte)
    largura_texto = direita - esquerda
    altura_texto = fundo - topo
    margem = 8 * ESCALA
    chip_x = 36 * ESCALA
    chip_y = (ALTURA * ESCALA - altura_texto) // 2
    desenho.rounded_rectangle(
        [chip_x, chip_y - margem, chip_x + largura_texto + 2 * margem,
         chip_y + altura_texto + margem],
        radius=9 * ESCALA, fill=COR_DE_FUNDO)
    desenho.text((chip_x + margem - esquerda, chip_y - topo), rotulo,
                 font=fonte, fill=COR_DO_TEXTO)
    return img.resize((LARGURA, ALTURA), Image.LANCZOS)


def _registar_classe():
    if _classe[0]:
        return True
    instancia = _kernel32.GetModuleHandleW(None)
    classe = _WNDCLASSW()
    classe.style = 0
    classe.lpfnWndProc = _WNDPROC(_ENDERECO_DO_DEFWNDPROC)
    classe.cbClsExtra = 0
    classe.cbWndExtra = 0
    classe.hInstance = instancia
    classe.lpszClassName = NOME_DA_CLASSE
    if not _user32.RegisterClassW(ctypes.byref(classe)):
        raise OSError("RegisterClassW recusou a classe do ponteiro")
    _classe[0] = instancia
    return True


def _criar():
    _registar_classe()
    ex = (WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW
          | WS_EX_NOACTIVATE | WS_EX_TOPMOST)
    hwnd = _user32.CreateWindowExW(ex, NOME_DA_CLASSE, "AxioCursor", WS_POPUP,
                                   0, 0, LARGURA, ALTURA, None, None, _classe[0], None)
    if not hwnd:
        raise OSError("CreateWindowExW recusou a janela do ponteiro")
    _user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
    return hwnd


def _pintar(hwnd, imagem, x, y):
    largura, altura = imagem.size
    dados = imagem.tobytes("raw", "BGRA")
    tela = _user32.GetDC(None)
    memoria = _gdi32.CreateCompatibleDC(tela)
    info = _BITMAPINFO()
    info.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
    info.bmiHeader.biWidth = largura
    info.bmiHeader.biHeight = -altura
    info.bmiHeader.biPlanes = 1
    info.bmiHeader.biBitCount = 32
    info.bmiHeader.biCompression = BI_RGB
    bits = ctypes.c_void_p()
    mapa = _gdi32.CreateDIBSection(tela, ctypes.byref(info), DIB_RGB_COLORS,
                                   ctypes.byref(bits), None, 0)
    try:
        ctypes.memmove(bits, dados, len(dados))
        anterior = _gdi32.SelectObject(memoria, mapa)
        destino = wintypes.POINT(int(x), int(y))
        tamanho = wintypes.SIZE(int(largura), int(altura))
        origem = wintypes.POINT(0, 0)
        mistura = _BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
        pintou = bool(_user32.UpdateLayeredWindow(
            hwnd, tela, ctypes.byref(destino), ctypes.byref(tamanho),
            memoria, ctypes.byref(origem), 0, ctypes.byref(mistura), ULW_ALPHA))
        _gdi32.SelectObject(memoria, anterior)
        return pintou
    finally:
        if mapa:
            _gdi32.DeleteObject(mapa)
        if memoria:
            _gdi32.DeleteDC(memoria)
        if tela:
            _user32.ReleaseDC(None, tela)


def estado():
    """O que cada janela do ponteiro diz de si ao Win32: existe, esta visivel e onde."""
    with _trava:
        saida = []
        for nome, entrada in _janelas.items():
            hwnd = int(entrada.get("hwnd") or 0)
            vivo = bool(hwnd) and bool(_user32.IsWindow(hwnd))
            caixa = None
            if vivo:
                caixa_bruta = wintypes.RECT()
                _user32.GetWindowRect(hwnd, ctypes.byref(caixa_bruta))
                caixa = [int(caixa_bruta.left), int(caixa_bruta.top),
                         int(caixa_bruta.right - caixa_bruta.left),
                         int(caixa_bruta.bottom - caixa_bruta.top)]
            saida.append({
                "nome": nome,
                "vivo": vivo,
                "visivel": bool(_user32.IsWindowVisible(hwnd)) if vivo else False,
                "caixa": caixa,
            })
        return saida


def desenhar(cursores, janela):
    """Pinta um pino por agente sobre a janela do editor. Devolve False se nao der."""
    desenhou = True
    try:
        base_x = int((janela or {}).get("x") or 0)
        base_y = int((janela or {}).get("y") or 0)
        largura = int((janela or {}).get("largura") or 0)
        altura = int((janela or {}).get("altura") or 0)
    except (TypeError, ValueError):
        return False
    if largura < 80 or altura < 80:
        return False
    with _trava:
        vistos = set()
        for cursor in cursores or []:
            nome = str((cursor or {}).get("nome") or "").strip()
            if not nome:
                continue
            vistos.add(nome)
            entrada = _janelas.get(nome)
            if not entrada or not _user32.IsWindow(entrada["hwnd"]):
                try:
                    entrada = {"hwnd": _criar(), "assinatura": None, "imagem": None}
                except Exception:
                    continue
                _janelas[nome] = entrada
            assinatura = (str(cursor.get("cor") or ""), nome)
            if entrada["assinatura"] != assinatura or entrada["imagem"] is None:
                entrada["imagem"] = _pintura(nome, cursor.get("cor"))
                entrada["assinatura"] = assinatura
            try:
                px = base_x + float(cursor.get("x") or 0.0) * largura
                py = base_y + float(cursor.get("y") or 0.0) * altura
            except (TypeError, ValueError):
                continue
            if not _user32.IsWindowVisible(entrada["hwnd"]):
                _user32.ShowWindow(entrada["hwnd"], SW_SHOWNOACTIVATE)
            if not _pintar(entrada["hwnd"], entrada["imagem"],
                           round(px - PINO[0]), round(py - PINO[1])):
                desenhou = False
        for nome, entrada in list(_janelas.items()):
            if nome in vistos:
                continue
            if _user32.IsWindow(entrada["hwnd"]):
                _user32.ShowWindow(entrada["hwnd"], SW_HIDE)
        return desenhou


def limpar():
    with _trava:
        for entrada in _janelas.values():
            try:
                if _user32.IsWindow(entrada["hwnd"]):
                    _user32.ShowWindow(entrada["hwnd"], SW_HIDE)
            except Exception:
                pass
