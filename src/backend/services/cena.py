"""Espelha os subagentes na cena do Unreal: um marcador com o nome de cada um.

A posicao do marcador volta convertida em coordenada de tela por
WorldPosToScreenCoords, e e essa projecao que permite desenhar o ponteiro por
cima do viewport em vez de espalhar objetos pela cena.
"""

import base64
import contextvars
import ctypes
import json
import math
import os
import threading
import time
from ctypes import wintypes

from src.backend.services import mcp, mcp_cliente, ponte_preview
from src.backend.services.materiais import raiz_do_gerados

APP = "EditorToolset.EditorAppToolset"
CENA = "editor_toolset.toolsets.scene.SceneTools"
ATOR = "editor_toolset.toolsets.actor.ActorTools"
PROGRAMATICO = "editor_toolset.toolsets.programmatic.ProgrammaticToolset"

ETIQUETA = "axio_agente"
INTERVALO = 0.4
VALIDADE_DO_REGISTO = 30.0
OCIOSO_ATE_PARAR = 20
DESPEDIDA = 2.0
PARADO_ATE_SUMIR = 12.0
LEMBRANCA = 30.0
SILENCIO_ATE_ESQUECER = 90.0

CORES = ("#90a015", "#4ea1ff", "#22d3ee", "#c084fc")
MOLDURA = (0.1820, 0.1270, 0.6152, 0.6126)
DISTANCIA_DE_PRESENCA = 1600.0
ESPALHAMENTO_LATERAL = 280.0

_trava = threading.Lock()
_ativos = {}
_desejado = {}
_registo = [0.0, None]
_projecao = {"quando": 0.0, "pontos": {}, "locais": {}, "idades": {}}
_LOTE_TRAVADO = {"ate": 0.0}
_ESPACO = {"camera": None, "quando": 0.0, "tan_h": 0.0, "tan_v": 0.0, "tamanho": None}
_JANELA = {"hwnd": 0, "quando": 0.0}
_PUBLICACAO = {"quando": 0.0, "visivel": False, "cursores": 0, "motivo": "nunca publicado"}
VALIDADE_DA_CAMERA = 30.0
INTERVALO_DA_CAMERA = 10.0
INTERVALO_DA_CAMERA_OCIOSO = 30.0
FALHAS_ATE_PARAR = 12
VALIDADE_DO_HWND = 10.0
_sincronizador = None
_vigia = None
_parar = threading.Event()
_novo = threading.Event()
_AGENTE = contextvars.ContextVar("agente_na_cena", default=None)


def _rastrear(**campos):
    try:
        destino = os.path.join(os.path.dirname(raiz_do_gerados()), "_rastreio_cursores.jsonl")
        with open(destino, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time(), 3), **campos}, ensure_ascii=False, default=str) + "\n")
    except Exception:
        pass


def definir_agente(nome):
    _AGENTE.set(str(nome or "").strip()[:40] or None)
    _rastrear(etapa="agente-definido", agente=_AGENTE.get())


def _registro_do_unreal():
    agora = time.monotonic()
    with _trava:
        if _registo[1] is not None and agora - _registo[0] < VALIDADE_DO_REGISTO:
            return _registo[1]
    achado = None
    for servidor in mcp.listar_instalados():
        rotulo = f"{servidor.get('titulo') or ''} {servidor.get('nome') or ''}".lower()
        if "unreal" in rotulo:
            achado = servidor
            break
    if not achado:
        raise RuntimeError("nao ha MCP do Unreal instalado (Configuracoes -> MCP)")
    with _trava:
        _registo[0], _registo[1] = agora, achado
    return achado


def _chamar(conjunto, ferramenta, argumentos=None):
    resultado = mcp_cliente.chamar(
        _registro_do_unreal(),
        "call_tool",
        {"toolset_name": conjunto, "tool_name": ferramenta, "arguments": argumentos or {}},
    )
    texto = "".join(
        bloco.get("text") or ""
        for bloco in (resultado or {}).get("content") or []
        if bloco.get("type") == "text"
    )
    if (resultado or {}).get("isError"):
        raise RuntimeError((texto.strip() or f"{ferramenta} recusou")[:300])
    if not texto.strip():
        return {}
    try:
        return json.loads(texto)
    except ValueError:
        return {"cru": texto}



class _Alca:
    """So o handle - e tudo o que as verificacoes baratas do Win32 precisam."""

    def __init__(self, hwnd):
        self.handle = int(hwnd)


