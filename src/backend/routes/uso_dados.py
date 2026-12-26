from flask import Blueprint, jsonify, request
from src.backend.services import uso_dados

uso_dados_bp = Blueprint("uso_dados", __name__)


@uso_dados_bp.route('/api/uso_dados', methods=['GET'])
def ver_uso_dados():
    try:
        return jsonify(uso_dados.retrato())
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


@uso_dados_bp.route('/api/uso_dados/preferencia', methods=['POST'])
def trocar_preferencia_de_dados():
    dados = request.json or {}
    try:
        uso_dados.definir(dados.get("chave", ""), dados.get("valor"))
        return jsonify(uso_dados.retrato())
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400


@uso_dados_bp.route('/api/uso_dados/limpar', methods=['POST'])
def limpar_dados_temporarios():
    dados = request.json or {}
    try:
        return jsonify(uso_dados.limpar(dados.get("pasta", "")))
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400


@uso_dados_bp.route('/api/uso_dados/zerar', methods=['POST'])
def zerar_contador_do_modelo():
    dados = request.json or {}
    try:
        uso_dados.zerar_contador(dados.get("modelo", ""))
        return jsonify(uso_dados.retrato())
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400
