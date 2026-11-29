from flask import Blueprint, jsonify, request

from src.backend.services import mcp
from src.backend.services import mcp_cliente

mcp_bp = Blueprint("mcp", __name__)


@mcp_bp.route('/api/mcp/buscar', methods=['GET'])
def buscar_no_catalogo():
    try:
        resultado = mcp.buscar(
            request.args.get("q", ""),
            request.args.get("cursor", ""),
            int(request.args.get("limite") or 30),
        )
        return jsonify({
            "ok": True,
            "runtimes": mcp.runtimes_disponiveis(),
            "servidores": resultado["servidores"],
            "proximo": resultado["proximo"],
        })
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 502


@mcp_bp.route('/api/mcp/instalados', methods=['GET'])
def listar_os_instalados():
    try:
        return jsonify({
            "ok": True,
            "travada": mcp.esta_travada(),
            "runtimes": mcp.runtimes_disponiveis(),
            "servidores": mcp.listar_instalados(),
        })
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@mcp_bp.route('/api/mcp/instalar', methods=['POST'])
def instalar_um_mcp():
    dados = request.json or {}
    try:
        servidor = dados.get("servidor") or {}
        if isinstance(servidor, str):
            servidor = mcp.procurar(servidor) or {}
        if not servidor:
            return jsonify({"ok": False, "error": "servidor nao informado"}), 400
        return jsonify({"ok": True, "servidor": mcp.instalar(servidor)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@mcp_bp.route('/api/mcp/remover', methods=['POST'])
def remover_um_mcp():
    dados = request.json or {}
    try:
        return jsonify({"ok": mcp.remover(dados.get("nome", ""))})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@mcp_bp.route('/api/mcp/ligar', methods=['POST'])
def ligar_um_mcp():
    dados = request.json or {}
    try:
        ligado = mcp.definir_ligado(dados.get("nome", ""), bool(dados.get("ligado")))
        return jsonify({"ok": True, "ligado": ligado})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@mcp_bp.route('/api/mcp/ambiente', methods=['POST'])
def gravar_as_variaveis():
    dados = request.json or {}
    try:
        servidor = mcp.definir_ambiente(dados.get("nome", ""), dados.get("valores") or {})
        return jsonify({"ok": True, "servidor": servidor})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@mcp_bp.route('/api/mcp/configurar', methods=['POST'])
def configurar_um_mcp():
    dados = request.json or {}
    try:
        servidor = mcp.definir_configuracao(
            dados.get("nome", ""),
            dados.get("argumentos"),
            dados.get("ambiente") or {},
        )
        return jsonify({"ok": True, "servidor": servidor})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@mcp_bp.route('/api/mcp/cadeado', methods=['POST'])
def alternar_o_cadeado_do_mcp():
    dados = request.json or {}
    try:
        return jsonify({"ok": True, "travada": mcp.definir_travada(bool(dados.get("travada")))})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@mcp_bp.route('/api/mcp/testar', methods=['POST'])
def testar_um_mcp():
    dados = request.json or {}
    registro = mcp.obter(dados.get("nome", ""))
    if not registro:
        return jsonify({"ok": False, "error": "mcp nao instalado"}), 404
    try:
        return jsonify({"ok": True, **mcp_cliente.testar(registro)})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400
