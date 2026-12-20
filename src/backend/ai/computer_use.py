import base64
import ctypes
import io
import json
import logging
import time
import webbrowser
from threading import Lock

from src.backend.ai.deepseek import get_deepseek_client
from src.backend.ai.gemini import get_gemini_client_estudio
from src.backend.state import emit_event

logging.getLogger("google.genai").setLevel(logging.ERROR)

MODELO_COMPUTADOR = "gemini-3.8-flash"
MODELO_COMPUTADOR_DEEPSEEK = "deepseek-flash"
SCREEN_WIDTH = 1440
SCREEN_HEIGHT = 900
TURN_LIMIT_PADRAO = 8
MAX_IMAGENS_NO_HISTORICO = 3
CAPTURA_QUALIDADE = 80

_lock = Lock()

_agente = {
    "motor": None,
    "desktop": False,
    "tela_tam": None,
    "playwright": None,
    "browser": None,
    "context": None,
    "page": None,
    "interaction_id": None,
    "objetivo": None,
    "url_atual": "",
    "pendencia": None,
    "historico_ds": None,
    "resposta_ds": None,
}


def _ferramenta_computador():
    return {
        "type": "computer_use",
        "environment": "browser",
        "enable_prompt_injection_detection": True,
    }


def _captura_jpeg(page):
    return page.screenshot(type="jpeg", quality=CAPTURA_QUALIDADE)


_CARACTERES_DE_TECLA = "+^%~(){}"
_MODIFICADORES_DE_TECLA = {"ctrl": "^", "control": "^", "alt": "%", "shift": "+"}
_TECLAS_COM_WIN = {"win", "windows", "super", "meta", "lwin"}
_NOMES_DE_TECLA_DESKTOP = {
    "enter": "ENTER", "return": "ENTER", "tab": "TAB",
    "esc": "ESC", "escape": "ESC", "space": "SPACE",
    "backspace": "BACKSPACE", "delete": "DELETE", "del": "DELETE",
    "insert": "INSERT", "home": "HOME", "end": "END",
    "pageup": "PGUP", "pagedown": "PGDN",
    "up": "UP", "down": "DOWN", "left": "LEFT", "right": "RIGHT",
    "arrowup": "UP", "arrowdown": "DOWN", "arrowleft": "LEFT", "arrowright": "RIGHT",
    "f1": "F1", "f2": "F2", "f3": "F3", "f4": "F4", "f5": "F5", "f6": "F6",
    "f7": "F7", "f8": "F8", "f9": "F9", "f10": "F10", "f11": "F11", "f12": "F12",
}


def _rato_desktop():
    from pywinauto import mouse
    return mouse


def _teclado_desktop():
    from pywinauto import keyboard
    return keyboard


def _literal_teclado(texto):
    return "".join("{" + c + "}" if c in _CARACTERES_DE_TECLA else c for c in str(texto))


def _tecla_para_send_keys(tecla):
    bruto = str(tecla or "").strip()
    if not bruto or "{" in bruto:
        return bruto
    tokens = [t.strip() for t in bruto.split("+")]
    modificadores = ""
    com_win = False
    while len(tokens) > 1:
        baixo = tokens[0].lower()
        if baixo in _MODIFICADORES_DE_TECLA:
            modificadores += _MODIFICADORES_DE_TECLA[baixo]
        elif baixo in _TECLAS_COM_WIN:
            com_win = True
        else:
            break
        tokens.pop(0)
    if not tokens:
        return bruto
    resto = tokens[-1]
    nome = _NOMES_DE_TECLA_DESKTOP.get(resto.lower())
    if nome:
        corpo = modificadores + "{" + nome + "}"
    elif len(resto) == 1:
        corpo = modificadores + resto
    elif len(tokens) == 1 and not modificadores:
        corpo = bruto
    else:
        corpo = modificadores + "{" + resto.upper() + "}"
    if com_win:
        return "{VK_LWIN down}" + corpo + "{VK_LWIN up}"
    return corpo


def _capturar_desktop():
    from PIL import ImageGrab
    imagem = ImageGrab.grab()
    if imagem.mode not in ("RGB", "L"):
        imagem = imagem.convert("RGB")
    return imagem


def _jpeg_da_imagem(imagem):
    buffer = io.BytesIO()
    imagem.save(buffer, format="JPEG", quality=CAPTURA_QUALIDADE)
    return buffer.getvalue()


def _escala_do_desktop(tamanho):
    try:
        logica = (ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1))
    except Exception:
        return 1.0
    if logica[0] and tamanho and tamanho[0] != logica[0]:
        return logica[0] / float(tamanho[0])
    return 1.0


def _ponto_real(x, y):
    tamanho = _agente.get("tela_tam") or (SCREEN_WIDTH, SCREEN_HEIGHT)
    escala = _escala_do_desktop(tamanho)
    return int(round(float(x or 0) * escala)), int(round(float(y or 0) * escala))