def _janela_do_unreal():
    """A janela do editor, com o handle guardado.

    Procurar a janela pelo titulo custa uma varredura do UI Automation (segundos,
    e as vezes quatro). No laco do ponteiro isso e o ciclo inteiro. O handle fica
    guardado e cada ciclo so faz as perguntas baratas do Win32; a procura so
    volta a correr quando ele morre ou a cada VALIDADE_DO_HWND segundos.
    """
    from src.backend.tools import janelas  # import-local: services nao pode depender de tools no topo (dependencia invertida)

    agora = time.monotonic()
    with _trava:
        hwnd = int(_JANELA["hwnd"] or 0)
        quando = _JANELA["quando"]
    expirou = agora - quando > VALIDADE_DO_HWND
    if not hwnd and not expirou:
        return None
    if expirou or not janelas._viva(hwnd):
        try:
            janela, _motivo = janelas._janela("Unreal Editor")
        except Exception:
            janela = None
        hwnd = int(getattr(janela, "handle", 0) or 0) if janela is not None else 0
        with _trava:
            _JANELA["hwnd"] = hwnd
            _JANELA["quando"] = time.monotonic()
        if not hwnd:
            return None
    if janelas._esta_minimizada(_Alca(hwnd)):
        return None
    try:
        caixa = janelas._caixa_do_hwnd(hwnd)
    except Exception:
        return None
    if not caixa:
        return None
    x, y, largura, altura = caixa
    if largura < 80 or altura < 80:
        return None
    return {
        "x": int(x),
        "y": int(y),
        "largura": int(largura),
        "altura": int(altura),
        "a_frente": janelas._a_frente(hwnd),
    }


def _projetar(local):
    try:
        projetado = _chamar(APP, "WorldPosToScreenCoords", {"position": local})
        ponto = projetado.get("returnValue") or {}
        return float(ponto.get("x", 0.5)), float(ponto.get("y", 0.5))
    except Exception:
        return None


def _script_dos_locais(mapa):
    """Le no editor o transform de quem ainda nao tem posicao conhecida.

    A projecao fica toda deste lado. Pedir WorldPosToScreenCoords para um ponto
    atras da camara enche o log do editor com 'Unable to convert position into
    screen space' e nao devolve nada aproveitavel - a conta local ja sabe que
    esse ponto esta fora, sem incomodar o editor.
    """
    return (
        "import json\n"
        "def run():\n"
        f"    mapa = {json.dumps(mapa)}\n"
        "    saida = {}\n"
        "    for nome, dados in mapa.items():\n"
        "        try:\n"
        f"            achado = execute_tool({(ATOR + '.get_actor_transform')!r}, "
        "json.dumps({'actor': {'refPath': dados['alvo']}}))\n"
        "            local = achado['returnValue']['location']\n"
        "            saida[nome] = {'x': float(local['x']), 'y': float(local['y']), 'z': float(local['z'])}\n"
        "        except Exception as erro:\n"
        "            texto = str(erro)\n"
        "            baixo = texto.lower()\n"
        "            morto = any(m in baixo for m in ('has been destroyed', 'not valid actor', 'does not exist'))\n"
        "            saida[nome] = {'erro': ('ATOR MORTO: ' if morto else '') + texto[:300]}\n"
        "    return {'locais': saida}\n"
    )


def _locais_do_editor(mapa):
    if not mapa:
        return {}, {}
    try:
        resposta = _chamar(PROGRAMATICO, "execute_tool_script", {"script": _script_dos_locais(mapa)})
    except Exception:
        return {}, {}
    bruto = (resposta or {}).get("returnValue")
    if isinstance(bruto, str):
        try:
            bruto = json.loads(bruto)
        except ValueError:
            return {}, {}
    if not isinstance(bruto, dict):
        return {}, {}
    locais, erros = {}, {}
    for nome, dados in (bruto.get("locais") or {}).items():
        if not isinstance(dados, dict):
            continue
        if "x" in dados and "y" in dados and "z" in dados:
            locais[nome] = {"x": float(dados["x"]), "y": float(dados["y"]), "z": float(dados["z"])}
        elif dados.get("erro"):
            erros[nome] = str(dados["erro"])
    return locais, erros


def _eixos(camera):
    rotacao = camera.get("rotation") or {}
    yaw = math.radians(float(rotacao.get("yaw", 0.0)))
    pitch = math.radians(float(rotacao.get("pitch", 0.0)))
    frente = (math.cos(pitch) * math.cos(yaw), math.cos(pitch) * math.sin(yaw), math.sin(pitch))
    direita = (-math.sin(yaw), math.cos(yaw), 0.0)
    cima = (
        frente[1] * direita[2] - frente[2] * direita[1],
        frente[2] * direita[0] - frente[0] * direita[2],
        frente[0] * direita[1] - frente[1] * direita[0],
    )
    return frente, direita, cima


def _no_espaco(local, camera, frente, direita, cima):
    base = camera.get("location") or {}
    desvio = (
        float(local["x"]) - float(base.get("x", 0.0)),
        float(local["y"]) - float(base.get("y", 0.0)),
        float(local["z"]) - float(base.get("z", 0.0)),
    )
    return (
        desvio[0] * direita[0] + desvio[1] * direita[1] + desvio[2] * direita[2],
        desvio[0] * cima[0] + desvio[1] * cima[1] + desvio[2] * cima[2],
        desvio[0] * frente[0] + desvio[1] * frente[1] + desvio[2] * frente[2],
    )


