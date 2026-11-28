"""Projecoes de uma panoramica: equirectangular <-> faces de cubo.

Existe porque estimar profundidade num equirectangular inteiro da resultado suave e
errado (o modelo foi treinado em perspetiva) e estimar nas 6 faces de um cubo da a
geometria lisa. O caminho de ida e o de volta sao a mesma matematica, e sem eles o
trabalho faz-se a mao em cada projeto que peca uma panoramica navegavel.
"""
import os

import numpy as np
from PIL import Image

from src.backend.services.file_service import resolver_caminho
from src.backend.state import emit_event
from src.backend.tools.registry import register

FACES = ("frente", "direita", "tras", "esquerda", "cima", "baixo")
LADO_DE_PARTIDA = 512


def _direcoes_da_face(nome, lado):
    """Vetores unitarios de cada pixel de uma face, no referencial do cubo (+Z a frente, +Y em cima)."""
    eixo = np.linspace(-1.0, 1.0, lado, dtype=np.float32)
    u, v = np.meshgrid(eixo, -eixo)
    if nome == "frente":
        vetor = np.stack([u, v, np.ones_like(u)], axis=-1)
    elif nome == "direita":
        vetor = np.stack([np.ones_like(u), v, -u], axis=-1)
    elif nome == "tras":
        vetor = np.stack([-u, v, -np.ones_like(u)], axis=-1)
    elif nome == "esquerda":
        vetor = np.stack([-np.ones_like(u), v, u], axis=-1)
    elif nome == "cima":
        vetor = np.stack([u, np.ones_like(u), -v], axis=-1)
    elif nome == "baixo":
        vetor = np.stack([u, -np.ones_like(u), v], axis=-1)
    else:
        raise ValueError(f"face desconhecida '{nome}'. Use uma de: {', '.join(FACES)}")
    norma = np.linalg.norm(vetor, axis=-1, keepdims=True)
    return vetor / norma


def _equirectangular_para_faces(imagem, lado):
    largura, altura = imagem.size
    origem = np.asarray(imagem.convert("RGB"), dtype=np.uint8)
    faces = {}
    for nome in FACES:
        direcoes = _direcoes_da_face(nome, lado)
        longitude = np.arctan2(direcoes[..., 0], direcoes[..., 2])
        latitude = np.arcsin(np.clip(direcoes[..., 1], -1.0, 1.0))
        coluna = ((longitude / (2 * np.pi) + 0.5) * (largura - 1)).astype(np.int32)
        linha = ((0.5 - latitude / np.pi) * (altura - 1)).astype(np.int32)
        np.clip(coluna, 0, largura - 1, out=coluna)
        np.clip(linha, 0, altura - 1, out=linha)
        faces[nome] = Image.fromarray(origem[linha, coluna])
    return faces


def _faces_para_equirectangular(faces, largura, altura):
    eixo_x = (np.arange(largura, dtype=np.float32) + 0.5) / largura
    eixo_y = (np.arange(altura, dtype=np.float32) + 0.5) / altura
    longitude = (eixo_x - 0.5) * 2 * np.pi
    latitude = (0.5 - eixo_y) * np.pi
    lon, lat = np.meshgrid(longitude, latitude)
    dx = np.cos(lat) * np.sin(lon)
    dy = np.sin(lat)
    dz = np.cos(lat) * np.cos(lon)

    maior = np.maximum(np.abs(dx), np.maximum(np.abs(dy), np.abs(dz)))
    dx, dy, dz = dx / maior, dy / maior, dz / maior
    resultado = np.zeros((altura, largura, 3), dtype=np.uint8)

    planos = [
        ("frente", dz > 0, lambda: (dx / dz, -dy / dz)),
        ("tras", dz < 0, lambda: (-dx / -dz, -dy / -dz)),
        ("direita", dx > 0, lambda: (-dz / dx, -dy / dx)),
        ("esquerda", dx < 0, lambda: (dz / -dx, -dy / -dx)),
        ("cima", dy > 0, lambda: (dx / dy, dz / dy)),
        ("baixo", dy < 0, lambda: (dx / -dy, -dz / -dy)),
    ]
    for nome, mascara, projetar in planos:
        face = faces.get(nome)
        if face is None:
            continue
        lado = face.size[0]
        u, v = projetar()
        coluna = np.clip(((u + 1) * 0.5 * (lado - 1)).astype(np.int32), 0, lado - 1)
        linha = np.clip(((v + 1) * 0.5 * (lado - 1)).astype(np.int32), 0, lado - 1)
        dados = np.asarray(face.convert("RGB"), dtype=np.uint8)
        resultado[mascara] = dados[linha[mascara], coluna[mascara]]
    return Image.fromarray(resultado)


def _ler(caminho_relativo):
    alvo, erro = resolver_caminho(caminho_relativo, permitir_extra=True)
    if erro:
        return None, erro
    if not os.path.isfile(alvo):
        return None, f"ERRO: ficheiro nao encontrado: {caminho_relativo}"
    try:
        return Image.open(alvo), ""
    except Exception as falha:
        return None, f"ERRO: nao consegui abrir '{caminho_relativo}' ({falha})."


