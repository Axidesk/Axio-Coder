import os

from src.backend.services.materiais import definir_projeto_do_material
from src.backend.state import estado
from src.backend.tools.registry import familias_ativas, register


@register(
    "tool_projeto_do_trabalho",
    "Fixa o projeto do trabalho desta sessao (ex: 'tibia74', 'unreal'): e o que faz aparecer as ferramentas daquele projeto e escolhe a gaveta de gerados/ do material. Vazio so diz qual esta. LEIA O MANUAL: tool_manual('tool_projeto_do_trabalho').",
    {"projeto": {"tipo": "STRING", "padrao": "",
                 "desc": "Apelido do projeto (ex: 'tibia74', 'unreal'); vazio devolve o atual."}},
)
def tool_projeto_do_trabalho(projeto=""):
    if str(projeto or "").strip():
        definir_projeto_do_material(projeto)
    foco = str(estado.get("projeto_material") or "").strip()
    if not foco:
        raiz = estado.get("pasta_raiz", "") or ""
        foco = os.path.basename(os.path.normpath(raiz)) if raiz else ""
    liberadas = familias_ativas()
    return (
        f"Projeto do trabalho: {foco or 'nenhum'}. "
        f"Ferramentas de projeto liberadas: {', '.join(liberadas) if liberadas else 'nenhuma'}."
    )