def _camera(janela, forcar=False):
    """A camara do editor. Quem desenha le a copia guardada; quem a vai buscar e o vigia."""
    tamanho = (int(janela.get("largura") or 0), int(janela.get("altura") or 0))
    agora = time.monotonic()
    with _trava:
        guardada = _ESPACO["camera"]
        idade = agora - _ESPACO["quando"]
        if guardada and not forcar and idade < VALIDADE_DA_CAMERA:
            if _ESPACO["tamanho"] == tamanho:
                return guardada
    try:
        camera = _chamar(APP, "GetCameraTransform", {}).get("returnValue") or {}
    except Exception:
        return guardada
    if not camera:
        return guardada
    with _trava:
        if _ESPACO["tamanho"] != tamanho:
            _ESPACO["tan_h"] = 0.0
            _ESPACO["tan_v"] = 0.0
        _ESPACO["camera"] = camera
        _ESPACO["quando"] = time.monotonic()
        _ESPACO["tamanho"] = tamanho
    return camera


def _vigia_da_camera():
    """Mantem a camara quente para que desenhar nunca espere pelo editor.

    A leitura custa ~1,5s e sai da fila unica do MCP. Feita no laco do ponteiro,
    engasgava o desenho a cada poucos segundos; aqui corre num fio a parte, e o
    desenho limita-se a ler o ultimo valor conhecido.
    """
    falhas = 0
    while not _parar.is_set():
        with _trava:
            trabalhando = [n for n, a in _desejado.items() if not _estado_do_cursor(a.get("estado"))]
        try:
            janela = _janela_do_unreal()
            if janela:
                camera = _camera(janela)
                if camera:
                    with _trava:
                        quente = _ESPACO["tan_h"] > 0.0 and _ESPACO["tan_v"] > 0.0
                    if not quente:
                        _calibrar(janela, camera)
                falhas = 0
            else:
                falhas += 1
                if falhas >= FALHAS_ATE_PARAR:
                    return
        except Exception:
            falhas += 1
            if falhas >= FALHAS_ATE_PARAR:
                return
        time.sleep(INTERVALO_DA_CAMERA if trabalhando else INTERVALO_DA_CAMERA_OCIOSO)


def _calibrar(janela, camera):
    """Descobre tan(hfov/2) e tan(vfov/2) com a projecao do proprio editor.

    A conta local so vale com estes dois numeros certos, e por isso eles ficam
    provados contra um terceiro ponto antes de serem aceites. Se o desvio passar
    meio por cento, a projecao local fica desligada e volta-se a perguntar ao
    editor - um ponteiro torto e pior do que um ponteiro lento.
    """
    frente, direita, cima = _eixos(camera)
    base = camera.get("location") or {}
    centro = tuple(
        float(base.get(eixo, 0.0)) + frente[i] * 900.0 for i, eixo in enumerate(("x", "y", "z"))
    )
    lados = (260.0, 180.0)
    achados = []
    for desvio_direita, desvio_cima in ((lados[0], 0.0), (0.0, lados[1])):
        ponto = tuple(
            centro[i] + direita[i] * desvio_direita + cima[i] * desvio_cima for i in range(3)
        )
        projetado = _projetar({"x": ponto[0], "y": ponto[1], "z": ponto[2]})
        if not projetado:
            return False
        achados.append((ponto, projetado))
    horizontal = _no_espaco({"x": achados[0][0][0], "y": achados[0][0][1], "z": achados[0][0][2]},
                            camera, frente, direita, cima)
    vertical = _no_espaco({"x": achados[1][0][0], "y": achados[1][0][1], "z": achados[1][0][2]},
                          camera, frente, direita, cima)
    if horizontal[2] <= 1.0 or vertical[2] <= 1.0:
        return False
    sx = achados[0][1][0]
    sy = achados[1][1][1]
    if abs(2 * sx - 1) < 1e-6 or abs(1 - 2 * sy) < 1e-6:
        return False
    tan_h = horizontal[0] / (horizontal[2] * (2 * sx - 1))
    tan_v = vertical[1] / (vertical[2] * (1 - 2 * sy))
    if tan_h <= 0.01 or tan_v <= 0.01:
        return False
    prova = tuple(centro[i] + direita[i] * 150.0 + cima[i] * 120.0 for i in range(3))
    esperado = _projetar({"x": prova[0], "y": prova[1], "z": prova[2]})
    if not esperado:
        return False
    x, y, z = _no_espaco({"x": prova[0], "y": prova[1], "z": prova[2]}, camera, frente, direita, cima)
    if z <= 1.0:
        return False
    calculado = (0.5 + (x / (z * tan_h)) * 0.5, 0.5 - (y / (z * tan_v)) * 0.5)
    if abs(calculado[0] - esperado[0]) > 0.005 or abs(calculado[1] - esperado[1]) > 0.005:
        return False
    with _trava:
        _ESPACO["tan_h"] = tan_h
        _ESPACO["tan_v"] = tan_v
    return True


