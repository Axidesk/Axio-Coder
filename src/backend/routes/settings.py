from flask import Blueprint, jsonify, request
from src.backend.memory import skills_catalogo
from src.backend.memory.skills import (
    definir_ligada,
    definir_travada,
    escrever_skill,
    esta_travada,
    importar_skill,
    ler_skill,
    listar_skills,
    pasta_skills,
    remover_skill,
)
from src.backend.services import creditos, orcamento
from src.backend.services.settings import atualizar_settings, load_settings, save_settings

settings_bp = Blueprint("settings", __name__)


@settings_bp.route('/api/orcamento/saldo', methods=['GET'])
def ler_saldo_da_api():
    """Saldo para o ecra: nunca prende o pedido a espera do fornecedor (ver saldo_api)."""
    try:
        return jsonify(orcamento.saldo_api(esperar=False))
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


@settings_bp.route('/api/creditos', methods=['GET'])
def ler_os_creditos():
    """Janela de Configuracoes: o saldo vem do cache/segundo plano, nao do caminho do pedido."""
    try:
        saldo = orcamento.saldo_api(esperar=False)
        return jsonify({
            "ok": True,
            "provedor": "deepseek",
            "saldo": saldo,
            "gasto_total": creditos.total("deepseek"),
            "gasto_total_google": creditos.total("google"),
            "lista": creditos.listar("deepseek"),
            "lista_google": creditos.listar("google"),
        })
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 500


@settings_bp.route('/api/creditos/apagar', methods=['POST'])
def apagar_uma_linha_dos_creditos():
    dados = request.json or {}
    provedor = dados.get("provedor") or "deepseek"
    try:
        resultado = creditos.apagar(dados.get("projeto", ""), provedor)
        if not resultado.get("ok"):
            return jsonify(resultado), 404
        return jsonify({
            **resultado,
            "gasto_total": creditos.total("deepseek"),
            "gasto_total_google": creditos.total("google"),
            "lista": creditos.listar("deepseek"),
            "lista_google": creditos.listar("google"),
        })
    except Exception as e:
        return jsonify({"ok": False, "erro": str(e)}), 400


@settings_bp.route('/api/skills', methods=['GET'])
def listar_as_skills():
    try:
        skills = listar_skills()
        return jsonify({
            "ok": True,
            "pasta": pasta_skills(criar=False),
            "travada": esta_travada(),
            "skills": [
                {
                    "nome": s["nome"],
                    "descricao": s["descricao"],
                    "autor": s["autor"],
                    "projeto": s.get("projeto", ""),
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
        nome = dados.get("nome", "")
        ligada = definir_ligada(nome, bool(dados.get("ligada")))
        nota = skills_catalogo.instalar_dependencias(nome)["nota"] if ligada else ""
        return jsonify({"ok": True, "ligada": ligada, "nota": nota})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400



@settings_bp.route('/api/skills/cadeado', methods=['POST'])
def alternar_o_cadeado():
    dados = request.json or {}
    try:
        return jsonify({"ok": True, "travada": definir_travada(bool(dados.get("travada")))})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@settings_bp.route('/api/skills/importar', methods=['POST'])
def importar_uma_skill():
    dados = request.json or {}
    try:
        nome = importar_skill(dados.get("caminho", ""))
        return jsonify({"ok": True, "nome": nome,
                        "nota": skills_catalogo.instalar_dependencias(nome)["nota"]})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@settings_bp.route('/api/skills/remover', methods=['POST'])
def remover_uma_skill():
    dados = request.json or {}
    try:
        return jsonify({"ok": remover_skill(dados.get("nome", ""))})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400

@settings_bp.route('/api/skills/buscar', methods=['GET'])
def buscar_skills_no_catalogo():
    try:
        resultado = skills_catalogo.buscar(
            request.args.get("q", ""),
            request.args.get("cat", ""),
            request.args.get("limite", 30),
            request.args.get("offset", 0),
        )
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 502
    return jsonify({"ok": True, **resultado})


@settings_bp.route('/api/skills/catalogo/instalar', methods=['POST'])
def instalar_uma_skill_do_catalogo():
    dados = request.json or {}
    try:
        resultado = skills_catalogo.instalar_do_catalogo(dados.get("id"), dados.get("autor", ""))
        return jsonify({"ok": True, **resultado})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@settings_bp.route('/api/skills/instalar-link', methods=['POST'])
def instalar_uma_skill_de_link():
    dados = request.json or {}
    try:
        resultado = skills_catalogo.instalar_de_link(dados.get("link", ""))
        return jsonify({"ok": True, **resultado})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@settings_bp.route('/api/skills/ver', methods=['GET'])
def ver_o_corpo_de_uma_skill():
    dados = ler_skill(request.args.get("nome", ""))
    if not dados:
        return jsonify({"ok": False, "error": "skill inexistente"}), 404
    return jsonify({
        "ok": True,
        "nome": dados["nome"],
        "descricao": dados["descricao"],
        "corpo": dados["corpo"],
        "extras": dados["extras"],
    })


@settings_bp.route('/api/skills/editar', methods=['POST'])
def editar_o_corpo_de_uma_skill():
    dados = request.json or {}
    nome = dados.get("nome", "")
    atual = ler_skill(nome)
    if not atual:
        return jsonify({"ok": False, "error": "skill inexistente"}), 404
    descricao = dados.get("descricao")
    if descricao is None:
        descricao = atual["descricao"]
    try:
        return jsonify({"ok": True, "nome": escrever_skill(nome, descricao, dados.get("corpo", ""))})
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
