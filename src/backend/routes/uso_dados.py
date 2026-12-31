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


@uso_dados_bp.route('/api/uso_dados/texto', methods=['GET'])
def ver_texto_editavel():
    try:
        qual = request.args.get("qual", "")
        return jsonify({"ok": True, "qual": qual, "texto": uso_dados.texto_editavel(qual)})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400


@uso_dados_bp.route('/api/uso_dados/texto', methods=['POST'])
def salvar_texto_editavel():
    dados = request.json or {}
    try:
        total = uso_dados.gravar_texto_editavel(dados.get("qual", ""), dados.get("texto", ""))
        return jsonify({"ok": True, "total": total})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400


@uso_dados_bp.route('/api/uso_dados/conhecimento', methods=['GET'])
def listar_conhecimento():
    from src.backend.services import conhecimento
    try:
        return jsonify({"ok": True, "notas": conhecimento.listar()})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


@uso_dados_bp.route('/api/uso_dados/conhecimento/nota', methods=['GET'])
def ler_nota_conhecimento():
    from src.backend.services import conhecimento
    try:
        titulo = request.args.get("titulo", "")
        return jsonify({"ok": True, "titulo": titulo, "texto": conhecimento.ler(titulo)})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400


@uso_dados_bp.route('/api/uso_dados/conhecimento/nota', methods=['POST'])
def gravar_nota_conhecimento():
    from src.backend.services import conhecimento
    dados = request.json or {}
    try:
        r = conhecimento.gravar(dados.get("titulo", ""), dados.get("texto", ""))
        return jsonify({"ok": True, "vetor": r.get("vetor", "")})
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400