def _projetar_local(local, camera):
    """Devolve (ponto, motivo). O motivo diz porque nao ha ponto.

    'atras' e 'sem-camera' nao se perguntam ao editor: ele responde com o mesmo
    'Unable to convert position into screen space' e o log enche-se de ruido.
    """
    if not camera:
        return None, "sem-camera"
    with _trava:
        tan_h = _ESPACO["tan_h"]
        tan_v = _ESPACO["tan_v"]
    if tan_h <= 0.0 or tan_v <= 0.0:
        return None, "sem-calibracao"
    frente, direita, cima = _eixos(camera)
    x, y, z = _no_espaco(local, camera, frente, direita, cima)
    if z <= 1.0:
        return None, "atras"
    return (0.5 + (x / (z * tan_h)) * 0.5, 0.5 - (y / (z * tan_v)) * 0.5), None


def _pontos(nomes, janela=None):
    """Posicao de tela de cada agente, calculada aqui em vez de perguntada ao editor.

    Cada projecao feita pelo MCP custa ~0,7s e ocupa a fila unica por onde os
    agentes trabalham. Quem move um ator ja disse para onde o moveu - o
    'xform.location' viaja na propria chamada - e a conta de camera para tela e
    trigonometria, feita em microssegundos. Ao editor so se pede o transform de
    quem tem referencia e nenhuma posicao conhecida, e a projecao desse
    transform tambem e feita aqui.
    """
    agora = time.monotonic()
    with _trava:
        desejado = {nome: dict(_desejado.get(nome) or {}) for nome in nomes}
        guardados = dict(_projecao["pontos"])
        usados = dict(_projecao["locais"])
        idades = dict(_projecao["idades"])
        calibrado = _ESPACO["tan_h"] > 0.0 and _ESPACO["tan_v"] > 0.0
    camera = _camera(janela or {}) if janela else None
    if janela and not calibrado:
        with _trava:
            guardada = _ESPACO["camera"]
            tentou = float(_ESPACO.get("tentativa") or 0.0)
        alvo = camera or guardada
        if alvo and agora - tentou > 20.0:
            with _trava:
                _ESPACO["tentativa"] = agora
            _calibrar(janela, alvo)
            camera = alvo
    pedidos = {}
    for nome in nomes:
        dados = desejado.get(nome) or {}
        local = dados.get("local")
        ref = dados.get("alvo") or ""
        if local:
            achado, _ = _projetar_local(local, camera)
            if achado:
                guardados[nome] = achado
                usados[nome] = local
                idades[nome] = agora
            continue
        if ref and (nome not in guardados or agora - idades.get(nome, 0.0) > 2.0):
            pedidos[nome] = {"alvo": ref}
    sem_nada = [nome for nome in nomes if nome not in guardados]
    if sem_nada and camera:
        for nome, local in _alvos_de_presenca(sem_nada, camera).items():
            achado, _ = _projetar_local(local, camera)
            if achado:
                guardados[nome] = achado
                usados[nome] = local
                idades[nome] = agora
    erros = {}
    if pedidos and time.monotonic() >= _LOTE_TRAVADO["ate"]:
        comeco = time.monotonic()
        locais, erros = _locais_do_editor(pedidos)
        demora = time.monotonic() - comeco
        if demora > 2.0:
            _LOTE_TRAVADO["ate"] = time.monotonic() + 30.0
            _rastrear(etapa="lote-travado", demora=round(demora, 2), pedidos=len(pedidos))
        for nome, local in locais.items():
            achado, _ = _projetar_local(local, camera)
            if achado:
                guardados[nome] = achado
                usados[nome] = local
                idades[nome] = agora
    for nome, motivo in erros.items():
        _esquecer_ator_morto(nome, motivo)
    with _trava:
        _projecao["pontos"] = dict(guardados)
        _projecao["locais"] = dict(usados)
        _projecao["idades"] = dict(idades)
        _projecao["quando"] = agora
    return {nome: guardados[nome] for nome in nomes if nome in guardados}


def _estado_do_cursor(estado):
    texto = str(estado or "").strip().lower()
    if texto.startswith("conclui"):
        return "concluido"
    if texto.startswith("falh"):
        return "falhou"
    return ""


def _ainda_aparece(dados, agora):
    """Agente terminado sai da tela, e o que parou de mexer em peca tambem sai.

    Medido a 2026-12-01: quatro agentes passaram 34 a 105 segundos a explorar
    ferramentas sem criar nada, e o ponteiro deles ficou plantado no mesmo ponto
    a leva toda - lido como 'cursor parado a nao fazer nada'. Sem peca nova ha
    PARADO_ATE_SUMIR segundos, o desenho sai; volta no instante em que ele volta
    a mexer numa peca.
    """
    if not _estado_do_cursor((dados or {}).get("estado")):
        visto = float((dados or {}).get("visto") or 0.0)
        return not visto or agora - visto < PARADO_ATE_SUMIR
    fim = float((dados or {}).get("fim") or 0.0)
    return bool(fim) and agora - fim < DESPEDIDA


