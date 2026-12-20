"""Midia: o que um video E, como o preparar para uma interface, e trazer um ficheiro da web.

O `tool_info_video` existe porque a focal de uma camera nao vem em lado nenhum e toda a
reconstrucao depende dela; e porque a distancia entre keyframes decide a fluidez de um
video numa interface (o mesmo ficheiro recuava a 2,5 quadros/s ou a 20 so pela distancia
entre keyframes) e nada disso aparece no `ffprobe` sem ser medido.
"""
import json
import os
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

from src.backend.services.file_service import resolver_caminho
from src.backend.services.materiais import definir_projeto_do_material, destino_de_material
from src.backend.state import emit_event
from src.backend.tools.registry import register

TEMPO_DO_FFPROBE = 60
TEMPO_DO_FFMPEG = 1800
BLOCOS_DE_DOWNLOAD = 256 * 1024


def _ferramenta(nome):
    caminho = shutil.which(nome)
    if not caminho:
        raise RuntimeError(
            f"'{nome}' nao esta no PATH. Instale o FFmpeg (winget install Gyan.FFmpeg) e volte a tentar."
        )
    return caminho


def _correr(argumentos, tempo=TEMPO_DO_FFPROBE):
    processo = subprocess.run(
        argumentos,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=tempo,
    )
    if processo.returncode != 0:
        raise RuntimeError((processo.stderr or "").strip()[:400] or f"'{argumentos[0]}' falhou")
    return processo.stdout


def _sondar(caminho):
    saida = _correr([
        _ferramenta("ffprobe"), "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", caminho,
    ])
    return json.loads(saida or "{}")


def _gop_medio(caminho, tempo=TEMPO_DO_FFPROBE):
    """Distancia media entre keyframes, em quadros - medida, nao deduzida do bitrate."""
    saida = _correr([
        _ferramenta("ffprobe"), "-v", "error", "-select_streams", "v:0",
        "-show_entries", "frame=key_frame", "-of", "csv=p=0", caminho,
    ], tempo=tempo)
    marcas = [i for i, linha in enumerate(saida.splitlines()) if linha.strip().startswith("1")]
    if len(marcas) < 2:
        return None, len(marcas)
    intervalos = [b - a for a, b in zip(marcas, marcas[1:])]
    return sum(intervalos) / len(intervalos), len(marcas)


def _taxa(texto):
    if not texto or "/" not in str(texto):
        try:
            return float(texto)
        except (TypeError, ValueError):
            return 0.0
    cima, baixo = str(texto).split("/", 1)
    try:
        baixo_numero = float(baixo)
        return float(cima) / baixo_numero if baixo_numero else 0.0
    except ValueError:
        return 0.0


def _focal_declarada(video):
    if not video:
        return ""
    tags = video.get("tags") or {}
    for chave in ("focal_length", "FocalLength", "com.apple.quicktime.camera.focal.length"):
        if tags.get(chave):
            return f"{chave}={tags[chave]}"
    return ""


