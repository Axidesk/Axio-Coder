from flask import Blueprint, jsonify, request
from src.backend.memory.skills import (
    definir_ligada,
    importar_skill,
    listar_skills,
    pasta_skills,
    remover_skill,
)
from src.backend.services.settings import atualizar_settings, load_settings, save_settings

settings_bp = Blueprint("settings", __name__)


@settings_bp.route('/api/skills', methods=['GET'])
def listar_as_skills():
    try:
        skills = listar_skills()
        return jsonify({
            "ok": True,
            "pasta": pasta_skills(criar=False),
            "skills": [
                {
                    "nome": s["nome"],
                    "descricao": s["descricao"],
                    "ligada": s["ligada"],
                    "extras": s["extras"],
                    "kb": round(len(s["corpo"].encode("utf-8")) / 1024, 1),
                }
                for s in skills
            ],
        })
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@settings_bp.route('/api/skills/alternar', methods=['POST'])
def alternar_skill():
    dados = request.json or {}
    try:
        ligada = definir_ligada(dados.get("nome", ""), bool(dados.get("ligada")))
        return jsonify({"ok": True, "ligada": ligada})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@settings_bp.route('/api/skills/importar', methods=['POST'])
def importar_uma_skill():
    dados = request.json or {}
    try:
        return jsonify({"ok": True, "nome": importar_skill(dados.get("caminho", ""))})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@settings_bp.route('/api/skills/remover', methods=['POST'])
def remover_uma_skill():
    dados = request.json or {}
    try:
        return jsonify({"ok": remover_skill(dados.get("nome", ""))})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400

@settings_bp.route('/api/settings', methods=['GET'])
def obter_settings():
    return jsonify(load_settings())

@settings_bp.route('/api/settings', methods=['POST'])
def gravar_settings():
    dados = request.json or {}
    try:
        gravado = save_settings(dados)
        return jsonify({"ok": True, "settings": gravado})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@settings_bp.route('/api/settings/parcial', methods=['POST'])
def gravar_settings_parcial():
    try:
        return jsonify({"ok": True, "settings": atualizar_settings(request.json or {})})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500
