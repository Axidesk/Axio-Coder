from flask import Blueprint, jsonify, request, send_file

from src.backend.services import cofre

cofre_bp = Blueprint("cofre", __name__)


@cofre_bp.route('/api/cofre', methods=['GET'])
def ler_cofre():
    revelar = (request.args.get("revelar") or "").lower() in ("1", "true", "sim")
    return jsonify({
        "ok": True,
        "entradas": cofre.listar(revelar=revelar),
        "categorias": cofre.categorias(),
    })


@cofre_bp.route('/api/cofre', methods=['POST'])
def gravar_cofre():
    try:
        entrada = cofre.definir(request.json or {})
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    return jsonify({"ok": True, "entrada": entrada})


@cofre_bp.route('/api/cofre/ordem', methods=['POST'])
def ordenar_cofre():
    dados = request.json or {}
    try:
        cofre.reordenar(dados.get("categoria", ""), dados.get("ids") or [])
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    return jsonify({"ok": True})


@cofre_bp.route('/api/cofre/<entrada_id>', methods=['DELETE'])
def apagar_cofre(entrada_id):
    return jsonify({"ok": cofre.remover(entrada_id)})


@cofre_bp.route('/api/cofre/documentos', methods=['GET'])
def ler_documentos():
    return jsonify({"ok": True, "documentos": cofre.listar_documentos()})


@cofre_bp.route('/api/cofre/documentos', methods=['POST'])
def enviar_documento():
    dados = request.json or {}
    try:
        guardado = cofre.guardar_documento(
            dados.get("nome", ""),
            dados.get("conteudo", ""),
            base64_=True,
        )
    except ValueError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    return jsonify({"ok": True, **guardado})


@cofre_bp.route('/api/cofre/documentos/<path:nome>', methods=['GET'])
def abrir_documento(nome):
    caminho = cofre.caminho_do_documento(nome)
    if not caminho:
        return jsonify({"ok": False, "error": "documento nao encontrado"}), 404
    return send_file(caminho, as_attachment=False, download_name=nome)


@cofre_bp.route('/api/cofre/documentos/<path:nome>', methods=['DELETE'])
def apagar_documento(nome):
    return jsonify({"ok": cofre.remover_documento(nome)})
