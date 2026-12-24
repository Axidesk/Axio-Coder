"""Metricas de marcha (caminhada) a partir do log de telemetria do Unreal.

Referencias: Perry, 'Normal Gait' (Atlas of Limb Prosthetics, cap. 13);
Fang & Jiang 2020 (PMC7350916, PeerJ 8:e9329) para rotacoes da pelve/torax.
"""

import math

REF = {
    "velocidade": (1.1, 2.0, "m/s", "caminhada 1.1-2.0"),
    "cadencia": (100.0, 135.0, "passos/min", "100-135"),
    "deslize": (0.0, 20.0, "cm/s", "ate 20"),
    "pelve": (6.0, 16.0, "graus", "6-16 (Bötzel 9-14 a 2-6 km/h)"),
    "ombros": (6.0, 15.0, "graus", "6-15 (torax ~9-12)"),
    "contra": (8.0, 24.0, "graus", "8-24"),
    "obliquidade": (2.0, 8.0, "graus", "2-8 (Perry ~4)"),
    "bobbing": (3.0, 6.5, "cm", "3-6.5 (Perry 5)"),
    "sway": (1.0, 6.0, "cm", "1-6"),
    "braco": (15.0, 35.0, "graus", "15-35"),
    "joelho": (50.0, 70.0, "graus", "50-70 (Perry 60)"),
}


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _norm(v):
    m = math.sqrt(_dot(v, v)) or 1.0
    return [x / m for x in v]


def _loc(quadro, nome):
    osso = quadro["bones"].get(nome)
    if not osso or len(osso.get("loc", [])) < 3:
        return None
    return osso["loc"]


def _ang(xa, xb):
    return math.degrees(math.atan2(xb[1] - xa[1], xb[0] - xa[0]))


def _desdobrar(vals):
    if not vals:
        return []
    out = [vals[0]]
    for x in vals[1:]:
        while x - out[-1] > 180.0:
            x -= 360.0
        while x - out[-1] < -180.0:
            x += 360.0
        out.append(x)
    return out


def _corr(a, b):
    if len(a) < 3 or len(a) != len(b):
        return None
    ma = sum(a) / len(a)
    mb = sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return num / den if den else 0.0


def _detrend(tempos, valores):
    n = len(tempos)
    mx = sum(tempos) / n
    my = sum(valores) / n
    den = sum((t - mx) ** 2 for t in tempos) or 1.0
    a = sum((t - mx) * (v - my) for t, v in zip(tempos, valores)) / den
    return [v - (my + a * (t - mx)) for t, v in zip(tempos, valores)]