def _recortar_zoom(args):
    imagem = _capturar_desktop()
    largura, altura = imagem.size
    x = max(0, min(int(args.get("x") or 0), largura - 1))
    y = max(0, min(int(args.get("y") or 0), altura - 1))
    w = max(1, min(int(args.get("width") or 800), largura - x))
    h = max(1, min(int(args.get("height") or 450), altura - y))
    recorte = imagem.crop((x, y, x + w, y + h))
    return (
        {"ok": True, "zoom": [x, y, w, h],
         "aviso": f"recorte de ({x},{y}) {w}x{h} - as coordenadas da tela real sao (px+{x}, py+{y})"},
        _jpeg_da_imagem(recorte),
    )


def _executar_acao_desktop(nome, args):
    rato = _rato_desktop()
    teclado = _teclado_desktop()
    nome = (nome or "").lower()
    if nome in ("screenshot", "done"):
        return {"ok": True}
    if nome == "click":
        x, y = _ponto_real(args.get("x"), args.get("y"))
        rato.click(coords=(x, y), button=(args.get("button") or "left"))
    elif nome == "double_click":
        x, y = _ponto_real(args.get("x"), args.get("y"))
        rato.double_click(coords=(x, y), button="left")
    elif nome == "type_text":
        x, y = args.get("x"), args.get("y")
        if x is not None and y is not None:
            px, py = _ponto_real(x, y)
            rato.click(coords=(px, py))
            time.sleep(0.15)
        if args.get("clear_first", True):
            teclado.send_keys("^a")
            time.sleep(0.05)
            teclado.send_keys("{BACKSPACE}")
            time.sleep(0.05)
        teclado.send_keys(
            _literal_teclado(args.get("text", "")), with_spaces=True, with_tabs=True, with_newlines=True
        )
        if args.get("press_enter"):
            teclado.send_keys("{ENTER}")
    elif nome == "press_key":
        teclado.send_keys(_tecla_para_send_keys(args.get("key", "")))
    elif nome == "key_combo":
        teclado.send_keys(_tecla_para_send_keys(args.get("keys", "")))
    elif nome == "scroll":
        x, y = args.get("x"), args.get("y")
        px, py = _ponto_real(x, y) if x is not None and y is not None else (None, None)
        if px is not None:
            rato.move(coords=(px, py))
        amount = int(args.get("amount") or 400)
        direction = (args.get("direction") or "down").lower()
        passos = max(1, int(round(amount / 100.0)))
        if direction in ("up", "down"):
            rato.scroll(coords=(px or 0, py or 0), wheel_dist=passos if direction == "up" else -passos)
        else:
            delta = ctypes.c_long(passos * 120 * (1 if direction == "right" else -1))
            ctypes.windll.user32.mouse_event(0x01000, 0, 0, delta, 0)
    elif nome == "move":
        x, y = _ponto_real(args.get("x"), args.get("y"))
        rato.move(coords=(x, y))
    elif nome == "drag":
        fx, fy = _ponto_real(args.get("from_x"), args.get("from_y"))
        tx, ty = _ponto_real(args.get("to_x"), args.get("to_y"))
        rato.move(coords=(fx, fy))
        time.sleep(0.05)
        rato.press(button="left", coords=(fx, fy))
        passos = 16
        for i in range(1, passos + 1):
            rato.move(coords=(int(round(fx + (tx - fx) * i / passos)), int(round(fy + (ty - fy) * i / passos))))
            time.sleep(0.015)
        rato.release(button="left", coords=(tx, ty))
    elif nome == "navigate":
        webbrowser.open(args.get("url", ""))
    elif nome == "go_back":
        teclado.send_keys("%{LEFT}")
    elif nome == "go_forward":
        teclado.send_keys("%{RIGHT}")
    elif nome == "wait":
        time.sleep(min(max(float(args.get("seconds", 1) or 1), 0.0), 10.0))
    else:
        return {"ok": False, "error": f"acao nao tratada: {nome}"}
    time.sleep(0.25)
    return {"ok": True}


def _chamar_interacoes(entrada, previous_interaction_id=None, max_tentativas=3):
    cliente = get_gemini_client_estudio()
    ultimo_erro = None
    for tentativa in range(max_tentativas):
        try:
            kwargs = {
                "model": MODELO_COMPUTADOR,
                "input": entrada,
                "tools": [_ferramenta_computador()],
            }
            if previous_interaction_id:
                kwargs["previous_interaction_id"] = previous_interaction_id
            return cliente.interactions.create(**kwargs)
        except Exception as e:
            codigo = getattr(e, "status_code", None)
            permanente = codigo is not None and 400 <= codigo < 500 and codigo != 429
            if permanente:
                raise
            ultimo_erro = e
            if tentativa < max_tentativas - 1:
                time.sleep(2 ** (tentativa + 1))
    raise ultimo_erro


