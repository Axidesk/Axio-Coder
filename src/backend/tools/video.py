"""Video do projeto: pedir a um gerador externo e guardar o ficheiro."""
import os

from src.backend.services import video_gerado
from src.backend.services.materiais import (
    definir_projeto_do_material,
    destino_de_material,
    rotulo_de_material,
    slug,
)
from src.backend.state import emit_event
from src.backend.tools.registry import register


@register(
    "tool_gerar_video",
    "Pede a um gerador externo o video descrito no prompt e grava-o em gerados/<projeto>/videos/. Usa a chave do fal.ai do icone do video. Demora minutos: a geracao corre na fila do provedor. LEIA O MANUAL: tool_manual('tool_gerar_video').",
    {
        "prompt": {
            "tipo": "STRING", "obrig": True,
            "desc": "O que o video mostra, em ingles rende mais. Diga o assunto, o movimento da camera, a luz e o ritmo; diga tambem o que NAO quer (texto, marca de agua).",
        },
        "duracao": {"tipo": "INTEGER", "obrig": False, "padrao": 5,
                    "desc": "Segundos de video. Modelos cobram por segundo: 5 s e o normal para um fundo de site."},
        "destino": {"tipo": "STRING", "obrig": False, "padrao": "",
                    "desc": "Caminho a gravar. Vazio usa gerados/<projeto>/videos/<data>_<prompt>.mp4."},
        "modelo": {"tipo": "STRING", "obrig": False, "padrao": "",
                   "desc": "Id do modelo no fal.ai (ex: 'blackforestlabs/flux-3-max/text-to-video'). Vazio usa o das Configuracoes."},
        "projeto": {"tipo": "STRING", "obrig": False, "padrao": "",
                    "desc": "Gaveta de gerados/ (ex: 'unreal'). Vazio usa o projeto aberto; preenchido fixa a sessao nessa gaveta."},
    },
)
def tool_gerar_video(prompt, duracao=5, destino="", modelo="", projeto=""):
    if (projeto or "").strip():
        definir_projeto_do_material(projeto)
    emit_event("executing", function=f"Gerando video: {str(prompt)[:60]}")
    try:
        bruto, quem = video_gerado.gerar(prompt, duracao, modelo)
    except (video_gerado.FalhaDeVideo, ValueError) as falha:
        return f"ERRO: {falha}"
    if destino:
        alvo = os.path.abspath(destino)
    else:
        alvo = os.path.abspath(destino_de_material("video", f"{slug(prompt)}_{int(duracao or 5)}s.mp4"))
    os.makedirs(os.path.dirname(alvo) or ".", exist_ok=True)
    with open(alvo, "wb") as ficheiro:
        ficheiro.write(bruto)
    return {
        "texto": (
            f"Video gerado e gravado em {rotulo_de_material(alvo)} ({quem}, "
            f"{len(bruto) // 1024} KB). Confira a duracao e o fps com tool_info_video "
            "antes de o por no layout."
        ),
        "caminho": alvo,
    }
