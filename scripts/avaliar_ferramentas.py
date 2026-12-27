import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

from src.backend.ai import instructions as _inst
from src.backend.ai import loop
from src.backend.ai.base import converter_schema_google_para_openai
from src.backend.ai.deepseek import get_deepseek_client
from src.backend.ai.turno import config_do_turno
from src.backend.state import estado
from src.backend.tools import registry
from src.backend.tools.web import busca_configurada

MODELO = "deepseek-flash"


def _ferramentas_openai(declaracoes):
    return [
        {
            "type": "function",
            "function": {
                "name": f.name,
                "description": f.description or "",
                "parameters": converter_schema_google_para_openai(getattr(f, "parameters", None)),
            },
        }
        for f in declaracoes
    ]


def _chamar(cliente, sistema, ferramentas, pergunta, tentativas=3):
    mensagens = [{"role": "system", "content": sistema}, {"role": "user", "content": pergunta}]
    ultimo = None
    for n in range(tentativas):
        try:
            return cliente.chat.completions.create(model=MODELO, messages=mensagens, tools=ferramentas, temperature=0), None
        except Exception as erro:
            ultimo = erro
            time.sleep(2 + 3 * n)
    return None, ultimo


def _uso(resposta):
    u = getattr(resposta, "usage", None)
    if u is None:
        return {}
    return {
        "entrada": getattr(u, "prompt_tokens", 0) or 0,
        "saida": getattr(u, "completion_tokens", 0) or 0,
        "cache_hit": getattr(u, "prompt_cache_hit_tokens", 0) or 0,
        "cache_miss": getattr(u, "prompt_cache_miss_tokens", 0) or 0,
    }


def _ler_chamadas(mensagem):
    chamadas = []
    for tc in (getattr(mensagem, "tool_calls", None) or []):
        try:
            args = json.loads(tc.function.arguments or "{}")
        except json.JSONDecodeError:
            args = {}
        chamadas.append((tc.function.name, args))
    return chamadas


def _parametros(nome):
    return registry.TOOL_REGISTRY.get(nome, {}).get("params") or {}


def _faltam_obrigatorios(nome, args):
    return [p for p, meta in _parametros(nome).items()
            if meta.get("obrig") and (p not in args or args[p] in (None, ""))]


def _enums_invalidos(nome, args):
    errados = []
    for p, meta in _parametros(nome).items():
        opcoes = meta.get("enum")
        if opcoes and p in args and args[p] not in opcoes:
            errados.append(p)
    return errados


def _avaliar(caso, chamadas):
    if caso.get("sem_ferramenta"):
        acertou = not chamadas
        return {
            "acerto_ferramenta": acertou,
            "acerto_argumentos": acertou,
            "acerto_total": acertou,
            "via_manual": False,
            "via_preparo": False,
            "motivo": "" if acertou else "chamou ferramenta sem precisar",
            "obtida": chamadas[0][0] if chamadas else "",
            "faltam": [],
            "desconhecidos": [],
            "enum_invalido": [],
        }
    if not chamadas:
        return {
            "acerto_ferramenta": False,
            "acerto_argumentos": False,
            "acerto_total": False,
            "via_manual": False,
            "via_preparo": False,
            "motivo": "respondeu sem chamar ferramenta",
            "obtida": "",
            "faltam": [],
            "desconhecidos": [],
            "enum_invalido": [],
        }
    nome, args = chamadas[0]
    esperadas = caso.get("esperada") or []
    via_manual = nome == "tool_manual" and str(args.get("nome", "")) in esperadas
    via_preparo = nome in (caso.get("preparo") or [])
    acertou = nome in esperadas or via_manual or via_preparo
    if not acertou:
        return {
            "acerto_ferramenta": False,
            "acerto_argumentos": False,
            "acerto_total": False,
            "via_manual": False,
            "via_preparo": False,
            "motivo": "ferramenta errada",
            "obtida": nome,
            "faltam": [],
            "desconhecidos": [],
            "enum_invalido": [],
        }
    base = str(args.get("nome")) if via_manual else nome
    faltam = [] if via_manual else _faltam_obrigatorios(base, args)
    desconhecidos = [] if via_manual else [x[0] for x in registry.argumentos_desconhecidos(_parametros(base), args)]
    invalidos = [] if via_manual else _enums_invalidos(base, args)
    total = not faltam and not desconhecidos and not invalidos
    return {
        "acerto_ferramenta": True,
        "acerto_argumentos": total,
        "acerto_total": total,
        "via_manual": via_manual,
        "via_preparo": via_preparo,
        "motivo": "" if total else "argumentos incorretos",
        "obtida": nome,
        "faltam": faltam,
        "desconhecidos": desconhecidos,
        "enum_invalido": invalidos,
    }


def _neutralizar_blocos_da_sessao():
    _inst._bloco_plano = lambda: ""
    _inst._bloco_pendencias = lambda: ""
    _inst._bloco_modo_persistente = lambda: ""
    _inst._bloco_sessao = lambda: ""
    _inst.bloco_atrito = lambda: ""