def _coberto_por_outra(hwnd, caixa):
    """True so quando outra janela tapa a area do editor."""
    if not hwnd:
        return False
    try:
        user32 = ctypes.windll.user32
        user32.GetAncestor.restype = ctypes.c_void_p
        x, y, largura, altura = caixa
        for fracao in (0.5, 0.3, 0.7):
            ponto = wintypes.POINT(int(x + largura * 0.5), int(y + altura * fracao))
            topo = user32.WindowFromPoint(ponto)
            if not topo:
                continue
            raiz = int(user32.GetAncestor(topo, 2) or 0)
            if raiz == int(hwnd):
                return False
            titulo = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(raiz, titulo, 256)
            if titulo.value.strip().lower().startswith("axio - agentes"):
                return False
        return True
    except Exception:
        return False


def _anotar_publicacao(visivel, cursores, motivo=""):
    with _trava:
        _PUBLICACAO.update({"quando": time.monotonic(), "visivel": bool(visivel),
                            "cursores": int(cursores), "motivo": str(motivo or "")})
    _rastrear(etapa="publicacao", visivel=bool(visivel), cursores=int(cursores),
              motivo=str(motivo or "")[:120])


def estado_da_publicacao():
    """O que a ultima pintura fez e porque: e aqui que se ve se o cursor desenhou."""
    with _trava:
        return dict(_PUBLICACAO)


def publicar(visivel=True):
    janela = _janela_do_unreal()
    with _trava:
        nomes = sorted(_desejado.keys())
        estados = {nome: dict(dados) for nome, dados in _desejado.items()}
    if not janela or not nomes or not visivel:
        motivo = ("o editor do Unreal nao esta aberto" if not janela
                  else "nenhum agente no registo" if not nomes
                  else "pedido para esconder")
        _anotar_publicacao(False, 0, motivo)
        ponte_preview.pedir("agentes", visivel=False, janela=janela or {}, cursores=[])
        return {"visivel": False, "cursores": 0, "motivo": motivo}
    if not janela.get("a_frente"):
        with _trava:
            hwnd = int(_JANELA["hwnd"] or 0)
        if _coberto_por_outra(hwnd, (janela["x"], janela["y"], janela["largura"], janela["altura"])):
            motivo = "a janela do Unreal esta tapada por outra - poe o editor a frente"
            _anotar_publicacao(False, 0, motivo)
            ponte_preview.pedir("agentes", visivel=False, janela=janela, cursores=[])
            return {"visivel": False, "cursores": 0, "motivo": motivo}
    pontos = _pontos(nomes, janela)
    esquerda, topo, largura, altura = MOLDURA
    agora = time.monotonic()
    cursores = []
    for indice, nome in enumerate(nomes):
        dados = estados.get(nome) or {}
        if not _ainda_aparece(dados, agora):
            continue
        ponto = pontos.get(nome)
        if not ponto:
            continue
        fora_x = max(-1.5, min(2.5, float(ponto[0])))
        fora_y = max(-1.5, min(2.5, float(ponto[1])))
        cursores.append({
            "nome": nome,
            "cor": CORES[indice % len(CORES)],
            "x": round(esquerda + fora_x * largura, 5),
            "y": round(topo + fora_y * altura, 5),
            "estado": _estado_do_cursor(dados.get("estado")),
            "acao": str(dados.get("acao") or ""),
            "visivel": True,
        })
    if not cursores:
        if not nomes:
            motivo = "nenhum agente no registo"
        elif not pontos:
            motivo = "agentes no registo mas sem posicao na tela (camara por calibrar?)"
        else:
            motivo = "os agentes ja terminaram (a despedida de 2s passou)"
        _anotar_publicacao(False, 0, motivo)
        ponte_preview.pedir("agentes", visivel=False, janela=janela, cursores=[])
        return {"visivel": False, "cursores": 0, "motivo": motivo}
    _rastrear(etapa="publicar-ok", nomes=[c["nome"] for c in cursores],
              xy=[[c["nome"], c["x"], c["y"]] for c in cursores],
              pontos=list(pontos.keys()))
    resposta, erro = ponte_preview.pedir(
        "agentes", visivel=True, janela=janela, cursores=cursores
    )
    _rastrear(etapa="ponte-respondeu", resposta=resposta, erro=erro)
    _anotar_publicacao(True, len(cursores), erro or "")
    return {"visivel": True, "cursores": len(cursores), "erro": erro}


def a_ver():
    """Diz se ha editor a mostra o ponteiro: ele existe, esta vivo e nao minimizado.

    Quem chama usa isto para escolher entre ir devagar a mostrar o trabalho (ha
    quem esteja a olhar) ou despachar tudo de uma vez (o editor nao esta aberto).
    Nao exige o editor em primeiro plano: encostado ao lado da janela do Axio ele
    continua a vista, e e o proprio publicar que decide se o desenho sai ou nao.
    """
    return bool(_janela_do_unreal())