def medir(frames):
    out = {}
    idx = [i for i, q in enumerate(frames)
           if "Hips" in q["bones"] and len(q["bones"]["Hips"].get("loc", [])) >= 3]
    if len(idx) < 10:
        return out
    spd = {}
    for a, b in zip(idx, idx[1:]):
        dt = frames[b]["t"] - frames[a]["t"]
        if dt <= 0:
            continue
        ha = frames[a]["bones"]["Hips"]["loc"]
        hb = frames[b]["bones"]["Hips"]["loc"]
        spd[b] = math.hypot(hb[0] - ha[0], hb[1] - ha[1]) / dt
    if not spd:
        return out
    vmax = max(spd.values())
    if vmax < 20.0:
        return out
    brutos = [i for i in idx if spd.get(i, 0.0) >= 0.55 * vmax]
    if len(brutos) < 8:
        return out
    runs = []
    atual = [brutos[0]]
    for i in brutos[1:]:
        if i - atual[-1] <= 3:
            atual.append(i)
        else:
            runs.append(atual)
            atual = [i]
    runs.append(atual)
    andar = max(runs, key=len)
    if len(andar) < 8:
        return out
    duracao = frames[andar[-1]]["t"] - frames[andar[0]]["t"]
    if duracao <= 0:
        return out

    fw = {}
    for i in andar:
        lo = max(0, i - 3)
        hi = min(len(frames) - 1, i + 3)
        a = frames[lo]["bones"].get("Hips")
        b = frames[hi]["bones"].get("Hips")
        if a and b and len(a["loc"]) >= 3 and len(b["loc"]) >= 3:
            d = [b["loc"][0] - a["loc"][0], b["loc"][1] - a["loc"][1], 0.0]
            if math.hypot(d[0], d[1]) > 1e-6:
                fw[i] = _norm(d)

    vel = sorted(spd.get(i, 0.0) for i in andar)
    out["velocidade"] = vel[len(vel) // 2] / 100.0

    contatos = 0
    deslizes = []
    for pe in ("LeftFoot", "RightFoot"):
        rel = []
        for i in andar:
            f = _loc(frames[i], pe)
            h = _loc(frames[i], "Hips")
            if f and h:
                rel.append((i, f[2] - h[2]))
        if len(rel) < 8:
            continue
        zs = [z for _, z in rel]
        apoio = min(zs) + max(0.25 * (max(zs) - min(zs)), 0.5)
        contato = {i for i, z in rel if z <= apoio}
        em_contato = False
        for i, z in rel:
            if not em_contato and z <= apoio:
                em_contato = True
                contatos += 1
            elif em_contato and z >= apoio + 2.0:
                em_contato = False
        for i in contato:
            if i - 1 in contato:
                p0 = _loc(frames[i - 1], pe)
                p1 = _loc(frames[i], pe)
                dt = frames[i]["t"] - frames[i - 1]["t"]
                if p0 and p1 and dt > 0:
                    deslizes.append(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / dt)
    out["cadencia"] = contatos / duracao * 60.0
    if deslizes:
        deslizes.sort()
        out["deslize"] = deslizes[len(deslizes) // 2]

    def serie_linha(a, b):
        vals = []
        for i in andar:
            pa = _loc(frames[i], a)
            pb = _loc(frames[i], b)
            if pa and pb:
                vals.append(_ang(pa, pb))
        return _desdobrar(vals)

    if all(_loc(frames[andar[0]], n) for n in ("LeftUpLeg", "RightUpLeg")):
        pel = serie_linha("LeftUpLeg", "RightUpLeg")
        if pel:
            out["pelve"] = max(pel) - min(pel)
        obl = []
        for i in andar:
            pa = _loc(frames[i], "LeftUpLeg")
            pb = _loc(frames[i], "RightUpLeg")
            if pa and pb:
                dz = pa[2] - pb[2]
                dh = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
                obl.append(math.degrees(math.atan2(dz, dh)))
        if obl:
            out["obliquidade"] = max(obl) - min(obl)
    if all(_loc(frames[andar[0]], n) for n in ("LeftArm", "RightArm")):
        sho = serie_linha("LeftArm", "RightArm")
        if sho:
            out["ombros"] = max(sho) - min(sho)
        if "pelve" in out and len(sho) == len(pel):
            rel = _desdobrar([s - p for s, p in zip(sho, pel)])
            out["contra"] = max(rel) - min(rel)
            c = _corr(pel, sho)
            if c is not None:
                out["corr_pelve_ombros"] = c

    tempos = [frames[i]["t"] for i in andar]
    zs = [frames[i]["bones"]["Hips"]["loc"][2] for i in andar]
    zdet = _detrend(tempos, zs)
    out["bobbing"] = max(zdet) - min(zdet)

    if fw:
        soma = [sum(v[0] for v in fw.values()), sum(v[1] for v in fw.values()), 0.0]
        m_dir = _norm(soma)
        d_medio = [-m_dir[1], m_dir[0], 0.0]
        lat = []
        lat_t = []
        origem = frames[andar[0]]["bones"]["Hips"]["loc"]
        for i in andar:
            h = frames[i]["bones"]["Hips"]["loc"]
            lat.append(_dot([h[0] - origem[0], h[1] - origem[1], 0.0], d_medio))
            lat_t.append(frames[i]["t"])
        if len(lat) >= 8:
            ldet = _detrend(lat_t, lat)
            out["sway"] = max(ldet) - min(ldet)

    def sagital(a, b):
        vals = []
        for i in andar:
            if i not in fw:
                continue
            pa = _loc(frames[i], a)
            pb = _loc(frames[i], b)
            if pa and pb:
                v = _norm(_sub(pb, pa))
                vals.append(math.degrees(math.atan2(_dot(v, fw[i]), -v[2])))
        return vals

    braco = {}
    perna = {}
    for lado in ("Left", "Right"):
        if _loc(frames[andar[0]], lado + "Arm") and _loc(frames[andar[0]], lado + "ForeArm"):
            braco[lado] = sagital(lado + "Arm", lado + "ForeArm")
        if _loc(frames[andar[0]], lado + "UpLeg") and _loc(frames[andar[0]], lado + "Leg"):
            perna[lado] = sagital(lado + "UpLeg", lado + "Leg")
    if braco.get("Left"):
        out["braco"] = max(braco["Left"]) - min(braco["Left"])
        out["braco_medio"] = sum(braco["Left"]) / len(braco["Left"])
    if braco.get("Left") and perna.get("Right"):
        c = _corr(braco["Left"], perna["Right"])
        if c is not None:
            out["corr_braco_perna"] = c

    joelhos = []
    for lado in ("Left", "Right"):
        if not (_loc(frames[andar[0]], lado + "UpLeg") and _loc(frames[andar[0]], lado + "Leg")
                and _loc(frames[andar[0]], lado + "Foot")):
            continue
        for i in andar:
            up = _loc(frames[i], lado + "UpLeg")
            lg = _loc(frames[i], lado + "Leg")
            ft = _loc(frames[i], lado + "Foot")
            if up and lg and ft:
                v1 = _norm(_sub(lg, up))
                v2 = _norm(_sub(ft, lg))
                joelhos.append(math.degrees(math.acos(max(-1.0, min(1.0, _dot(v1, v2))))))
    if joelhos:
        out["joelho"] = max(joelhos)
        out["joelho_min"] = min(joelhos)

    for lado in ("Left", "Right"):
        nome_f = lado + "HandMiddle1"
        nome_i = lado + "HandIndex1"
        nome_p = lado + "HandPinky1"
        nome_m = lado + "Hand"
        if not all(_loc(frames[andar[0]], n) for n in (nome_f, nome_i, nome_p, nome_m)):
            continue
        vals = []
        dobras = []
        for i in andar:
            if i not in fw:
                continue
            wrist = _loc(frames[i], nome_m)
            mid = _loc(frames[i], nome_f)
            ind = _loc(frames[i], nome_i)
            pin = _loc(frames[i], nome_p)
            if not (wrist and mid and ind and pin):
                continue
            F = _norm(_sub(mid, wrist))
            A = _norm(_sub(ind, pin))
            N = _norm(_cross(F, A))
            d = [-fw[i][1], fw[i][0], 0.0]
            vals.append((_dot(N, fw[i]), _dot(N, d), _dot(N, [0.0, 0.0, 1.0]), _dot(A, fw[i])))
            fore = _loc(frames[i], lado + "ForeArm")
            if fore:
                df = _norm(_sub(wrist, fore))
                dobras.append(math.degrees(math.acos(max(-1.0, min(1.0, _dot(F, df))))))
        if vals:
            out["palma_" + lado] = {
                "frente": sum(v[0] for v in vals) / len(vals),
                "direita": sum(v[1] for v in vals) / len(vals),
                "cima": sum(v[2] for v in vals) / len(vals),
                "indicador": sum(v[3] for v in vals) / len(vals),
            }
        if dobras:
            out["pulso_" + lado] = sum(dobras) / len(dobras)
    return out


def _classificar(chave, valor):
    if chave not in REF:
        return ""
    lo, hi, unidade, _ = REF[chave]
    if valor < lo:
        return "BAIXO"
    if valor > hi:
        return "ALTO"
    return "OK"


def texto(marcha):
    if not marcha:
        return []
    linhas = ["", "MARCHA (ref: Perry 'Normal Gait'; Fang & Jiang 2020 PMC7350916):"]
    rotulos = [
        ("velocidade", "  velocidade", "%.2f"),
        ("cadencia", "  cadencia", "%.0f"),
        ("deslize", "  deslize do pe no contacto", "%.1f"),
        ("pelve", "  rotacao da pelve (pico-a-pico)", "%.1f"),
        ("ombros", "  rotacao dos ombros (pico-a-pico)", "%.1f"),
        ("contra", "  contra-rotacao ombros-pelve", "%.1f"),
        ("obliquidade", "  obliquidade da pelve", "%.1f"),
        ("bobbing", "  oscilacao vertical (detrend)", "%.1f"),
        ("sway", "  balanco lateral do quadril", "%.1f"),
        ("braco", "  balanco do braco (sagital)", "%.1f"),
        ("joelho", "  flexao maxima do joelho", "%.1f"),
    ]
    for chave, rotulo, fmt in rotulos:
        if chave not in marcha:
            continue
        valor = marcha[chave]
        status = _classificar(chave, valor)
        ref = REF[chave]
        linhas.append(f"{rotulo}: {fmt % valor} {ref[2]} ({status}; ref {ref[3]})")
    for chave in ("corr_pelve_ombros", "corr_braco_perna"):
        if chave in marcha:
            nome = "pelve x ombros" if chave == "corr_pelve_ombros" else "braco esq x perna dir"
            r = marcha[chave]
            nota = "contra-rotacao OK" if nome.startswith("pelve") and r < -0.2 else (
                "em fase OK" if nome.startswith("braco") and r > 0.5 else "conferir")
            linhas.append(f"  correlacao {nome}: {r:+.2f} ({nota})")
    for lado in ("Left", "Right"):
        p = marcha.get("palma_" + lado)
        if p:
            natural = (p["indicador"] > 0.7 and abs(p["frente"]) < 0.45 and abs(p["direita"]) > 0.8)
            medial = "mao natural (polegar a frente, palma para a coxa) OK" if natural else "mao fora do natural"
            linhas.append(f"  palma {lado}: plano·frente={p['frente']:+.2f} plano·direita={p['direita']:+.2f} "
                          f"plano·cima={p['cima']:+.2f} indicador(fw)={p['indicador']:+.2f} -> {medial}")
        pulso = marcha.get("pulso_" + lado)
        if pulso is not None:
            linhas.append(f"  dobra do pulso {lado}: {pulso:.1f} graus")
    return linhas


def comparar(a, b):
    if not a or not b:
        return []
    linhas = ["", "MARCHA A -> B:"]
    for chave, rotulo, fmt in [
        ("velocidade", "velocidade m/s", "%.2f"),
        ("cadencia", "cadencia", "%.0f"),
        ("deslize", "deslize pe cm/s", "%.1f"),
        ("pelve", "pelve yaw", "%.1f"),
        ("ombros", "ombros yaw", "%.1f"),
        ("contra", "contra-rotacao", "%.1f"),
        ("obliquidade", "obliquidade", "%.1f"),
        ("bobbing", "bobbing cm", "%.1f"),
        ("sway", "sway cm", "%.1f"),
        ("braco", "braco amp", "%.1f"),
        ("joelho", "joelho max", "%.1f"),
    ]:
        if chave in a and chave in b:
            va, vb = a[chave], b[chave]
            delta = ((vb - va) / abs(va) * 100.0) if va else 0.0
            linhas.append(f"  {rotulo:22} {fmt % va:>8} -> {fmt % vb:>8}  ({delta:+.0f}%)")
    for lado in ("Left", "Right"):
        pa, pb = a.get("palma_" + lado), b.get("palma_" + lado)
        if pa and pb:
            linhas.append(f"  palma {lado} direita: {pa['direita']:+.2f} -> {pb['direita']:+.2f} | "
                          f"frente: {pa['frente']:+.2f} -> {pb['frente']:+.2f}")
    return linhas