@register(
    "tool_equirectangular_para_faces",
    "Corta uma panoramica equirectangular (2:1) nas 6 faces de um cubo, e o caminho de volta. Serve a "
    "estimativa de profundidade de uma panoramica: no equirectangular inteiro o modelo (treinado em "
    "perspetiva) devolve um manto ondulado; estimando face a face e voltando a juntar, a geometria fica "
    "lisa. Com 'recompor' faz o contrario: pega nas 6 faces (pasta 'origem') e reconstroi o "
    "equirectangular. Prove com 'largura' na recomposicao: 2:1 e a proporcao de uma panoramica.",
    {
        "origem": {
            "tipo": "STRING", "obrig": True, "padrao": "",
            "desc": "Imagem equirectangular (ida) ou pasta com as 6 faces 'frente/direita/tras/esquerda/cima/baixo' (volta).",
        },
        "destino": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "Pasta onde gravar as faces (ida) ou ficheiro equirectangular a gravar (volta).",
        },
        "lado": {
            "tipo": "INTEGER", "obrig": False, "padrao": LADO_DE_PARTIDA,
            "desc": "Lado de cada face em pixeis (ida). 512 e o que se usa para estimar profundidade.",
        },
        "recompor": {
            "tipo": "BOOLEAN", "obrig": False, "padrao": False,
            "desc": "True = juntar as 6 faces da pasta 'origem' num equirectangular.",
        },
        "largura": {
            "tipo": "INTEGER", "obrig": False, "padrao": 2048,
            "desc": "Largura do equirectangular na recomposicao (a altura e metade).",
        },
    },
)
def tool_equirectangular_para_faces(origem, destino="", lado=LADO_DE_PARTIDA, recompor=False, largura=2048):
    if recompor:
        return _recompor(origem, destino, largura)

    emit_event("executing", function=f"Cortando a panoramica em 6 faces: {origem}")
    imagem, erro = _ler(origem)
    if erro:
        return erro
    with imagem:
        if imagem.size[0] < 2 * imagem.size[1] * 0.9:
            return (
                f"ERRO: '{origem}' tem {imagem.size[0]}x{imagem.size[1]} - uma equirectangular e 2:1. "
                "Confirme que e mesmo uma panoramica esferica."
            )
        medida = max(64, min(int(lado or LADO_DE_PARTIDA), 2048))
        faces = _equirectangular_para_faces(imagem, medida)

    relativo = destino if str(destino or "").strip() else (
        os.path.splitext(str(origem))[0] + "_faces"
    )
    pasta, erro_pasta = resolver_caminho(relativo, permitir_extra=False, permitir_escrita=True)
    if erro_pasta:
        return erro_pasta
    os.makedirs(pasta, exist_ok=True)
    gravadas = []
    for nome, face in faces.items():
        caminho = os.path.join(pasta, f"{nome}.png")
        face.save(caminho)
        gravadas.append(f"{nome}.png ({face.size[0]}x{face.size[1]})")
    return (
        f"GRAVADAS 6 faces de {origem} em {relativo}: " + ", ".join(gravadas) + ".\n"
        "Cada face e uma vista em perspetiva - e onde a estimativa de profundidade da resultado liso. "
        "Depois de estimar, junte com 'recompor' True e a mesma pasta como 'origem'."
    )


def _recompor(origem, destino, largura):
    pasta, erro = resolver_caminho(origem, permitir_extra=True)
    if erro:
        return erro
    if not os.path.isdir(pasta):
        return f"ERRO: '{origem}' nao e uma pasta."
    faces = {}
    faltam = []
    for nome in FACES:
        caminho = os.path.join(pasta, f"{nome}.png")
        if os.path.isfile(caminho):
            faces[nome] = Image.open(caminho)
        else:
            faltam.append(nome)
    if faltam:
        return f"ERRO: faltam as faces {', '.join(faltam)} em '{origem}'."
    largura = max(256, min(int(largura or 2048), 16384))
    altura = largura // 2
    emit_event("executing", function=f"Recompondo o equirectangular de {len(faces)} faces")
    juntada = _faces_para_equirectangular(faces, largura, altura)
    relativo = destino if str(destino or "").strip() else os.path.join(origem, "panoramica.png")
    alvo, erro_destino = resolver_caminho(relativo, permitir_extra=False, permitir_escrita=True)
    if erro_destino:
        return erro_destino
    os.makedirs(os.path.dirname(alvo) or ".", exist_ok=True)
    juntada.save(alvo)
    return (
        f"GRAVADO: {relativo} ({largura}x{altura}, 2:1). As 6 faces vinham de '{origem}'.\n"
        "AVISO: a emenda entre faces depende de a escala de cada mapa de profundidade ter sido alinhada "
        "por mediana contra um mapa global - faces estimadas em separado tem escalas diferentes e a "
        "costura nota-se como um degrau."
    )