def _alvos_de_presenca(nomes, camera=None):
    """Onde cada agente esta na cena, em coordenadas de mundo: em fila a frente da camera.

    A camara chega de fora, ja lida com cache. Medido a 2026-12-01: pedida aqui
    a cada publicacao (0,4s) por causa de um agente sem posicao, eram ~2,5
    leituras por segundo a ocupar a fila unica do MCP - o editor deixava de
    desenhar e os proprios agentes esperavam atras dela. Uma leva de 14 tarefas
    arrastou-se 11 minutos com o viewport a cair.
    """
    camera = camera or _camera(_janela_do_unreal() or {})
    local = camera.get("location") or {}
    rotacao = camera.get("rotation") or {}
    yaw = math.radians(float(rotacao.get("yaw", 0.0)))
    pitch = math.radians(float(rotacao.get("pitch", 0.0)))
    frente = (
        math.cos(pitch) * math.cos(yaw),
        math.cos(pitch) * math.sin(yaw),
        math.sin(pitch),
    )
    direita = (math.sin(yaw), -math.cos(yaw), 0.0)
    centro = (
        float(local.get("x", 0.0)) + frente[0] * DISTANCIA_DE_PRESENCA,
        float(local.get("y", 0.0)) + frente[1] * DISTANCIA_DE_PRESENCA,
        float(local.get("z", 0.0)) + frente[2] * DISTANCIA_DE_PRESENCA,
    )
    total = len(nomes)
    alvos = {}
    for indice, nome in enumerate(nomes):
        desvio = (indice - (total - 1) / 2.0) * ESPALHAMENTO_LATERAL
        alvos[nome] = {
            "x": centro[0] + direita[0] * desvio,
            "y": centro[1] + direita[1] * desvio,
            "z": centro[2] + direita[2] * desvio,
        }
    return alvos


def _marcadores():
    encontrados = _chamar(CENA, "find_actors", {"name": "", "tag": ETIQUETA, "collision_channels": []})
    return [item["refPath"] for item in encontrados.get("returnValue") or [] if item.get("refPath")]


def marcar(agentes):
    """Regista os agentes para o ponteiro 2D. Nao cria nada na cena: sem atores, sem formas."""
    nomes = []
    for indice, agente in enumerate([a for a in (agentes or []) if isinstance(a, dict)]):
        nomes.append(str(agente.get("nome") or f"agente {indice + 1}").strip()[:40] or f"agente {indice + 1}")
    if not nomes:
        return []
    alvos = _alvos_de_presenca(nomes)
    feitos = []
    with _trava:
        _projecao["pontos"] = {}
        _projecao["quando"] = 0.0
        agora = time.monotonic()
        for nome in nomes:
            _ativos[nome] = {"local": alvos[nome]}
            _desejado[nome] = {"estado": "a comecar", "acao": "", "sujo": False,
                               "visto": agora, "fim": 0.0}
            feitos.append({"nome": nome, "local": alvos[nome]})
    _acordar()
    return feitos


def limpar():
    removidos = 0
    for referencia in _marcadores():
        try:
            _chamar(CENA, "remove_from_scene", {"actor": {"refPath": referencia}})
            removidos += 1
        except Exception:
            continue
    with _trava:
        _ativos.clear()
        _desejado.clear()
        _projecao["pontos"] = {}
        _projecao["quando"] = 0.0
    return removidos


def dispersar():
    """Fim de rodada: esquece os agentes e esconde a janela dos ponteiros."""
    with _trava:
        havia = bool(_desejado) or bool(_ativos)
        _desejado.clear()
        _ativos.clear()
        _projecao["pontos"] = {}
        _projecao["locais"] = {}
        _projecao["idades"] = {}
        _projecao["quando"] = 0.0
    if havia:
        try:
            publicar(visivel=False)
        except Exception:
            pass
    return havia


def tela():
    """A mesma posicao que o overlay desenha: sai de _pontos, nunca da posicao de partida."""
    agora = time.monotonic()
    with _trava:
        desenhados = {n for n, a in _desejado.items() if _ainda_aparece(a, agora)}
        nomes = sorted(n for n, a in _desejado.items()
                       if n in desenhados or agora - float(a.get("fim") or 0.0) < LEMBRANCA)
        ativos = sorted(_ativos.keys())
    if not nomes and not ativos:
        return []
    janela = _janela_do_unreal()
    pontos = _pontos(nomes, janela) if nomes else {}
    saida = []
    for nome in nomes or ativos:
        ponto = pontos.get(nome)
        if not ponto:
            saida.append({"nome": nome, "erro": "sem posicao conhecida", "na_tela": False})
            continue
        x, y = float(ponto[0]), float(ponto[1])
        saida.append({
            "nome": nome,
            "x": round(x, 4),
            "y": round(y, 4),
            "na_tela": 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0,
            "desenhado": nome in desenhados,
        })
    return saida