def _denormalizar_x(x):
    return int((x or 0) / 1000 * SCREEN_WIDTH)


def _denormalizar_y(y):
    return int((y or 0) / 1000 * SCREEN_HEIGHT)


def _executar_acao(page, fname, args):
    fname = (fname or "").lower()
    if fname in ("open_web_browser", "open_app", "take_screenshot"):
        return {"ok": True}

    if fname in ("click", "click_at"):
        page.mouse.click(_denormalizar_x(args.get("x")), _denormalizar_y(args.get("y")))
    elif fname == "double_click":
        page.mouse.dblclick(_denormalizar_x(args.get("x")), _denormalizar_y(args.get("y")))
    elif fname == "triple_click":
        x, y = _denormalizar_x(args.get("x")), _denormalizar_y(args.get("y"))
        for _ in range(3):
            page.mouse.click(x, y)
    elif fname == "middle_click":
        page.mouse.click(_denormalizar_x(args.get("x")), _denormalizar_y(args.get("y")), button="middle")
    elif fname == "right_click":
        page.mouse.click(_denormalizar_x(args.get("x")), _denormalizar_y(args.get("y")), button="right")
    elif fname == "mouse_down":
        page.mouse.move(_denormalizar_x(args.get("x")), _denormalizar_y(args.get("y")))
        page.mouse.down()
    elif fname == "mouse_up":
        page.mouse.move(_denormalizar_x(args.get("x")), _denormalizar_y(args.get("y")))
        page.mouse.up()
    elif fname in ("move", "hover_at"):
        page.mouse.move(_denormalizar_x(args.get("x")), _denormalizar_y(args.get("y")))
    elif fname == "long_press":
        page.mouse.move(_denormalizar_x(args.get("x")), _denormalizar_y(args.get("y")))
        page.mouse.down()
        time.sleep(args.get("seconds", 2))
        page.mouse.up()
    elif fname in ("type", "type_text_at"):
        texto = args.get("text", "")
        if args.get("x") is not None and args.get("y") is not None:
            page.mouse.click(_denormalizar_x(args.get("x")), _denormalizar_y(args.get("y")))
        if args.get("clear_before_typing", True):
            page.keyboard.press("Control+A")
            page.keyboard.press("Backspace")
        page.keyboard.type(texto)
        if args.get("press_enter"):
            page.keyboard.press("Enter")
    elif fname == "navigate":
        page.goto(args.get("url", ""))
    elif fname == "go_back":
        page.go_back()
    elif fname == "go_forward":
        page.go_forward()
    elif fname == "wait":
        time.sleep(args.get("seconds", 1))
    elif fname == "wait_5_seconds":
        time.sleep(5)
    elif fname == "press_key":
        page.keyboard.press(args.get("key", ""))
    elif fname == "key_down":
        page.keyboard.down(args.get("key", ""))
    elif fname == "key_up":
        page.keyboard.up(args.get("key", ""))
    elif fname in ("shortcut", "tecla de atalho"):
        keys = args.get("keys") or []
        if isinstance(keys, str):
            keys = [keys]
        page.keyboard.press("+".join(keys))
    elif fname == "key_combination":
        page.keyboard.press(args.get("keys", ""))
    elif fname == "drag_and_drop":
        sx = args.get("start_x") if args.get("start_x") is not None else args.get("x")
        sy = args.get("start_y") if args.get("start_y") is not None else args.get("y")
        ex = args.get("end_x") if args.get("end_x") is not None else args.get("destination_x")
        ey = args.get("end_y") if args.get("end_y") is not None else args.get("destination_y")
        page.mouse.move(_denormalizar_x(sx), _denormalizar_y(sy))
        page.mouse.down()
        page.mouse.move(_denormalizar_x(ex), _denormalizar_y(ey))
        page.mouse.up()
    elif fname == "scroll":
        page.mouse.move(_denormalizar_x(args.get("x")), _denormalizar_y(args.get("y")))
        magnitude = args.get("magnitude_in_pixels") or args.get("magnitude") or 300
        direction = args.get("direction", "down")
        dx = dy = 0
        if direction == "down":
            dy = magnitude
        elif direction == "up":
            dy = -magnitude
        elif direction == "right":
            dx = magnitude
        elif direction == "left":
            dx = -magnitude
        page.mouse.wheel(dx, dy)
    elif fname in ("scroll_document", "scroll_at"):
        if fname == "scroll_at":
            page.mouse.move(_denormalizar_x(args.get("x")), _denormalizar_y(args.get("y")))
        magnitude = args.get("magnitude", 800)
        direction = args.get("direction", "down")
        page.mouse.wheel(0, magnitude if direction == "down" else -magnitude)
    else:
        return {"ok": False, "error": f"funcao nao tratada: {fname}"}

    try:
        page.wait_for_load_state(timeout=5000)
    except Exception:
        pass
    return {"ok": True}


