"""Espelha os subagentes na cena do Unreal: um marcador com o nome de cada um.

A posicao do marcador volta convertida em coordenada de tela por
WorldPosToScreenCoords, e e essa projecao que permite desenhar o ponteiro por
cima do viewport em vez de espalhar objetos pela cena.
"""

import base64
import json
import math
import os
import threading
import time

from src.backend.services import mcp, mcp_cliente, ponte_preview
from src.backend.services.materiais import raiz_do_gerados

APP = "EditorToolset.EditorAppToolset"
ATOR = "editor_toolset.toolsets.actor.ActorTools"
CENA = "editor_toolset.toolsets.scene.SceneTools"
PRIM = "editor_toolset.toolsets.primitive.PrimitiveTools"

ETIQUETA = "axio_agente"
FORMAS = ("add_sphere", "add_cube", "add_cone", "add_cylinder")
ESPACO = 420.0
ALTURA = 100.0
INTERVALO = 1.2
VALIDADE_DO_REGISTO = 30.0
OCIOSO_ATE_PARAR = 3
VOO_DA_CAMERA = 1.0

CORES = ("#90a015", "#4ea1ff", "#22d3ee", "#c084fc")
MOLDURA = (0.1820, 0.1270, 0.6152, 0.6126)
DISTANCIA_DE_PRESENCA = 1600.0
ESPALHAMENTO_LATERAL = 280.0

_trava = threading.Lock()
_ativos = {}
_desejado = {}
_registo = [0.0, None]
_sincronizador = None
_parar = threading.Event()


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


def _rotulo(nome, estado, acao):
    if estado == "a trabalhar" and acao:
        limpo = str(acao).replace("tool_", "").replace("_", " ")
        return f"{nome} - {limpo}"[:70]
    return f"{nome} - {estado or 'a comecar'}"[:70]


def _janela_do_unreal():
    from src.backend.tools import janelas  # import-local: services nao pode depender de tools no topo (dependencia invertida)

    try:
        janela, _motivo = janelas._janela("Unreal Editor")
    except Exception:
        return None
    if janela is None:
        return None
    hwnd = int(getattr(janela, "handle", 0) or 0)
    if not hwnd or janelas._esta_minimizada(janela):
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


def _pontos_de_presenca(nomes):
    camera = (_chamar(APP, "GetCameraTransform", {}).get("returnValue") or {})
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
    pontos = {}
    for indice, nome in enumerate(nomes):
        desvio = (indice - (total - 1) / 2.0) * ESPALHAMENTO_LATERAL
        alvo = {
            "x": centro[0] + direita[0] * desvio,
            "y": centro[1] + direita[1] * desvio,
            "z": centro[2] + direita[2] * desvio,
        }
        pontos[nome] = _projetar(alvo)
    return pontos


def _pontos(nomes):
    with _trava:
        locais = {nome: (_ativos.get(nome) or {}).get("local") for nome in nomes}
    if locais and all(locais.values()):
        return {nome: _projetar(local) for nome, local in locais.items()}
    return _pontos_de_presenca(nomes)


def _estado_do_cursor(estado):
    texto = str(estado or "").strip().lower()
    if texto.startswith("conclui"):
        return "concluido"
    if texto.startswith("falh"):
        return "falhou"
    return ""


def publicar(visivel=True):
    janela = _janela_do_unreal()
    with _trava:
        nomes = sorted(_desejado.keys())
        estados = {nome: dict(dados) for nome, dados in _desejado.items()}
    if not janela or not nomes or not visivel or not janela.get("a_frente"):
        ponte_preview.pedir("agentes", visivel=False, janela=janela or {}, cursores=[])
        return {"visivel": False, "cursores": 0}
    pontos = _pontos(nomes)
    esquerda, topo, largura, altura = MOLDURA
    cursores = []
    for indice, nome in enumerate(nomes):
        ponto = pontos.get(nome)
        if not ponto or not (0.0 <= ponto[0] <= 1.0 and 0.0 <= ponto[1] <= 1.0):
            continue
        cursores.append({
            "nome": nome,
            "cor": CORES[indice % len(CORES)],
            "x": round(esquerda + ponto[0] * largura, 5),
            "y": round(topo + ponto[1] * altura, 5),
            "estado": _estado_do_cursor((estados.get(nome) or {}).get("estado")),
            "visivel": True,
        })
    resposta, erro = ponte_preview.pedir(
        "agentes", visivel=True, janela=janela, cursores=cursores
    )
    return {"visivel": True, "cursores": len(cursores), "erro": erro}


