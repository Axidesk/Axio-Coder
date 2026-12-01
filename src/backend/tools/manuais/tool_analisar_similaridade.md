# tool_analisar_similaridade

Acha codigo duplicado no projeto, por dois motores que respondem a perguntas diferentes.

## Quando usar

Antes de criar um modulo ou funcao grande, para saber o que ja existe; e depois de uma refatoracao, para confirmar que nao sobrou copia. E a auditoria GLOBAL - o gate de edicao so avisa quando EU crio algo, nao ve o que ja la esta.

## Os dois motores

- `motor="jscpd"` (padrao) - compara TOKENS. Apanha o bloco copiado entre ficheiros, igual letra a letra. Exige 5+ linhas por omissao. Corre por `npx --yes jscpd`, logo a primeira execucao pode baixar o pacote.
- `motor="estrutural"` - compara a FORMA de cada funcao, sem nomes nem valores. Apanha a copia que teve as variaveis e a funcao renomeadas. Cobre Python, JavaScript, TypeScript, C, C++ e Rust.

## Parametros

- `caminho_relativo` (obrigatorio) - ficheiro ou pasta. No motor estrutural, apontar a pasta larga e o normal.
- `min_linhas` (5) - so no jscpd: o bloco minimo para contar como duplicado.
- `motor` - `jscpd` ou `estrutural`.
- `semelhanca` (90) - so no estrutural: percentagem minima. Abaixo de 85 vem ruido.

## Como o motor estrutural escolhe o backend

1. O binario `codeknit.exe`, quando existe em `.axio/ferramentas/` da raiz do Axio. E o caminho de 12 linguagens, com fuzzy de 90 a 95%.
2. Sem o binario, cai no esqueleto EXATO do indice de simbolos (100%, so onde o corpo e igual). Nao precisa de nada instalado; e a rede de seguranca portavel.

O texto da resposta diz sempre a fonte: `fonte: codeknit` ou `fonte: esqueleto do indice (codeknit ausente)`.

## Armadilhas medidas

- **Funcoes de 2 a 4 linhas dao muitos falsos positivos.** O fuzzy ve "um if e um return" e chama duplicata. Caso real medido no Axio a 2026-12-01: `Sessao.__enter__` (cdp.py) apareceu a 90% com `eh_erro_transitorio` (context.py) - nao tem nada a ver. Olhe o corpo antes de mesclar.
- **O sinal mais forte e o mesmo NOME em dois sitios**, nao a percentagem.
- **Duas listas de constantes quase iguais** tambem aparecem (95%). Caso real: `BUILTINS_NODE` em `dependencias.py` e `_BUILTINS_NODE` em `skills_dependencias.py`, que ja tinham DIVERGIDO (`constants` e `sys` a mais numa). Consolidar para uma so e a cura: duas copias do mesmo dado divergem no primeiro dia.
- **O numero desce depois de consolidar.** No Axio, de 47 para 45 pares depois de unificar duas duplicatas reais - e essa descida e a prova de que a correcao pegou.
- **Funcoes de 2 linhas em pacotes diferentes** (ex: um `_texto` que so extrai bytes) nao valem a consolidacao: o acoplamento entre pacotes custa mais que as duas linhas.