def _texto_do_video(caminho_relativo, dados, gop, keyframes):
    video = next((s for s in (dados.get("streams") or []) if s.get("codec_type") == "video"), None)
    if not video:
        return f"ERRO: '{caminho_relativo}' nao tem nenhuma faixa de video."
    formato = dados.get("format") or {}

    largura = int(video.get("width") or 0)
    altura = int(video.get("height") or 0)
    fps = _taxa(video.get("avg_frame_rate")) or _taxa(video.get("r_frame_rate"))
    duracao = float(formato.get("duration") or video.get("duration") or 0)
    quadros = int(video.get("nb_frames") or 0) or int(round(fps * duracao))
    tamanho = int(formato.get("size") or 0)
    bitrate = int(formato.get("bit_rate") or 0)
    if not bitrate and tamanho and duracao:
        bitrate = int(tamanho * 8 / duracao)

    bits_por_quadro = bitrate / fps if fps else 0
    orientacao = "vertical" if altura > largura else ("quadrada" if altura == largura else "horizontal")
    rotacao = ""
    for lado in video.get("side_data_list") or []:
        if "rotation" in lado:
            rotacao = f", rotacao {lado['rotation']} graus nos metadados"

    linhas = [
        f"VIDEO '{caminho_relativo}': {largura}x{altura} ({orientacao}), {fps:.3f} fps real, "
        f"{duracao:.2f} s, {quadros} quadro(s)",
        f"CODIFICACAO: {video.get('codec_name')} {video.get('profile') or ''}, "
        f"pix_fmt {video.get('pix_fmt')}, nivel {video.get('level')}",
        f"TAXA: {bitrate / 1e6:.2f} Mbit/s no total, {bits_por_quadro / 1000:.0f} kbit por quadro"
        + (f", ficheiro com {tamanho / 1e6:.1f} MB" if tamanho else ""),
    ]
    if bits_por_quadro and bits_por_quadro < 120000:
        linhas.append(
            "  ATENCAO: menos de ~120 kbit por quadro a esta resolucao e pouco - a imagem parece suave "
            "por compressao, nao por ser nitida. A 120 fps num ficheiro de 10 MB cada quadro tem quase nada."
        )
    audio = next((s for s in (dados.get("streams") or []) if s.get("codec_type") == "audio"), None)
    linhas.append(
        "AUDIO: " + (f"{audio.get('codec_name')} {audio.get('channels')} canal(is)" if audio else "sem faixa de audio")
        + rotacao
    )
    if gop:
        quando = f"({gop / fps:.2f} s)" if fps else ""
        linhas.append(
            f"KEYFRAMES: {keyframes} no ficheiro, um a cada {gop:.1f} quadro(s) em media {quando}"
        )
        if gop > 30:
            intervalo = f"{gop / fps:.1f} s" if fps else f"{gop:.0f} quadros"
            linhas.append(
                "  AVISO: um keyframe a cada " + intervalo + " torna a busca para tras lenta numa "
                "interface: cada salto obriga a descodificar desde o keyframe anterior. Para video que se "
                "reproduz numa pagina, reencode com -g 4 (tool_preparar_video)."
            )
    else:
        linhas.append(f"KEYFRAMES: {keyframes} (nao chega para medir o intervalo).")
    focal = _focal_declarada(video)
    if focal:
        linhas.append(f"FOCAL DECLARADA NOS METADADOS: {focal}")
    else:
        linhas.append(
            "FOCAL: nao vem nos metadados (o ffprobe nao traz o campo de visao). Para reconstrucao 3D, "
            "estime pelos 26 mm equivalentes de um telemovel (~640 px nesta largura) e diga que e estimativa."
        )
    return "\n".join(linhas)


@register(
    "tool_info_video",
    "Diz o que um video E, por medicao: resolucao, fps real, duracao, orientacao, bitrate por quadro "
    "(o numero que explica a suavidade da imagem) e a distancia entre keyframes (o que decide a fluidez "
    "numa interface). Le tambem a focal declarada nos metadados, quando existe - e diz quando nao existe, "
    "porque nenhuma reconstrucao 3D pode adivinhar a focal sem o dizer. Use ANTES de estimar focal, "
    "reencodar ou pos video numa pagina.",
    {
        "caminho_relativo": {
            "tipo": "STRING", "obrig": True, "padrao": "",
            "desc": "Ficheiro de video dentro do projeto (ou um caminho absoluto permitido).",
        },
    },
)
def tool_info_video(caminho_relativo):
    emit_event("executing", function=f"Sondando o video: {caminho_relativo}")
    alvo, erro = resolver_caminho(caminho_relativo, permitir_extra=True)
    if erro:
        return erro
    if not os.path.isfile(alvo):
        return f"ERRO: ficheiro nao encontrado: {caminho_relativo}"
    try:
        dados = _sondar(alvo)
    except RuntimeError as falha:
        return f"ERRO: {falha}"
    except Exception as falha:
        return f"ERRO: nao consegui sondar '{caminho_relativo}' ({falha})."
    try:
        gop, keyframes = _gop_medio(alvo)
    except Exception:
        gop, keyframes = None, 0
    return _texto_do_video(caminho_relativo, dados, gop, keyframes)