_FERRAMENTAS_DEEPSEEK = [
    {
        "type": "function",
        "name": "click",
        "description": "Clica com o mouse nas coordenadas (x, y) em pixels da captura da tela (o tamanho esta no texto inicial da tarefa: x de 0 a largura-1, y de 0 a altura-1).",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "pixels a partir da borda esquerda"},
                "y": {"type": "integer", "description": "pixels a partir do topo"},
                "button": {"type": "string", "enum": ["left", "right", "middle"], "description": "botao do mouse; padrao left"},
            },
            "required": ["x", "y"],
        },
    },
    {
        "type": "function",
        "name": "double_click",
        "description": "Da dois cliques rapidos com o mouse nas coordenadas (x, y) em pixels da tela.",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "pixels a partir da borda esquerda"},
                "y": {"type": "integer", "description": "pixels a partir do topo"},
            },
            "required": ["x", "y"],
        },
    },
    {
        "type": "function",
        "name": "type_text",
        "description": "Digita um texto. Se x e y forem informados, clica nesse ponto antes de digitar. Por padrao limpa o campo (Control+A + Backspace) antes; use clear_first=false para acrescentar.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "texto a digitar"},
                "x": {"type": "integer", "description": "pixels a partir da esquerda (opcional)"},
                "y": {"type": "integer", "description": "pixels a partir do topo (opcional)"},
                "clear_first": {"type": "boolean", "description": "limpa o campo antes de digitar; padrao true"},
                "press_enter": {"type": "boolean", "description": "pressiona Enter depois de digitar; padrao false"},
            },
            "required": ["text"],
        },
    },
    {
        "type": "function",
        "name": "press_key",
        "description": "Pressiona uma tecla, ex: Enter, Tab, Escape, Backspace, ArrowDown, ArrowUp, PageDown.",
        "parameters": {
            "type": "object",
            "properties": {"key": {"type": "string", "description": "nome da tecla"}},
            "required": ["key"],
        },
    },
    {
        "type": "function",
        "name": "key_combo",
        "description": "Pressiona uma combinacao de teclas, ex: 'Control+A', 'Control+C', 'Control+V', 'Shift+Tab'.",
        "parameters": {
            "type": "object",
            "properties": {"keys": {"type": "string", "description": "teclas unidas por +"}},
            "required": ["keys"],
        },
    },
    {
        "type": "function",
        "name": "scroll",
        "description": "Rola a pagina na direcao indicada (up, down, left, right) por amount pixels. Se x e y forem informados, posiciona o mouse nesse ponto antes.",
        "parameters": {
            "type": "object",
            "properties": {
                "direction": {"type": "string", "enum": ["up", "down", "left", "right"], "description": "direcao da rolagem"},
                "amount": {"type": "integer", "description": "quantidade em pixels; padrao 400"},
                "x": {"type": "integer", "description": "pixels a partir da esquerda (opcional)"},
                "y": {"type": "integer", "description": "pixels a partir do topo (opcional)"},
            },
            "required": ["direction"],
        },
    },
    {
        "type": "function",
        "name": "move",
        "description": "Move o mouse para as coordenadas (x, y) em pixels da tela, sem clicar.",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "pixels a partir da borda esquerda"},
                "y": {"type": "integer", "description": "pixels a partir do topo"},
            },
            "required": ["x", "y"],
        },
    },
    {
        "type": "function",
        "name": "drag",
        "description": "Arrasta o mouse de (from_x, from_y) ate (to_x, to_y), em pixels da tela, segurando o botao esquerdo.",
        "parameters": {
            "type": "object",
            "properties": {
                "from_x": {"type": "integer", "description": "pixels a partir da esquerda"},
                "from_y": {"type": "integer", "description": "pixels a partir do topo"},
                "to_x": {"type": "integer", "description": "pixels a partir da esquerda"},
                "to_y": {"type": "integer", "description": "pixels a partir do topo"},
            },
            "required": ["from_x", "from_y", "to_x", "to_y"],
        },
    },
    {
        "type": "function",
        "name": "zoom",
        "description": "Recorta uma regiao da tela (x, y, width, height em pixels da captura) e devolve a imagem ampliada, para ler texto pequeno (item de menu, campo, titulo). O recorte mantem as coordenadas da tela real: some x e y ao ponto onde quer clicar dentro do recorte.",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "pixels a partir da esquerda"},
                "y": {"type": "integer", "description": "pixels a partir do topo"},
                "width": {"type": "integer", "description": "largura do recorte; padrao 800"},
                "height": {"type": "integer", "description": "altura do recorte; padrao 450"},
            },
            "required": ["x", "y"],
        },
    },
    {
        "type": "function",
        "name": "navigate",
        "description": "Abre um endereco (URL) no navegador.",
        "parameters": {
            "type": "object",
            "properties": {"url": {"type": "string", "description": "endereco completo http(s)://..."}},
            "required": ["url"],
        },
    },
    {
        "type": "function",
        "name": "go_back",
        "description": "Volta para a pagina anterior do historico do navegador.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "go_forward",
        "description": "Avanca para a proxima pagina do historico do navegador.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "wait",
        "description": "Espera alguns segundos (maximo 10) para a pagina carregar ou uma animacao terminar.",
        "parameters": {
            "type": "object",
            "properties": {"seconds": {"type": "number", "description": "segundos a esperar; padrao 1"}},
        },
    },
    {
        "type": "function",
        "name": "screenshot",
        "description": "Tira uma nova captura da tela atual sem executar acao nenhuma.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "type": "function",
        "name": "done",
        "description": "Encerra a tarefa e devolve um resumo do que foi feito e do resultado visto na tela.",
        "parameters": {
            "type": "object",
            "properties": {"summary": {"type": "string", "description": "resumo final da tarefa e do resultado"}},
            "required": ["summary"],
        },
    },
]


