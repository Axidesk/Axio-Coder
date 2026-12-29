import argparse
import glob
import json
import os


def raiz_do_axio():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def pastas_de_log():
    candidatas = []
    for raiz in (os.getcwd(), raiz_do_axio()):
        pasta = os.path.join(raiz, ".axio", "logs", "session_logs")
        if os.path.isdir(pasta) and pasta not in candidatas:
            candidatas.append(pasta)
    return candidatas


def achar_log_mais_recente():
    melhor = ""
    for pasta in pastas_de_log():
        for nome in glob.glob(os.path.join(pasta, "sessionlog_*.json")):
            if not os.path.isfile(nome):
                continue
            if not melhor or os.path.getmtime(nome) > os.path.getmtime(melhor):
                melhor = nome
    return melhor


def achar_viva():
    for raiz in (os.getcwd(), raiz_do_axio()):
        caminho = os.path.join(raiz, ".axio", "rodada_viva.json")
        if os.path.isfile(caminho):
            return caminho
    return ""


def _linhas_das_ferramentas(ferramentas):
    linhas = ["## FERRAMENTAS (%d)" % len(ferramentas)]
    for i, t in enumerate(ferramentas, 1):
        if isinstance(t, dict):
            nome = t.get("nome") or t.get("name") or ""
            args = t.get("args")
            texto = args if isinstance(args, str) else json.dumps(args or {}, ensure_ascii=False, default=str)
        else:
            nome, texto = t, ""
        linhas.append("%d. %s %s" % (i, nome, texto))
    return linhas


def montar_texto():
    viva = achar_viva()
    if viva:
        with open(viva, encoding="utf-8") as f:
            dados = json.load(f)
        ferramentas = dados.get("ferramentas") or []
        pensamentos = dados.get("pensamentos") or []
        linhas = [
            "# Raciocinio e ferramentas da rodada",
            "",
            "- fonte: %s (atualizado em %s)" % (viva, dados.get("atualizado_em", "?")),
            "- ferramentas: %d | pensamentos: %d | chars de raciocinio: %d" % (
                len(ferramentas), len(pensamentos), sum(len(str(p)) for p in pensamentos)),
            "",
        ]
        linhas.extend(_linhas_das_ferramentas(ferramentas))
        linhas.append("")
        linhas.append("## RACIOCINIO (%d pensamentos)" % len(pensamentos))
        for i, p in enumerate(pensamentos, 1):
            texto = str(p)
            linhas.append("--- pensamento %d (%d chars) ---" % (i, len(texto)))
            linhas.append(texto)
        return "\n".join(linhas)
    caminho = achar_log_mais_recente()
    if not caminho:
        raise SystemExit("nem .axio/rodada_viva.json nem sessionlog encontrado")
    with open(caminho, encoding="utf-8") as f:
        dados = json.load(f)
    logs = dados.get("logs") or []
    if not logs:
        raise SystemExit("o sessionlog mais recente nao tem turnos: " + caminho)
    turno = logs[-1]
    ferramentas = turno.get("tools") or []
    pensamentos = turno.get("thoughts") or []
    linhas = [
        "# Raciocinio e ferramentas da rodada",
        "",
        "- fonte: %s (sessionlog, %d KB)" % (caminho, os.path.getsize(caminho) // 1024),
        "- turno: %s | %s | %s" % (turno.get("id"), turno.get("timestamp"), turno.get("turnId")),
        "- ferramentas: %d | pensamentos: %d | chars de raciocinio: %d" % (
            len(ferramentas), len(pensamentos), sum(len(str(p)) for p in pensamentos)),
        "",
    ]
    linhas.extend(_linhas_das_ferramentas(ferramentas))
    linhas.append("")
    linhas.append("## RACIOCINIO (%d pensamentos)" % len(pensamentos))
    for i, p in enumerate(pensamentos, 1):
        texto = str(p)
        linhas.append("--- pensamento %d (%d chars) ---" % (i, len(texto)))
        linhas.append(texto)
    return "\n".join(linhas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salvar", default="", help="grava o texto completo neste ficheiro")
    ap.add_argument("--de", type=int, default=0)
    ap.add_argument("--ate", type=int, default=0)
    args = ap.parse_args()
    texto = montar_texto()
    if args.salvar:
        with open(args.salvar, "w", encoding="utf-8") as f:
            f.write(texto)
        linhas = texto.splitlines()
        print("gravado %s | %d chars | %d linhas" % (args.salvar, len(texto), len(linhas)))
        print("\n".join(linhas[:5]))
        return
    inicio = max(0, args.de)
    fim = args.ate if args.ate > 0 else len(texto)
    print(texto[inicio:fim])


if __name__ == "__main__":
    main()
