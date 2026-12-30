"""Ver video: entregar ao modelo o que um ficheiro mostra, em folhas de contacto medidas."""
import io
import mimetypes
import os
import shutil
import subprocess
import tempfile
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src.backend.services import creditos
from src.backend.services.file_service import resolver_caminho
from src.backend.services.imagem import codificar_para_envio, registar_imagem_olhada
from src.backend.state import caminho_estado_projeto, emit_event
from src.backend.tools.registry import register

LARGURA_FOLHA = 1200
AMOSTRAS_DE_MOVIMENTO = 8
LARGURA_QUADRO = 1600
MAXIMO_FOLHAS = 36
TEMPO_DO_FFMPEG = 900
LARGURA_PROXY = 64
ALTURA_PROXY = 36
MODELO_AUDIO = "small"
TEMPO_DA_TRANSCRICAO = 1800
MODELOS_GEMINI = ("gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite")
LIMITE_GEMINI = 18 * 1024 * 1024
TEMPO_DO_GEMINI = 300
JANELA_DO_AUDIO = 1024
SALTO_DO_AUDIO = 512
SEGUNDOS_DO_RETRATO = 45
BANDA_DA_VOZ = (200.0, 4000.0)
BANDA_GRAVE = (20.0, 200.0)


def _cv2():
    try:
        import cv2
        return cv2
    except Exception:
        return None


def _segundos(valor, padrao=0.0):
    texto = str(valor or "").strip().replace(",", ".")
    if not texto:
        return float(padrao)
    try:
        partes = texto.split(":")
        total = 0.0
        for parte in partes:
            total = total * 60 + float(parte)
        return max(0.0, total)
    except ValueError:
        return float(padrao)