@register(
    "tool_preparar_video",
    "Produz a versao 'de jogar' de um video: keyframe curto (para a busca para tras ser instantanea numa "
    "interface) e moov atom no inicio (+faststart, para comecar a tocar antes de o ficheiro terminar de "
    "descarregar). Serve qualquer projeto que ponha video numa pagina. Demora o tempo do reencode - para "
    "video longo, diga ao utilizador o que esta a correr em vez de esperar em silencio.",
    {
        "caminho_relativo": {
            "tipo": "STRING", "obrig": True, "padrao": "",
            "desc": "Video de origem.",
        },
        "destino": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "Destino dentro do projeto. Vazio grava '<nome>_jogavel.mp4' ao lado da origem.",
        },
        "keyframe": {
            "tipo": "INTEGER", "obrig": False, "padrao": 4,
            "desc": "Um keyframe a cada N quadros (-g). 4 e o que se usa para busca fluida; 1 e cada quadro (pesado).",
        },
        "crf": {
            "tipo": "INTEGER", "obrig": False, "padrao": 20,
            "desc": "Qualidade do H.264 (18 a 23 e o intervalo util; menor = melhor e maior).",
        },
    },
)
def tool_preparar_video(caminho_relativo, destino="", keyframe=4, crf=20):
    alvo, erro = resolver_caminho(caminho_relativo, permitir_extra=True)
    if erro:
        return erro
    if not os.path.isfile(alvo):
        return f"ERRO: ficheiro nao encontrado: {caminho_relativo}"
    relativo = destino if str(destino or "").strip() else f"{os.path.splitext(str(caminho_relativo))[0]}_jogavel.mp4"
    saida, erro_destino = resolver_caminho(relativo, permitir_extra=False, permitir_escrita=True)
    if erro_destino:
        return erro_destino
    os.makedirs(os.path.dirname(saida) or ".", exist_ok=True)

    gop = max(1, min(int(keyframe or 4), 300))
    qualidade = max(0, min(int(crf or 20), 51))
    emit_event(
        "executing",
        function=f"Reencodando para jogar (keyframe a cada {gop} quadros): {caminho_relativo}",
    )
    inicio = time.time()
    try:
        _correr([
            _ferramenta("ffmpeg"), "-y", "-i", alvo,
            "-c:v", "libx264", "-preset", "medium", "-crf", str(qualidade), "-g", str(gop),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-c:a", "aac", "-b:a", "128k",
            saida,
        ], tempo=TEMPO_DO_FFMPEG)
    except subprocess.TimeoutExpired:
        return (
            f"ERRO: o reencode de '{caminho_relativo}' passou {TEMPO_DO_FFMPEG // 60} min e foi cortado. "
            "Divide o video ou corre o ffmpeg como card do terminal (tool_executar_processo) para "
            "acompanhar o progresso."
        )
    except RuntimeError as falha:
        return f"ERRO: {falha}"
    except Exception as falha:
        return f"ERRO: o reencode falhou ({falha})."

    gasto = time.time() - inicio
    try:
        novo = _sondar(saida)
        gop_novo, keyframes_novo = _gop_medio(saida)
    except Exception:
        novo, gop_novo, keyframes_novo = {}, None, 0
    tamanho_origem = os.path.getsize(alvo)
    tamanho_novo = os.path.getsize(saida) if os.path.exists(saida) else 0
    linhas = [
        f"GRAVADO: {relativo} em {gasto:.1f} s "
        f"({tamanho_origem / 1e6:.1f} MB -> {tamanho_novo / 1e6:.1f} MB)",
        "",
        _texto_do_video(relativo, novo, gop_novo, keyframes_novo) if novo
        else f"Novo ficheiro com keyframe a cada {gop} quadros.",
    ]
    return "\n".join(linhas)