def retrato(destino=""):
    anotacoes = {
        "gridSpacing": 0.0,
        "gridExtent": 0.0,
        "gridHeight": 0.0,
        "maxLabelDistance": 20000.0,
        "classFilter": {"refPath": "/Script/Engine.StaticMeshActor"},
        "maxLabels": 4,
    }
    try:
        capturado = _chamar(APP, "CaptureViewport", {
            "captureTransform": None,
            "annotations": anotacoes,
            "bShowUI": False,
        })
    except RuntimeError as erro:
        if "captureTransform" not in str(erro):
            raise
        camera = (_chamar(APP, "GetCameraTransform", {}).get("returnValue") or {})
        capturado = _chamar(APP, "CaptureViewport", {
            "captureTransform": camera,
            "annotations": anotacoes,
            "bShowUI": False,
        })
    corpo = capturado.get("returnValue") or {}
    dados = (corpo.get("image") or {}).get("data") or ""
    if not dados:
        raise RuntimeError("o Unreal devolveu a captura vazia")
    if not destino:
        pasta = os.path.join(raiz_do_gerados(), "unreal", "imagens")
        os.makedirs(pasta, exist_ok=True)
        destino = os.path.join(pasta, time.strftime("%Y-%m-%d_%H%M%S") + "_agentes.png")
    os.makedirs(os.path.dirname(os.path.abspath(destino)), exist_ok=True)
    with open(destino, "wb") as ficheiro:
        ficheiro.write(base64.b64decode(dados))
    return {
        "ficheiro": destino,
        "bytes": os.path.getsize(destino),
        "rotulados": corpo.get("labeledActors") or [],
        "camera": corpo.get("cameraLocation") or {},
    }


def espelhar(nome, estado="", acao="", alvo=None):
    nome = str(nome or "").strip()[:40]
    if not nome:
        return
    with _trava:
        anterior = _desejado.get(nome) or {}
        agora = time.monotonic()
        anterior["visto"] = agora
        igual = anterior.get("estado") == estado and anterior.get("acao") == acao
        if igual and (alvo is None or anterior.get("alvo") == alvo):
            return
        registo = dict(anterior)
        registo.update({"estado": str(estado or ""), "acao": str(acao or ""),
                        "sujo": True, "visto": agora})
        registo["fim"] = agora if _estado_do_cursor(registo["estado"]) else 0.0
        if alvo is not None:
            registo["alvo"] = str(alvo)
        _desejado[nome] = registo
    _acordar()


def _argumentos_da_ferramenta(dados):
    """Desembrulha a chamada do MCP ate aos argumentos reais da ferramenta."""
    corpo = dados if isinstance(dados, dict) else {}
    for _ in range(4):
        if any(chave in corpo for chave in ("actor", "xform", "transform", "location")):
            return corpo
        interno = corpo.get("arguments")
        if interno is None:
            interno = corpo.get("argumentos")
        if isinstance(interno, str):
            try:
                interno = json.loads(interno)
            except ValueError:
                return corpo
        if not isinstance(interno, dict):
            return corpo
        corpo = interno
    return corpo


def _local_do_xform(argumentos):
    """Coordenada de mundo que a chamada pediu, quando ela existe e e de mundo."""
    if not isinstance(argumentos, dict):
        return {}
    if argumentos.get("parent"):
        return {}
    if argumentos.get("worldspace", True) is False:
        return {}
    xform = argumentos.get("xform")
    if not isinstance(xform, dict):
        xform = argumentos.get("transform")
    if not isinstance(xform, dict):
        xform = argumentos
    bruto = xform.get("location")
    if not isinstance(bruto, dict) or not all(eixo in bruto for eixo in ("x", "y", "z")):
        return {}
    return {"x": float(bruto["x"]), "y": float(bruto["y"]), "z": float(bruto["z"])}


def _apaga_ator(dados):
    """Diz se a chamada vai DESTRUIR o ator, em vez de o criar ou mover."""
    corpo = dados if isinstance(dados, dict) else {}
    nome = str(corpo.get("tool_name") or "")
    argumentos = corpo.get("arguments")
    if not nome and isinstance(argumentos, dict):
        nome = str(argumentos.get("tool_name") or "")
    if not nome:
        return False
    curto = nome.rstrip(".")
    if curto.endswith(("remove_from_scene", "delete_actor", "destroy_actor")):
        return "um"
    if curto.endswith("execute_tool_script") and isinstance(argumentos, dict):
        script = str(argumentos.get("script") or "")
        if any(chave in script for chave in ("remove_from_scene", "delete_actor", "destroy_actor")):
            return "lote"
    return ""


def _esquecer_alvo(nome):
    with _trava:
        registo = _desejado.get(nome)
        if registo is None or "alvo" not in registo:
            return
        registo.pop("alvo", None)
        registo["sujo"] = True
    _acordar()


_ATOR_MORTO = ("ator morto", "has been destroyed", "not valid actor", "does not exist", "not found")


