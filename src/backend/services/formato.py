"""Texto curto para o que se mostra: duracao, hora e tamanho.

So a biblioteca padrao - o corredor da transferencia (processo proprio) importa
este modulo sem arrastar o estado do Axio atras, e servicos e ferramentas
escrevem a mesma duracao, a mesma hora e o mesmo tamanho com uma implementacao so.
"""

import os
import time
from datetime import datetime


def agora_texto():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def hora_local(quando):
    return time.strftime("%d/%m %H:%M:%S", time.localtime(quando))


def duracao_texto(segundos):
    segundos = max(0.0, float(segundos or 0))
    if segundos < 10:
        return f"{segundos:.1f}s"
    segundos = int(segundos)
    if segundos < 60:
        return f"{segundos}s"
    if segundos < 3600:
        return f"{segundos // 60}m{segundos % 60:02d}s"
    return f"{segundos // 3600}h{(segundos % 3600) // 60:02d}m"


def tamanho_do_ficheiro(caminho):
    try:
        return os.path.getsize(caminho)
    except OSError:
        return 0


def tamanho_legivel(bytes_):
    numero = int(bytes_ or 0)
    if numero < 1024:
        return f"{numero} B"
    if numero < 1024 * 1024:
        return f"{round(numero / 1024)} KB"
    return f"{numero / (1024 * 1024):.1f} MB"