def _texto_do_objetivo(objetivo, desktop=False, tamanho=None):
    if desktop:
        largura, altura = tamanho or (SCREEN_WIDTH, SCREEN_HEIGHT)
        return (
            "Voce controla a TELA DO COMPUTADOR (Windows, tela principal) com "
            f"{largura}x{altura} pixels - qualquer janela ou programa aberto pode ser operado. "
            "Use as ferramentas de click, double_click, type_text, press_key, key_combo, scroll, drag e move "
            "com coordenadas em pixels da captura (0,0 no canto superior esquerdo da tela). "
            "Cada acao devolve uma nova captura da tela: olhe a captura antes de cada passo e confirme o efeito "
            "da acao anterior. Antes de clicar, localize o alvo na imagem e clique no centro dele. "
            "Para LER texto pequeno (itens de menu, campos, titulos) chame zoom(x, y, width, height): vem o "
            "recorte ampliado e as coordenadas desse recorte continuam em pixels da tela real "
            "(some x e y do canto do recorte ao ponto onde quer clicar). "
            "Se um menu nao abriu, olhe de novo antes de repetir. "
            "Quando a tarefa estiver concluida, chame a ferramenta done com um resumo do resultado.\n\n"
            f"Tarefa: {objetivo}"
        )
    return (
        "Voce controla um navegador Chromium numa tela de 1440x900 pixels. "
        "Use as ferramentas de click, type_text, press_key, scroll e outras com coordenadas em pixels da tela real "
        "(a captura devolvida tem 1440x900 pixels). Cada acao devolve uma nova captura de tela. "
        "Olhe a captura antes de cada passo e confirme o efeito da acao anterior. "
        "Quando a tarefa estiver concluida, chame a ferramenta done com um resumo do resultado.\n\n"
        f"Tarefa: {objetivo}"
    )


def _chamar_deepseek(historico, max_tentativas=3):
    cliente = get_deepseek_client()
    ultimo_erro = None
    for tentativa in range(max_tentativas):
        try:
            return cliente.responses.create(
                model=MODELO_COMPUTADOR_DEEPSEEK,
                input=list(historico),
                tools=_FERRAMENTAS_DEEPSEEK,
                reasoning={"effort": "none"},
            )
        except Exception as e:
            codigo = getattr(e, "status_code", None)
            permanente = codigo is not None and 400 <= codigo < 500 and codigo != 429
            if permanente:
                raise
            ultimo_erro = e
            if tentativa < max_tentativas - 1:
                time.sleep(2 ** (tentativa + 1))
    raise ultimo_erro