def _esquecer_ator_morto(nome, motivo):
    """O ator foi apagado por fora: parar de o consultar em vez de bater no log de 2 em 2 s."""
    texto = str(motivo or "").lower()
    if not any(marca in texto for marca in _ATOR_MORTO):
        return False
    with _trava:
        registo = _desejado.get(nome)
        if registo is None or "alvo" not in registo:
            return False
        registo.pop("alvo", None)
        registo["sujo"] = True
    _rastrear(etapa="alvo-esquecido", agente=nome, motivo=texto[:90])
    return True


def _esquecer_alvos_de_todos():
    """Um script que apaga em lote mata as pecas de TODOS os agentes, nao so a de quem o correu."""
    with _trava:
        for registo in _desejado.values():
            if "alvo" in registo:
                registo.pop("alvo", None)
                registo["sujo"] = True
    _acordar()


def notar_alvo_de_mcp(dados):
    """Le de cada chamada do agente a peca em que ele esta a mexer e onde ela ficou.

    Serve tanto para MOVER (o 'actor.refPath' diz qual, o 'xform.location' diz
    para onde) como para CRIAR (o 'xform.location' diz onde a peca nasceu, mesmo
    sem 'actor' nenhum). Sem a segunda metade o ponteiro ficava cego a construcao
    e caia na fila de presenca, longe da peca que o agente acabou de criar.
    """
    nome = _AGENTE.get()
    apagamento = _apaga_ator(dados)
    if apagamento:
        if apagamento == "lote":
            _esquecer_alvos_de_todos()
        elif nome:
            _esquecer_alvo(nome)
        return
    if not nome:
        return
    argumentos = _argumentos_da_ferramenta(dados)
    ref = str(((argumentos.get("actor") or {}) or {}).get("refPath") or "")
    local = _local_do_xform(argumentos)
    if not ref and not local:
        _rastrear(etapa="notar", agente=nome, motivo="sem ref nem local",
                  chaves=list(argumentos.keys())[:8],
                  tem_xform=bool(argumentos.get("xform")),
                  tem_actor=bool(argumentos.get("actor")),
                  parent=bool(argumentos.get("parent")))
        return
    with _trava:
        registo = _desejado.get(nome)
        if registo is None:
            agora = time.monotonic()
            registo = {"estado": "", "acao": "", "fim": 0.0, "sujo": True, "visto": agora}
            _desejado[nome] = registo
        registo["visto"] = time.monotonic()
        mudou = (bool(ref) and registo.get("alvo") != ref) or (bool(local) and registo.get("local") != local)
        if not mudou:
            return
        if ref:
            registo["alvo"] = ref
        if local:
            registo["local"] = local
        registo["sujo"] = True
    _rastrear(etapa="notar", agente=nome, motivo="registado", ref=ref[:60], local=local)
    _acordar()


def _arrancar_vigia():
    global _vigia
    with _trava:
        if _vigia is not None and _vigia.is_alive():
            return
        _vigia = threading.Thread(target=_vigia_da_camera, daemon=True, name="cena-camera")
        _vigia.start()


def aquecer_a_cena(porta=0):
    """Deixa janela, camara e calibracao prontas antes de um agente pedir a cena.

    Com porta (arranque do servidor) espera o servidor atender. Sem porta (inicio
    de um trabalho de agentes) so garante o vigia vivo. Assim o aquecimento - que
    passa pela fila unica do MCP - nunca corre com os agentes ja a ocupar essa
    fila, que era o que adiava o ponteiro para o fim do movimento.
    """
    if not porta:
        _arrancar_vigia()
        return None
    from src.backend.services.aquecimento import depois_do_arranque  # import-local: o arranque importa este modulo
    return depois_do_arranque(porta, _arrancar_vigia, nome="cena-unreal")


def _acordar():
    global _sincronizador
    with _trava:
        precisa_laco = _sincronizador is None or not _sincronizador.is_alive()
        if precisa_laco:
            _sincronizador = threading.Thread(target=_laco, daemon=True, name="cena-unreal")
            _sincronizador.start()
    _arrancar_vigia()
    _novo.set()


def _laco():
    ociosos = 0
    while not _parar.is_set():
        agora = time.monotonic()
        with _trava:
            for nome in [n for n, a in _desejado.items()
                         if not _estado_do_cursor(a.get("estado"))
                         and agora - float(a.get("visto") or 0.0) > SILENCIO_ATE_ESQUECER]:
                _desejado.pop(nome, None)
                _ativos.pop(nome, None)
            pendentes = {n for n, a in _desejado.items() if a.get("sujo")}
            vivos = [n for n, a in _desejado.items() if _ainda_aparece(a, agora)]
        if not pendentes and not vivos:
            ociosos += 1
            if ociosos == 1:
                try:
                    publicar()
                except Exception:
                    pass
            if ociosos >= OCIOSO_ATE_PARAR:
                dispersar()
                return
            _novo.wait(INTERVALO)
            _novo.clear()
            continue
        ociosos = 0
        try:
            publicar()
        except Exception:
            return
        with _trava:
            for nome in pendentes:
                if nome in _desejado:
                    _desejado[nome]["sujo"] = False
        _novo.wait(INTERVALO)
        _novo.clear()
        time.sleep(0.03)