def _correr(casos, workers):
    cliente = get_deepseek_client()
    estado["multi_agentes"] = True
    _neutralizar_blocos_da_sessao()
    instrucao = loop.build_system_instructions(
        "auto", "", "", "", tem_web_search=busca_configurada(), use_deepseek=True,
        mensagem_usuario="", ai_model=MODELO,
    )
    declaracoes, _config = config_do_turno(instrucao, "auto", True, MODELO)
    ferramentas = _ferramentas_openai(declaracoes)
    print(f"ferramentas visiveis: {len(declaracoes)} | instrucao: {len(instrucao)} chars | casos: {len(casos)}")

    def um(caso):
        resposta, erro = _chamar(cliente, instrucao, ferramentas, caso["pergunta"])
        if erro is not None:
            return {
                "id": caso["id"], "pergunta": caso["pergunta"], "esperada": caso.get("esperada") or [],
                "sem_ferramenta": bool(caso.get("sem_ferramenta")), "erro": str(erro),
                "acerto_ferramenta": False, "acerto_argumentos": False, "acerto_total": False,
                "via_manual": False, "motivo": "erro de API", "obtida": "", "faltam": [],
                "desconhecidos": [], "enum_invalido": [], "uso": {},
            }
        mensagem = resposta.choices[0].message
        chamadas = _ler_chamadas(mensagem)
        resultado = _avaliar(caso, chamadas)
        resultado.update({
            "id": caso["id"],
            "pergunta": caso["pergunta"],
            "esperada": caso.get("esperada") or [],
            "sem_ferramenta": bool(caso.get("sem_ferramenta")),
            "argumentos": chamadas[0][1] if chamadas else {},
            "texto": (getattr(mensagem, "content", "") or "")[:200],
            "uso": _uso(resposta),
        })
        return resultado

    resultados = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for r in pool.map(um, casos):
            resultados.append(r)
            marca = "OK " if r["acerto_total"] else ("~  " if r["acerto_ferramenta"] else "ERR")
            print(f"{marca} {r['id']}: pediu={r['obtida'] or '-'} esperado={','.join(r['esperada']) or 'nenhuma'} {r['motivo']}", flush=True)
    return resultados, len(declaracoes)


def _resumir(resultados):
    validos = [r for r in resultados if r.get("motivo") != "erro de API"]
    com = [r for r in validos if not r["sem_ferramenta"]]
    sem = [r for r in validos if r["sem_ferramenta"]]
    acertos_ferramenta = sum(1 for r in com if r["acerto_ferramenta"])
    acertos_argumentos = sum(1 for r in com if r["acerto_argumentos"])
    acertos_totais = sum(1 for r in com if r["acerto_total"])
    via_manual = sum(1 for r in com if r["via_manual"])
    sem_acerto = sum(1 for r in sem if r["acerto_total"])
    return {
        "casos": len(resultados),
        "erros_de_api": len(resultados) - len(validos),
        "com_ferramenta": len(com),
        "acerto_ferramenta": acertos_ferramenta,
        "taxa_acerto_ferramenta": round(100.0 * acertos_ferramenta / len(com), 1) if com else 0,
        "acerto_argumentos": acertos_argumentos,
        "taxa_acerto_argumentos": round(100.0 * acertos_argumentos / len(com), 1) if com else 0,
        "acerto_total": acertos_totais,
        "taxa_acerto_total": round(100.0 * acertos_totais / len(com), 1) if com else 0,
        "via_manual": via_manual,
        "via_preparo": sum(1 for r in com if r.get("via_preparo")),
        "sem_ferramenta": len(sem),
        "acerto_sem_ferramenta": sem_acerto,
        "entrada_total": sum((r.get("uso") or {}).get("entrada", 0) for r in resultados),
        "saida_total": sum((r.get("uso") or {}).get("saida", 0) for r in resultados),
        "cache_hit_total": sum((r.get("uso") or {}).get("cache_hit", 0) for r in resultados),
        "cache_miss_total": sum((r.get("uso") or {}).get("cache_miss", 0) for r in resultados),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--casos", default=os.path.join("scripts", "tarefas_das_ferramentas.json"))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limite", type=int, default=0)
    parser.add_argument("--ids", default="")
    parser.add_argument("--saida", default="")
    args = parser.parse_args()

    with open(args.casos, "r", encoding="utf-8") as f:
        casos = json.load(f)
    if args.limite:
        casos = casos[:args.limite]
    if args.ids:
        queridos = {x.strip() for x in args.ids.split(",") if x.strip()}
        casos = [c for c in casos if c.get("id") in queridos]

    resultados, visiveis = _correr(casos, args.workers)
    resumo = _resumir(resultados)
    resumo["ferramentas_visiveis"] = visiveis

    saida = args.saida or os.path.join(
        "gerados", "coder", "relatorios", time.strftime("avaliar_ferramentas_%Y%m%d_%H%M%S.json")
    )
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with open(saida, "w", encoding="utf-8") as f:
        json.dump({"resumo": resumo, "resultados": resultados}, f, ensure_ascii=False, indent=2)

    print()
    print(json.dumps(resumo, ensure_ascii=False, indent=2))
    print(f"relatorio: {saida}")


if __name__ == "__main__":
    main()