def _executar_acao_deepseek(page, nome, args):
    nome = (nome or "").lower()
    if nome in ("screenshot", "done"):
        return {"ok": True}
    if nome == "click":
        page.mouse.click(int(args.get("x", 0)), int(args.get("y", 0)), button=(args.get("button") or "left"))
    elif nome == "double_click":
        page.mouse.dblclick(int(args.get("x", 0)), int(args.get("y", 0)))
    elif nome == "type_text":
        x, y = args.get("x"), args.get("y")
        if x is not None and y is not None:
            page.mouse.click(int(x), int(y))
        if args.get("clear_first", True):
            page.keyboard.press("Control+A")
            page.keyboard.press("Backspace")
        page.keyboard.type(args.get("text", ""))
        if args.get("press_enter"):
            page.keyboard.press("Enter")
    elif nome == "press_key":
        page.keyboard.press(args.get("key", ""))
    elif nome == "key_combo":
        page.keyboard.press(args.get("keys", ""))
    elif nome == "scroll":
        x, y = args.get("x"), args.get("y")
        if x is not None and y is not None:
            page.mouse.move(int(x), int(y))
        amount = int(args.get("amount") or 400)
        direction = (args.get("direction") or "down").lower()
        dx = -amount if direction == "left" else (amount if direction == "right" else 0)
        dy = -amount if direction == "up" else (amount if direction == "down" else 0)
        page.mouse.wheel(dx, dy)
    elif nome == "move":
        page.mouse.move(int(args.get("x", 0)), int(args.get("y", 0)))
    elif nome == "drag":
        page.mouse.move(int(args.get("from_x", 0)), int(args.get("from_y", 0)))
        page.mouse.down()
        page.mouse.move(int(args.get("to_x", 0)), int(args.get("to_y", 0)), steps=12)
        page.mouse.up()
    elif nome == "navigate":
        page.goto(args.get("url", ""))
    elif nome == "go_back":
        page.go_back()
    elif nome == "go_forward":
        page.go_forward()
    elif nome == "wait":
        time.sleep(min(max(float(args.get("seconds", 1)), 0.0), 10.0))
    else:
        return {"ok": False, "error": f"acao nao tratada: {nome}"}

    try:
        page.wait_for_load_state(timeout=4000)
    except Exception:
        pass
    return {"ok": True}


def _podar_imagens_do_historico(historico, manter=MAX_IMAGENS_NO_HISTORICO):
    vistas = 0
    for item in reversed(historico):
        if not isinstance(item, dict) or item.get("type") != "function_call_output":
            continue
        saida = item.get("output")
        if not isinstance(saida, list):
            continue
        if not any(isinstance(p, dict) and p.get("type") == "input_image" for p in saida):
            continue
        vistas += 1
        if vistas > manter:
            item["output"] = [p for p in saida if not (isinstance(p, dict) and p.get("type") == "input_image")]


def _textos_da_interacao(interacao):
    textos = []
    for passo in getattr(interacao, "steps", []) or []:
        if getattr(passo, "type", None) == "model_output":
            for bloco in getattr(passo, "content", []) or []:
                if getattr(bloco, "type", None) == "text" and getattr(bloco, "text", None):
                    textos.append(bloco.text)
    return "\n".join(textos).strip()


def _encerrar(silencioso=False):
    try:
        if _agente.get("browser") is not None:
            _agente["browser"].close()
    except Exception:
        pass
    try:
        if _agente.get("playwright") is not None:
            _agente["playwright"].stop()
    except Exception:
        pass
    _agente.update({
        "motor": None,
        "desktop": False,
        "tela_tam": None,
        "playwright": None,
        "browser": None,
        "context": None,
        "page": None,
        "interaction_id": None,
        "objetivo": None,
        "url_atual": "",
        "pendencia": None,
        "historico_ds": None,
        "resposta_ds": None,
    })
    return "" if silencioso else "Sessao de uso do computador encerrada."


def _rodar_loop(interacao):
    for turno in range(1, TURN_LIMIT_PADRAO + 1):
        page = _agente["page"]
        emit_event("status", message=f"Uso do computador: turno {turno}")

        chamadas = [
            passo for passo in getattr(interacao, "steps", []) or []
            if getattr(passo, "type", None) == "function_call"
        ]
        if not chamadas:
            textos = _textos_da_interacao(interacao)
            _encerrar(silencioso=True)
            return "Concluido: " + (textos or "tarefa finalizada.")

        resultados = []
        pendencia = None
        for call in chamadas:
            fname = call.name
            args = dict(call.arguments) if call.arguments else {}
            decisao = (args.get("safety_decision") or {})
            if decisao.get("decision") == "require_confirmation":
                pendencia = {"name": fname, "args": args, "call_id": getattr(call, "id", None)}
                break
            try:
                resultado = _executar_acao(page, fname, args)
            except Exception as e:
                resultado = {"error": str(e)}
            resultados.append((fname, getattr(call, "id", None), resultado))

        if pendencia is not None:
            _agente["pendencia"] = pendencia
            _agente["interaction_id"] = interacao.id
            explicacao = (pendencia["args"].get("safety_decision") or {}).get("explanation", "")
            return (
                "A ACAO REQUER CONFIRMACAO DO USUARIO.\n"
                f"Acao: {pendencia['name']}\n"
                f"Motivo: {explicacao or 'decisao de seguranca do modelo'}\n"
                "Pergunte ao usuario se ele autoriza. Se autorizar, chame tool_computador(acao='continuar', confirmar=True). "
                "Se recusar, chame tool_computador(acao='encerrar')."
            )

        screenshot = page.screenshot(type="png")
        respostas = []
        for fname, call_id, resultado in resultados:
            respostas.append({
                "type": "function_result",
                "name": fname,
                "call_id": call_id,
                "result": [
                    {"type": "text", "text": json.dumps({"url": page.url, **resultado})},
                    {"type": "image", "data": base64.b64encode(screenshot).decode("utf-8"), "mime_type": "image/png"},
                ],
            })

        interacao = _chamar_interacoes(respostas, previous_interaction_id=interacao.id)
        _agente["interaction_id"] = interacao.id
        _agente["url_atual"] = page.url

    _encerrar(silencioso=True)
    return f"Limite de {TURN_LIMIT_PADRAO} turnos atingido. Chame tool_computador(acao='executar') para continuar."


