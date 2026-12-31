import os
import time

from src.backend.memory.store import garantir_pasta_knowledge, nome_arquivo_seguro


def _pasta():
    return garantir_pasta_knowledge()


def _caminho(titulo):
    pasta = _pasta()
    if not pasta:
        raise ValueError("nenhum projeto aberto")
    return os.path.join(pasta, nome_arquivo_seguro(str(titulo or "")) + ".md")


def listar():
    pasta = _pasta()
    if not pasta or not os.path.isdir(pasta):
        return []
    notas = []
    for nome in os.listdir(pasta):
        if not nome.endswith(".md"):
            continue
        caminho = os.path.join(pasta, nome)
        try:
            quando = os.path.getmtime(caminho)
            tamanho = os.path.getsize(caminho)
        except OSError:
            continue
        notas.append({
            "titulo": nome[:-3],
            "data": time.strftime("%d/%m/%Y", time.localtime(quando)),
            "quando": quando,
            "kb": round(tamanho / 1024, 1),
        })
    notas.sort(key=lambda n: n["quando"], reverse=True)
    return notas


def resumo():
    notas = listar()
    return {
        "notas": len(notas),
        "kb": round(sum(n["kb"] for n in notas), 1),
        "descricao": "Notas que eu escrevo sobre o projeto, lembradas nas conversas seguintes.",
        "caminho": _pasta(),
    }


def ler(titulo):
    caminho = _caminho(titulo)
    if not os.path.isfile(caminho):
        raise FileNotFoundError("nota nao encontrada")
    with open(caminho, "r", encoding="utf-8") as f:
        return f.read()


def gravar(titulo, conteudo):
    titulo = str(titulo or "").strip()
    if not titulo:
        raise ValueError("titulo vazio")
    caminho = _caminho(titulo)
    texto = str(conteudo if conteudo is not None else "")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)
    from src.backend.memory.vector import salvar_memoria_no_vetor
    return {"vetor": str(salvar_memoria_no_vetor(titulo, texto))}
