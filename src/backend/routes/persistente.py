"""Rota do modo persistente: o retrato da missao deste workspace para o chat."""

from flask import Blueprint, jsonify

from src.backend.services import persistente
from src.backend.state import chave_do_workspace

persistente_bp = Blueprint("persistente", __name__)


@persistente_bp.route("/api/persistente", methods=["GET"])
def estado_persistente():
    chave = chave_do_workspace()
    dados = persistente.estado_atual(chave)
    if not dados or not dados.get("ativo"):
        return jsonify({"ok": True, "workspace": chave, "ativo": False, "situacao": "vazia"})
    situacao = "concluida" if dados.get("concluido") else ("pausada" if dados.get("pausado") else "ativa")
    saldo = persistente.ler_saldo()
    return jsonify({
        "ok": True,
        "workspace": chave,
        "ativo": situacao == "ativa",
        "situacao": situacao,
        "volta": int(dados.get("voltas") or 0) + 1,
        "tarefa": persistente.numero_da_tarefa(dados.get("pasta") or "", chave),
        "inicio": dados.get("inicio") or 0,
        "fim": dados.get("fim") or 0,
        "desde": persistente._hora_curta(dados.get("inicio")) if dados.get("inicio") else "",
        "objetivo": dados.get("objetivo") or "",
        "criterio_fim": dados.get("criterio_fim") or "",
        "plano": dados.get("plano") or "",
        "motivo_pausa": dados.get("motivo_pausa") or "",
        "saldo": (float(saldo.get("saldo")) if saldo.get("ok") else None),
        "saldo_texto": (persistente.texto_do_saldo(saldo) if saldo.get("ok") else ""),
        "resumo": persistente.resumo_curto(chave),
    })
