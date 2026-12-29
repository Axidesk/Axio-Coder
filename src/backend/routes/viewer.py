import os
import shutil
import subprocess

from flask import Blueprint, jsonify, request, send_file

from src.backend.routes.static import pasta_da_area
from src.backend.services import cache_modelos
from src.backend.services.file_service import caminho_contido, resolver_caminho
from src.backend.state import estado

viewer_bp = Blueprint("viewer", __name__)

FORMATOS_DE_AUDIO = {
    "mp3": ["-vn", "-c:a", "libmp3lame", "-q:a", "2"],
    "wav": ["-vn", "-c:a", "pcm_s16le"],
    "ogg": ["-vn", "-c:a", "libvorbis", "-q:a", "5"],
    "m4a": ["-vn", "-c:a", "aac", "-b:a", "192k"],
    "flac": ["-vn", "-c:a", "flac"],
    "opus": ["-vn", "-c:a", "libopus", "-b:a", "128k"],
}
TEMPO_DA_CONVERSAO = 300


def _caminho_de_projeto(relativo, area):
    if not area:
        return resolver_caminho(relativo, permitir_extra=False)
    raiz = pasta_da_area(area)
    if not raiz:
        return None, "area sem pasta: " + area
    rel = str(relativo).replace("\\\\", os.sep).replace("/", os.sep)
    if os.path.isabs(rel):
        return None, "com area o caminho tem de ser relativo ao projeto"
    alvo = os.path.abspath(os.path.join(raiz, rel))
    if not caminho_contido(alvo, raiz):
        return None, "o caminho esta fora da pasta da area"
    return alvo, ""


def _nome_convertido(caminho, formato):
    base, _ = os.path.splitext(caminho)
    destino = base + "." + formato
    n = 2
    while os.path.exists(destino):
        destino = "%s (%d).%s" % (base, n, formato)
        n += 1
    return destino


@viewer_bp.route('/api/audio/convert', methods=['POST'])
def audio_convert():
    dados = request.get_json(silent=True) or {}
    relativo = str(dados.get("caminho") or "").strip()
    formato = str(dados.get("formato") or "").strip().lower()
    if formato not in FORMATOS_DE_AUDIO:
        return jsonify({"error": "formato nao suportado: " + (formato or "(vazio)")}), 400
    area = str(dados.get("area") or "").strip()
    if not relativo:
        return jsonify({"error": "caminho em falta"}), 400
    caminho, erro = _caminho_de_projeto(relativo, area)
    if erro or not caminho or not os.path.isfile(caminho):
        return jsonify({"error": erro or "ficheiro nao encontrado"}), 404
    if os.path.splitext(caminho)[1].lower() == "." + formato:
        return jsonify({"error": "o ficheiro ja esta em " + formato.upper()}), 400
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return jsonify({"error": "ffmpeg nao encontrado no PATH"}), 500
    destino = _nome_convertido(caminho, formato)
    comando = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", caminho] + FORMATOS_DE_AUDIO[formato] + [destino]
    try:
        corrida = subprocess.run(
            comando,
            capture_output=True,
            text=True,
            timeout=TEMPO_DA_CONVERSAO,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception as e:
        return jsonify({"error": "falha ao converter: " + str(e)}), 500
    if corrida.returncode != 0 or not os.path.isfile(destino):
        linhas = (corrida.stderr or "").strip().splitlines()
        motivo = linhas[-1] if linhas else ("codigo " + str(corrida.returncode))
        return jsonify({"error": "o ffmpeg recusou: " + motivo}), 500
    raiz = pasta_da_area(area) if area else (estado.get("pasta_raiz") or "")
    rel_destino = destino
    if raiz:
        try:
            rel = os.path.relpath(destino, raiz)
            if not rel.startswith(".."):
                rel_destino = rel.replace(os.sep, "/")
        except ValueError:
            pass
    return jsonify({
        "ok": True,
        "caminho": rel_destino,
        "nome": os.path.basename(destino),
        "bytes": os.path.getsize(destino),
    })


def _alvo():
    relativo = (request.args.get("caminho") or "").strip()
    if not relativo:
        return None, (jsonify({"error": "caminho em falta"}), 400)
    caminho, erro = resolver_caminho(relativo, permitir_extra=False)
    if erro or not caminho:
        return None, (jsonify({"error": erro or "caminho invalido"}), 403)
    return caminho, None


@viewer_bp.route('/api/modelo_convertido', methods=['GET'])
def modelo_convertido():
    caminho, falha = _alvo()
    if falha:
        return falha
    guardado = cache_modelos.ler(caminho)
    if not guardado:
        return '', 204
    resposta = send_file(guardado, mimetype='application/octet-stream')
    resposta.headers['Cache-Control'] = 'no-store'
    return resposta


@viewer_bp.route('/api/modelo_convertido', methods=['POST'])
def guardar_modelo_convertido():
    caminho, falha = _alvo()
    if falha:
        return falha
    conteudo = request.get_data()
    if not conteudo:
        return jsonify({"error": "corpo vazio"}), 400
    guardado = cache_modelos.gravar(caminho, conteudo)
    if not guardado:
        return jsonify({"error": "origem indisponivel"}), 409
    return jsonify({"ok": True, "bytes": len(conteudo), "removidos": cache_modelos.limpar_excedente()})