def _executar(objetivo, url_inicial):
    _encerrar(silencioso=True)
    get_gemini_client_estudio()
    from playwright.sync_api import sync_playwright

    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=False)
    context = browser.new_context(viewport={"width": SCREEN_WIDTH, "height": SCREEN_HEIGHT})
    page = context.new_page()

    _agente.update({
        "motor": "gemini",
        "playwright": playwright,
        "browser": browser,
        "context": context,
        "page": page,
        "interaction_id": None,
        "objetivo": objetivo,
        "url_atual": "",
        "pendencia": None,
        "historico_ds": None,
        "resposta_ds": None,
    })

    if url_inicial:
        page.goto(url_inicial)

    screenshot = page.screenshot(type="png")
    entrada = [
        {"type": "text", "text": objetivo},
        {"type": "image", "data": base64.b64encode(screenshot).decode("utf-8"), "mime_type": "image/png"},
    ]
    interacao = _chamar_interacoes(entrada)
    _agente["interaction_id"] = interacao.id
    _agente["url_atual"] = page.url
    return _rodar_loop(interacao)


def _continuar(confirmar=False):
    page = _agente.get("page")
    pendencia = _agente.get("pendencia")
    if page is None or pendencia is None or _agente.get("interaction_id") is None:
        return "Nenhuma acao pendente de confirmacao. Inicie com tool_computador(acao='executar')."
    if not confirmar:
        return "Confirmacao nao recebida. Para autorizar a acao pendente, use confirmar=True."

    fname = pendencia["name"]
    args = pendencia["args"]
    try:
        resultado = _executar_acao(page, fname, args)
    except Exception as e:
        resultado = {"error": str(e)}
    resultado["safety_acknowledgement"] = True

    screenshot = page.screenshot(type="png")
    respostas = [{
        "type": "function_result",
        "name": fname,
        "call_id": pendencia["call_id"],
        "result": [
            {"type": "text", "text": json.dumps({"url": page.url, **resultado})},
            {"type": "image", "data": base64.b64encode(screenshot).decode("utf-8"), "mime_type": "image/png"},
        ],
    }]
    _agente["pendencia"] = None
    interacao = _chamar_interacoes(respostas, previous_interaction_id=_agente["interaction_id"])
    _agente["interaction_id"] = interacao.id
    _agente["url_atual"] = page.url
    return _rodar_loop(interacao)


def _executar_deepseek(objetivo, url_inicial, desktop=False):
    _encerrar(silencioso=True)
    if desktop:
        imagem = _capturar_desktop()
        tamanho = imagem.size
        _agente.update({
            "motor": "deepseek",
            "desktop": True,
            "tela_tam": tamanho,
            "objetivo": objetivo,
            "url_atual": "",
            "pendencia": None,
            "historico_ds": None,
            "resposta_ds": None,
        })
        b64 = base64.b64encode(_jpeg_da_imagem(imagem)).decode("utf-8")
        historico = [{
            "role": "user",
            "content": [
                {"type": "input_text", "text": _texto_do_objetivo(objetivo, desktop=True, tamanho=tamanho)},
                {"type": "input_image", "image_url": f"data:image/jpeg;base64,{b64}", "detail": "high"},
            ],
        }]
        _agente["historico_ds"] = historico
        resposta = _chamar_deepseek(historico)
        _agente["resposta_ds"] = resposta
        return _rodar_loop_deepseek(resposta, historico)

    from playwright.sync_api import sync_playwright

    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=False)
    context = browser.new_context(viewport={"width": SCREEN_WIDTH, "height": SCREEN_HEIGHT})
    page = context.new_page()

    _agente.update({
        "motor": "deepseek",
        "desktop": False,
        "playwright": playwright,
        "browser": browser,
        "context": context,
        "page": page,
        "interaction_id": None,
        "objetivo": objetivo,
        "url_atual": "",
        "pendencia": None,
        "historico_ds": None,
        "resposta_ds": None,
    })

    if url_inicial:
        page.goto(url_inicial)

    captura = _captura_jpeg(page)
    b64 = base64.b64encode(captura).decode("utf-8")
    historico = [{
        "role": "user",
        "content": [
            {"type": "input_text", "text": _texto_do_objetivo(objetivo)},
            {"type": "input_image", "image_url": f"data:image/jpeg;base64,{b64}", "detail": "high"},
        ],
    }]
    _agente["historico_ds"] = historico
    resposta = _chamar_deepseek(historico)
    _agente["resposta_ds"] = resposta
    _agente["url_atual"] = page.url
    return _rodar_loop_deepseek(resposta, historico)


