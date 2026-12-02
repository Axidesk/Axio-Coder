"""Geracao de video por API externa, pela fila do fal.ai.

O fal nao devolve o video na mesma resposta: aceita o pedido numa fila, da um
endereco de estado e outro de resultado, e o video fica pronto alguns minutos
depois. MEDIDO na documentacao oficial a 2026-12-02
(docs.fal.ai/api-reference/inference-api/queue/submit-path): POST em
queue.fal.run/<modelo> com `Authorization: Key <chave>` devolve
status/request_id/response_url/status_url; o estado vai de IN_QUEUE para
IN_PROGRESS e acaba em COMPLETED, e nesse momento o response_url entrega o
resultado com a url do video.
"""
import json
import time
import urllib.error
import urllib.request

from src.backend.services import cofre, settings

FAL_FILA = "https://queue.fal.run/{modelo}"
MODELO_PADRAO = "blackforestlabs/flux-3-max/text-to-video"
TEMPO_LIMITE = 120
ESPERA_MAXIMA = 900
INTERVALO = 4
LIMITE_BYTES = 200 * 1024 * 1024


class FalhaDeVideo(Exception):
    """O provedor recusou ou nao entregou o video."""


def _credencial():
    videos = settings.load_settings().get("videos") or {}
    chave = str(videos.get("api_key") or "").strip()
    if chave:
        return chave
    return str(cofre.obter("fal_ai", revelar=True, campo="chave") or "").strip()


def modelo():
    videos = settings.load_settings().get("videos") or {}
    return str(videos.get("modelo") or "").strip() or MODELO_PADRAO


def _json(endereco, corpo=None, chave=""):
    dados = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    cabecalhos = {"Authorization": f"Key {chave}"}
    if dados:
        cabecalhos["Content-Type"] = "application/json"
    pedido = urllib.request.Request(endereco, data=dados, headers=cabecalhos)
    try:
        with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
            return json.loads(resposta.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as falha:
        texto = falha.read().decode("utf-8", "replace")[:300]
        raise FalhaDeVideo(f"HTTP {falha.code}: {texto}")
    except urllib.error.URLError as falha:
        raise FalhaDeVideo(f"sem ligacao: {falha.reason}")


def _endereco_do_video(dados):
    achado = dados.get("video")
    if isinstance(achado, dict):
        return str(achado.get("url") or "")
    if isinstance(achado, str):
        return achado
    return ""


def _baixar(endereco):
    pedido = urllib.request.Request(endereco, headers={"User-Agent": "axio"})
    try:
        with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
            return resposta.read(LIMITE_BYTES)
    except urllib.error.HTTPError as falha:
        raise FalhaDeVideo(f"o video foi gerado mas nao desceu: HTTP {falha.code}")
    except urllib.error.URLError as falha:
        raise FalhaDeVideo(f"o video foi gerado mas nao desceu: {falha.reason}")


def gerar(prompt, duracao=5, modelo_escolhido=""):
    """Bytes do video e o modelo que o entregou.

    Levanta FalhaDeVideo com a razao quando a fila recusa ou o tempo esgota.
    """
    texto = str(prompt or "").strip()
    if not texto:
        raise ValueError("o prompt esta vazio")
    chave = _credencial()
    if not chave:
        raise FalhaDeVideo("Configuracoes > APIs sem chave do fal.ai no icone do video")
    escolhido = str(modelo_escolhido or "").strip() or modelo()
    pedido = {"prompt": texto}
    if duracao:
        pedido["duration"] = int(duracao)
    submetido = _json(FAL_FILA.format(modelo=escolhido), pedido, chave)
    estado_url = submetido.get("status_url") or ""
    resultado_url = submetido.get("response_url") or ""
    if not estado_url or not resultado_url:
        raise FalhaDeVideo(f"a fila nao devolveu os enderecos: {str(submetido)[:200]}")
    decorrido = 0
    while decorrido < ESPERA_MAXIMA:
        time.sleep(INTERVALO)
        decorrido += INTERVALO
        estado = _json(estado_url, None, chave)
        situacao = estado.get("status")
        if situacao == "COMPLETED":
            if estado.get("error"):
                raise FalhaDeVideo(str(estado.get("error"))[:200])
            endereco = _endereco_do_video(_json(resultado_url, None, chave))
            if not endereco:
                raise FalhaDeVideo("o resultado nao trouxe a url do video")
            return _baixar(endereco), escolhido
    raise FalhaDeVideo(f"o video nao ficou pronto em {ESPERA_MAXIMA}s")