def _local(agente, indice, total):
    try:
        return {
            "x": float(agente["x"]),
            "y": float(agente["y"]),
            "z": float(agente["z"]),
        }
    except (KeyError, TypeError, ValueError):
        return {
            "x": (indice - (total - 1) / 2.0) * ESPACO,
            "y": 0.0,
            "z": ALTURA,
        }


def _marcadores():
    encontrados = _chamar(CENA, "find_actors", {"name": "", "tag": ETIQUETA, "collision_channels": []})
    return [item["refPath"] for item in encontrados.get("returnValue") or [] if item.get("refPath")]


def _criar(nome, local, indice):
    criado = _chamar(CENA, "add_to_scene_from_class", {
        "actor_type": {"refPath": "/Script/Engine.StaticMeshActor"},
        "name": f"Axio_{nome}",
        "xform": {"location": local},
    })
    referencia = ((criado.get("returnValue") or {}).get("refPath") or "").strip()
    if not referencia:
        raise RuntimeError(f"o Unreal nao criou o marcador de {nome}")
    alvo = {"refPath": referencia}
    forma = FORMAS[indice % len(FORMAS)]
    corpo = {"actor": alvo, "name": "Corpo"}
    if forma == "add_cube":
        corpo["dimensions"] = {"x": 130.0, "y": 130.0, "z": 130.0}
    elif forma == "add_cylinder":
        corpo.update({"radius": 70.0, "height": 240.0})
    else:
        corpo["radius"] = 85.0
    _chamar(PRIM, forma, corpo)
    _chamar(ATOR, "set_label", {"actor": alvo, "label": _rotulo(nome, "a comecar", "")})
    _chamar(ATOR, "add_tag", {"actor": alvo, "tag": ETIQUETA})
    return referencia


def _enquadrar(referencias):
    """Leva a camera aos marcadores e espera que a viagem acabe.

    O FocusOnActors anima a camera: medido logo a seguir, o terceiro de tres
    marcadores projetava em (1.39, 1.50) porque a camera ainda ia a meio do voo.
    """
    if not referencias:
        return
    try:
        _chamar(APP, "FocusOnActors", {"actors": [{"refPath": r} for r in referencias]})
    except Exception:
        return
    time.sleep(VOO_DA_CAMERA)


def marcar(agentes):
    limpar()
    lista = [item for item in (agentes or []) if isinstance(item, dict)]
    total = len(lista)
    referencias = []
    feitos = []
    for indice, agente in enumerate(lista):
        nome = str(agente.get("nome") or f"agente {indice + 1}").strip()[:40] or f"agente {indice + 1}"
        local = _local(agente, indice, total)
        referencia = _criar(nome, local, indice)
        referencias.append(referencia)
        with _trava:
            _ativos[nome] = {"ref": referencia, "local": local}
            _desejado[nome] = {"estado": "a comecar", "acao": "", "sujo": False}
        feitos.append({"nome": nome, "local": local})
    _enquadrar(referencias)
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
    return removidos


def tela():
    saida = []
    with _trava:
        alvos = [(nome, dict(dados)) for nome, dados in _ativos.items()]
    for nome, dados in alvos:
        try:
            projetado = _chamar(APP, "WorldPosToScreenCoords", {"position": dados["local"]})
            ponto = projetado.get("returnValue") or {}
            x = float(ponto.get("x", 0.0))
            y = float(ponto.get("y", 0.0))
            saida.append({
                "nome": nome,
                "x": round(x, 4),
                "y": round(y, 4),
                "na_tela": 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0,
            })
        except Exception as erro:
            saida.append({"nome": nome, "erro": str(erro)[:120], "na_tela": False})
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


def espelhar(nome, estado="", acao=""):
    nome = str(nome or "").strip()[:40]
    if not nome:
        return
    with _trava:
        anterior = _desejado.get(nome) or {}
        if anterior.get("estado") == estado and anterior.get("acao") == acao:
            return
        _desejado[nome] = {"estado": str(estado or ""), "acao": str(acao or ""), "sujo": True}
    _acordar()


def _acordar():
    global _sincronizador
    with _trava:
        if _sincronizador is not None and _sincronizador.is_alive():
            return
        _sincronizador = threading.Thread(target=_laco, daemon=True, name="cena-unreal")
        _sincronizador.start()


def _laco():
    ociosos = 0
    while not _parar.is_set():
        time.sleep(INTERVALO)
        with _trava:
            pendentes = {n: dict(a) for n, a in _desejado.items() if a.get("sujo")}
        if not pendentes:
            ociosos += 1
            if ociosos >= OCIOSO_ATE_PARAR:
                try:
                    publicar(visivel=False)
                except Exception:
                    pass
                return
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