def _rodar_loop_deepseek(resposta, historico):
    for turno in range(1, TURN_LIMIT_PADRAO + 1):
        desktop = bool(_agente.get("desktop"))
        page = None if desktop else _agente["page"]
        emit_event("status", message=f"Uso do computador (DeepSeek): turno {turno}")

        chamadas = [
            item for item in (getattr(resposta, "output", None) or [])
            if getattr(item, "type", None) == "function_call"
        ]
        texto = (getattr(resposta, "output_text", "") or "").strip()
        if not chamadas:
            _encerrar(silencioso=True)
            return "Concluido: " + (texto or "tarefa finalizada.")

        resumo_final = None
        for chamada in chamadas:
            nome = getattr(chamada, "name", "") or ""
            try:
                args = json.loads(getattr(chamada, "arguments", "") or "{}")
            except Exception:
                args = {}
            if nome == "done":
                resumo_final = args.get("summary") or texto or "tarefa finalizada."
                continue
            captura = None
            if desktop:
                if nome.lower() == "zoom":
                    try:
                        resultado, captura = _recortar_zoom(args)
                    except Exception as e:
                        resultado = {"ok": False, "error": str(e)}
                else:
                    try:
                        resultado = _executar_acao_desktop(nome, args)
                    except Exception as e:
                        resultado = {"ok": False, "error": str(e)}
                if captura is None:
                    captura = _jpeg_da_imagem(_capturar_desktop())
                contexto = {"tela": "desktop"}
            else:
                try:
                    resultado = _executar_acao_deepseek(page, nome, args)
                except Exception as e:
                    resultado = {"ok": False, "error": str(e)}
                captura = _captura_jpeg(page)
                contexto = {"url": page.url}
            b64 = base64.b64encode(captura).decode("utf-8")
            historico.append({
                "type": "function_call",
                "call_id": getattr(chamada, "call_id", None),
                "name": nome,
                "arguments": getattr(chamada, "arguments", "") or "{}",
            })
            historico.append({
                "type": "function_call_output",
                "call_id": getattr(chamada, "call_id", None),
                "output": [
                    {"type": "input_text", "text": json.dumps({**contexto, **resultado})},
                    {"type": "input_image", "image_url": f"data:image/jpeg;base64,{b64}", "detail": "high"},
                ],
            })

        if resumo_final is not None:
            _encerrar(silencioso=True)
            return "Concluido: " + resumo_final

        _podar_imagens_do_historico(historico)
        _agente["historico_ds"] = historico
        if not desktop:
            _agente["url_atual"] = page.url
        resposta = _chamar_deepseek(historico)
        _agente["resposta_ds"] = resposta

    _agente["historico_ds"] = historico
    _agente["resposta_ds"] = resposta
    return (f"Limite de {TURN_LIMIT_PADRAO} turnos atingido. Chame tool_computador(acao='continuar') "
            "para retomar de onde parou.")


def _continuar_deepseek():
    resposta = _agente.get("resposta_ds")
    historico = _agente.get("historico_ds")
    if resposta is None or not historico:
        return "Nenhuma tarefa pendente. Inicie com tool_computador(acao='executar')."
    return _rodar_loop_deepseek(resposta, historico)


def executar_computador(objetivo, acao="executar", url_inicial="", confirmar=False, use_deepseek=False, ai_model="gemini", tela=""):
    with _lock:
        try:
            if acao == "encerrar":
                return _encerrar()
            if acao == "continuar":
                if _agente.get("motor") == "deepseek":
                    return _continuar_deepseek()
                return _continuar(confirmar=bool(confirmar))
            if not objetivo.strip():
                return "Forneca o 'objetivo' da tarefa."
            modo = str(tela or "").strip().lower()
            if modo in ("desktop", "tela", "windows", "janela"):
                modo = "desktop"
            elif modo in ("browser", "navegador", "chromium"):
                modo = "browser"
            else:
                modo = "browser" if url_inicial else ("desktop" if (use_deepseek and ai_model != "deepseek-v4-pro") else "browser")
            if use_deepseek and ai_model != "deepseek-v4-pro":
                return _executar_deepseek(objetivo, url_inicial, desktop=(modo == "desktop"))
            if modo == "desktop":
                return (
                    f"O modo desktop (tela do Windows) so existe no motor DeepSeek - este turno usa {ai_model}."
                    " Use tela='browser' (Chromium) ou um turno com o DeepSeek."
                )
            return _executar(objetivo, url_inicial)
        except Exception as e:
            _encerrar(silencioso=True)
            return f"ERRO no uso do computador: {str(e)}"
