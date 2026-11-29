"""Pecas de um turno usadas pelo agente principal E pelos subagentes.

Vivem aqui, e nao no loop, para os subagentes as poderem usar sem importar o
loop - que importa as ferramentas, que importam os subagentes.
"""

import base64
import re

from google.genai import types

from src.backend.tools.registry import build_function_declarations
from src.backend.tools.web import busca_configurada


def config_do_turno(instrucao, modo, use_deepseek, ai_model, apenas=None):
    """Declaracoes das ferramentas disponiveis + config de geracao do turno.

    `apenas` limita as declaracoes a um conjunto de nomes: e assim que um
    subagente recebe so as ferramentas da tarefa dele, e nunca as que mexem em
    recursos unicos do programa.
    """
    ferramentas_base = build_function_declarations(
        types, modo=modo, use_deepseek=use_deepseek, web_ok=busca_configurada(), ai_model=ai_model
    )
    if apenas is not None:
        permitidos = set(apenas)
        ferramentas_base = [d for d in ferramentas_base if d.name in permitidos]

    lista_tools = []
    if ferramentas_base:
        lista_tools.append(types.Tool(function_declarations=ferramentas_base))
    if not use_deepseek and apenas is None:
        lista_tools.append(types.Tool(google_search=types.GoogleSearch()))

    config = types.GenerateContentConfig(
        system_instruction=instrucao,
        tools=lista_tools,
        temperature=0.1,
        thinking_config=types.ThinkingConfig(include_thoughts=True),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)
    )
    return ferramentas_base, config


def extrair_pensamentos_e_textos(partes, tem_calls):
    """Separa as partes da resposta em pensamentos e texto final."""
    pensamentos = []
    textos_finais = []
    for i, p in enumerate(partes):
        rc = getattr(p, 'reasoning_content', None)
        if rc:
            pensamentos.append(rc.strip())
            continue
        if not (hasattr(p, 'text') and p.text):
            continue
        texto = p.text
        if getattr(p, 'thought', False) or getattr(p, 'is_thought', False):
            pensamentos.append(texto)
        elif '<think>' in texto:
            match = re.search(r'<think>(.*?)</think>', texto, re.DOTALL)
            if match:
                pensamentos.append(match.group(1).strip())
                texto_sem_think = re.sub(r'<think>.*?</think>', '', texto, flags=re.DOTALL).strip()
                if texto_sem_think:
                    textos_finais.append(texto_sem_think)
            else:
                partes_think = texto.split('<think>')
                if len(partes_think) > 1:
                    pensamentos.append(partes_think[1].strip())
                if partes_think[0].strip():
                    textos_finais.append(partes_think[0].strip())
        elif len(partes) > 1 and i == 0 and not tem_calls:
            tem_outro_texto = any(hasattr(p_next, 'text') and p_next.text for p_next in partes[i+1:])
            if tem_outro_texto:
                pensamentos.append(texto)
            else:
                textos_finais.append(texto)
        elif len(partes) > 1 and i == 0 and tem_calls:
            pensamentos.append(texto)
        else:
            textos_finais.append(texto)
    return pensamentos, textos_finais


def separar_imagem_do_resultado(resultado):
    """(texto, imagens) de um resultado de ferramenta.

    Uma ferramenta de visao devolve {'texto', 'imagem'} ou {'texto', 'imagens'};
    as restantes devolvem texto. As imagens NAO podem seguir no corpo da resposta
    da ferramenta (a API so aceita imagens em mensagens do utilizador), por isso
    saem daqui e sao entregues a parte, no pedido seguinte.
    """
    if not isinstance(resultado, dict):
        return resultado, []
    if "imagens" in resultado:
        return str(resultado.get("texto", "")), [i for i in (resultado.get("imagens") or []) if i]
    if "imagem" in resultado:
        imagem = resultado.get("imagem")
        return str(resultado.get("texto", "")), [imagem] if imagem else []
    if "texto" in resultado:
        return str(resultado["texto"]), []
    return resultado, []


def partes_das_imagens(imagens):
    """Partes de uma mensagem do utilizador com as imagens que as ferramentas entregaram."""
    partes = []
    for imagem in imagens:
        dados = (imagem or {}).get("base64")
        if not dados:
            continue
        partes.append(types.Part.from_text(text=imagem.get("rotulo") or "[Imagem entregue pela ferramenta]"))
        partes.append(types.Part.from_bytes(
            data=base64.b64decode(dados),
            mime_type=imagem.get("mime") or "image/png",
        ))
    return partes
