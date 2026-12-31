from flask import Blueprint, jsonify, request
from src.backend.services import memorias, uso_dados

memorias_bp = Blueprint("memorias", __name__)


@memorias_bp.route('/api/memorias', methods=['GET'])
def ver_memorias():
    try:
        return jsonify(memorias.retrato())
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


@memorias_bp.route('/api/memorias/opcao', methods=['POST'])
def trocar_opcao_de_memorias():
    dados = request.json or {}
    try:
        uso_dados.definir(dados.get("chave", ""), dados.get("valor"))
        return jsonify(memorias.retrato())
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400


@memorias_bp.route('/api/memorias/texto', methods=['GET'])
def ver_texto_de_memorias():
    try:
        qual = request.args.get("qual", "")
        return jsonify({"ok": True, "qual": qual, "texto": memorias.texto(qual)})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400


@memorias_bp.route('/api/memorias/texto', methods=['POST'])
def salvar_texto_de_memorias():
    dados = request.json or {}
    try:
        total = memorias.gravar(dados.get("qual", ""), dados.get("texto", ""))
        return jsonify({"ok": True, "total": total})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400


@memorias_bp.route('/api/memorias/conhecimento', methods=['GET'])
def listar_conhecimento():
    from src.backend.services import conhecimento
    try:
        return jsonify({"ok": True, "notas": conhecimento.listar()})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


@memorias_bp.route('/api/memorias/conhecimento/nota', methods=['GET'])
def ler_nota_conhecimento():
    from src.backend.services import conhecimento
    try:
        titulo = request.args.get("titulo", "")
        return jsonify({"ok": True, "titulo": titulo, "texto": conhecimento.ler(titulo)})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400


@memorias_bp.route('/api/memorias/conhecimento/nota', methods=['POST'])
def gravar_nota_conhecimento():
    from src.backend.services import conhecimento
    dados = request.json or {}
    try:
        r = conhecimento.gravar(dados.get("titulo", ""), dados.get("texto", ""))
        return jsonify({"ok": True, "vetor": r.get("vetor", "")})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400