@register(
    "tool_baixar_arquivo",
    "Traz um ficheiro da internet para dentro do projeto, com progresso e sem o deixar pela metade: "
    "descarrega para um temporario e so o move para o destino quando o tamanho confere. O destino vive "
    "dentro do projeto (ex: gerados/<projeto>/imagens/video.mp4) e nada e escrito fora dele.",
    {
        "url": {
            "tipo": "STRING", "obrig": True, "padrao": "",
            "desc": "Endereco direto do ficheiro (http/https).",
        },
        "destino": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "Caminho de destino DENTRO do projeto (ex: gerados/game/imagens/video.mp4). Vazio grava em gerados/<projeto>/baixados/<nome do ficheiro>.",
        },
        "projeto": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "Gaveta de gerados/ (ex: 'unreal'). Vazio usa o projeto aberto; preenchido fixa a sessao nessa gaveta.",
        },
    },
)
def tool_baixar_arquivo(url, destino="", projeto=""):
    if (projeto or "").strip():
        definir_projeto_do_material(projeto)
    endereco = str(url or "").strip()
    if not endereco.lower().startswith(("http://", "https://")):
        return "ERRO: indique um endereco http ou https."
    if (destino or "").strip():
        alvo, erro = resolver_caminho(destino, permitir_extra=False, permitir_escrita=True)
    else:
        nome = os.path.basename(urllib.parse.urlparse(endereco).path) or "arquivo"
        alvo, erro = os.path.abspath(destino_de_material("baixado", nome)), ""
    if erro:
        return erro
    os.makedirs(os.path.dirname(alvo) or ".", exist_ok=True)
    parcial = alvo + ".parcial"
    emit_event("executing", function=f"Baixando {endereco[:90]}")

    pedido = urllib.request.Request(endereco, headers={"User-Agent": "AxioCoder/1.0"})
    escrito = 0
    total = 0
    try:
        with urllib.request.urlopen(pedido, timeout=60) as resposta, open(parcial, "wb") as ficheiro:
            total = int(resposta.headers.get("Content-Length") or 0)
            ultimo_aviso = 0.0
            while True:
                bloco = resposta.read(BLOCOS_DE_DOWNLOAD)
                if not bloco:
                    break
                ficheiro.write(bloco)
                escrito += len(bloco)
                agora = time.time()
                if agora - ultimo_aviso > 2:
                    ultimo_aviso = agora
                    if total:
                        emit_event(
                            "status",
                            message=f"Baixando {os.path.basename(alvo)}: {escrito / 1e6:.1f} de {total / 1e6:.1f} MB",
                        )
                    else:
                        emit_event("status", message=f"Baixando {os.path.basename(alvo)}: {escrito / 1e6:.1f} MB")
    except (urllib.error.URLError, socket.timeout, OSError) as falha:
        try:
            os.remove(parcial)
        except OSError:
            pass
        return f"ERRO: o download falhou ({falha}). Nada ficou no destino."
    except Exception as falha:
        try:
            os.remove(parcial)
        except OSError:
            pass
        return f"ERRO: o download falhou ({falha})."

    if total and escrito != total:
        tamanho_obtido = os.path.getsize(parcial) if os.path.exists(parcial) else 0
        try:
            os.remove(parcial)
        except OSError:
            pass
        return (
            f"ERRO: o servidor prometeu {total} bytes e chegaram {tamanho_obtido}. O ficheiro ficou "
            "incompleto e foi apagado - tente outra vez."
        )
    os.replace(parcial, alvo)
    detalhe = f", de {total} bytes anunciados" if total else ""
    return f"GRAVADO: {destino} ({escrito / 1e6:.1f} MB{detalhe}) - {endereco}"
