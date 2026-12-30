from flask import Blueprint, jsonify, request

from src.backend.services import conectores

conectores_bp = Blueprint("conectores", __name__)


@conectores_bp.route('/api/conectores', methods=['GET'])
def ver_conectores():
    try:
        forcar = (request.args.get("forcar") or "") in ("1", "true", "sim")
        return jsonify(conectores.retrato(forcar=forcar))
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


@conectores_bp.route('/api/conectores/youtube/conectar', methods=['POST'])
def conectar_youtube():
    try:
        resultado = conectores.conectar_youtube()
        return jsonify(resultado), 200 if resultado.get("ok") else 400
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


@conectores_bp.route('/api/conectores/<conector_id>/conectar', methods=['POST'])
def conectar_conector(conector_id):
    try:
        resultado = conectores.conectar(conector_id)
        return jsonify(resultado), 200 if resultado.get("ok") else 400
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


@conectores_bp.route('/api/conectores/<conector_id>/resultado', methods=['GET'])
def resultado_conector(conector_id):
    try:
        return jsonify(conectores.resultado_oauth(conector_id))
    except Exception as e:
        return jsonify({"ok": False, "estado": "erro", "erro": str(e)}), 500


@conectores_bp.route('/api/conectores/<conector_id>/cancelar', methods=['POST'])
def cancelar_conector(conector_id):
    try:
        resultado = conectores.cancelar(conector_id)
        return jsonify(resultado), 200 if resultado.get("ok") else 400
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


@conectores_bp.route('/api/conectores/<conector_id>/desconectar', methods=['POST'])
def desconectar_conector(conector_id):
    try:
        resultado = conectores.desconectar(conector_id)
        return jsonify(resultado), 200 if resultado.get("ok") else 400
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500
