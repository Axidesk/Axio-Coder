import math
import os

import numpy as np

CASAS = 6
CONVENCAO_POR_EXTENSAO = {".glb": "y", ".gltf": "y"}
CONVENCAO_PADRAO = "z"


def carregar(caminho):
    """Vertices (N,3) e faces (M,3) de um ficheiro de malha, em unidades do ficheiro."""
    import trimesh

    carregado = trimesh.load(caminho, force="mesh")
    vertices = np.asarray(carregado.vertices, dtype=float)
    faces = np.asarray(carregado.faces, dtype=int)
    if not len(faces):
        raise ValueError("o ficheiro nao tem faces (e um conjunto de pontos?)")
    return vertices, faces


_TIPOS_PLY = {
    "float": "<f4", "float32": "<f4", "double": "<f8", "float64": "<f8",
    "uchar": "u1", "uint8": "u1", "char": "i1", "int8": "i1",
    "ushort": "<u2", "uint16": "<u2", "short": "<i2", "int16": "<i2",
    "uint": "<u4", "uint32": "<u4", "int": "<i4", "int32": "<i4",
}


def carregar_pontos(caminho):
    """Vertices (N,3) de uma nuvem de pontos: .splat ou .ply sem faces (Gaussian Splatting).

    Existe porque um splat nao e uma malha: nao tem faces nem arestas, e o trimesh
    recusa-o. A caixa e o eixo mais longo continuam a ser os numeros que decidem onde
    a camara nasce, e sao exatamente os que faltavam.
    """
    extensao = os.path.splitext(str(caminho))[1].lower()
    if extensao == ".splat":
        return _pontos_splat(caminho)
    if extensao == ".ply":
        return _pontos_ply(caminho)
    return None


def _pontos_splat(caminho):
    with open(caminho, "rb") as ficheiro:
        corpo = ficheiro.read()
    if not corpo or len(corpo) % 32:
        raise ValueError(
            f"o ficheiro .splat tem {len(corpo)} bytes, e nao um multiplo de 32: nao esta no formato "
            "de 32 bytes por gaussiana (posicao, escala, cor, rotacao)"
        )
    registo = np.dtype([("posicao", "<f4", 3), ("escala", "<f4", 3), ("cor", "u1", 4), ("rotacao", "u1", 4)])
    pontos = np.frombuffer(corpo, dtype=registo)
    return np.asarray(pontos["posicao"], dtype=float)


def _pontos_ply(caminho):
    with open(caminho, "rb") as ficheiro:
        cabecalho = []
        while True:
            linha = ficheiro.readline()
            if not linha:
                raise ValueError("cabecalho PLY incompleto (sem 'end_header')")
            texto = linha.decode("ascii", "replace").strip()
            cabecalho.append(texto)
            if texto == "end_header":
                break
        corpo = ficheiro.read()

    formato = ""
    total = 0
    propriedades = []
    for linha in cabecalho:
        partes = linha.split()
        if not partes:
            continue
        if partes[0] == "format" and len(partes) > 1:
            formato = partes[1]
        elif partes[0] == "element" and len(partes) > 2 and partes[1] == "vertex":
            total = int(partes[2])
        elif partes[0] == "property" and len(partes) > 2 and total:
            propriedades.append((partes[1], partes[2]))
    nomes = [nome for _, nome in propriedades]
    if not total or not all(eixo in nomes for eixo in ("x", "y", "z")):
        raise ValueError("o PLY nao declara vertices com x, y e z")

    if formato == "ascii":
        tabela = np.loadtxt(corpo.decode("ascii", "replace").splitlines(), dtype=float, ndmin=2)
        colunas = [nomes.index(eixo) for eixo in ("x", "y", "z")]
        return np.asarray(tabela[:, colunas], dtype=float)

    if formato not in ("binary_little_endian", "binary_big_endian"):
        raise ValueError(f"formato PLY '{formato}' nao suportado")
    ordem = "<" if formato == "binary_little_endian" else ">"
    tipos = []
    for tipo, _ in propriedades:
        base = _TIPOS_PLY.get(tipo)
        if not base:
            raise ValueError(f"tipo de propriedade PLY '{tipo}' nao suportado")
        tipos.append(ordem + base[1:])
    registo = np.dtype({"names": nomes, "formats": tipos})
    pontos = np.frombuffer(corpo, dtype=registo, count=total)
    return np.stack([pontos["x"], pontos["y"], pontos["z"]], axis=1).astype(float)


