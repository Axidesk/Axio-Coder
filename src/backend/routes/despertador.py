from flask import Blueprint, jsonify, request

from src.backend.services import despertador

despertador_bp = Blueprint("despertador", __name__)


@despertador_bp.route('/api/despertador', methods=['GET'])
def ler_despertador():
    area = request.args.get("area", "")
    return jsonify({"ok": True, **despertador.retrato(area)})


@despertador_bp.route('/api/despertador', methods=['POST'])
def armar_despertador():
    dados = request.json or {}
    resultado = despertador.agendar(
        quando=dados.get("quando", ""),
        depois_de=dados.get("depois_de", ""),
        quando_processo=dados.get("quando_processo", ""),
        quando_ficheiro=dados.get("quando_ficheiro", ""),
        nota=dados.get("nota", ""),
        sinal=dados.get("sinal", ""),
        prazo=dados.get("prazo", ""),
        motivo=dados.get("motivo", ""),
    )
    if resultado.get("erro"):
        return jsonify({"ok": False, "error": resultado["erro"]}), 400
    return jsonify({"ok": True, **resultado})


@despertador_bp.route('/api/despertador', methods=['DELETE'])
def desarmar_despertador():
    dados = request.get_json(silent=True) or {}
    area = request.args.get("area", "") or dados.get("area", "")
    motivo = dados.get("motivo", "") or "cancelado pelo utilizador"
    resultado = despertador.cancelar(motivo, area=area)
    return jsonify({"ok": resultado.get("cancelado", False), **resultado})


@despertador_bp.route('/api/despertador/entregue', methods=['POST'])
def marcar_entregue():
    dados = request.get_json(silent=True) or {}
    area = request.args.get("area", "") or dados.get("area", "")
    return jsonify(despertador.confirmar_entrega(area))