def _rotulo(segundos):
    segundos = max(0.0, float(segundos))
    minutos = int(segundos // 60)
    resto = segundos - minutos * 60
    if minutos >= 60:
        horas = minutos // 60
        return f"{horas}:{minutos % 60:02d}:{resto:04.1f}"
    return f"{minutos}:{resto:04.1f}"


def _fonte(tamanho):
    for nome in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(nome, tamanho)
        except Exception:
            continue
    return ImageFont.load_default()


def _medidas(caminho):
    cv2 = _cv2()
    if cv2 is None:
        raise RuntimeError("OpenCV nao esta instalado: 'pip install opencv-python'.")
    captura = cv2.VideoCapture(caminho)
    if not captura.isOpened():
        raise RuntimeError("nao consegui abrir o ficheiro como video.")
    try:
        fps = float(captura.get(cv2.CAP_PROP_FPS) or 0) or 25.0
        quadros = int(captura.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        largura = int(captura.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        altura = int(captura.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    finally:
        captura.release()
    duracao = quadros / fps if fps else 0.0
    return {"fps": fps, "quadros": quadros, "largura": largura, "altura": altura, "duracao": duracao}


def _tem_audio(caminho):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return True
    try:
        saida = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=codec_type", "-of", "csv=p=0", caminho],
            capture_output=True, text=True, timeout=60,
        ).stdout
        return "audio" in saida.lower()
    except Exception:
        return True


_MOTORES_WHISPER = {}


def _motor_whisper(modelo):
    if modelo not in _MOTORES_WHISPER:
        from faster_whisper import WhisperModel

        try:
            _MOTORES_WHISPER[modelo] = WhisperModel(modelo, device="cuda", compute_type="float16")
        except Exception:
            _MOTORES_WHISPER[modelo] = WhisperModel(modelo, device="cpu", compute_type="int8")
    return _MOTORES_WHISPER[modelo]


def _transcrever(ffmpeg, caminho, modelo=MODELO_AUDIO):
    bruto = os.path.join(tempfile.gettempdir(), f"axio_voz_{os.getpid()}_{int(time.time() * 1000)}.f32")
    try:
        subprocess.run(
            [ffmpeg, "-v", "error", "-i", caminho, "-vn", "-ac", "1", "-ar", "16000",
             "-f", "f32le", "-y", bruto],
            capture_output=True, timeout=TEMPO_DA_TRANSCRICAO,
        )
        if not os.path.exists(bruto):
            return None, "ffmpeg nao extraiu o audio"
        audio = np.fromfile(bruto, dtype=np.float32)
        if audio.size == 0:
            return None, "audio vazio"
        motor = _motor_whisper(modelo)
        segmentos, info = motor.transcribe(
            audio, vad_filter=False, condition_on_previous_text=False, no_speech_threshold=0.6,
        )
        trechos = [(float(s.start), float(s.end), s.text.strip()) for s in segmentos if s.text.strip()]
        return trechos, info.language
    except Exception as falha:
        return None, f"{type(falha).__name__}: {falha}"
    finally:
        try:
            os.remove(bruto)
        except Exception:
            pass


def _so_audio(caminho):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return False
    try:
        saida = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", caminho],
            capture_output=True, text=True, timeout=60,
        ).stdout.lower()
    except Exception:
        return False
    tipos = saida.split()
    return "audio" in tipos and "video" not in tipos


def _duracao_pelo_ffprobe(caminho):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return 0.0
    try:
        saida = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", caminho],
            capture_output=True, text=True, timeout=60,
        ).stdout.strip()
        return max(0.0, float(saida))
    except Exception:
        return 0.0


def _ler_so_audio(ffmpeg, caminho, caminho_relativo, transcrever, modelo_audio):
    duracao = _duracao_pelo_ffprobe(caminho)
    retrato = _analise_do_audio(ffmpeg, caminho)
    linhas = [
        f"AUDIO '{caminho_relativo}': {_rotulo(duracao) if duracao > 0 else 'duracao desconhecida'}.",
        f"LEITURA: {retrato.get('resumo', 'nao analisado')} - leitura de audio {retrato.get('estado', 'indefinido')}.",
    ]
    pedido_de_fala = str(transcrever or "auto").strip().lower()
    if pedido_de_fala == "nao" or (
        pedido_de_fala != "sim" and retrato.get("estado") != "fala_provavel"
    ):
        linhas.append(
            "FALA: transcricao NAO corrida - o audio nao pareceu fala "
            "(para forcar: transcrever='sim')."
        )
        return "\n".join(linhas)
    emit_event("executing", function=f"Transcrevendo o audio: {caminho_relativo}")
    trechos, lingua = _transcrever(ffmpeg, caminho, modelo_audio)
    if trechos is None:
        linhas.append(f"FALA: nao consegui transcrever o audio ({lingua}).")
    elif not trechos:
        linhas.append("FALA: ha audio, mas nenhuma voz detectada.")
    else:
        linhas.append(
            f"FALA (transcricao automatica, whisper {modelo_audio}, lingua {lingua}):\n"
            + "\n".join(f"  [{_rotulo(s)}] {t}" for s, _e, t in trechos)
        )
    return "\n".join(linhas)


def _curva_de_movimento(ffmpeg, caminho):
    pasta = tempfile.mkdtemp(prefix="axio_movimento_")
    bruto = os.path.join(pasta, "proxy.raw")
    try:
        subprocess.run(
            [
                ffmpeg, "-v", "error", "-i", caminho,
                "-vf", f"fps={AMOSTRAS_DE_MOVIMENTO},scale={LARGURA_PROXY}:{ALTURA_PROXY}",
                "-f", "rawvideo", "-pix_fmt", "gray", "-y", bruto,
            ],
            capture_output=True, timeout=TEMPO_DO_FFMPEG,
        )
        if not os.path.exists(bruto):
            return np.zeros(0), 1.0 / AMOSTRAS_DE_MOVIMENTO
        dados = np.fromfile(bruto, dtype=np.uint8)
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
    lado = LARGURA_PROXY * ALTURA_PROXY
    total = dados.size // lado
    if total < 3:
        return np.zeros(0), 1.0 / AMOSTRAS_DE_MOVIMENTO
    cubo = dados[: total * lado].reshape(total, ALTURA_PROXY, LARGURA_PROXY).astype(np.float32)
    diferencas = np.abs(np.diff(cubo, axis=0)).mean(axis=(1, 2)) / 255.0
    return diferencas, 1.0 / AMOSTRAS_DE_MOVIMENTO


def _cortes(diferencas, passo):
    if diferencas.size < 3:
        return []
    limite = max(0.08, float(diferencas.mean() + 2.5 * diferencas.std()))
    marcas = []
    for indice in range(1, diferencas.size - 1):
        valor = float(diferencas[indice])
        if valor < limite:
            continue
        if valor < float(diferencas[indice - 1]) or valor < float(diferencas[indice + 1]):
            continue
        marcas.append((indice + 1) * passo)
    juntos = []
    for quando in marcas:
        if not juntos or quando - juntos[-1] > 0.6:
            juntos.append(quando)
    return juntos


def _picos(diferencas, passo, quantos=5):
    if diferencas.size < 2:
        return []
    ordem = np.argsort(diferencas)[::-1][:quantos]
    return sorted((float((indice + 1) * passo), float(diferencas[indice])) for indice in ordem)


def _trecho_agitado(diferencas, passo, janela=0.6):
    """Faixa de maior movimento continuo, em segundos - a media move-se, o pico de um quadro nao."""
    if diferencas.size < 3:
        return None
    amostras = max(1, int(round(janela / passo)))
    if amostras >= diferencas.size:
        return (0.0, float(diferencas.size * passo))
    somas = np.convolve(diferencas, np.ones(amostras) / amostras, mode="valid")
    melhor = int(np.argmax(somas))
    return (float(melhor * passo), float((melhor + amostras) * passo))


def _espalhar(tempos, duracao, maximo):
    ordenados = sorted({round(float(t), 2) for t in tempos if 0 <= float(t) < duracao})
    if not ordenados:
        ordenados = [0.0]
    if len(ordenados) > maximo:
        salto = len(ordenados) / maximo
        return [ordenados[int(i * salto)] for i in range(maximo)]
    while len(ordenados) < maximo:
        vazios = [(b - a, (a + b) / 2) for a, b in zip(ordenados, ordenados[1:])]
        vazios.append((duracao - ordenados[-1], (ordenados[-1] + duracao) / 2))
        vazios.append((ordenados[0], ordenados[0] / 2))
        vazios = [v for v in vazios if v[0] > 0.35]
        if not vazios:
            break
        vazios.sort(reverse=True)
        ordenados = sorted(ordenados + [round(vazios[0][1], 2)])
    return ordenados


def _uniforme(inicio, fim, maximo, salto_minimo=0.2):
    if fim <= inicio:
        fim = inicio + 1.0
    salto = max(float(salto_minimo), (fim - inicio) / max(1, maximo))
    tempos = []
    quando = inicio
    while quando < fim and len(tempos) < maximo:
        tempos.append(round(quando, 2))
        quando += salto
    return tempos or [inicio]


def _gravar_quadro(ffmpeg, caminho, quando, largura, destino):
    subprocess.run(
        [
            ffmpeg, "-v", "error", "-ss", f"{max(0.0, quando):.3f}", "-i", caminho,
            "-frames:v", "1", "-vf", f"scale={largura}:-2", "-y", destino,
        ],
        capture_output=True, timeout=120,
    )
    if not os.path.exists(destino) or os.path.getsize(destino) == 0:
        return None
    try:
        with Image.open(destino) as imagem:
            imagem.load()
            return imagem.convert("RGB")
    except Exception:
        return None


def _folha(quadros, colunas, largura_folha=LARGURA_FOLHA):
    colunas = max(1, min(int(colunas or 4), len(quadros)))
    linhas = (len(quadros) + colunas - 1) // colunas
    largura_celula = max(120, largura_folha // colunas)
    primeira = quadros[0][1]
    proporcao = (primeira.height / primeira.width) if primeira.width else 0.5625
    altura_celula = max(60, int(round(largura_celula * proporcao)))
    faixa = 20
    folga = 4
    largura = colunas * largura_celula + (colunas + 1) * folga
    altura = linhas * (altura_celula + faixa) + (linhas + 1) * folga
    tela = Image.new("RGB", (largura, altura), (16, 16, 16))
    desenho = ImageDraw.Draw(tela)
    fonte = _fonte(13)
    for indice, (quando, imagem) in enumerate(quadros):
        coluna = indice % colunas
        linha = indice // colunas
        x = folga + coluna * (largura_celula + folga)
        y = folga + linha * (altura_celula + faixa + folga)
        tela.paste(imagem.resize((largura_celula, altura_celula), Image.Resampling.LANCZOS), (x, y))
        desenho.text((x + 5, y + altura_celula + 1), f"{indice + 1:02d}  {_rotulo(quando)}",
                     fill=(205, 205, 205), font=fonte)
    return tela


def _pasta_das_folhas():
    pasta = caminho_estado_projeto("prints")
    if not pasta:
        pasta = os.path.join(tempfile.gettempdir(), "axio_video")
    os.makedirs(pasta, exist_ok=True)
    return pasta


def _entregar(folhas, caminho_relativo, texto):
    entregas = []
    pasta = _pasta_das_folhas()
    base = "video_" + os.path.splitext(os.path.basename(caminho_relativo))[0][:40] + "_" + time.strftime("%H%M%S")
    for indice, folha in enumerate(folhas, 1):
        nome = os.path.join(pasta, f"{base}_{indice}.png")
        try:
            folha.save(nome, format="PNG", optimize=True)
            registar_imagem_olhada(nome)
        except Exception:
            nome = ""
        buffer = io.BytesIO()
        folha.save(buffer, format="PNG", optimize=True)
        base64_img, mime, _ = codificar_para_envio(buffer.getvalue())
        entregas.append({
            "base64": base64_img,
            "mime": mime,
            "rotulo": f"[Video '{caminho_relativo}' - folha {indice}/{len(folhas)}]",
        })
    resultado = {"texto": texto + (f"\nFolhas gravadas em: {pasta}" if pasta else "")}
    if len(entregas) == 1:
        resultado["imagem"] = entregas[0]
    else:
        resultado["imagens"] = entregas
    return resultado


def _gemini_video(caminho, pergunta):
    from google.genai import types

    from src.backend.ai.gemini import get_gemini_client_estudio

    tamanho = os.path.getsize(caminho)
    if tamanho > LIMITE_GEMINI:
        return None, (
            f"o ficheiro tem {tamanho / 1e6:.1f} MB e o envio direto aceita ate "
            f"{LIMITE_GEMINI / 1e6:.0f} MB - use o modo local (fonte='local') ou corte o video"
        )
    try:
        cliente = get_gemini_client_estudio()
    except RuntimeError as falha:
        return None, str(falha)
    tipo = mimetypes.guess_type(caminho)[0] or "video/mp4"
    with open(caminho, "rb") as ficheiro:
        conteudo = ficheiro.read()
    partes = [
        types.Part.from_bytes(data=conteudo, mime_type=tipo),
        types.Part.from_text(text=pergunta),
    ]
    ultima = ""
    for modelo in MODELOS_GEMINI:
        try:
            resposta = cliente.models.generate_content(
                model=modelo,
                contents=partes,
                config=types.GenerateContentConfig(
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)
                ),
            )
        except Exception as falha:
            ultima = f"{type(falha).__name__}: {falha}"
            if "UNAVAILABLE" in str(falha) or "overloaded" in str(falha).lower():
                continue
            return None, ultima
        creditos.registar_google(resposta, modelo)
        texto = (getattr(resposta, "text", "") or "").strip()
        if texto:
            return texto, getattr(resposta, "usage_metadata", None)
        ultima = f"{modelo} respondeu sem texto"
    return None, ultima or "nenhum modelo respondeu"


PEDIDO_PADRAO = (
    "Descreve em portugues o que acontece neste video, por partes: "
    "(1) O que se ve: cenario, objetos, personagens, cores e luz. "
    "(2) Movimento: o que se move, para onde, com que ritmo; a camara esta fixa ou anda? "
    "(3) O que muda do inicio ao fim, em ordem. "
    "(4) Fala, musica ou ruido que se ouve. "
    "Diz o instante (m:ss) de cada coisa importante. Nao inventes o que nao aparece."
)


def _fonte_pedida(fonte, caminho):
    escolhida = str(fonte or "auto").strip().lower()
    if escolhida != "gemini":
        return "local", ""
    tamanho = os.path.getsize(caminho)
    if tamanho > LIMITE_GEMINI:
        return "local", (
            f"tem {tamanho / 1e6:.1f} MB e o envio direto aceita ate {LIMITE_GEMINI / 1e6:.0f} MB"
        )
    return "gemini", ""


def _analise_do_audio(ffmpeg, caminho):
    bruto = os.path.join(tempfile.gettempdir(), f"axio_retrato_{os.getpid()}_{int(time.time() * 1000)}.f32")
    try:
        subprocess.run(
            [ffmpeg, "-v", "error", "-i", caminho, "-vn", "-ac", "1", "-ar", "16000",
             "-t", str(SEGUNDOS_DO_RETRATO), "-f", "f32le", "-y", bruto],
            capture_output=True, timeout=120,
        )
        if not os.path.exists(bruto):
            return {"estado": "indefinido", "resumo": "o ffmpeg nao extraiu o audio"}
        audio = np.fromfile(bruto, dtype=np.float32)
    finally:
        try:
            os.remove(bruto)
        except Exception:
            pass
    if audio.size < 16000 * 2:
        return {"estado": "indefinido", "resumo": "menos de 2 s de audio"}
    pico = float(np.abs(audio).max())
    if pico < 0.01:
        return {"estado": "mudo", "resumo": "a faixa de som esta praticamente em silencio"}
    total = 1 + (audio.size - JANELA_DO_AUDIO) // SALTO_DO_AUDIO
    indices = np.arange(JANELA_DO_AUDIO)[None, :] + SALTO_DO_AUDIO * np.arange(total)[:, None]
    janelas = audio[indices]
    rms = np.sqrt((janelas.astype(np.float32) ** 2).mean(axis=1))
    silencioso = float((rms < pico * 0.02).mean())
    baixo, alto = np.percentile(rms, [10, 90])
    dinamica = float(alto / max(baixo, 1e-6))
    amostras = janelas[:: max(1, total // 60)].astype(np.float32)
    espectro = np.abs(np.fft.rfft(amostras * np.hanning(JANELA_DO_AUDIO), axis=1)).mean(axis=0)
    frequencias = np.fft.rfftfreq(JANELA_DO_AUDIO, d=1.0 / 16000)

    def fatia(intervalo):
        mascara = (frequencias >= intervalo[0]) & (frequencias < intervalo[1])
        return float(espectro[mascara].sum())

    grave = fatia(BANDA_GRAVE)
    voz = fatia(BANDA_DA_VOZ)
    agudo = fatia((4000.0, 8000.0))
    soma = grave + voz + agudo + 1e-9
    fracao_voz = voz / soma
    fracao_grave = grave / soma
    resumo = (
        f"banda da fala {fracao_voz * 100:.0f}% da energia, graves {fracao_grave * 100:.0f}%, "
        f"pausas {silencioso * 100:.0f}%, dinamica {dinamica:.1f}x"
    )
    if fracao_voz >= 0.34 and (silencioso >= 0.18 or dinamica >= 4.0):
        return {"estado": "fala_provavel", "resumo": resumo}
    if fracao_grave >= 0.45 or silencioso < 0.08:
        return {"estado": "musica_provavel", "resumo": resumo}
    return {"estado": "indefinido", "resumo": resumo}


@register(
    "tool_ver_video",
    "Olha para um video: extrai fotogramas em folhas de contacto numeradas (12 por imagem, com o "
    "tempo). 'mapa' segue cortes de cena e picos de movimento; 'denso' ve uma faixa segundo a "
    "segundo; 'quadro' abre um instante em tamanho real. Tambem OUVE: num ficheiro so de audio "
    "(.wav, .mp3, .ogg, .m4a, .flac) transcreve a fala com whisper local. A transcricao do audio "
    "(whisper local) so corre quando o audio PARECE voz. Com fonte='gemini' manda o video inteiro "
    "e responde a 'pergunta' - mas as folhas vem sempre junto, para conferir. "
    "LEIA O MANUAL: tool_manual('tool_ver_video').",
    {
        "caminho_relativo": {
            "tipo": "STRING", "obrig": True, "padrao": "",
            "desc": "Ficheiro de video ou de audio dentro do projeto (.mp4, .mov, .avi, .mkv, .webm, .wav, .mp3, .ogg, .m4a, .flac).",
        },
        "modo": {
            "tipo": "STRING", "obrig": False, "padrao": "mapa",
            "desc": "'mapa' (cortes de cena + picos de movimento), 'denso' (faixa segundo a segundo, use inicio/fim) ou 'quadro' (um instante em tamanho real, use alvo).",
        },
        "inicio": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "Comeco da faixa, em segundos ou 'm:ss' (ex: '1:20'). Vazio = do inicio.",
        },
        "fim": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "Fim da faixa. Vazio = ate ao fim do video.",
        },
        "alvo": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "Instante exato a abrir no modo 'quadro' (ex: '1:23.5').",
        },
        "maximo": {
            "tipo": "INTEGER", "obrig": False, "padrao": 12,
            "desc": "Quantos fotogramas no total (1 a 36). Acima de 12 saem varias folhas.",
        },
        "colunas": {
            "tipo": "INTEGER", "obrig": False, "padrao": 4,
            "desc": "Colunas por folha (3 a 6). Menos colunas = cada celula maior.",
        },
        "modelo_audio": {
            "tipo": "STRING", "obrig": False, "padrao": "small",
            "desc": "Modelo whisper da transcricao: tiny, base, small (padrao) ou medium. small = melhor equilibrio entre precisao e tempo.",
        },
        "fonte": {
            "tipo": "STRING", "obrig": False, "padrao": "auto",
            "desc": "'auto' (padrao: folhas de contacto locais, sem gastar nada), 'gemini' (manda o video inteiro com som e responde a 'pergunta' - as folhas vem SEMPRE junto, para conferir) ou 'local'.",
        },
        "transcrever": {
            "tipo": "STRING", "obrig": False, "padrao": "auto",
            "desc": "'auto' (padrao: so transcreve se o audio parecer voz), 'sim' (forca) ou 'nao' (video com musica ou sem som util - poupa o whisper).",
        },
        "pergunta": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "Com fonte='gemini': o que quer saber do video, em linguagem natural (ex: 'o que a pessoa faz e o que ela diz?').",
        },
    },
)
def tool_ver_video(caminho_relativo, modo="mapa", inicio="", fim="", alvo="", maximo=12, colunas=4, modelo_audio=MODELO_AUDIO, fonte="auto", transcrever="auto", pergunta=""):
    emit_event("executing", function=f"Olhando o video: {caminho_relativo}")
    caminho, erro = resolver_caminho(caminho_relativo, permitir_extra=True)
    if erro:
        return erro
    if not os.path.isfile(caminho):
        return f"ERRO: ficheiro nao encontrado: {caminho_relativo}"
    escolhida, motivo_do_gemini = _fonte_pedida(fonte, caminho)
    emit_event("executing", function=f"Lendo o video localmente: {caminho_relativo}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return "ERRO: 'ffmpeg' nao esta no PATH (winget install Gyan.FFmpeg)."

    try:
        medidas = _medidas(caminho)
    except RuntimeError as falha:
        if _so_audio(caminho):
            return _ler_so_audio(ffmpeg, caminho, caminho_relativo, transcrever, modelo_audio)
        return f"ERRO: {falha}"
    duracao = medidas["duracao"]
    if duracao <= 0:
        if _so_audio(caminho):
            return _ler_so_audio(ffmpeg, caminho, caminho_relativo, transcrever, modelo_audio)
        return f"ERRO: '{caminho_relativo}' nao tem duracao legivel (nao e um video?)."

    limite = max(1, min(int(maximo or 12), MAXIMO_FOLHAS))
    escolhido = str(modo or "mapa").strip().lower()
    pasta = tempfile.mkdtemp(prefix="axio_video_")
    try:
        if escolhido == "quadro":
            quando = _segundos(alvo or inicio, 0.0)
            if quando >= duracao:
                return f"ERRO: '{alvo or inicio}' esta fora do video (dura {_rotulo(duracao)})."
            largura = min(LARGURA_QUADRO, medidas["largura"] or LARGURA_QUADRO)
            imagem = _gravar_quadro(ffmpeg, caminho, quando, largura, os.path.join(pasta, "um.png"))
            if imagem is None:
                return f"ERRO: nao consegui extrair o fotograma em {_rotulo(quando)}."
            texto = (
                f"VIDEO '{caminho_relativo}': {medidas['largura']}x{medidas['altura']}, "
                f"{medidas['fps']:.3f} fps, {duracao:.2f} s.\n"
                f"FOTOGRAMA em {_rotulo(quando)}, entregue em tamanho real."
            )
            return _entregar([imagem], caminho_relativo, texto)

        fala = None
        if not _tem_audio(caminho):
            fala = "AUDIO: nenhuma faixa de som."
        else:
            retrato = _analise_do_audio(ffmpeg, caminho)
            pedido_de_fala = str(transcrever or "auto").strip().lower()
            if pedido_de_fala == "nao" or (
                pedido_de_fala != "sim" and retrato.get("estado") != "fala_provavel"
            ):
                fala = (
                    f"AUDIO: {retrato.get('resumo', 'nao analisado')} - leitura de audio "
                    f"{retrato.get('estado', 'indefinida')}, transcricao NAO corrida "
                    f"(para forcar: transcrever='sim')."
                )
            else:
                emit_event("executing", function="Transcrevendo a fala do video")
                trechos, lingua = _transcrever(ffmpeg, caminho, modelo_audio)
                if trechos is None:
                    fala = f"FALA: nao consegui transcrever o audio ({lingua})."
                elif not trechos:
                    fala = f"FALA: ha audio ({retrato.get('resumo', '')}), mas nenhuma voz detectada."
                else:
                    fala = (
                        f"FALA (transcricao automatica, whisper {modelo_audio}, lingua {lingua}):\n"
                        + "\n".join(f"  [{_rotulo(s)}] {t}" for s, _e, t in trechos)
                    )

        diferencas, passo = _curva_de_movimento(ffmpeg, caminho)
        cortes = _cortes(diferencas, passo)
        picos = _picos(diferencas, passo)

        if escolhido == "denso":
            comeco = _segundos(inicio, 0.0)
            final = _segundos(fim, duracao)
            if final <= comeco:
                final = duracao
            tempos = _uniforme(comeco, min(final, duracao), limite, 1.0)
        else:
            tempos = _espalhar([0.0] + cortes, duracao, limite) if cortes else _uniforme(0.0, duracao, limite)

        quadros = []
        for quando in tempos:
            imagem = _gravar_quadro(
                ffmpeg, caminho, quando, min(560, medidas["largura"] or 560),
                os.path.join(pasta, f"q_{len(quadros):03d}.png"),
            )
            if imagem is not None:
                quadros.append((quando, imagem))
        if not quadros:
            return f"ERRO: nao consegui extrair nenhum fotograma de '{caminho_relativo}'."

        por_folha = max(2, min(int(colunas or 4), 6) * 3)
        folhas = []
        indices = []
        for comeco in range(0, len(quadros), por_folha):
            bloco = quadros[comeco:comeco + por_folha]
            folhas.append(_folha(bloco, colunas))
            indices.append([(i + comeco + 1, t) for i, (t, _) in enumerate(bloco)])

        linhas = [
            f"VIDEO '{caminho_relativo}': {medidas['largura']}x{medidas['altura']}, "
            f"{medidas['fps']:.3f} fps, {duracao:.2f} s ({medidas['quadros']} quadros).",
            f"LEITURA: {len(quadros)} fotograma(s) em {len(folhas)} folha(s) de contacto; "
            f"movimento medido a {AMOSTRAS_DE_MOVIMENTO} amostras por segundo.",
            "CORTES DE CENA: "
            + (", ".join(_rotulo(t) for t in cortes[:12]) if cortes else "nenhum corte nitido (plano continuo)"),
        ]

        if fala:
            linhas.append(fala)
        media = float(diferencas.mean()) if diferencas.size else 0.0
        if picos and media > 0:
            linhas.append(
                "MOVIMENTO (picos): "
                + ", ".join(f"{_rotulo(t)} ({v / media:.1f}x a media)" for t, v in picos[:3])
            )
            agitado = _trecho_agitado(diferencas, passo)
            if agitado:
                linhas.append(f"TRECHO MAIS AGITADO: {_rotulo(agitado[0])} a {_rotulo(agitado[1])}")
        else:
            linhas.append("MOVIMENTO: praticamente parado (nenhuma mudanca mensuravel).")
        for numero, lista in enumerate(indices, 1):
            linhas.append(
                f"Folha {numero}: "
                + " | ".join(f"{i:02d}={_rotulo(t)}" for i, t in lista)
            )
        linhas.append(
            "Cada celula mostra o numero e o tempo. Para um trecho, use modo='denso' com inicio e fim; "
            "para um instante exato, modo='quadro' com alvo."
        )
        if escolhida == "gemini":
            emit_event("executing", function=f"Pedindo ao Gemini para ver o video: {caminho_relativo}")
            texto, extra = _gemini_video(caminho, pergunta.strip() or PEDIDO_PADRAO)
            if texto is not None:
                contagem = ""
                if extra is not None:
                    entrada = getattr(extra, "prompt_token_count", None)
                    saida = getattr(extra, "candidates_token_count", None)
                    if entrada:
                        contagem = f" [{entrada} de entrada, {saida or 0} de saida]"
                linhas.append("")
                linhas.append(f"O QUE O GEMINI DISSE{contagem} - confira nas folhas acima antes de afirmar:")
                linhas.append(texto)
            else:
                linhas.append(f"GEMINI: nao respondeu ({extra}); vale a leitura local acima.")
        elif motivo_do_gemini:
            linhas.append(f"GEMINI: nao usado porque {motivo_do_gemini}.")
        return _entregar(folhas, caminho_relativo, "\n".join(linhas))
    except subprocess.TimeoutExpired:
        return f"ERRO: a leitura de '{caminho_relativo}' passou {TEMPO_DO_FFMPEG}s e foi cortada."
    except Exception as falha:
        return f"ERRO: nao consegui ler '{caminho_relativo}' ({falha})."
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
