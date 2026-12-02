# tool_buscar_modelo3d

Traz um modelo 3D de terceiros para o projeto, com a licença dita e a estrutura medida.
Sem argumentos: diz o tamanho de cada catálogo. Com `termo`: procura. Com `modelo`: baixa.

## As duas fontes (medidas a 2026-12-03)

| fonte | o que tem | formato | licença | precisa |
|---|---|---|---|---|
| **polyhaven** | 522 objetos fotorrealistas (móveis, plantas, utensílios, cenário) | `.gltf` + `.bin` + texturas JPG em `textures/` | CC0 | nada - API sem chave |
| **grab3d** | 468 modelos de jogo (veículos, animais, personagens, comida) | `.glb` único | CC0 | nada - sem login |

**Poly Haven**: `https://api.polyhaven.com/assets?t=models` devolve o catálogo inteiro em JSON,
com `tags`, `categories`, `download_count` e `max_resolution`. O download real está em
`/files/<id>`, que traz um bloco `gltf` por resolução (`1k`, `2k`, `4k`) e, dentro dele,
um `include` com cada textura e o `.bin`. A ferramenta grava tudo nos caminhos relativos
que o próprio `.gltf` espera — por isso ele abre em qualquer visualizador sem conserto.

**grab3d**: não tem API. O catálogo constrói-se lendo `/models/<categoria>/` (onze categorias
fixas) e o download é `https://grab3d.com/dl/<slug>/<slug>.glb`. A primeira chamada sem
memória percorre as onze páginas e leva ~5 s; depois fica em cache por uma hora.

**Kenney não entra**: o `.zip` de cada pacote não aparece no HTML da página do pack (é montado
por JavaScript), logo não há download programático. A categoria `3D` lista 16 pacotes por página
e a paginação devolve os mesmos — confirmado, não é falha de regex.

## Armadilha medida: o User-Agent

`urllib` com o cabeçalho padrão leva **403** na API do Poly Haven. Com um User-Agent de
navegador, 200. É a primeira coisa que quebra quando se testa isto com `requests.get(url)`.

## O veredicto das peças - e por que ele importa

A ferramenta lê a estrutura do glTF e conta os **nós com nome**. Isso decide uma coisa só:
se o modelo se pode **desmontar com nome e eixo**, como o motor da página de teste.

Mas há uma segunda camada, que a ferramenta NÃO mede (é caro no download): quantas **peças
ligadas por arestas** a malha tem. Medido a 2026-12-03 no `car-engine` do grab3d:

- nós no glTF: **1** (`car-engine_body`)
- peças ligadas por arestas (`tool_medir_malha`): **118**

Ou seja: é uma malha só no papel, mas 118 pedaços soltos na geometria. **Dá para explodir**
separando por conectividade — com o custo de não vir com nome nem pivô prontos.

Regra prática depois de baixar: correr `tool_medir_malha` no ficheiro e olhar o número de
"peças ligadas". Muitas peças = dá para desmontar. Uma só = é um bloco maciço.

## Orçamento antes de pôr no site

A ferramenta diz os triângulos. O teto prático para web: **abaixo de 100 mil cabe num celular
médio**; acima disso, decimar no Blender antes. O mesmo vale para a textura: cada salto de
resolução (1k→2k→4k) **quadruplica** a memória de placa de vídeo, não o peso do ficheiro.

## O que NÃO existe em CC0

Peças soltas de motor. Procurado a 2026-12-03:

- Poly Haven: 0 resultados para `engine`, `motor`, `gear`, `turbine`, `mechanical`.
- grab3d: nenhum motor na listagem, embora `/models/vehicles/car-engine/` exista (CC0, 19 668 triângulos).
- GrabCAD tem montagens de engenharia com peças separadas de verdade — mas a licença padrão é
  **não comercial** e exige conta. Não serve para site de cliente.

Conclusão que vale repetir: **catálogo serve para objetos e cenário**. Para um mecanismo que se
desmonta com nomes, modelar em código (como o motor da página de teste) continua a ser o caminho.

## Fluxo

```
tool_buscar_modelo3d()                          -> tamanho dos catálogos
tool_buscar_modelo3d(termo="chair")             -> resultados das duas fontes
tool_buscar_modelo3d(modelo="ArmChair_01")      -> baixa em gerados/<projeto>/modelos/
tool_medir_malha("gerados/.../car-engine.glb")  -> quantas peças soltas tem
tool_ver_imagem("gerados/.../car-engine.glb")   -> olhar antes de usar
```

## Onde grava

`gerados/<projeto>/modelos/`. O Poly Haven deixa o `.gltf`, o `.bin` e uma pasta `textures/`;
o grab3d deixa um `.glb`. O `destino` sobrepõe a pasta, nunca o nome do ficheiro.