def guardar(caminho, vertices, faces):
    """Grava a malha no formato pedido pela extensao do caminho."""
    import trimesh

    trimesh.Trimesh(vertices=np.asarray(vertices, dtype=float), faces=np.asarray(faces, dtype=int)).export(caminho)


def grupos(vertices, faces, casas=CASAS):
    """Indices das faces de cada peca LIGADA por arestas, da maior para a menor.

    A uniao e feita sobre vertices SOLDADOS por coordenada arredondada: sem soldar, um
    ficheiro que repete o vertice em cada triangulo daria uma peca por face.
    """
    ident = _identidades(vertices, casas)
    pai = list(range(int(ident.max()) + 1))

    def achar(x):
        while pai[x] != x:
            pai[x] = pai[pai[x]]
            x = pai[x]
        return x

    for face in faces:
        i = int(ident[int(face[0])])
        for outro in (int(ident[int(face[1])]), int(ident[int(face[2])])):
            raiz_i, raiz_outro = achar(i), achar(outro)
            if raiz_i != raiz_outro:
                pai[raiz_outro] = raiz_i

    por_raiz = {}
    for posicao, face in enumerate(faces):
        por_raiz.setdefault(achar(int(ident[int(face[0])])), []).append(posicao)
    return sorted(por_raiz.values(), key=len, reverse=True)


def caixa(vertices):
    """(minimo, maximo, tamanho) por eixo."""
    minimo = np.asarray(vertices).min(axis=0)
    maximo = np.asarray(vertices).max(axis=0)
    return minimo, maximo, maximo - minimo


def volume(vertices, faces):
    """Volume da malha pela soma dos tetraedros com o vertice na origem."""
    a = vertices[faces[:, 0]]
    b = vertices[faces[:, 1]]
    c = vertices[faces[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def eixos_principais(vertices):
    """Direcoes principais (PCA) com o comprimento da malha medido ao longo de cada uma."""
    centrados = np.asarray(vertices) - np.asarray(vertices).mean(axis=0)
    _, _, vetores = np.linalg.svd(centrados, full_matrices=False)
    projecoes = centrados @ vetores.T
    extensao = projecoes.max(axis=0) - projecoes.min(axis=0)
    ordem = np.argsort(-extensao)
    return [(vetores[i], float(extensao[i])) for i in ordem]


def rodar(vertices, eixo, graus):
    """Vertices rodados em torno de um dos eixos, com o centro na origem."""
    angulo = math.radians(graus)
    cosseno, seno = math.cos(angulo), math.sin(angulo)
    if eixo == "x":
        matriz = ((1.0, 0.0, 0.0), (0.0, cosseno, -seno), (0.0, seno, cosseno))
    elif eixo == "y":
        matriz = ((cosseno, 0.0, seno), (0.0, 1.0, 0.0), (-seno, 0.0, cosseno))
    elif eixo == "z":
        matriz = ((cosseno, -seno, 0.0), (seno, cosseno, 0.0), (0.0, 0.0, 1.0))
    else:
        raise ValueError(f"eixo '{eixo}' desconhecido. Use x, y ou z")
    return np.asarray(vertices, dtype=float) @ np.asarray(matriz, dtype=float).T


def de_y_para_z(vertices):
    """Leva a convencao Y-para-cima (glTF/GLB, three.js) para Z-para-cima (IFC, CAD)."""
    vertices = np.asarray(vertices, dtype=float)
    return np.column_stack((vertices[:, 0], -vertices[:, 2], vertices[:, 1]))


def convencao_do_ficheiro(caminho, cima=None):
    """(convencao, motivo) dos eixos ao desenhar: 'y' para Y-para-cima, 'z' para Z-para-cima."""
    extensao = os.path.splitext(str(caminho))[1].lower()
    pedida = str(cima or "").strip().lower()
    if pedida and pedida not in ("y", "z"):
        raise ValueError(f"convencao '{cima}' desconhecida. Use 'y' (Y para cima: glTF, three.js) ou 'z' (Z para cima: IFC, CAD)")
    if pedida:
        return pedida, "declarada por si"
    assumida = CONVENCAO_POR_EXTENSAO.get(extensao, CONVENCAO_PADRAO)
    if assumida == "y":
        return "y", f"assumida pela extensao {extensao} (glTF/GLB e Y para cima)"
    return "z", "padrao do desenhador (Z para cima: IFC, CAD, STL)"


def _identidades(vertices, casas):
    chaves = np.round(np.asarray(vertices, dtype=float), casas)
    _, ident = np.unique(chaves, axis=0, return_inverse=True)
    return np.asarray(ident).reshape(-1)
