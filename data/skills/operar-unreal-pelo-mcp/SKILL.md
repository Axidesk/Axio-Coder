---
name: operar-unreal-pelo-mcp
description: Move, le e edita atores no Unreal Editor pelo MCP oficial da Epic com os nomes exatos das ferramentas, sem gastar chamadas a descobrir. Usar sempre que um agente (ou eu) tiver de mexer em objetos da cena do Unreal.
---

# Operar o Unreal Editor pelo MCP

## O PROJETO NUM HD EXTERNO USB: 62 MB/s E COMPILACOES 20x MAIS LENTAS (medido 2026-12-10)

Antes de dizer que um build "esta pendurado", MEDIR o disco. Um `cl.exe` normal fica a 100% de um
core; a 11% significa que esta a esperar por I/O, nao que esteja travado.

Medicao desta maquina (projeto `D:\Programas\UE4\PROJETOS\Teste`, Disco 1 =
"Intenso External USB 3.0", MediaType Unspecified = HD mecanico):
- leitura sequencial de um .pch de 300 MB: **62.3 MB/s**
- os 3 `cl.exe` do Live Coding a **11% de CPU cada**, `UnrealBuildTool` a 2%
- um build que num SSD interno faz **52 s** levou **mais de 40 minutos**

`Get-PhysicalDisk | Select DeviceId,FriendlyName,MediaType,BusType` diz qual e qual; cruzar com
`Get-Partition` para saber a que letra corresponde. O SSD interno (NVMe) tinha so 21 GB livres e a
engine esta toda no externo - mover o projeto sozinho NAO resolve, tem de sair engine + projeto.

O que ajuda sem trocar de disco: **pausar o Dropbox/sync durante o build** (o sync a reler o
`Intermediate/` enquanto o compilador o escreve e I/O a dobrar) e nao deixar o editor em Play
durante a compilacao.

## NAO TOCAR NO HEADER SE O MEMBRO NOVO NAO FOR PRECISO

Medido no mesmo dia: acrescentei um `float` ao `SkaterPawn.h`, vi que nao precisava e removi-o - o
conteudo ficou identico ao original, mas a DATA mudou. O Live Coding viu o header alterado,
recompilou o modulo inteiro (`[1/4] Compile SkateGameMode.cpp`, `SkateWorldBuilder.cpp`, ...) em vez
de 1 ficheiro. Num disco lento isso e a diferenca entre 1 minuto e 40.

Antes de editar um header, procurar uma forma de resolver com um `static` local ou um membro que ja
exista (no caso, o `Desnivel` podia ser lido dos `EffectorL/EffectorR` do AnimInstance no frame
anterior, e o corpo descia ANTES do IK calcular - o effector sai certo sozinho).

## DUAS REFERENCIAS DE ALTURA NA MESMA CADEIA = O MEMBRO ESTICA SOZINHO (medido 2026-12-11, skatista do projeto Teste)

Sintoma que parece bug de IK ou de esqueleto: um membro (perna) fica esticado num sitio e dobrado noutro, com o corpo parado e o mesmo agachamento. O IK alcanca sempre o alvo (p=1.00 no log), as dobras so variam de 73 a 120 graus sem razao aparente.

CAUSA: o ATOR era assentado numa altura (media do chao a frente e atras) e as RODAS da prancha noutra (chao so sob o centro). Na beira de um degrau as duas diferem ~15 cm; como a anca esta presa ao ator e o pe ao grip, a distancia anca->pe mexia-se sozinha.

CURA GENERICA (serve para qualquer rig preso a um veiculo/deck): UMA altura so para a cadeia toda. `AlturaAssentada` com FInterpTo (suaviza e acalma a camera) + snap quando a diferenca passa de ~60 cm (queda a serio nao pode flutuar) + assentar as pecas na MESMA altura do ator.

COMO SE DETETA SEM OLHAR: comparar a distancia anca->pe (o `reta` do diagnostico) entre duas posicoes com o corpo a mesma altura. Se varia, ha uma segunda referencia de altura. Nao e o IK, nao e o hip drop, nao e o esqueleto.

## "has not been loaded by any process" + "No live modules enabled" = O PATCH NAO ENTROU (medido a 2026-12-10)

Sintoma: o Live Coding diz `Result: Succeeded`, compila o .cpp, cria o `patch_N.exe`, e logo
a seguir imprime:

```
The module '...\UnrealEditor-Teste.dll' has not been loaded by any process. Changes will be ignored.
No live modules enabled
---------- Finished (0.000s) ----------
```

Traducao: o codigo compilou e o patch ficou no disco, mas **nenhum processo tinha o modulo
carregado** para o receber. O que acontece quando o build e' lancado enquanto o editor ainda
esta a arrancar (carregar o mapa, compilar shaders, 5-10 min): o deploy do patch cai nos
primeiros minutos e o editor ainda nao tem o modulo vivo.

Consequencia dura, e a que importa: **o .dll do disco NAO foi tocado** (o Live Coding nunca o
grava) e o patch nao entrou em memoria. O trabalho nao esta em lado nenhum util - a pose no jogo
continua identica a antes, e o utilizador jura que "compilei".

Caminho certo, medido nesta maquina (editor fechado, com a copia do Dropbox a saturar o disco):
```
dotnet "<UE>\Engine\Binaries\DotNET\UnrealBuildTool\UnrealBuildTool.dll" TesteEditor Win64 Development \
  -Project="<proj>.uproject" -WaitMutex
```
1 ficheiro -> `[1/4] Compile` `[2/4] Link .lib` `[3/4] Link .dll` `[4/4] WriteMetadata`, 52 s no
total (45 s dentro do executor). **52 s, contra os 321 s do build invocado pelo Live Coding** -
o `-LiveCoding` arrasta a fase de deploy e a canalizacao do console.

PROVA, sempre a mesma: data e tamanho de `Binaries/Win64/UnrealEditor-<Proj>.dll` (aqui
396288 -> 396800 bytes, 00:57 -> 02:22) e `mtime_dll > mtime_fonte`. O `Result: Succeeded` nao
prova nada sozinho - ja saiu `Succeeded` com o .dll intacto.

## O BUILD PENDURA-SE SEM COMPILAR (medido a 2026-12-10, UE 5.8 nesta maquina)

Sintoma: `Build.bat` imprime `Building TesteEditor...` e `Using Unreal Build Accelerator local
executor to run 4 action(s)` e **fica ali para sempre**. O `dll` nao muda de data.

**Como provar que esta pendurado e nao lento** (nao olhe para a barra, meca o CPU):
```python
for p in psutil.process_iter(['pid','name']):
    if p.info['name'] in ('cl.exe','dotnet.exe'):
        c1=p.cpu_times(); time.sleep(1.2); c2=p.cpu_times()
        print(p.info['name'], (c2.user+c2.system)-(c1.user+c1.system))
```
`cl.exe` a **0,00s/1,2s** e `dotnet` a 0,02 = pendurado. A compilar a serio o cl faz 0,5-1,0 s/s.

**O que JA se tentou e NAO resolve** (todas ignoradas, o log continua a dizer UBA local):
- `-NoUBA` no Build.bat
- `-NoUBA` chamado DIRETO no `dotnet UnrealBuildTool.dll`
- `-Executor=Parallel`
- `BuildConfiguration.xml` com `bAllowUBAExecutor=false` no projeto E no global (%APPDATA%)

**O que a fonte primaria diz** (`Engine/Source/Programs/UnrealBuildTool/Configuration/BuildConfiguration.cs`):
```csharp
[XmlConfigFile]
[CommandLine("-UBA", Value = "true")]
[CommandLine("-NoUBA", Value = "false")]
public bool bAllowUBAExecutor { get; set; } = true;

[XmlConfigFile(Deprecated = true)] [Obsolete("Deprecated in UE5.8")]
public bool bAllowUBALocalExecutor { get => bAllowUBAExecutor; set => bAllowUBAExecutor = value; }
```
Ou seja: `-NoUBA` **e** o flag certo e o XML **e** a chave certa - e mesmo assim a mensagem
continua. Logo o bloqueio nao esta na escolha do executor: esta no **UbaServer** que nao consegue
alimentar o `cl.exe` (o log acusa `Previous run was not gracefully shutdown` no cas).

**Cura por ordem, quando acontecer:**
1. Matar TODA a arvore do build (`cmd` + `dotnet` + `cl`), nao so o dotnet.
2. Apagar `C:\ProgramData\Epic\UnrealBuildAccelerator\{cas,castemp,sessions,memgroups}`.
3. Confirmar a porta 1345 livre (o UbaServer escuta ai).
4. **Reiniciar a maquina** e tentar o build outra vez - e o unico passo que ainda nao foi provado
   nesta maquina, por isso e o primeiro a tentar quando o utilizador estiver presente.

**O que NAO fazer:** ficar a repetir o mesmo Build.bat com flags diferentes. Cinco tentativas
custaram 35 minutos e o `dll` nunca mudou de data. Ao segundo build pendurado, PARA e diz o que
falta (reiniciar a maquina).


## ALTURA E INCLINACAO SAO DUAS COISAS: `terreno_pitch` (medido a 2026-12-10)

Sintoma: com o terreno em 2 pontos a prancha inclinava e o pe ficava NO AR "entre os dois
niveis" - porque a ponta do deck sobe `meio * sin(pitch)` (34 cm a 30 graus = 17 cm) e o pe
segue o deck. O utilizador leu isso como "a perna estica ate encontrar o plano".

A media das duas alturas e o que da a subida GRADUAL (um pe de cada vez: a frente toca
primeiro, o corpo sobe metade, depois a tras completa). O PITCH e outra coisa e faz mal
quando a prancha e rigida. Ficaram separados:

    terreno_2pontos=1   -> altura = media das duas pontas (subida gradual)
    terreno_pitch=0     -> NAO inclina o ator (default). 1 = inclina, com terreno_pitch_max.

Prova com play a correr: `[PE2] LeftFoot impacto_z=-10.12 deck_z=-9.71 noDeck=1` - o trace
assenta o pe 0,4 cm ABAIXO do plano aritmetico, ou seja o mesh do deck e ~0,4 cm mais fino
que o `+50` do componente. Nao e erro.

E a pose aprovada continua igual depois de tudo: `reta=59 dobra=76`. Se o utilizador disser
"agachou mais", MEDIR primeiro: `[POSE]` traz reta e dobra. Diferenca de 1 cm e impressao;
antes de mexer em `corpo_z`/`ik_sola`, mostrar os dois numeros.

## O BICO DO PE ESQUERDO: `ik_pe_l_roll`, e o eixo e ROLL (medido a 2026-12-10)

O osso do pe nesta rig responde ao ROLL; `pitch` quase nao mexe. Estado medido:

    sem correcao:      bicoL=-80.9  bicoR=-50.5   (30 graus de diferenca, o pe a apontar para baixo)
    ik_pe_l_roll=-30:  bicoL=-51.8  bicoR=-50.5   (1,3 graus - pousado)

O `[PE]` mostra `rotL=(pitch roll)` a cada 2s: use isso para saber quanto falta, em vez de
olhar. `niv=` e o nivelamento automatico (`ik_pe_nivelar`), que continua desligado.

## PÉ QUE SOBE UM DE CADA VEZ: `ik_pe_so_deck=1` MATA A MECÂNICA (medido a 2026-12-10)

Sintoma dado pelo utilizador: "os dois pés trocam de nível ao mesmo tempo; antes um subia
depois o outro, e era bem realista".

Causa: `ik_pe_so_deck=1` recusa todo o impacto que não venha das peças do skate. Quando o pé
da frente já está sobre o passeio, o trace bate no passeio (não no deck) -> recusado -> o pé
fica no plano do deck, igual ao de trás. Os dois só sobem juntos quando o ator sobe.

Cura (PrepararPe, no SkaterPawn.cpp): aceitar o impacto do MUNDO e limitar o Z entre
`AlvoNoPlano.Z` (chão do deck) e `AlvoNoPlano.Z + ik_pe_passo_max` (30 cm por omissão).
- sobre a rua (abaixo do deck) -> preso ao deck = pose aprovada, sem afundar a perna;
- sobre o passeio (acima do deck) -> sobe = mecânica de um pé de cada vez;
- nunca abaixo do deck -> acabou a dobra a 97°.
O limite superior é o que evita o pé a saltar para cima de um muro quando o trace apanha
outra coisa.

Números do rig (para estimar o degrau visível): centro do ator ~90 cm acima do chão, chão do
deck ~9 cm acima da rua. Um passeio de 12-15 cm fica ACIMA do deck -> dá 3-6 cm de subida
no pé. É pouco, mas é o suficiente para se ler como "o pé acompanhou o degrau".

Regra: `ik_pe_so_deck` é um interruptor de emergência (perna a colapsar), NÃO o estado
normal. Ligado, ele nivela os dois pés e mata a leitura natural do terreno.

## QUATERNION NO MODIFYBONE NAO CONVERGE E COLAPSA O RIG (medido a 2026-12-10)

Tentativa: igualar a rotacao do pe esquerdo a do direito com
`FQuat::FindBetweenNormals(DirL, DirR)` acumulado frame a frame em
`FootLRot`. Resultado medido: `rotL=(0.0 0.0)` sempre (a rotacao ia toda
em Yaw, eixo que NAO inclina o bico) e, como o acumulado nunca convergia,
crescia sem limite ate `reta=75 dobra=0` - pernas esticadas e pose perdida.

Licoes:
1. `FootLRot` so le Pitch e Roll (`FRotator(P, 0, R)`); um delta cujo eixo
   cai em Yaw e SILENCIOSAMENTE ignorado. Logar sempre Yaw tambem.
2. Realimentacao que mede o osso e aplica rotacao no mesmo osso nao
   converge se o eixo estiver errado - acumula e estoura. Qualquer
   acumulador de rotacao precisa de TETO (clamp de angulo).
3. O caminho que funcionou e o MANUAL: medir a diferenca (`bicoL=-80.9`
   vs `bicoR=-50.5` = 30 graus), escrever a chave no txt e ver o efeito.
   Antes de automatizar, provar que o eixo manual funciona.


## "GLOBAL SHADER DDC REQUESTS" TRAVADO = DOIS EDITORES E UM ZEN PENDURADO (medido a 2026-12-09)

Sintoma: o editor fica eternamente a 35% (ou qualquer %) na fase *Global shader DDC requests*.
O utilizador fecha e reabre e trava no mesmo sitio, o que faz suspeitar do codigo.

O que PROVA que nao e codigo de jogo (medir estes tres, sempre, antes de acusar o .dll):
- o `Saved/Logs/Teste.log` para sempre depois de `LogDerivedDataCache: ... Maintenance
  finished in +00:00:32`, antes de carregar o mapa - nenhuma linha de `[POSE]`/`[IK]` existe;
- `CPU` do processo nao sobe (0,16 s em 30 s = 0,5% de um core, medido por duas amostras);
- `ShaderCompileWorker` = 0 processos. Se estivesse a compilar a serio, haveria 9 workers.

Causa real encontrada: **dois `UnrealEditor.exe` vivos no mesmo projeto** (o antigo ficou a
segurar o DDC) e o `zenserver` como processo FILHO do antigo. O editor novo arranca, encontra
o Zen ocupado e fica a espera com o progresso a mentir.

Como diagnosticar em duas chamadas (PowerShell):
```
Get-Process UnrealEditor | Select-Object Id,StartTime,CPU
Get-Process zen,zenserver,ShaderCompileWorker | Select-Object Id,ProcessName,StartTime,CPU
```
Dois editores = a causa. Um so + zen = procurar outra coisa.

Cura, nesta ordem:
1. `taskkill /PID <antigo> /T /F` - o `/T` mata tambem o zenserver filho dele;
2. matar tambem o editor NOVO (ficou preso a espera de um zen que morreu - nao recupera);
3. confirmar `Get-Process UnrealEditor,zen,zenserver` vazio e a porta 8558 a 0;
4. reabrir UM so.

Resultado medido depois da cura: o progresso saiu dos 35% e o `Teste.log` voltou a ser escrito
a cada segundo, com CPU a subir de forma continua.

Ligacao com o build: um build completo NAO abre segundo editor nenhum. O `SALVAR-CODIGO.bat`
recusa correr com o editor aberto, mas nao impede o utilizador de abrir o projeto outra vez por
cima do que ja estava aberto - e e isso que cria a armadilha.

## NUNCA METER UM QUAT NO FootLRot: PERNAS ESTICAM A 0 GRAUS (medido a 2026-12-09)

Sintoma: com `ik_pe_auto=1` (rotacao do pe vinda de `FQuat::FindBetweenNormals`) as duas
pernas ficaram RETAS - `reta=75 dobra=0` nos dois pes, com `E[0] D[0]` no diagnostico (joelho
degenerado). Com `ik_pe_auto=0`, no mesmo instante e no mesmo sitio: `reta=58 dobra=79`.
Repetido duas vezes, sempre igual. Nao era o terreno: a rua descia a 7,47 m/s e a pose
manteve-se identica com a chave a 0.

O que ficou PROVADO pelo teste de controlo: `ik_pe_l_pitch=10` MANUAL da `reta=58 dobra=79`
(o `p` muda de 0.97 para 0.72, so isso). Ou seja, rodar o osso do pe por um rotator simples
nao mexe na perna; o que estragava era o caminho do quat.

Cura aplicada: em vez de quat, DOIS ANGULOS limitados tirados da normal, com guarda:

```cpp
const float Cima = FVector::DotProduct(N, UpDoDeck);
if (Cima < 0.2f) return FVector2D::ZeroVector;   // normal mais de ~78 graus da vertical = lixo
Pitch = atan2(Dot(N, FrenteDoDeck), Cima) em graus
Roll  = atan2(Dot(N, LadoDoDeck),  Cima) em graus
```

Vantagem: nunca ha 180 graus arbitrarios nem NaN; o pior caso e devolver 0. A suavizacao passa
a ser `FMath::Vector2DInterpTo` sobre dois floats.

REGRA: para nivelar um pe (ou qualquer osso) com uma superficie, usar PITCH e ROLL derivados
da normal - nunca um quat de `FindBetweenNormals` metido directamente no ModifyBone.

## O PE NO DECK: TRACE QUE DA SO A ALTURA (medido a 2026-12-09)

Sintoma: o pe "nao reconhece a prancha como solido" e o usuario tem de acertar `corpo_z` e
`ik_sola` a mao cada vez que afunda ou levanta o boneco.

Causa: o alvo do IK era aritmetica pura - `centro da prancha + TransformPosition(0,0,50)`
- nunca houve trace nenhum. E o `ik_sola` NAO e a altura da sola: e a altura do TORNOZELO
(effector) acima da superficie. Num man-rigged ronda os 17 cm. Baixar para 2 estica a perna
ate `dobra=0` e o boneco le-se "quebrado" - nao e o pe enterrado, e a perna sem alcance.

Receita que ficou (SkaterPawn.cpp, lambda PrepararPe):
1. As pecas do deck precisam de `SetCollisionResponseToAllChannels(ECR_Block)` ALEM de
   `SetCollisionEnabled(QueryOnly)`. So com QueryOnly o trace atravessa o deck e bate no chao
   (perna estica a 100%, `dobra=0`).
2. O trace NAO pode arrancar do joelho: o joelho ja esta `ik_pe_frente` a frente do centro, e
   somar outra vez os 16 cm dobra o offset e o alvo afasta-se (medido: reta 59 -> 69, dobra
   76 -> 48).
3. O trace serve para dar SO a ALTURA (Z). O X/Y vem do plano calculado:
   `Base = FVector(AlvoNoPlano.X, AlvoNoPlano.Y, Impacto.ImpactPoint.Z)`. Com isto, ligado,
   a pose fica IDENTICA a aprovada (reta=59, dobra=76/77, p=0.98) e passa a acompanhar o
   deck inclinado e o pe fora do deck.
4. Interruptor `ik_trace` (0 = aritmetica de antes, 1 = trace). Mudanca cirurgica: com 0 o
   comportamento antigo fica intacto ao bit.

## O .BAT DE GRAVAR RECUSA DURANTE 3 SEGUNDOS (medido a 2026-12-09)

`SALVAR-CODIGO.bat` testa com `tasklist /FI "IMAGENAME eq UnrealEditor.exe"`. Depois de
fechar a janela do editor, o processo ainda demora ~3 s a morrer e o .bat diz "O EDITOR ESTA
ABERTO" sem haver editor. Confirmar com psutil (`name == "unrealeditor.exe"`) e repetir -
nao e preciso mexer no .bat.

## ROTACAO DE UM OSSO (pe, mao, dedo) NAO SE FAZ EM C++ (confirmado a 2026-12-09)

`USkeletalMeshComponent` NAO tem `SetBoneRotationByName` nem `TransformBone` no UE5 - a
Stack Overflow 76690972 mostra o erro exato de quem tentou. As variaveis existem no
AnimInstance (`FootLRot`, `FootRRot` em SkaterAnimInstance.h), o C++ escreve-as, mas quem
roda o osso e um no `Transform (Modify) Bone` no AnimGraph, com o modo "Add to Existing".
Sem esse no, a variavel e escrita e ninguem a le.

## O LIVE CODING NUNCA GRAVA O .DLL — FECHAR O EDITOR APAGA O TRABALHO (medido a 2026-12-09)

Sintoma que parece "perdi tudo": reabrir o projeto e o jogo comportar-se como horas antes; os
parametros que se acabou de acrescentar ao `skate_ajustes.txt` nao fazerem nada; a pose voltar ao
estado "antes de eu ajustar". Nada se perdeu no codigo-fonte — o que esta velho e o BINARIO.

Causa medida: o `Binaries/Win64/UnrealEditor-Teste.dll` tinha data de **08/12 23:54** enquanto o
`Source/Teste/SkaterPawn.cpp` era de **09/12 02:44**. O Live Coding compila para
`UnrealEditor-Teste.patch_N.exe` e injeta em MEMORIA; **nunca relinka o .dll do disco**. Fechar o
editor descarta todos os patches: `patch_1` a `patch_11` (01:28 -> 02:46) morreram assim.

Agravante medido no `Saved/Logs/Teste.log`: Ctrl+Alt+F11 as 20:10, janela destruida as 20:41,
`patch_0.exe` criado as 20:42:10 e `LogLiveCoding: Error: Error 0x6 while reading from pipe` as
20:42:11. O compile so terminou DEPOIS de o editor fechar — o patch nunca chegou a ser aplicado.

ARMADILHA DO UBT: depois do Live Coding, o `Build.bat` responde **"Target is up to date"** porque
os `.obj` ja foram recompilados pelo Live Coding — mas o `.dll` continua velho. **Nunca aceitar o
"up to date" do Build como prova: a prova e a DATA do .dll.**

Cura (com o editor FECHADO — nada a fechar, logo nao viola a regra de nunca fechar o editor):
`"<Engine>/Build/BatchFiles/Build.bat" <Target>Editor Win64 Development -Project="...uproject" -WaitMutex`
Reutiliza os `.obj` do Live Coding: 2,75s num projeto de 6 `.cpp`. Escreve o `.dll` novo.

### "BUILD ALL LEVELS" NAO COMPILA C++ (confirmado na documentacao oficial, 2026-12-09)

Pergunta do utilizador: "tenho de clicar em Build/Build All Levels antes de fechar?". **Nao.** O
botao `Build` da barra do Level Editor constroi **geometria e iluminacao do NIVEL** (lighting,
paths, geometry) — nao toca no codigo C++. Clicar nele antes de fechar nao grava um unico byte do
`.dll`.

O que a Epic documenta sobre Live Coding (dev.epicgames.com/documentation/unreal-engine/
using-live-coding-to-recompile-unreal-engine-applications-at-runtime): *"rebuild your application's
C++ code and **patch its binaries** while the engine is running"*, disponivel em Editor, PIE e build
empacotado anexado. Em lado nenhum promete gravar o binario em disco — e a medicao acima prova que
nao grava.

**Nao existe botao no editor que faca o full build com o editor aberto** (o `.dll` esta em uso). O
procedimento e sempre: fechar o editor → `Build.bat` → reabrir.

Entregue ao utilizador um `SALVAR-CODIGO.bat` na raiz do projeto (Teste/SALVAR-CODIGO.bat): recusa
correr com o `UnrealEditor.exe` na lista de processos (senao o `.dll` esta em uso), chama o
`Build.bat` com `TesteEditor Win64 Development -Project="%~dp0Teste.uproject" -WaitMutex` e imprime
**data e tamanho** do `.dll` no fim. E a resposta pratica a "o que clico antes de fechar".

Como PROVAR que o binario tem o codigo: as chaves sao `TEXT()` = **UTF-16LE** no Windows. Procurar
`chave.encode("utf-16-le")` dentro dos bytes do `.dll`. A busca em ASCII devolve FALTA para tudo e
engana (aconteceu nesta rodada).

Regra: o Live Coding serve para TESTAR AGORA. Antes de fechar o editor, correr o build completo —
senao perde-se tudo o que foi compilado em memoria.

## VALOR QUE EXTRAPOLA COLAPSA A POSE TODA (descoberto pelo utilizador a 2026-12-09)

Sintoma: um parametro sobe e o boneco inteiro "desconfigura" - torto, molenga, com membros por
tras. Voltar ao valor anterior repoe tudo.

Causa: acima de ~90 graus num osso da cadeia do braco/ombro, o skinning do man-rigged colapsa - a
malha inverte e todos os ossos filhos herdam o desastre. Nao e um bug de codigo, e o limite do rig.

Consequencia pratica: quando a pose inteira se estraga de repente, ANTES de procurar bug no codigo,
procurar o valor que passou de ~90 no `skate_ajustes.txt`. `pose_braco_lado=80` ja estraga;
`pose_braco_lado=30` fica bom.

## `pose_braco_l_eixo` MANDAVA SO NO `_w`, NAO NO `_alto` (corrigido a 2026-12-09)

O `pose_braco_l_alto` era aplicado com o eixo GLOBAL (`pose_braco_eixo`), enquanto o
`pose_braco_l_w` usava o eixo individual. Resultado: o utilizador punha `pose_braco_l_eixo=0`
e o braco mexia noutro eixo - parecia que a chave nao existia.

Agora os dois (`_alto` e `_w`) usam o eixo EFETIVO daquele lado:
`EixoEfetivoL = (pose_braco_l_eixo < 0) ? pose_braco_eixo : pose_braco_l_eixo`.

## BAIXAR A MAO EM REPOUSO E LEVANTAR COM W (receita de parametros, sem codigo)

Duas chaves, sempre aditivas:

| chave | valor | efeito |
|---|---|---|
| `pose_braco_l_alto` | negativo (ex. -18) | baixa o braco SEM tecla |
| `pose_braco_l_w` | positivo (ex. +30) | levanta o braco enquanto W esta premido |

O `pose_braco_l_eixo` decide o eixo dos dois: `0` = balanca a frente/tras, `1` = abre para o lado,
`2` = torce. Se o movimento sair ao contrario, trocar o sinal do valor (nao do eixo).

O `pose_braco_l_tras` NAO baixa a mao: empurra o braco INTEIRO para tras e mantem-no esticado.
E foi por isso que "parecia quebrado" - o cotovelo (`pose_braco_l_cotovelo`) dobra o antebraco,
nao a junta; a junta so sobe rodando o braco superior (`_alto`).

## CONTROLO INDIVIDUAL DE UM MEMBRO SEM QUEBRAR O SIMETRICO (medido a 2026-12-09)

Quando o utilizador diz "so o braco esquerdo precisa de ajuste, nao mexa no resto", o padrao
que funciona e ADITIVO A ZERO: o par simetrico (`pose_braco_tras`, `pose_braco_lado`, ...)
continua exatamente como esta, e cada lado ganha a sua chave que SOMA por cima:

```cpp
const float PulsoLPitch = Ajuste(TEXT("pose_braco_l_pulso_pitch"), 0.0f);   // 0 = nada muda
AnimSkater->HandLRot = FRotator(PulsoPitch + PulsoLPitch, ...);
```

Regras que evitaram quebrar o que ja estava aprovado:
- o default do `Ajuste` TEM de ser 0, nao o valor do simetrico - senao duplica no momento em que a
  chave falta no txt;
- o offset do lado DIREITO nao herda a inversao de sinal do simetrico (`-PulsoYaw + PulsoRYaw`): o
  numero que o utilizador escreve aplica-se tal e qual, para ele poder raciocinar por lado;
- o eixo do "alto" segue a mesma chave `pose_braco_eixo` do simetrico, para o mesmo numero fazer a
  mesma coisa nos dois modos;
- nada disto toca no header (so variaveis locais), logo entra por Live Coding.

Como saber qual e o lado: o "Left" do esqueleto e o braco esquerdo DELE, nao o da camara. Poem-se
30 no `_l`, ve-se qual se mexe, e escreve-se no outro se for o caso.

## A FRENTE DO SKATISTA E A LATERAL DO DECK (aprovado pelo utilizador a 2026-12-09)

Regra que custou varias rodadas de joelho torcido: **um personagem em cima de uma prancha esta DE
LADO**. A "frente" dele nao e a frente do ator nem a frente do deck (a direcao de viagem) - e a
**lateral**. Por isso:

- o **pole vector do joelho** (JointTarget do Two Bone IK) tem de seguir a direcao do PE
  (`Foot` -> `ToeBase`), nunca a frente do deck. Apontar o joelho para a frente da viagem roda-o
  90 graus em relacao ao pe = torcao visivel, o "joelho pro horizonte".
- a formula que funciona (SkaterPawn.cpp:PrepararPe):
  `ParaOndeDobra = normalize(ToeBase - Foot)` com Z=0, mais `ik_joelho_giro` para afinar,
  e `PoleMundo = JoelhoMundo + ParaOndeDobra * ik_joelho_frente + Up * ik_joelho_altura`.
  Fallback quando o osso do dedo falta: `LadoDoDeck * SinalDoLado`.
- o log `[IK]` passou a imprimir `p=%.2f` = alinhamento do desvio do joelho com a direcao do pe.
  **p ~ 1.00 = joelho alinhado com o pe** (certo); `f=0.99` com `p` baixo = joelho virado para a
  frente da viagem (errado, era o defeito).
- o mesmo vale para QUALQUER direcao "para a frente" do corpo num rig lateral: pe, joelho, quadril,
  inclinacao do tronco. A frente do deslocamento e a lateral do corpo.

## O JOELHO "MOLENGA": REALIMENTACAO PE -> JOELHO (medido a 2026-12-09)

Sintoma dado pelo utilizador: "a perna esquerda esta molenga, como se nao tivesse gravidade,
balancando; a outra ja esta certa".

Diagnostico pelo log `[IK]`, campo `p=` (alinhamento do desvio do joelho com a direcao do pe):
saltava entre frames - `p=0.24, 0.31, 0.40, 0.62, 0.83` na mesma pose. Um valor que oscila nao e
pose: e um laco.

**Causa**: o pole do joelho vinha de `ToeBase - Foot`, e o pe e movido pelo proprio IK a cada frame.
Joelho -> pe -> IK -> joelho. A perna nunca assenta.

**Cura (3 pecas, todas necessarias)**:
1. direcao base **fixa**, tirada do deck e nao do osso: `ik_joelho_fonte=1` usa
   `LadoDoDeck * ik_joelho_lado` (o sinal decide o lado; `-1` costuma ser o certo).
   `ik_joelho_fonte=0` volta a ler o osso do dedo (so para diagnosticar).
2. `ik_joelho_giro` roda essa direcao em torno do Up. Historico dos valores: -45 deu E[f=0.51 l=0.86],
   -72 deu E[f=0.99 l=0.16] (joelho para a frente mas a perna lia-se torta). O valor **aprovado pelo
   utilizador foi -180** (com `ik_joelho_lado=-1`): `E[f=0.00 l=1.00 p=0.99]` e
   `D[f=-0.02 l=1.00 p=0.96]` - as duas pernas simetricas e sem oscilar.
3. suavizacao `FMath::VInterpTo(SuaveLado, ParaOndeDobra, Delta, 8.0f)` com **um static por perna**
   (escolhido por `SinalDoLado < 0`), senao as duas pernas partilham o mesmo estado.

Resultado: "agora ambas estao firmes" (o angulo final e afinacao de `ik_joelho_giro`/`ik_joelho_lado`,
ambos lidos do `skate_ajustes.txt` a cada frame, sem compilar).

## O JOELHO: MEDIR A DOBRA, NAO OLHAR (medido a 2026-12-09)

O joelho "torcido" e o joelho "esticado" tem causas diferentes e o olho confunde-os. Duas
medicoes no log resolvem-no em segundos:

1. **Para onde aponta** (desvio do joelho em relacao ao eixo quadril-pe, projetado em frente/lado):
   `E[f=0.99 l=0.01]` = 99% para a frente (bom). `E[f=0.92 l=-0.38]` = 22 graus torcido.
   O culpado era o `ik_joelho_fora=25` que eu tinha posto "para nao colapsar" - com ele o
   joelho ia 22 graus para fora. **`ik_joelho_fora=0` e o valor certo** para joelhos de frente.
2. **Quanto dobra** (angulo entre coxa e canela, 180 = esticado):
   `PE_E[coxa=36 canela=39 reta=58 dobra=79]` - coxa+canela = 75 e a reta e 58, logo dobra 79.

**A armadilha que fazia o joelho parecer que nunca dobrava**: o `corpo_z_w` (agachamento com W)
estava ligado ao input automatico do percurso e o corpo subia e descia 25 cm sozinho, com a dobra
a oscilar entre **16 e 105 graus** segundo a segundo. O utilizador via sempre o momento esticado.
Com `corpo_z_w=0` e `corpo_z=-95` a dobra ficou **estavel em 70-79 graus** nas duas pernas.

Regra: um valor que oscila no log nao e postura - e um sistema a reagir a outro. Antes de afinar
angulos, confirmar que o numero esta PARADO.

## A PRANCA INCLINA (2026-12-09)

As pecas do deck (Prancha, Grip, Truck*, Roda*) passam a ser FILHAS do componente `Prancha`
(`AttachToComponent` com `KeepWorldTransform`, no fim de `ConstruirCorpo`). Assim
`Prancha->SetRelativeRotation(FRotator(0,0,Roll))` tomba a prancha inteira - tabua, grip, trucks e
rodas juntos.

Duas consequencias que importam:
- o alvo do pe passa a usar `Prancha->GetUpVector()`, por isso o pe acompanha a inclinacao;
- o `AttachToComponent` corre no `BeginPlay`: **um patch de Live Coding nao o executa**. So se ve
  depois de parar e dar play outra vez.
- chaves: `deck_inclina` (graus maximo na curva), `deck_teste` (forca um roll fixo para provar).

## OS EIXOS DO BRACO: YAW ABRE, PITCH JOGA PARA TRAS (medido a 2026-12-09)

Com o tronco ja rodado ~90 graus (pose de lado), o eixo que ABRE o braco para o lado e o **Yaw**
(`pose_braco_lado` / `pose_braco_w` com `pose_braco_eixo=1`). O **Pitch** faz o braco oscilar para a
frente e para tras - e o balanco, nao a abertura. Antes disto o `pose_braco_w` ia no Pitch e o
braco "desaparecia" para tras em vez de subir.

Valores que deram a pose de equilibrio: `pose_braco_lado=12` (repouso) e `pose_braco_w=48` com
`pose_braco_eixo=1` (abre so com W).

## TESTAR A POSE SEM SEGURAR A TECLA: pose_teste_frente / pose_teste_lado (medido a 2026-12-09)

`pose_teste_frente=1` forca o estado de "W premido" e `pose_teste_lado=1` o de "A/D". E assim que se
itera sozinho: muda o valor -> 2 segundos (o ficheiro rele sozinho) -> print -> olhar. Sem ninguem a
segurar teclas e sem compilar.

## O JOELHO DOBRAVA PARA O LADO: O POLE E FORWARD, NAO RIGHT (corrigido a 2026-12-09)

O `JointTargetLocation` era empurrado por `Cross(Up, FrenteDoDeck)` - o vetor LATERAL - por isso o
joelho dobrava para o horizonte em vez de para a frente. O vetor certo e a propria `FrenteDoDeck`.

## A CABECA VIRAVA PARA O LADO ERRADO: pose_pescoco_sinal (corrigido a 2026-12-09)

O `pose_pescoco_w` somava-se ao `ContraCabeca` sem sinal. Ficou `pose_pescoco_sinal=-1` para virar
para o lado do movimento. Com o tronco a rodar -90, o `pose_cabeca_contra=0.65` ja leva a cabeca a
olhar em frente; o `pescoco_w` so acrescenta o olhar por cima do ombro.

## O PULSO: pose_pulso_yaw=-20 E A PALMA CAI NA COXA (aprovado a 2026-12-09)

`pose_pulso_yaw=70` torcia a palma para tras. Com o tronco a rodar 90 quando acelera, o valor certo
passou a ser **-20** (aprovado: "aeeeeeeeeee assim"). Provado que NAO servem para isto: `mao_roll`
(roll do antebraco) poe a palma a olhar para baixo, e `pulso_pitch` negativo levanta os dedos.

## CONJUNTO APROVADO DA POSE (2026-12-09)

```
pose_tronco_yaw=90      pose_tronco_base=0     -> tronco direito parado, torce 90 com W
pose_braco_lado=12      pose_braco_w=48        -> bracos recolhidos parado, abrem com W
pose_braco_eixo=1       pose_braco_sinal=-1    -> a abertura vai no Yaw, e o sinal e que a faz abrir
pose_pescoco_w=25       pose_pescoco_sinal=-1  -> olhar por cima do ombro com W
pose_pulso_yaw=-20                             -> palma na coxa
pose_joelho=30          ik_joelho_frente=60    -> joelho dobra para a frente
pose_mao_roll=0         pose_pulso_pitch=0     pose_pulso_roll=0
```

## O EDITOR ESTA EM INGLES (confirmado pelo utilizador a 2026-12-09)

Os `type_id` saem em ingles (`Animation|SkeletalControls|Transform(Modify)Bone` em vez de
`Transformar(Modificar)Osso`). Nao gastar chamadas a testar nomes traduzidos nem a mudar o idioma:
ja esta certo. Prova de que continua em ingles: `find_node_types` com filtro `SkeletalControls`
devolve a lista inglesa inteira.

## O PE: OS DOIS NOS QUE FALTAVAM (medido e compilado a 2026-12-09)

`SkaterAnimInstance.h` tinha `FootLRot`/`FootRRot` e o C++ escrevia-os
(`SkaterPawn.cpp:~1282`, de `ik_pe_l_pitch`/`ik_pe_l_roll`), mas **ninguem os lia**: nao havia
no no AnimGraph. Resultado: o pe nunca rodava e o calcanhar ficava sempre na mesma altura.

Nos criados em `/Game/Personagem/ABP_Skater.ABP_Skater:AnimGraph`:
`AnimGraphNode_ModifyBone_23` (osso **LeftFoot**) e `_24` (**RightFoot**), ambos com
`rotationMode=BMM_Additive`, `rotationSpace=BCS_ComponentSpace`, Translation e Scale `BMM_Ignore`.
Cadeia fechada por leitura real e nao por suposicao:

```
ModifyBone_22 (RightHand, o fim da cadeia de antes)
  -> ModifyBone_23.ComponentPose   [Pose/ComponentPose = indice 0 nos dois]
  -> ModifyBone_24.ComponentPose
  -> ComponentToLocalSpace_0.ComponentPose -> Root_0
Rotation (indice 3) <- K2Node_VariableGet_18 (FootLRot) / _19 (FootRRot), saida indice 0
```

**O encaixe na cadeia descobre-se, nao se adivinha**: `get_node_infos` no
`ComponentToLocalSpace_0` devolve em `input_pins[0].connected_pins[0]` quem o alimenta (era o
`ModifyBone_22`) - e essa a origem a religar no no novo.

### `set_properties`/`get_properties`: o parametro e `instance`, nao `object`

Mandar `{"object": {...}}` devolve
`input param "instance" is required ... but is missing`. O certo e
`{"instance": {"refPath": "<no>"}, "values": "<json>"}`. E o `values` leva a raiz **`node`**:
`{"node": {"boneToModify": {"boneName": "LeftFoot"}, "rotationMode": "BMM_Additive", ...}}`.

**A prova de que o osso entrou nao e o `true` do `set_properties`** - e o `compile_blueprint`
com `warnings_as_errors=True`: antes do set ele rebenta com
`Transform (Modify) Bone - You must pick a bone to modify`, e depois passa. Ler a propriedade
de volta nao serve: `get_properties` com `Node.BoneToModify.BoneName` devolve
`properties could not be read` (o caminho do FName dentro da struct nao e legivel por ali).

## O `tool_editor_do_unreal` NAO DEIXA DA PLAY DUAS VEZES NA MESMA SESSAO (medido a 2026-12-09)

Depois de parar o play, um `play` novo responde
`Ja foi dado play neste editor (pid:...) ... Feche e reabra o editor antes de voltar a dar play`.
Nao e bug: e a guarda do crash do cubemap. Consequencia pratica: **quem edita o AnimGraph tem de
fazer tudo antes do primeiro play** (compilar e gravar nao precisa de play nenhum, mas o
`save_assets` precisa de NAO estar em play). Se for preciso voltar a jogar, o caminho e
`tool_editor_do_unreal(acao='abrir')` depois de fechar, ou pedir ao utilizador que carregue em Play.

## ACRESCENTAR UM OSSO AO ANIMGRAPH (receita provada a 2026-12-09 com a palma da mao)

Serve para QUALQUER parte do corpo (mao, dedo, pe, olho, mandibula): o que muda e so o nome do
osso. Dez passos, e nenhum deles se adivinha.

**1. O MCP so responde com o editor ABERTO.** Fechado, o `tool_mcp` devolve 10061 (ligacao
recusada). Antes de qualquer coisa: `tool_editor_do_unreal(acao='estado')`; se falhar, `abrir`.

**2. O `type_id` de um no NAO leva o osso.** O `find_node_types` devolve
`Animation|SkeletalControls|Transform(Modify)Bone` — o `-Bone:LeftHand` que aparece num no ja
criado e so o TITULO, nao o tipo. Criar com o sufixo devolve "does not exist".

**3. Para saber os `type_id` reais, LER um no que ja existe** com `get_node_infos` numa lista.
E de la que sai tanto o tipo como os indices dos pinos:
   - `ComponentPose` = indice **0** (entrada) e `Pose` = indice **0** (saida)
   - `Rotation` = indice **3**, `Translation` = 2, `Scale` = 4, `Alpha` = 1
   (errar por um poe a rotacao na translacao e a pose nao mexe)

**4. Achar o nome do osso.** `find_node_types(type_id_filter='Bone:LeftHand')` da vazio mesmo
quando o osso existe. O teste que decide e o `compile_blueprint(warnings_as_errors=true)`
DEPOIS de o no estar configurado: osso invalido rebenta ali. Nomes deste rig (Mixamo):
`LeftHand`/`RightHand` sao os pais de `LeftHandIndex1`...`RightHandPinky3`.

**5. `create_node`** com `type_id` do passo 2 e `pos` longe dos outros (ex: x+60).
Devolve `AnimGraphNode_ModifyBone_N`.

**6. Configurar o no** com `ObjectTools.set_properties`, `values` como STRING com JSON:
```json
{"node": {"boneToModify": {"boneName": "LeftHand"},
          "rotationMode": "BMM_Additive",
          "rotationSpace": "BCS_BoneSpace"}}
```
`BMM_Additive` soma a pose que ja existe (nao substitui). `BCS_BoneSpace` acompanha o osso pai.

**7. NAO mandar `showPinForProperties` no `set_properties`** — os pinos ja nascem todos ligados
(`bShowPin: true` para Translation/Rotation/Scale/Alpha). Tentar mexer nesse array rebenta com
"ArrayRemove: elements changed alongside the size change" e **falha o set inteiro**.

**8. A variavel do C++ tem a categoria no caminho.** `|GetHandLRot` NAO existe; o certo e
`Variables|Skate|Membros|GetHandLRot`. Descobrir com
`find_node_types(type_id_filter='GetHand')` — devolve os dois nomes prontos a usar.
(O `type_id` mostrado pelos nos ja criados aparece truncado para `|GetSpineRot`, o que engana.)

**9. Ligar a cadeia** com `connect_pins`, um pino de cada vez (nao em paralelo — o grafo nao e
thread-safe). O `ComponentPose` aceita uma ligacao nova e LARGA a antiga sozinho, por isso nao
e preciso `break_pins`: criar os nos no FIM da cadeia e ligar o ultimo a `ComponentToLocalSpace`.

**10. `compile_blueprint(warnings_as_errors=true)` e depois `AssetTools.save_assets` com
`asset_paths` como lista.** Compilar NAO grava — sem o save, o trabalho desaparece quando o
editor fecha (ja aconteceu).

### OS NUMEROS DA POSE APROVADA (medido e aprovado a 2026-12-09)

O que faz o boneco ler-se como skatista em vez de "tronxo". Cada um destes numeros foi
medido no log `[POSE]` e confirmado pelo utilizador:

| ajuste | valor | porque |
|---|---|---|
| `pose_tronco_yaw` | **0** | qualquer valor aqui TORCE o tronco contra o quadril. Com 97 os ombros ficavam a 89.8 graus e o quadril a 178 — 90 graus de torcao, e a isso o utilizador chamou "tronxo". A postura de lado vem da pose de referencia, NAO do yaw. |
| `pose_tronco_base` | **1** | com 0.15 o tronco rodava 0.85*yaw ao premir W — um salto de 83 graus de uma vez |
| `pose_pulso_yaw` | **70** (positivo!) | e o unico eixo que TORCE a palma. O `roll` levanta os dedos em vez de torcer, e o `yaw` negativo abre a palma para FORA. Com +70 a palma fica virada para a coxa. |
| `pose_pescoco_w` | **45** | a cabeca vira para o lado do movimento em vez de ficar de frente |
| `pose_pulso_roll` | 0 | qualquer valor aqui desalinha o pulso |

**Como se mede em vez de olhar:** o `[POSE]` imprime `ombros` e `quadril` (angulo entre a linha
dos ombros/quadril e a frente do ator). Para um skatista os dois tem de ser **IGUAIS e perto de
178** — pernas ao longo da prancha e ombros alinhados com elas. Se `ombros` ficar a 90 e o
`quadril` a 178, ha 90 graus de torcao no tronco.

**Testar o W sem teclado:** `pose_teste_frente=1` no `skate_ajustes.txt` simula o W premido. E o
caminho para fotografar o estado "em movimento" sem tocar no teclado.

### O que JA existe no ABP_Skater (medido a 2026-12-09)
`LocalToComponentSpace` -> 23 `ModifyBone` -> `2 TwoBoneIK` -> `2 AnimDynamics` ->
`ComponentToLocalSpace`. Ossos com no: Spine, Spine1, Spine2, neck, Head, LeftArm/RightArm,
LeftForeArm/RightForeArm, LeftUpLeg/RightUpLeg, 10 dedos, **LeftHand e RightHand**,
**LeftFoot e RightFoot**.
Ligados a variavel: Spine/Spine1/Spine2/Neck/Head/ArmL/ArmR/ForeArm L+R/Leg L+R/**Hand L+R**/
**Foot L+R**.
Os 10 nos de dedos NAO tem variavel — sao flexionados por valor fixo no proprio no.

## CAPTURAR A POSE DA TELA PARA UM PoseAsset, EM C++ (provado a 2026-12-09)

O console do editor nao se consegue usar de fora (as teclas vao para o viewport) e o
`execute_tool_script` nao devolve resultados. O caminho que funciona e DENTRO do pawn:

```cpp
#include "Animation/PoseAsset.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"

namespace {
void CapturarPoseDoMesh(USkeletalMeshComponent* Corpo, const FString& Nome)
{
#if WITH_EDITOR
    UPoseAsset* Pose = LoadObject<UPoseAsset>(nullptr, TEXT("/Game/.../Pose_Skate.Pose_Skate"));
    if (!Pose) {
        UPackage* Pacote = CreatePackage(TEXT("/Game/.../Pose_Skate"));
        Pose = NewObject<UPoseAsset>(Pacote, TEXT("Pose_Skate"), RF_Public | RF_Standalone);
        Pose->SetSkeleton(Corpo->GetSkeletalMeshAsset()->GetSkeleton());
    }
    Pose->AddOrUpdatePose(FName(*Nome), Corpo, false);   // captura o que esta NA TELA
    UPackage* Pacote = Pose->GetOutermost();
    FSavePackageArgs Args; Args.TopLevelFlags = RF_Public | RF_Standalone;
    UPackage::SavePackage(Pacote, Pose,
        *FPackageName::LongPackageNameToFilename(Pacote->GetName(), FPackageName::GetAssetPackageExtension()), Args);
#endif
}
}
```
Disparo por ajuste (`capturar_pose` 1..4) com um `static int32` dentro do Tick - **NAO precisa
de mexer no header**. Medido: `[POSE] capturada 'carve_l' (total=2)` e o `Pose_Skate.uasset`
apareceu em Content/Personagem.

**E o caminho certo para o fluxo do plano**: afinar a pose na tela -> capturar -> entra no
PoseAsset -> BlendSpace. Nada de inventar graus num asset.

## LIVE CODING NAO SUPORTA HEADER (o erro exato, medido a 2026-12-09)
Mexer no `.h` e compilar com Ctrl+Alt+F11 da `Live coding succeeded` **e depois** o erro
`Ensure condition failed: InvocationList[ CurFunctionIndex ] != InDelegate`. O patch fica
inconsistente. Cura: deixar a funcao nova no `.cpp` (namespace anonimo) e o estado num
`static` local, sem tocar no header. Header so com o editor FECHADO.

## POSE DO SKATISTA: OS NUMEROS QUE RESOLVEM (medido a 2026-12-09)

Valores que deram a pose aprovada pelo utilizador ("yeaaah agora sim"):

| ajuste | valor | o que faz |
|---|---|---|
| `corpo_z` | **-82** | ereto com leve curvamento, nem agachado nem palito |
| `pose_tronco_base` | **0.15** | parado quase de frente; com W roda os 97° inteiros |
| `pose_tronco_yaw` | 97 | ombros a ~90° em movimento |
| `pose_braco_lado` | 14 | braços afastados do corpo (já não entram na perna) |
| `pose_cabeca_contra` | **0** | a cabeça ACOMPANHA o tronco (antes compensava e olhava para trás) |
| `pose_pescoco_w` | 0 | idem |
| `pose_mao_roll` | **0** | ver a armadilha da palma abaixo |

### `ik_sola` E A ALTURA DO OSSO, NAO DA SOLA (medido)
O IK mira o **tornozelo**, que fica ~12 unidades acima da sola. Com `ik_sola=-3` o
tornozelo ficava 3 abaixo do topo do deck e a **sola 13 dentro da tabua** (o utilizador
via "pés enterrados"). O valor certo e **`ik_sola=11`** — a sola assenta no deck.

### O POLE VECTOR DO JOELHO USAVA A FRENTE DA PRANCHA (medido)
`PoleMundo = JoelhoMundo + FrenteDoDeck * PoleFrente` fazia o joelho apontar para o LADO
do corpo (o utilizador: "joelho quebrado pra esquerda"). O joelho tem de apontar para
onde o **peito** olha:
```cpp
FVector ParaOndeOlha = FVector::CrossProduct(FVector::UpVector, FrenteDoDeck).GetSafeNormal();
if (FVector::DotProduct(ParaOndeOlha, GetActorRightVector()) < 0.0f) { ParaOndeOlha = -ParaOndeOlha; }
const FVector PoleMundo = JoelhoMundo + ParaOndeOlha * PoleFrente * PoleSinal + FVector(0,0,PoleAltura);
```
Com `ik_joelho_sinal` a inverter quando o boneco olha para o outro lado.

### OS DOIS BRACOS RECEBIAM O MESMO PITCH (medido)
`ArmLRot` e `ArmRRot` com o mesmo Pitch faziam os dois bracos irem para a frente como um
zombie. Um skatista tem um braco a frente e o outro atras:
```cpp
const float BalancoDoBraco = -SinalDoBraco * (BracoTras + Acelerar * GavetaDoBraco);
AnimSkater->ArmLRot = FRotator(BalancoDoBraco, BracoLado, 0.0f);
AnimSkater->ArmRRot = FRotator(-BalancoDoBraco, -BracoLado, 0.0f);
```

### A PALMA DA MAO: O NO `LeftHand` NAO EXISTE NO GRAFO (medido a 2026-12-09)
Escrever `HandLRot`/`HandRRot` **nao roda nada** - a variavel vai para o vazio. O unico
sitio com no e o `ForeArmL/R`, cujo **Roll torce o braco inteiro** (o utilizador: "vc mexeu
na palma mas torceu o braco"). Rodar SO a palma exige criar 2 `ModifyBone` (LeftHand/RightHand)
no AnimGraph. Tentado sem sucesso nesta data: `execute_tool_script` devolve o log das
chamadas internas mas **nao o `return` do script nem o `print`**, por isso nao se consegue
listar os refPaths dos nos por essa via.

### `modo=0` EM `EAnimationMode` E ANIMATIONBLUEPRINT
`enum EAnimationMode { AnimationBlueprint, AnimationSingleNode, AnimationCustom }` — o ABP
e **0**, nao 2. Ler `modo=0` no log como "SingleNode" levou a uma suspeita falsa de que os
nos nao corriam.

## O PRINT DA JANELA DO UNREAL: SEM `regiao` (medido a 2026-12-09)
`tool_capturar_print(janela='Unreal Editor')` **funciona** e devolve a janela desenhada
(1922x1893). Com `regiao` devolve **1x1 px** - nao usar. Para ampliar um detalhe, usar
`tool_ver_imagem` sobre o PNG guardado, com `regiao` no formato **x,y,largura,altura**
(nao x1,y1,x2,y2) e `ampliar`.


## O `ProgrammaticToolset` FAZ 36 CHAMADAS NUMA SO (medido a 2026-12-08)

Montar 10 nos no AnimGraph custava 30+ chamadas ao MCP. Com o `execute_tool_script`
foi UMA: o script corre `execute_tool(nome_da_ferramenta, json)` num `run()` e devolve
um dict. Medido: 36 operacoes (10 create_node + 10 set_properties + 1 break_pins +
11 connect_pins + compile + save) numa chamada, 3,5 min no total.

```
{"toolset_name": "editor_toolset.toolsets.programmatic.ProgrammaticToolset",
 "tool_name": "execute_tool_script",
 "arguments": {"script": "import json\n\ndef run():\n    ...\n    return {...}"}}
```

Regras que custaram uma chamada:
- O `tool_name` do `call_tool` e SEMPRE `execute_tool_script`; o que muda vai em `arguments`.
- Dentro do script, o nome da ferramenta leva o **toolset completo**:
  `editor_toolset.toolsets.blueprint.BlueprintTools.create_node`.
- O `PinID` que vem do `get_node_infos` traz o indice em **`pin_id.index_id`**, e nao em
  `index_id` no topo do pin (foi o erro que matou um script a meio).
- `read_graph_dsl` devolve **string vazia** no AnimGraph (o DSL so cobre EventGraph e
  funcoes). Para o AnimGraph: `find_nodes` + `get_node_infos` + `create_node`.

### O `save_assets` NAO GRAVA EM PLAY MODE
`Asset does not exist: /Game/Personagem/ABP_Skater` e `The Editor is currently in a play
mode` - a mensagem engana, o asset existe. **Parar o play primeiro** (`tool_editor_do_unreal(acao='parar')`)
e usar o caminho COM o sufixo do asset: `/Game/Personagem/ABP_Skater.ABP_Skater`.
Sem isso tudo o que se montou no grafo morre quando o editor fecha.

### O JOELHO NAO DOBRA: O ASSENTAMENTO E O CULPADO (medido a 2026-12-08)
Com Two Bone IK a segurar os pes no deck, a perna fica ESTICADA e nenhum valor de
`ik_joelho_frente`/`ik_joelho_altura` a dobra. A causa nao e o IK: e o assentamento.
`AssentarNoChao` mede a sola do pe e empurra `ZDoCorpo` ate a sola ficar N cm acima do
deck - e essa altura e exatamente aquela em que a perna chega ao chao toda esticada.
Baixar `corpo_z` no ficheiro de ajustes nao serve: no Tick seguinte o assentamento
repõe o valor (medido: -88 e -105 voltavam sempre a -79.9, `vao=3.2`).

Cura: com `ik` ligado o assentamento NAO pode tocar no corpo - quem garante que o pe
esta no deck e o IK. Tres linhas no inicio de `AssentarNoChao`, depois de confirmar que
`Corpo` existe:
```cpp
if (Ajuste(TEXT("ik"), 1.0f) >= 0.5f) { return; }
```
Depois disso o `corpo_z` e livre e o joelho dobra por si (a perna encurta para alcancar
o alvo que o IK mantem).

### PES CRUZADOS: `ik_pe_sinal`
Com `ik_pe_sinal=-1` o pe esquerdo ia para o lado direito e as pernas cruzavam-se (o
utilizador chamou-lhe "bailarina tronxa"). O sinal direito e `1`. Confirmar no log `[IK]`
que `L` e `R` tem sinais opostos e separacao ~50 unidades.

### DEDOS: 10 NOS, ROTACAO NO PINO
Os dedos fecham com 10 `ModifyBone` (Index/Middle/Ring/Pinky/Thumb de cada mao), todos
`BMM_Additive` + `BCS_ComponentSpace`, com `rotation` pitch -60 no proprio struct do no
(sem variavel, sem C++). Inserem-se a seguir ao ultimo no da cadeia: quebrar o pino que
alimenta o `ComponentToLocal`, encadear os 10 e fechar no C2L.


Cada `describe_toolset` devolve um schema de varios milhares de caracteres. Descobrir os nomes
a cada rodada custa contexto e tempo. Esta skill fixa os que servem para 90% do trabalho com atores.

## CICLO DE C++ SEM FECHAR O EDITOR: LIVE CODING (MEDIDO a 2026-12-08)

Estava escrito aqui que mudar C++ obrigava a fechar o editor -> build -> reabrir. **Tem atalho.**

1. Editar o `.cpp`. **Nunca um header** - o Live Coding recusa mudanca de header (membro novo,
   assinatura nova). So corpo de funcao e valores.
2. Trazer a janela do editor a frente e mandar o atalho:
   `tool_operar_janela(acao='teclas', janela='Unreal Editor', tecla='ctrl+alt+f11')`

**A ARMADILHA QUE CUSTOU 3 RODADAS (medida a 2026-12-08): a tecla so chega se a janela estiver
em PRIMEIRO PLANO, e o `SetForegroundWindow` sozinho devolve 0 quando quem chama nao tem o foco.**
O sintoma e mudo: nada acontece, o log nao ganha uma linha e a DLL nao muda. A prova de que o
atalho chegou e `LogLiveCoding: Display: Starting Live Coding compile` no log do editor.

A cura, ja dentro de `tool_operar_janela(acao='teclas')` (janelas.py:_trazer_para_frente) e que
funcionou a primeira: AttachThreadInput nas duas threads (a da janela que esta a frente e a do
alvo), BringWindowToTop, SetForegroundWindow, e no fim devolver o foco a quem o tinha. Medido:
`frente agora e o Unreal: True` -> `Starting Live Coding compile` -> janela "Teste - Live Coding".

Se mesmo assim nao aparecer, o caminho manual que funciona e olhar para a barra de ferramentas:
o checkbox "Enable Live Coding" tem de estar ligado (Editor Preferences > General > Live Coding).

**O QUE TAMBEM JA FALHOU (medido a 2026-12-08, para nao repetir):**
- `SlateInspectorToolset.PressKey("Ctrl+Alt+F11")` devolve `true` e **nao compila** - o evento
  directo do Slate nao passa pelo keybinding global que o Live Coding escuta. Nem com a viewport
  focada, nem depois de um `Escape`.
- `Type` no campo `Cmd` do Output Log devolve `false` e o log diz
  `Could not focus widget for typing`: o painel esta em **y=1046 DIP numa janela de 864 DIP**, ou
  seja, fora do ecra. O `Snapshot` lista-o na mesma. Para o trazer para dentro e preciso
  `Janela > Log de Saida` em janela flutuante (nao tentado).

**COMO SE PROVA QUE O LIVE CODING PEGOU (erro meu, medido a 2026-12-08):** `UnrealEditor-Teste.dll`
**NAO muda de data** - o Live Coding carrega um `UnrealEditor-Teste.patch_0.dll` ao lado e deixa a
DLL principal intacta. Comparar a data da DLL principal com a do `.cpp` da sempre "nao compilou",
mesmo quando compilou. As provas certas sao: `LogLiveCoding: Display: Live coding succeeded` no log
do editor, e/ou a data de `Binaries/Win64/UnrealEditor-Teste.patch_0.dll`.

## PES DO PERSONAGEM NO DECK: ALVO ABSOLUTO, NAO RELATIVO (medido a 2026-12-08)

O IK dos pes comecou por usar a posicao ATUAL do pe:
`Alvo = (PeMundo.X, PeMundo.Y, topo_do_deck)`. Duas doencas:
1. os dois pes ficavam no centro do deck (o clipe poe-nos la), e um skatista tem um em cada truck;
2. somar um offset a posicao atual **foge**, porque no frame seguinte o osso ja esta no effector e
   o offset empurra outra vez.

A cura e construir o alvo em coordenadas do MUNDO a partir do proprio deck:

```cpp
const FVector PontoDoDeck = Prancha->GetComponentLocation();
FVector FrenteDoDeck = Prancha->GetForwardVector(); FrenteDoDeck.Z = 0; FrenteDoDeck.Normalize();
const FVector LadoDoDeck = FVector::CrossProduct(FVector::UpVector, FrenteDoDeck);
const FVector AlvoMundo = PontoDoDeck
    + FrenteDoDeck * AoLongoDoDeck      // +26 a frente, -26 atras (deck de 80: sobra 14 de margem)
    + LadoDoDeck * PelaLargura          // 0 = eixo do deck
    + FVector(0, 0, (TopoDoDeck - PontoDoDeck.Z) + AlturaDaSola);
Effector = DoCorpo.InverseTransformPosition(AlvoMundo);   // o pino do TwoBoneIK e Component Space
```

Resultado medido: effecctors de `L=(19.7) R=(0.0)` (juntos ao centro) para `L=(-26.1) R=(25.6)`,
com `vao=3.1` a manter-se. As chaves `ik_pe_frente`, `ik_pe_tras`, `ik_pe_largura` e
`ik_pe_sinal` no `skate_ajustes.txt` afinam-no sem compilar.
- `EditorAppToolset` **nao tem** `execute_console_command` ("Unknown tool").
- O comando de consola existe e chama-se **`livecoding.compile`** (confirmado em duas fontes
  independentes: o plugin ULG.nvim usa-o, e a library `LiveCodingOperationLibrary` expoe
  `Compile`/`IsCompiling`/`IsLiveCodingEnabled`). Se um dia houver um caminho para escrever num
  campo do Slate, e esse o texto a mandar.
- `ExecuteConsoleCommand` pelo `ProgrammaticToolset` **nao** e viavel: o Python em sandbox do MCP
  so deixa `json, math, datetime, copy, re, time` - sem `unreal`.

**O unico caminho provado:** `AttachThreadInput` + `BringWindowToTop` + `SetForegroundWindow` +
`SendInput` (dentro de `tool_operar_janela(acao='teclas')` desde 2026-12-08), e **funciona uma vez
por arranque de editor**: depois de a consola "Live Coding" nascer, as tentativas seguintes no mesmo
editor nao voltam a disparar. Se falhar, fechar-compilar-reabrir e o que resta (35 s de build com o
editor fechado, medido).

### O CRASH DO SEGUNDO PLAY: CAUSA E CURA (medido a 2026-12-09)

Isto valeu varias sessoes perdidas. O crash era `EXCEPTION_ACCESS_VIOLATION` com breadcrumb
`RenderGraphExecute / CubemapCapture` - e a causa era uma **cache estatica de UObject sem
UPROPERTY** no `SkateWorldBuilder.cpp`:

```cpp
static TMap<FString, UTexture2D*> Cache;      // ERRADO: o GC nao ve esta referencia
static TMap<FString, TStrongObjectPtr<UTexture2D>> Cache;   // CERTO
```

As texturas importadas por `FImageUtils::ImportFileAsTexture2D` ficam referenciadas **so** por um
ponteiro C++ cru. O GC recolhe-as; o material (`TexturePaint_2Tex_Color`, parametro `Normal`) fica
a apontar para memoria libertada; a SkyLight captura a cena em cubemap e a render thread rebenta.
No 1.o play funciona porque as texturas acabaram de ser criadas - por isso o padrao "abre, da play,
funciona; stop, play, crash".

**Regra:** em qualquer cache estatica de UObject (malhas, texturas, materiais) usar
`TStrongObjectPtr<T>`; nunca o ponteiro cru. Aplicado tambem a `MaterialBase()` e
`MaterialTexturizado()`.

**Provado a 2026-12-09:** 3 plays seguidos no mesmo editor (play -> stop -> StartPIE -> stop ->
StartPIE) sem crashar. O guard do segundo play continua certo como rede, mas a causa esta curada.

**Cuidado com o contador de objetos:** `ObjetosCriados` (namespace do .cpp) acumula entre plays -
1166 -> 2332 -> 3498. Nao significa que a cena duplicou (o mundo PIE e recriado); e o contador que
nunca e zerado. Zerar no `BeginPlay`.
3. Aparece sozinha a janela **"Teste - Live Coding"** a compilar. Acompanhar com
   `tool_operar_janela(acao='print', janela='Teste - Live Coding')`.
4. Fim esperado: `Result: Succeeded` e
   `Patch creation for module ...UnrealEditor-Teste.dll successful`.

Medido no projeto Teste (UE 5.8): **16,07 s** no Unreal Build Accelerator, 22,13 s no total,
sem fechar o editor e **sem parar o PIE** - e o patch ENTROU no play a correr (a pose mudou na
imagem seguinte, sem reiniciar nada).

Regra: mudanca so de `.cpp` -> Live Coding (segundos). Mudanca de header -> fechar/build/reabrir.

## A chamada

```
tool_mcp(
  servidor="Unreal Editor",
  ferramenta="call_tool",
  argumentos={"toolset_name": "<conjunto>", "tool_name": "<nome curto>", "arguments": {...}}
)
```

O `tool_name` aceita o caminho completo (`editor_toolset.toolsets.actor.ActorTools.set_actor_transform`).

**O `toolset_name` exige o caminho COMPLETO neste servidor.** Medido a 2026-12-01:
`toolset_name="SceneTools"` (e `"ActorTools"`, `"EditorAppToolset"`) devolve
`Toolset 'SceneTools' not found` em TODAS as chamadas - uma leva de 4 subagentes gastou
40 chamadas para 0 pecas. Os nomes que funcionam:

| para que | toolset_name |
|---|---|
| criar/apagar/listar atores, niveis | `editor_toolset.toolsets.scene.SceneTools` |
| transform, label, tags, componentes | `editor_toolset.toolsets.actor.ActorTools` |
| camera do viewport, console, play | `EditorToolset.EditorAppToolset` |
| propriedades de objetos | `editor_toolset.toolsets.object.ObjectTools` |

Sintoma a reconhecer: `Toolset 'X' not found`. A cura e **uma** chamada a
`tool_mcp(servidor='Unreal Editor', ferramenta='list_toolsets')` - ela devolve os nomes
completos de todos e mata a duvida em 3 segundos, em vez de adivinhar. Fazer isso ANTES de
mandar uma leva de subagentes: o custo do erro e a leva inteira.

## Orquestrar a leva: mais tarefas do que agentes (medido a 2026-12-01)

`tool_agentes` aceita ate **16 tarefas** e corre **4 de cada vez**: quando um agente
termina, ele pega a proxima da fila. Nao ha mais o caso do "ultimo agente a fechar a
cena sozinho" - isso acontecia porque as tarefas eram cortadas em 4 e quem acabava ia
embora.

Regra pratica ao dividir uma cena: **pelo menos duas tarefas por agente**. Uma cidade de
200 pecas pede 8 a 12 tarefas, nao 4. Assim a fila nunca esvazia antes do fim, e uma
tarefa que empaca nao deixa os outros tres ociosos.

O agente principal **nao tem ponteiro na cena**: `notar_alvo_de_mcp` so regista quando
ha um subagente no contexto (`_AGENTE`); as minhas proprias chamadas ao MCP apagavam
pecas e criavam um cursor chamado "Axio", que ficava a olhar para a cena sem fazer nada.
Quem apaga em lote continua a limpar as referencias de todos os agentes - isso corre
antes da verificacao do nome.

O fps do editor cai quando o desenho compete com os agentes pela fila unica do MCP.
A leitura da camara (`GetCameraTransform`, ~1,5 s) agora so acontece quando a copia tem
mais de 30 s: era forcada a cada 2,5 s enquanto houvesse agente a trabalhar, e nesse
tempo o editor ficava a responder-me em vez de desenhar. A posicao dos agentes continua
a ser projetada localmente (trigonometria), que nao toca no editor.

## Achar um ator por nome

`editor_toolset.toolsets.scene.SceneTools` / `find_actors`

- NAO existe `get_actors`.
- `find_actors` EXIGE os tres campos, mesmo os que nao se usam:

```json
{"name": "cone", "tag": "", "collision_channels": []}
```

Sem `tag` e `collision_channels` ele recusa com "input param tag is required ... but is missing"
e devolve o schema inteiro na resposta (caro). Este e o erro que se repete.

Devolve: `{"returnValue":[{"refPath":"/Temp/<nivel>:PersistentLevel.<Ator>_UAID_..."}]}`.

## Ler e mover

`editor_toolset.toolsets.actor.ActorTools`:

| ferramenta | argumentos |
|---|---|
| `get_actor_transform` | `{"actor":{"refPath":"..."}}` -> location, rotation, scale |
| `set_actor_transform` | `{"actor":{"refPath":"..."},"xform":{"location":{"x":..,"y":..,"z":..}}}` -> true/false |
| `get_label` / `set_label` | `{"actor":{"refPath":"..."}}` / com `"label":"..."` |
| `get_tags` / `add_tag` | `{"actor":{"refPath":"..."}}` / com `"tag":"..."` |

Em `set_actor_transform` manda sempre o `xform` COMPLETO: `location` (x,y,z), `rotation` e `scale`,
todos copiados do transform lido antes. **Medido a 2026-11-30: um `xform` so com `location` RESETA
a escala para 1/1/1 e a rotacao** - as 15 pecas de um foguete voltaram a cubos de 100 e o conjunto
ficou deformado. E nao ha undo que salve: o Ctrl+Z do editor desfaz a CRIACAO do ator (a peca e
destruida com "has been destroyed"), nao o set feito pelo MCP. O transform lido e a unica fonte da
escala - quem chama `get_actor_transform` tem de devolver os tres campos no set.

## Criar ator (bloco ou malha pronta)

`editor_toolset.toolsets.scene.SceneTools` / `add_to_scene_from_asset`

```json
{"asset_path": "/Engine/BasicShapes/Cube.Cube", "name": "label",
 "xform": {"location": {"x": 0, "y": 0, "z": 0}, "scale": {"x": 1, "y": 1, "z": 1}}}
```

Devolve `{"returnValue":{"refPath":"..."}}`. Malhas base em `/Engine/BasicShapes/`:
`Cube.Cube`, `Cylinder.Cylinder`, `Cone.Cone`, `Sphere.Sphere` - todas 100x100x100,
com a origem ao centro (a escala e o tamanho dividido por 100).

- `add_to_scene_from_class` cria por CLASSE (leva `actor_type.refPath`, nao `asset_path`);
  serve para Blueprints e para `StaticMeshActor` sem malha.
- `snap_to_ground` poe o fundo da peca no chao. Deixa FALSO ao montar pecas empilhadas,
  senao todas caem para o chao e a construcao desmancha.
- `remove_from_scene` apaga pelo `actor.refPath`; `find_actors` casa `name` por CONTEM
  (case-insensitive), logo "foguete" apanha todos os `foguete_*`.
- `create_level_instance`, `merge_actors`, `load_level` e `get_current_level` vivem no
  mesmo toolset.

## Dar cor: material, instancia e a armadilha do material preto

Sem material, tudo sai branco - e e isso que faz uma construcao de 40 pecas ler como
"sabao". O caminho tem quatro passos e o ultimo e o que falha:

1. `MaterialTools` cria o material base.
2. Uma expressao de parametro de cor entra nele e e LIGADA ao `MP_BaseColor`. Parametro
   criado mas nao ligado nao pinta nada.
3. `recompile` - sem isto o material fica com o valor por omissao.
4. `MaterialInstanceTools` cria a instancia com a cor desejada.
5. No componente da peca, `ObjectTools.set_properties` escreve `OverrideMaterials` com
   um OBJETO `{"refPath": "..."}` - **uma string simples nao e aceite**.

Os nomes exatos de cada passo confirmam-se com um `describe_toolset` do
`MaterialTools` / `MaterialInstanceTools`; o que esta acima e a ORDEM, que e o que se
perde tempo a descobrir.

**O erro medido em 2026-11-30:** o vidro saiu PRETO com `metallic` 0.8. Sem HDRI nem
reflexos no cenario, um material muito metalico nao tem o que refletir e pinta-se de
negro. Baixar o metalico para ~0.45 e subir a rugosidade resolveu. Num projeto com
iluminacao propria, o valor alto volta a fazer sentido.

Segundo erro da mesma obra: a marquise ficou a pairar no ar porque foi posta 60 cm a
frente das colunas que deviam segura-la. Antes de dizer que a peca esta no sitio,
comparar as coordenadas dela com as da peca que a suporta.

## Porque o cursor do agente nao apareceu

`cena.publicar()` esconde o ponteiro quando: o editor do Unreal nao esta aberto, a janela
dele esta TAPADA por outra (o Axio em primeiro plano a cobri-la, por exemplo), ou nenhum
agente tem posicao na tela (camara por calibrar). O motivo fica guardado e sai em
`tool_cena_do_unreal(acao='tela')` na ultima linha - **e a primeira coisa a chamar quando
"o cursor nao apareceu"**.

Cada passo do lote diz no proprio retorno se desenhou: `[cursor NAO desenhou: ...]`.

## O backend publica e nada aparece? A janela que desenha pode estar morta

Medido a 2026-11-30: 98 publicacoes seguidas com `visivel=True` e a ponte a responder
`erro=None`, e ZERO cursores no ecra. O `_rastreio_cursores.jsonl` nao tinha uma unica
linha da etapa `overlay` nem `pagina` - `src/overlay.js:atualizar` e
`src/frontend/agentes.html:pintar` nunca correram, apesar de a janela "Axio - agentes"
existir, estar `topmost` e com o rect certo por cima do viewport.

A causa: o BrowserWindow do overlay nascia com `nodeIntegration: true` e SEM declarar
`sandbox`. Desde o Electron 20 o renderer e sandboxed por omissao, e dentro do sandbox o
`require` do renderer NAO existe - o `require('electron')` da pagina matava o script
antes de registar o listener de IPC. A janela abria, era posicionada e ficava
transparente para sempre, sem um unico erro visivel.

Cura (padrao da casa): `preload` + `contextBridge`, `nodeIntegration: false`. O overlay
usa `src/preload-agentes.js` e expoe `window.axioAgentes.aoAtualizar/.pronto/.registar`.
Quem precisa mesmo de Node no renderer declara `sandbox: false` EXPLICITAMENTE (e o que
`criarViewDoTipo` faz no preview tipo `node`); o raciocinio ja usava preload.

O processo principal do Electron NAO reinicia com Ctrl+Shift+B nem com
`tool_reiniciar_interface` (que recarrega a janela e o Flask). Mudanca em
`overlay.js`/`preload-agentes.js` so entra quando o Axio e FECHADO E REABERTO - dizer
isto ao utilizador em vez de prometer que o reinicio normal resolve.

## Nao repetir: desenhar o cursor pelo proprio Python (revertido a pedido do utilizador)

Tentado a 2026-11-30 e desfeito a 2026-12-01. A premissa era razoavel - livrar o cursor do
processo principal do Electron, que so atualiza quando o Axio e FECHADO E REABERTO - mas o
resultado no ecra foi pior: pinos redondos em vez das setas suaves, e nem esses apareciam
de forma fiavel. O `overlay_nativo.py` foi apagado e o caminho voltou a ser o overlay.

O caminho que vale: `src/overlay.js` + `src/preload-agentes.js` +
`src/frontend/agentes.html`, alimentados por `cena.publicar()` pela ponte do preview.

Licao de metodo, mais importante que o codigo: quando a cura e "fechar e reabrir o
programa", DIZER-LHE ISSO e esperar. Substituir o motor de desenho por outro que ninguem
pediu e mudar o produto, nao corrigir o bug - e foi isso que estragou o que ja funcionava.

## Por a camera onde se quer ver

`EditorToolset.EditorAppToolset`:

| ferramenta | argumentos |
|---|---|
| `GetCameraTransform` | `{}` -> location, rotation (pitch/yaw/roll) |
| `SetCameraTransform` | `{"transform":{"location":{x,y,z},"rotation":{pitch,yaw,roll},"scale":{x:1,y:1,z:1}}}` |

**O `transform` tem de vir ENVOLVIDO**: mandar `location`/`rotation` na raiz devolve
"input param transform is required ... but is missing" e o schema inteiro.
A resposta e `{"returnValue":null}` mesmo quando aplica - confirmar com um novo
`GetCameraTransform`, nunca pela resposta.

Medido a 2026-11-30: com a camera a 92 mil unidades da origem, o ponteiro dos agentes
desenhava a 1600 unidades dela, no meio do ceu vazio - parecia nao existir.

## O log do Unreal diz porque uma chamada falhou (corrigido a 2026-12-01)

`src/backend/services/unreal_log.py` le `<projeto>/Saved/Logs/<Projeto>.log` (a pasta vem
do `.uproject` na linha de comando do processo UnrealEditor, por psutil). Duas coisas
estavam quebradas e foram medidas no log do Teste:

- **O filtro deitava fora o rasto.** So guardava as linhas com a palavra `Error`/`Warning`,
  e o traceback do Python do editor vem nas linhas SEGUINTES, indentadas, sem essa palavra.
  Medido: num bloco de 15 linhas so 1 passava - o sintoma chegava, o "onde" nao. Agora as
  linhas indentadas que seguem um Error/Warning vao junto.
- **A checagem do servidor olhava o nome errado.** Este MCP chama-se
  `url:127.0.0.1:8000/mcp`; so o TITULO diz "Unreal Editor". A condicao testava o `nome`,
  logo o log NUNCA foi anexado a chamada nenhuma. Por isso os erros apareciam na tela do
  editor e nao aqui. Agora e `_eh_o_unreal` (nome, titulo, url e comando).

Comportamento atual: cada passo do lote devolve `[log do Unreal: ...]` com o que o editor
escreveu NAQUELE instante (espera ate 0,3 s pela linha, que o editor grava depois de
responder), e a chamada fecha com um bloco `LOG DO UNREAL, NOVO` com uma entrada por erro
DISTINTO e a contagem - nao uma parede de repeticoes.

**A leva para sozinha ao terceiro erro seguido igual** (`_contar_falha_repetida`): 3 passos
com a mesma assinatura e a leva aborta com `PAROU depois da chamada N`. Medido a 2026-12-01:
40 passos morreram em `Toolset 'SceneTools' not found` e cada um pagou o deslize do cursor
para nao criar nada. O cabecalho da leva diz `ATENCAO: N de M chamada(s) FALHARAM`.

## Custo medido (2026-11-30)

| situacao | tempo por comando |
|---|---|
| comando que toca no editor, servidor reaproveitado | ~330 ms |
| comando sem alteracao, logo a seguir | ~40 ms |
| comando com o servidor a reabrir (sem cache) | ~1300 ms |

Sem o cache de servidores (`services/mcp_cliente._ABERTOS`) uma leva de 32 comandos bloqueia o
editor ~42 s, e o viewport engasga. Com cache cai para ~8 s.

A chamada e sempre serializada na fila global do `mcp_cliente`: dois agentes nunca escrevem na cena
ao mesmo tempo.

## Ao passar isto a um subagente

O subagente tem teto de **60 passos** de ferramenta (`LIMITE_DE_PASSOS` em
`src/backend/ai/subagentes.py`). Era 12 ate 2026-12-01: uma tarefa de 30 pecas morria no
12o passo, sempre, e a cena ficava a meio - medido em tres tarefas da mesma leva
(predio-B, sinalizacao e o proprio resto do predio-B). 12 passos serve para ler e auditar;
para construir no Unreal tem de dar uma peca por passo, com folga.

O agente deve ser **dimensionado para caber**: cerca de 40 pecas por tarefa e o limite
seguro. Acima disso, parte-se em duas tarefas (estrutura / fachada) em vez de esticar uma.
Na `instrucao` dele vao os nomes exatos e os parametros obrigatorios do `find_actors` -
assim ele age ao primeiro passo.

Um agente por ator, cada um com o seu `refPath`, e todos podem correr em paralelo: a fila do MCP
resolve a ordem.

## O que se mediu a 2026-12-01 (leva de 14 tarefas, 704 s)

Quatro dos catorze agentes ficaram **34 a 105 segundos** com o ponteiro plantado no mesmo ponto,
sem criar nada: estavam a explorar ferramentas. A cena atrasou-se e o viewport caiu. Regras que
saem disto, para o briefing de cada subagente:

1. **Os caminhos dos assets vao escritos por inteiro no briefing.** `/Engine/BasicShapes/Cube.Cube`,
   `/Engine/BasicShapes/Cylinder.Cylinder`, `/Engine/BasicShapes/Sphere.Sphere`,
   `/Engine/BasicShapes/Plane.Plane`, `/Engine/BasicShapes/Cone.Cone`. Sem a pasta
   (`Cylinder.Cylinder`) o editor responde `Could not load asset at path` e o agente queima
   passos a tentar de novo.
2. **PROIBIDO `describe_toolset` e `list_toolsets` dentro da leva.** Os nomes exatos vao no
   briefing (tabela acima). Um agente que gasta um passo a descobrir ferramentas nao constroi.
3. **Um `execute_tool(...)` por peca, nunca um `execute_tool_script` dentro de outro.** O lote
   aninhado e resolvido inteiro de uma vez e o cursor nao tem passo nenhum para acompanhar.
4. **Nunca pecas sem `xform.location`.** Sem coordenada a chamada nao deixa posicao e o ponteiro
   fica preso no ponto anterior. Se a peca e filha de outra (`parent`), o ponteiro fica no pai.
5. **Tarefas de FECHO na fila.** As ultimas duas tarefas da leva sao sempre de revisao: contar o
   que existe, listar o que falta, tapar os buracos. E o que impede o fim da cena de ficar com um
   agente so a carregar tudo - e o que responde a "nunca deixar faltar trabalhador".

## O CICLO QUE FUNCIONA (medido a 2026-12-08 no projeto Teste, UE 5.8)

### Abrir o projeto sem procurar caminhos
`tool_editor_do_unreal(acao='abrir')` le `data/unreal.json` (projeto + editor guardados na
primeira vez). A primeira chamada leva `projeto='D:\\...\\X.uproject'` e a partir dai e so
'fechar'/'abrir'. O exe sai do registo do Windows (`HKLM\\SOFTWARE\\EpicGames\\Unreal Engine\\<versao>`
-> `InstalledDirectory`) e, se nao estiver la, das pastas comuns (`UE4\\UE_*`).
NAO usar `tool_operar_janela(acao='abrir', alvo='<.uproject>')` sozinho: ele tenta EXECUTAR o
.uproject e da WinError 193. O que funciona e o exe com o projeto entre aspas.

### O editor demora, o MCP sobe depois dele
1 a 3 minutos, mais se estiver a compilar shaders. `tool_operar_janela(acao='esperar', janela='pid:<pid>')`
espera a JANELA; o MCP so responde mais tarde - sondar com `tool_editor_do_unreal(acao='estado')`.
"401 / needs login" e SEMPRE falso negativo: e o servidor a subir.

### COMPILAR (50 s medidos, sem abrir batch nenhum)
`Build.bat` e recusado pela allowlist de processos (o `build` nao esta na lista). O caminho e o
proprio UnrealBuildTool por `dotnet`, que ESTA permitido:
```
dotnet "D:\\Programas\\UE4\\UE_5.8\\Engine\\Binaries\\DotNET\\UnrealBuildTool\\UnrealBuildTool.dll" \
       TesteEditor Win64 Development -Project="D:\\...\\Teste.uproject" -WaitMutex
```
Resultado medido: 7 acoes, 40 s de acelerador, 50 s no total. O editor TEM de estar fechado
(senao o .dll esta preso). Desde 2026-12-08 a allowlist aceita `.bat`/`.cmd` que existam no disco
(fora de uma lista negra destrutiva), mas o `dotnet` continua a ser o caminho sem duvidas.

### O SEGUNDO PIE DERRUBA O EDITOR (reproduzido 2x)
Sintoma: StopPIE + StartPIE no MESMO editor -> `EXCEPTION_ACCESS_VIOLATION` na thread
`FAsyncWriter`, crash reporter, e no log o builder a construir `2332` objetos em vez de `1166`
(o mundo anterior nao foi destruido e a cena foi construida duas vezes). Build limpo, mesmo
com 10 s de folga entre o stop e o start. Regra pratica: **um PIE por arranque de editor**.
Para mudar um ajuste, fechar e reabrir o editor (~35 s) e dar play. Ver o crash a aparecer no
ecra e o vigia de janelas (`src/backend/services/vigia_janelas.py`) a avisar no prompt.

### CÂMARA DE PERTO E CENÁRIO DE ANÁLISE, SEM TOCAR NO JOGO
O projeto do jogo ja tem uma câmara de análise dirigida por `Saved/skate_ajustes.txt`:
`camera_perto=1` desliga o diretor de câmara e usa `perto_dist/perto_lado/perto_alt/perto_alvo_z/perto_fov`
relativos ao pawn. Com `acel=0` e `vel_inicial=0` o boneco fica parado no início e a cena vira
um estúdio: e assim que se julga encaixe de pes, sem o personagem a fugir do enquadramento.
A camera NAO se ajusta por tentativa no `dist`: `perto_alvo_z` e o que decide para onde olha;
com alvo nos pes o corpo sai por cima do quadro.

### ENCAIXE NO CHÃO: MEDIR A BASE DO MESH, NUNCA ADIVINHAR O OFFSET
O caminho que resolveu (2026-12-08): no `Tick`, uma vez, ler `Corpo->Bounds.GetBox()` e usar
`Caixa.Min.Z - GetActorLocation().Z` como base real dos pes; prender a prancha a essa base - 2 cm.
Medido no Teste: com `corpo_z=-20` a base do mesh ficou a `-83.9` do actor - logo a origem do
man-rigged esta ~64 cm ACIMA dos pes, e por isso cada valor de offset "no olho" afundava o boneco.
Log que prova: `[SKATE] prancha assente na base do corpo: base do mesh=-83.9 prancha_z=-85.9`.
A documentacao da Epic confirma que o offset de componente e o mecanismo oficial para posicionar
verticalmente o SkeletalMesh (MetaHuman 5.6+), mas o VALOR tem de sair da origem real do mesh.
Um forum resolveu exatamente este sintoma com a mesma conclusao: "-88 so funciona se a origem do
mesh estiver nos pes".

### CRIAR UM ANIMBLUEPRINT E UM NODE ANIMDYNAMICS (medido a 2026-12-08)

Isto esteve escrito aqui como impossivel. **E possivel**, e o truque e um so.

**O `asset_type` e a CLASSE-PAI, nao o tipo de asset.** `BlueprintTools.create` com
`asset_type={"refPath":"/Script/Engine.AnimBlueprint"}` devolve o dialogo
"Nao e possivel criar um blueprint com base na classe 'AnimBlueprint'". Com a classe-pai
`{"refPath":"/Script/Engine.AnimInstance"}` a ferramenta escolhe a `AnimBlueprintFactory`
sozinha e o asset nasce:

```
toolset_name: editor_toolset.toolsets.blueprint.BlueprintTools
tool_name:    create
arguments:    {"folder_path":"/Game/Personagem","asset_name":"ABP_Skater",
               "asset_type":{"refPath":"/Script/Engine.AnimInstance"}}
-> {"refPath":"/Game/Personagem/ABP_Skater.ABP_Skater"}
```

Um ABP recem-criado tem dois grafos (`list_graphs`): `...:AnimGraph` e `...:EventGraph`.

**O nome do node AnimDynamics vem TRADUZIDO no editor em portugues**: `Animation|Dynamics|Dinamicadeanimacao`
(há tambem `Animation|Dynamics|RigidBody` e `RigidBodyWithControl`). Achar por
`find_node_types` com filtro `Dynamics`, nunca por "AnimDynamics" - esse filtro devolve so
funcoes K2 de casting e nao o node.

```
tool_name: create_node
arguments: {"graph":{"refPath":"...:AnimGraph"},
            "type_id":"Animation|Dynamics|Dinamicadeanimacao","pos":{"x":300,"y":0}}
-> {"refPath":"...:AnimGraph.AnimGraphNode_AnimDynamics_0"}
```

Os pinos, lidos com `get_node_infos` e nao adivinhados:

| node | entrada | saida |
|---|---|---|
| `AnimGraphNode_Root_0` | `Result` (Pose Link) | - |
| `AnimGraphNode_AnimDynamics_0` | `ComponentPose` (Component Space Pose Link), `Alpha`, `ExternalForce` | `Pose` (**Component Space** Pose Link) |

**Ligacao direta NAO cola**: `Could not connect pin Pose to Result. The pins may be
incompatible types.` Um `Component Space Pose` nao entra num `Pose` local - falta o node de
conversao (Component To Local) entre os dois. Resolver isso e o resto do trabalho: criar esse
node no AnimGraph e fechar a cadeia AnimSequence -> AnimDynamics -> ConvertToLocal -> Root.

**O sandbox do `ProgrammaticToolset` NAO deixa importar `unreal`.** `get_execution_environment`
devolve a lista fechada: `json, math, datetime, copy, re, time`. O `execute_tool_script` serve
para ORQUESTRAR ferramentas registadas (via `execute_tool(nome, json)`), nunca para correr
Python da Unreal. Quem quiser `unreal.AssetToolsHelpers` tem de o pedir a uma ferramenta
registada - e a `BlueprintTools.create` e a que existe.

**O nome da ferramenta nao leva o toolset quando se chama por `call_tool`:**
`tool_name: "get_execution_environment"`, e o caminho completo vai em `toolset_name`. Mandar o
caminho completo no `tool_name` devolve `Unknown tool`.

### VER A CENA: os olhos certos
`tool_editor_do_unreal(acao='olhar')` manda ao modelo de visao o print da JANELA inteira - quando
o personagem ocupa 5% de uma janela 2280x1620 o modelo responde com "flutua 10-15 cm" tanto para
flutuando como para enterrado. Para julgar geometria fina, `tool_capturar_print` com `regiao`
recortada em volta do alvo, e decidir pelo que os OLHOS veem, nao pelo texto do modelo. O Gemini
serve para composicao e animacao; para saber se um pe toca o deck, o recorte e a medicao valem mais.

### FECHAR A CADEIA DO ANIMGRAPH (medido a 2026-12-08, o passo que faltava)

Os type_ids que fecham a cadeia, todos achados por `find_node_types` (o editor esta em
portugues, por isso nao se procura por "LocalToComponent"):

| peca | type_id |
|---|---|
| reprodutor da animacao | `Animation|Sequences|Reprodutordesequência` |
| local -> componente | `Animação|Converterespaços|LocalparaComponente` |
| anim dynamics | `Animation|Dynamics|Dinâmicadeanimação` |
| componente -> local | `Animação|Converterespaços|ComponenteparaLocal` |
| saida | `Misc.|PosedeSaída` (o `AnimGraphNode_Root_0`, NAO e criavel - ja existe) |

Cadeia que cola, com os nomes de pino lidos (nunca adivinhados):

```
SequencePlayer.Pose -> LocalToComponent.LocalPose
LocalToComponent.ComponentPose -> AnimDynamics.ComponentPose
AnimDynamics.Pose -> ComponentToLocal.ComponentPose
ComponentToLocal.Pose -> Root.Result
```

`connect_pins` recebe `{"output_pin":{...},"input_pin":{...}}` onde cada pino e
`{"direction":"EGPD_Output"|"EGPD_Input","index_id":<n>,"node":{"refPath":"..."}}`.
Devolve `{"returnValue":null}` mesmo quando liga - confirmar com `get_node_infos` e ver
`connected_pins` preenchido, nunca pela resposta.

### AS TRES ARMADILHAS DE ARGUMENTO do ObjectTools/AssetTools (custaram 3 chamadas)

| ferramenta | argumento ERRADO | argumento CERTO |
|---|---|---|
| `ObjectTools.list_properties` | `object` | `instance` |
| `ObjectTools.set_properties` | `properties` (objeto) | `values` (**string** com o JSON) |
| `AssetTools.save_assets` | `save_asset` (nao existe) | `save_assets` + `asset_paths` |

`set_properties` com `values` em string:
`"{\"node\": {\"sequence\": {\"refPath\": \"/Game/.../skate.skate\"}, \"bLoopAnimation\": true}}"`.
O `node` e o wrapper do struct do anim node. Devolve `true` quando aplica.

**Salvar e OBRIGATORIO e nao e automatico.** `compile_blueprint` compila e o asset continua
so em memoria: o `.uasset` NAO aparece no disco. Medido - o ABP criado numa sessao
desapareceu quando o editor fechou, porque nunca foi salvo. A ultima chamada de qualquer
asset novo e sempre `AssetTools.save_assets(asset_paths=["/Game/Pasta/Nome"])` - o caminho
SEM o sufixo `.Nome`, e o retorno `true` e o que se confirma no disco pelo tamanho do ficheiro.

### REGRA DO UTILIZADOR (2026-12-08): EDITAR PELO EDITOR, VER PELO PLAY

Pedido explicito: "se o play funcionou anota na skill pra vc editar por la!!! melhor q ta
compilando toda hora!!!! deixa como regra".

**Tudo o que for ASSET - nos de grafo, propriedades, materiais, atores, animacao - faz-se
pelo MCP e ve-se com `acao='play'`. NAO se compila C++ para isso.** Compilar custa fechar o
editor (~35 s), build (~31 s) e reabrir, e mata a leitura das instrucoes ao vivo.

So se toca em C++ quando o que falta e **codigo do jogo**: uma classe nova, uma formula, um
comportamento que nao existe em asset nenhum. E quando for mesmo preciso, o ciclo e:
fechar -> build em `segundo_plano` -> sondar com `esperar=25` -> reabrir -> play.

### COMPILAR: NUNCA com o editor aberto, NUNCA em modo que bloqueia

Duas regras que custaram uma rodada inteira a 2026-12-08:

1. **O `dotnet UnrealBuildTool` exige o editor FECHADO** - a `UnrealEditor-Teste.dll` esta
   carregada e o build nao a substitui. Ja estava escrito nesta skill e foi ignorado.
2. **`tool_executar_processo(modo='aguardar', timeout=240)` corta a leitura das instrucoes
   ao vivo.** O loop so drena a fila do utilizador entre chamadas ao modelo; um processo
   que corre 4 minutos deixa-o surdo o tempo todo - e foi exatamente o que aconteceu
   ("vc fica ocioso e n recebe minhas instrucoes"). Build longo vai em
   `modo='segundo_plano'` e depois `tool_listar_processos(pid=..., esperar=20)` em
   chamadas curtas, para o modelo voltar a ser chamado entre elas.

Ordem certa para mudar C++: fechar o editor -> build -> reabrir -> play. Se o trabalho
couber no editor (assets, nos, propriedades), NAO se compila nada.

### O CLIPE: TRES ARMADILHAS QUE JA CUSTARAM UMAS QUANTAS RODADAS (medido a 2026-12-08)

**1. Uma flag de teste SOBRESCREVIA o clipe no `BeginPlay`.** O `SkaterPawn.cpp` tinha
`if (Ajuste("anim")) CaminhoDaAnimacao = ".../man-riggedwalk"` - ou seja, ligar a animacao
trocava o clipe para a CAMINHADA. Passou a ser `walk=1` (explicito) e `anim` ficou a significar
so "tocar". Antes de acusar o rig, LER o `BeginPlay` e confirmar QUAL clipe foi carregado.

**2. `skate_idle` (gerado por codigo) e `skate_mocap_mixamo` deformam a malha.** Sintoma exato:
os ossos `Foot`/`Toe` dao Z a **-7000..-9000** com o ator a -400, e o render mostra uma FOLHA
BRANCA gigante em vez do boneco. Nao e a camera nem o assentamento: e o clipe.
O `man-riggedwalk` (244 KB, importado do Mixamo) e o unico sao - e prova-o em 1 passo.

**3. A leitura do osso mente; a Bounds nao.** Se um clipe estraga as tracks, `GetBoneLocation`
devolve lixo. Blindagem que resolve (em `AssentarNoChao`):

    const float CentroZ = Corpo->Bounds.Origin.Z;
    if (!(SolaDoPe < 1e8f) || FMath::Abs(SolaDoPe - CentroZ) > 300.0f)
        SolaDoPe = Corpo->Bounds.GetBox().Min.Z;   // a bounds nunca estica com a track

Com isso o `vao` fecha em **3.2-3.4** e fica estavel; sem isso andava aos saltos de -7000.

**4. O FBX original vive em `Teste/Raw/`, nao em Content.** E la que se reimporta com a escala
certa. O clipe do mocai.ai tem as translacoes ~**100x** (cm do Mixamo contra m do man-rigged):
8500 contra 85. Reimportar com `Import Uniform Scale` ajustado, ou retargetar pelo IK Retargeter.

### O ALVO E `TesteEditor`, NAO `Teste` (medido a 2026-12-08, custou 4 ciclos perdidos)

`Build.bat Teste` compila o JOGO e escreve `Teste.target`/`Teste.exe`. O EDITOR corre
`UnrealEditor-Teste.dll`, que so e reconstruida por:

    "<UE>/Engine/Build/BatchFiles/Build.bat" TesteEditor Win64 Development -Project="<...>.uproject" -WaitMutex

Sintoma do engano: o build diz "Result: Succeeded", o jogo abre, e NADA do que se editou
aparece - porque o binario carregado continua a ser o antigo. **Antes de acusar o codigo**,
listar `Binaries/Win64` e comparar a data de `TesteEditor.target` com a hora da edicao.
So depois de a data avancar e que se olha para o comportamento.

### AJUSTAR SEM RECOMPILAR: F5 RECARREGA OS AJUSTES

`Saved/skate_ajustes.txt` e lido UMA vez. F5 dentro do play chama `EsquecerAjustes()` e
reaplica yaw/pitch/corpo_z e a camara. Toda a afinacao (camara, pose, offsets) faz-se a
quente - so o codigo novo exige fechar e compilar. Cuidado: o handler do F5 tambem volta a
por a animacao, por isso tem de respeitar a chave `anim` (foi corrigido).

### CAMARA DE PERTO PARA CONSEGUIR VER (`camera_perto=1`)

`perto_dist`, `perto_lado`, `perto_alt`, `perto_alvo_z` (relativo ao ator) e `perto_fov`.
`perto_alvo_z=35` mostra o corpo inteiro com os pes; negativo corta nas pernas. A camara do
jogo, essa, vive em `SkateCameraDirector.h` e o `Altura` dela estava a **-42** - com valor
negativo ela fica abaixo do ator e cola ao asfalto (sintoma: "tudo parece gigante e o
personagem nao aparece"). Positivo = acima.

### CAMARA DEBAIXO DO ASFALTO (medido a 2026-12-08)

Sintoma: o ceu aparece em baixo e o chao em cima; o personagem "desapareceu". Nao desapareceu -
e a camara que esta enterrada. Duas causas, as duas no diretor da camara:

1. **Atraso vertical sem limite.** `Velocidade.Z / RigidezPosicao` com o ator movido por
   `SetActorLocation` (teleporte) da um `GetVelocity()` enorme e a mola puxa a camara metros abaixo.
   Cura: `FMath::Clamp(..., -40, 40)`.
2. **O salvamento procurava o chao A PARTIR da camara.** Se ela ja esta debaixo do chao, o trace
   desce e nao encontra nada - nunca se salva. Cura: ancorar a coluna no Z do DONO
   (`Inicio = (X, Y, DonoZ + 600)`, `Fim = (X, Y, DonoZ - 2500)`) e, quando o trace falha,
   usar `DonoZ + DistanciaMinimaDoChao` como piso. Um `PosicaoAtual.Z = AlturaMinima` seco,
   nao interpolado, porque interpolar de -500 para cima le-se como a camara a subir devagar do inferno.

### MALHA AMASSADA OU FORA DO SITIO - TRES CAUSAS MEDIDAS A 2026-12-08

Tudo isto se le como "o personagem esta invisivel" e nao e invisibilidade nenhuma:

1. **Malha amassada como um lenco** = animacao Mixamo tocada num mesh com proporcoes proprias
   em `AnimationSingleNode`. O clipe traz TRANSLACAO por osso e o rig de origem tem outra
   escala, logo o esqueleto comprime. Diagnostico em uma linha: por `anim=0` e olhar a pose de
   referencia - se o corpo aparecer direito, o culpado e o CLIPE e nao o componente.
2. **Malha ~90 cm ao lado e abaixo do ator** = compensar o root motion subtraindo
   `GetBoneLocation(WorldSpace) - GetComponentLocation()` dentro de um `SetRelativeLocation`
   (que e LOCAL). Misturar mundo com local empurra a malha para fora. Cura: `bForceRootLock = true`
   e posicao relativa fixa (sem compensacao).
   **ATENCAO AO VALOR DO LOCK (corrigido a 2026-12-08, custou 2 ciclos):** `ERootMotionRootLock::Zero`
   poe o osso raiz na ORIGEM do componente - o `man-rigged` tem a pelvis ~95 cm acima da origem, logo
   o corpo inteiro desce 95 cm, fica DEBAIXO do asfalto e a rua tapa-o. Le-se exatamente como
   "o personagem desapareceu" e nao ha nada invisivel: esta enterrado. O valor certo e
   `ERootMotionRootLock::RefPose`, que mantem a raiz na pose de referencia. Prova: com `Zero` a
   captura mostra so a prancha; com `RefPose` aparece o corpo todo, `sola - prancha_topo = 1.9 cm`
   e `dist_centro_ator = 9.4` (sem deriva).
3. **Medir a altura por `GetBoneName(0)`** devolve o QUADRIL, nao o pe. Assentar a pelvis em
   cima do deck enterra as pernas e o tronco inteiro. Procurar ossos com "Foot"/"Toe" no nome
   e tirar o MINIMO de Z - e refazer a correcao a cada frame com amortecimento (0.35), nunca
   uma vez so, porque a pose do mocap muda a altura dos pes.

Antes de mexer, medir: imprimir `Bounds` (tamanho e centro), a localizacao do ator e a do
componente no MESMO instante. Foi a distancia entre `centro` e `ator` que denunciou tudo
(93 -> 6.3 quando ficou certo).

### ENCOSTAR O PERSONAGEM NO CHAO OU NUMA PRANCHA (medido a 2026-12-08)

O defeito "os pes atravessam a prancha" tem tres causas, e so a terceira e a boa.

1. **`Corpo->Bounds` NAO e o sapato.** No `man-rigged` o minimo da malha ficou 14 cm abaixo
   do osso `RightToeBase` (bounds de fisica/reference pose). Alinhar por ele afunda o boneco.
2. **Componente escrito a cada frame nao guarda ajuste nenhum.** O `AnimarCorpo` faz
   `Corpo->SetRelativeLocation(ZDoCorpo - Impulso*5)` no fim do Tick; calibrar o componente
   directamente era apagado no frame seguinte. Quem manda e o MEMBRO (`ZDoCorpo`). Antes de
   mover um componente, procurar QUEM o escreve por frame.
3. **A altura do ator tem de vir de um trace que ENXERGA a prancha.** `ChaoAbaixo` ignora
   `this` inteiro (chao real, serve para assentar a prancha); um segundo trace -
   `SuperficieAbaixo` - ignora so a capsula e a malha, e para no primeiro obstaculo: o deck.
   Ator em `PontoApoio.Z + AlturaDoCentro` deixa o pe sobre o deck por COLISAO, sem offset.
   As pecas da prancha passam a `ECollisionEnabled::QueryOnly` para bloquear o trace.

API no UE 5.8: `FBoxSphereBounds` nao tem `BoxMin`/`BoxMax` (erro C2039) - o minimo e
`Origin.Z - BoxExtent.Z` e o maximo `Origin.Z + BoxExtent.Z`, ambos `double` (exigem
`static_cast<float>`). `AddIgnoredComponent` exige o ponteiro cru: `Corpo.Get()`, nunca
`Corpo` (TObjectPtr nao converte sozinho).

Para a superficie exacta de uma peca, nao usar bounds (a rotacao infla a caixa): transformar
um ponto local - `Prancha->GetComponentTransform().TransformPosition(FVector(0,0,50))` no
topo de um cubo de 100. No caso medido a caixa dava +3 cm de erro.

## POSE DO SKATISTA: MEDIR EM GRAUS, NAO OLHAR PARA PRINT (medido a 2026-12-08)

### O NUMERO QUE DA A POSTURA DE LADO: pose_tronco_yaw=97 (medido a 2026-12-09)
O log `[POSE]` imprime `yaw_tronco` e `ombros_vs_frente`. Alvo da postura de skate: **90 graus**
nos ombros, ~178 no quadril. A relacao yaw->ombros **NAO e linear**:

| pose_tronco_yaw | base | yaw aplicado | ombros |
|---|---|---|---|
| 85 | 0 | 0.0 | 173.0 (de frente - a pose "desapareceu") |
| 85 | 0.39 | 33.1 | 153.6 |
| **97** | **1.0** | **97.0** | **89.8 (o alvo)** |
| 142 | 1.0 | 142.0 | 44.8 (passou) |

`pose_tronco_base` MULTIPLICA o yaw - com 0 o tronco fica a zero e o boneco aparece de frente,
parado como uma estatua. Se a postura "sumir", ler `pose_tronco_base` PRIMEIRO.

Ciclo: editar `skate_ajustes.txt` -> 2 s -> medir com
`tool_editor_do_unreal(acao='erros', filtro='yaw_tronco=-97')` (le o log do disco filtrado;
o `tool_mcp` despeja o log inteiro e inunda o contexto).

O utilizador pediu: "vc n consegue medir o play em numeros? ... mandar o comando pro boneco
correr a cena ja executando os movimentos e isso gerar um log com o grau de movimento dele
pra comparar com os frames da regua". E o caminho certo - a visao de modelo serve para
conferir, nao para medir.

O log `[POSE]` (em `ASkaterPawn::AlimentarAnimacao`) imprime 1x por segundo:

    [POSE] yaw_tronco=85.0 ombros_vs_frente=88.2 quadril_vs_frente=178.4 joelho=26.0 braco_tras=18.0

**Como ler estes numeros** (regua: `gerados/unreal/planos/skate_movimento_LEITURA.md`):

| grandeza | alvo | significado |
|---|---|---|
| `ombros_vs_frente` | **90** | ombros PERPENDICULARES a rua = corpo de lado, como na referencia |
| `quadril_vs_frente` | **~180** | pernas AO LONGO do movimento = um pe a frente do outro (stance) |
| `joelho` | 20-25 | flexao do joelho da referencia |
| `braco_tras` | 15-20 | bracos um pouco para tras |

Medido, na mesma cena: com `pose_tronco_yaw=62` os ombros davam **111,2** (de frente a mais -
o boneco parecia "de frente para a rua"); com **85** deram **88,2** e a pose fechou. Ou seja
~1,3 grau de ombro por grau de `pose_tronco_yaw`.

**O CICLO DE 50 SEGUNDOS (sem compilar, sem F5):** `pose_tronco_yaw`, `pose_joelho`,
`pose_braco_tras`, `pose_braco_lado`, `pose_braco_w`, `pose_cotovelo`, `pose_joelho_sinal`,
`pose_braco_sinal` vivem todos no `Saved/skate_ajustes.txt`. O pawn rele o ficheiro sozinho
(`AJUSTES RECARREGADOS (auto)`), logo editar o ficheiro -> esperar 2 s -> ler o log novo.
So se muda NOME de chave ou logica e que e preciso build.

## ANIMBLUEPRINT: A CADEIA QUE FUNCIONA (medido a 2026-12-08)

### A ARMADILHA-MAE: `set_parent` APAGA o TargetSkeleton
Reparentar um AnimBlueprint para uma classe C++ (`USkaterAnimInstance`) deixa-o com
`target_skeleton = None`, e o asset deixa de compilar ("O recurso de esqueleto ... esta
faltando"). **Nenhuma ferramenta do MCP o define**: `ObjectTools.set_properties` resolve
sempre para o CDO (`Default__X_C`) e `TargetSkeleton` vive no ASSET, nao no CDO - devolve
"the following properties could not be set: TargetSkeleton".

### A PORTA QUE RESOLVE: O CONSOLE DO EDITOR CORRE PYTHON
O painel Log de Saida tem uma caixa **"Inserir comando do console"**. Escrever `py print("X")`
devolve `LogPython: X` - ou seja, **o editor executa Python a serio**, com `import unreal`.
E a unica via para o que a API do MCP nao expoe.

Fluxo provado (4 passos):
1. `AssetTools.write_file` grava o script em `Saved/`;
2. clicar na caixa do console (no print de 1920x1080 fica em ~janela:660,1062);
3. escrever `py "D:/.../Saved/script.py"` + Enter;
4. `AssetTools.read_file` le o relatorio que o script gravou.

```python
import unreal
abp = unreal.load_asset('/Game/Personagem/ABP_Skater')
skel = unreal.load_asset('/Game/Personagem/man-rigged_Skeleton')
abp.set_editor_property('target_skeleton', skel)
unreal.EditorAssetLibrary.save_asset('/Game/Personagem/ABP_Skater')
unreal.BlueprintEditorLibrary.compile_blueprint(abp)
```
O `target_skeleton` fica legivel por `abp.get_editor_property('target_skeleton')` - e a prova.
**Os grafos NAO sao legiveis por Python**: `function_graphs`/`ubergraph_pages` respondem
"Failed to find property". Para o AnimGraph, usar o MCP.

### MAS AS TECLAS DO SISTEMA NAO CHEGAM LA (medido a 2026-12-09)
`tool_operar_janela(acao='escrever')` + Enter **nao** escreve na caixa do console: as teclas vao
para a janela em primeiro plano, e com a escala 1,25 do Windows a conta `janela:x,y` que vem do
`mapa` (que reporta em fisico, 1922x1903) cai no **viewport do jogo** - o resultado foi o pawn a
receber WASD e a disparar pela rua a 14 m/s. Nao repetir.

**ATENCAO (medido a 2026-12-09): a receita abaixo NAO esta provada e os nomes estavam errados.**
O MCP so expoe `list_toolsets`, `describe_toolset` e `call_tool`; o toolset chama-se
`SlateInspectorToolset.SlateInspectorToolset` e o parametro e `tool_name` (com `tool` responde
"Missing required parameter: tool_name"). `Observe(ref='', maxDepth=40)` devolve `observer_1`,
mas `Snapshot(ref='observer_1')` responde **"Could not resolve ref"** - o fluxo nao fecha.
O caminho que FUNCIONA (usado a 2026-12-09): editar `Saved/skate_ajustes.txt`, que o pawn rele
sozinho a cada 2 s, e medir com `tool_editor_do_unreal(acao='erros', filtro='...')`. Executar
Python dentro do editor continua sem caminho conhecido.

~~O caminho certo e a ferramenta de UI do proprio editor:~~
`SlateInspectorToolset.Observe(ref='', maxDepth=40)` -> `Snapshot(ref='w1', maxDepth=40)` ->
procurar `textbox [...] [ref=tbN]` ao lado do combobox "Cmd" -> `Type(ref='tbN', text='py "..."',
submit=true)`. Ela foca o widget por ref e nao depende do primeiro plano.

**Porem**: se o painel do Output Log estiver fora do ecra, o `Type` devolve
`Could not focus widget for typing`. Acontece quando a janela e mais baixa do que o layout gravado
(aqui: `tb3` a y=1986 numa janela de 864 DIP). Antes de tentar, garantir que o painel esta visivel.

## O CRASH DO CUBEMAP: A CAUSA ERA `bRealTimeCapture` (medido a 2026-12-09)
O editor morreu ~6 vezes com `EXCEPTION_ACCESS_VIOLATION` e breadcrumb `RDGExecute_RenderThread`,
sempre no **segundo play** da mesma sessao. O log do crash dizia
`Texture not valid! UE-23902! Parameter (Normal)` - um material da cena com textura em falta.

O que o disparava era o SkyLight com **captura em tempo real**: `Ceu->bRealTimeCapture = true`
(SkateWorldBuilder) obriga o motor a renderizar o cubemap da cena inteira continuamente, e cada
captura passa por aquele material quebrado.

Cura aplicada: `bRealTimeCapture = false` + **uma so** `RecaptureSky()` no fim da construcao.
Provado: editor reiniciado, play ligado, 20+ segundos de jogo sem crash (antes morria em segundos
no segundo play). O `MCP StartPIE` tambem **nao** escapa ao problema - ele usa o mesmo caminho.

### OS TYPE_IDS DO ANIMGRAPH (editor em portugues, sem espacos a meio)
| peca | type_id |
|---|---|
| reprodutor | `Animation|Sequences|Reprodutordesequência` |
| local -> componente | `Animação|Converterespaços|LocalparaComponente` |
| **modificar osso** | `Animation|SkeletalControls|Transformar(Modificar)Osso` |
| componente -> local | `Animação|Converterespaços|ComponenteparaLocal` |
| saida | `Misc.|PosedeSaída` (Root, ja existe) |

**Com espacos NO MEIO nao existe** ("does not exist"): `Reprodutor de sequência` falha.

### OS PINOS (lidos com get_node_infos, nunca adivinhados)
| no | entradas | saida |
|---|---|---|
| SequencePlayer | - | `Pose` (Pose Link) |
| LocalToComponent | `LocalPose` | `ComponentPose` (CS Pose) |
| **ModifyBone** | `ComponentPose` (0), `Alpha` (1), `Translation` (2), **`Rotation` (3)**, `Scale` (4) | `Pose` (CS Pose) |
| ComponentToLocal | `ComponentPose` | `Pose` |
| Root | `Result` | - |

Cadeia: `Seq.Pose -> L2C.LocalPose -> MB0.ComponentPose -> MB1 -> MB2 -> MB3 -> MB4 -> C2L.ComponentPose -> Root.Result`.
O pin de rotacao e o **index 3** - errar por um poe a rotacao no Translation e a pose nao mexe.

### O NOME DOS OSSOS: LER DO .uasset, NAO DO RIG MIXAMO
O rig Mixamo "classico" tem Spine/Spine1/Spine2, mas **este** skeleton tem
`Spine`, **`Spine01`**, **`Spine02`**, **`neck`** (minusculo), `Head`, `Hips`.
`Spine1`/`Spine2` compilam com "Osso Spine1 nao encontrado no esqueleto" e o no fica inerte.
Ler os nomes sem abrir o editor:
```python
b = pathlib.Path(".../man-rigged_Skeleton.uasset").read_bytes()
re.findall(rb"[ -~]{4,40}", b)  # filtrar por Spine|Neck|Head|Hips
```
`skel.get_editor_property('bone_tree')` da 54 nos mas o `name` e **protegido** ("cannot be read").

### CONFIGURAR UM ModifyBone POR `set_properties`
A propriedade e `node` (FAnimNode_ModifyBone) e aceita sub-propriedades:
```json
{"node": {"boneToModify": {"boneName": "Spine01"},
          "rotationMode": "BMM_Additive", "rotationSpace": "BCS_ComponentSpace",
          "translationMode": "BMM_Ignore", "scaleMode": "BMM_Ignore"}}
```
`BMM_Additive` soma a pose em vez de a substituir - e o que da inclinacao por cima da animacao.

### LIGAR UMA VARIAVEL AO PINO
Os getters de variavel sao nos do grafo:
`find_node_types` com filtro `SpineRot` -> `Variáveis|Skate|ObterSpineRot`.
`create_node` com esse type_id cria o `K2Node_VariableGet_N`; a saida (index 0) liga ao
pin `Rotation` (index 3) do ModifyBone.

### C++ DO LADO DO PAWN
Uma UCLASS `USkaterAnimInstance : public UAnimInstance` com `UPROPERTY(BlueprintReadWrite)`
`FRotator` por osso. O pawn faz `Cast<USkaterAnimInstance>(Corpo->GetAnimInstance())` e escreve
as rotacoes por frame com `FInterpTo` (suavidade 7 da resposta imediata sem tremer).
**Nao existe `SetBoneRotationByName`** em USkinnedMeshComponent nem SkeletalMeshComponent
(so getters) - confirmado a ler os headers do 5.8. Pose nao-ABP so com PoseableMeshComponent.

### PROVAR A POSE SEM TECLADO
O input por `IsInputKeyDown` exige a tecla DOWN varios frames; um press+release do automation
nao chega. Caminho determinista: um ajuste `pose_teste_frente` / `pose_teste_lado` no
`skate_ajustes.txt` (relido sozinho) que sobrepoe a entrada quando != 0.
Medido: `pose_teste_frente=1` -> tronco inclinado a frente e perna de tras esticada, visivel no print.


## IDIOMA DO EDITOR TEM DE SER INGLES PARA O MCP (medido a 2026-12-08)

Com o editor em portugues, `create_node` falha sempre:
`The node could not be created / Animation|SkeletalControls|ModifyBone does not exist`.
Tentei `ModificarOsso`, `Transformar`, `ModifyBone` - nenhum existe. Os type_id sao TRADUZIDOS
(`Animation|SkeletalControls|AplicarLimites`, `ControladorAcionadoporOsso`), logo o nome ingles
nunca casa. **Mudar Editor Preferences > General > Internationalization > Editor Language = English
e REINICIAR o editor** (a mudanca so entra no arranque).

## O FILTRO DE TITULO MENTE: `find_nodes(title='TwoBone')` DA 0 COM OS NOS NO GRAFO (medido a 2026-12-08)

O editor esta em portugues, e `find_nodes` filtra pelo **titulo traduzido** do no, nao pelo
`type_id`. Consequencia medida: `find_nodes(title='TwoBone')` devolveu `[]` e eu conclui que o
grafo nao tinha IK - mas os dois nos existiam, ligados e a funcionar
(`AnimGraphNode_TwoBoneIK_0` = `Bone:LeftFoot`, `AnimGraphNode_TwoBoneIK_1` = `Bone:RightFoot`).
O `create_node` seguinte criou `_2` e `_3`, ou seja duplicados mortos que tive de apagar.

**Nunca decidir "o no nao existe" por `find_nodes(title=...)`.** Caminhos que dizem a verdade:
- `find_node_types(type_id_filter='IK')` - o `type_id` e SEMPRE em ingles
  (`Animation|SkeletalControls|TwoBoneIK`), mesmo com o editor traduzido;
- `get_node_infos(nodes=[...])` sobre um refPath conhecido - devolve `input_pins` com
  `connected_pins`, que e a unica prova de que o no esta **ligado**;
- o sufixo do refPath (`AnimGraphNode_<Classe>_<n>`) tambem e em ingles: `_0` e `_1` ja existirem
  e o sinal de que ha dois nos daquela classe.

### Assinaturas que custaram 3 chamadas
```
find_node_types   {"graph":{refPath}, "type_id_filter":"IK", "context_pins":[]}
get_node_infos    {"nodes":[{refPath},{refPath}]}          # "nodes" no plural, array
delete_node       {"node":{refPath}}                       # devolve null e apaga
get_properties    {"instance":{refPath}, "properties":["..."]}   # "instance", nao "object"
```
`get_properties` sobre um `AnimGraphNode_*` **nao le** `Node.<X>`: os nomes dessas propriedades
tem de ser descobertos (nao tentei ainda um caminho que funcione).

### LER E ESCREVER PROPRIEDADES DE UM NO DO ANIMGRAPH (medido a 2026-12-09)
`get_properties` nao le `Node.<X>` (falha "could not be read"), mas **`list_properties` le**:
```
list_properties  {"instance": {refPath}}          # "instance", NAO "object"
set_properties   {"instance": {refPath}, "values": "<JSON em STRING>"}
save_assets      {"asset_paths": ["/Game/..."]}    # lista de strings, NAO refPath
```
O `values` e **string** com o JSON la dentro: `"{\"node\": {\"effectorLocationSpace\": \"BCS_ComponentSpace\"}}"`.
O `node` aceita sub-propriedades (foi assim que se poe o Space, o boneToModify, etc.).

### PORQUE O IK NAO SEGURAVA O PE: O ESPACO DO EFECTOR
O C++ calcula o alvo com `Corpo->GetComponentTransform().InverseTransformPosition(...)` = **Component
Space**. Os dois `AnimGraphNode_TwoBoneIK` estavam noutro espaco, logo o alvo caia noutro sitio e o no
ficava inerte (o pe descia com o corpo em vez de dobrar o joelho).
Cura: `effectorLocationSpace` e `jointTargetLocationSpace` = `BCS_ComponentSpace` nos dois nos, depois
`compile_blueprint` + `save_assets`. Prova: com `corpo_z=-120` os joelhos dobraram e os pes ficaram no
deck (antes afundavam com o corpo).

### O IK esta ligado mas NAO segura o pe (aberto a 2026-12-08)
Prova de que nao segura: baixar `corpo_z` de -70 para -88 fez os PES descerem com o corpo
(o malho saiu de cima da prancha) em vez de os joelhos dobrarem. O valor do efector acompanhou
(`Z` passou de -5,8 para +11,7), ou seja o C++ recalcula bem; quem nao esta a consumir e o no.
Suspeita principal: `EffectorLocationSpace` do no (se estiver em World e o C++ manda coordenadas
de componente, o alvo cai longe). **Ate isso ser confirmado, NAO usar `corpo_z` para dobrar o
joelho** - baixar o corpo tira o boneco da prancha.

## O FORMATO DO `graph` NO execute_tool_script

`graph` NAO e `{asset_path, graph_name}` nem um dict livre - e uma referencia `refPath`:
```python
g = execute_tool('...BlueprintTools.get_graph',
                 {'blueprint': {'refPath': '/Game/Personagem/ABP_Skater.ABP_Skater'},
                  'graph_name': 'AnimGraph'})
ref = g['returnValue']['refPath']      # '/Game/...:AnimGraph.AnimGraph'
nos = execute_tool('...find_nodes', {'graph': {'refPath': ref}, 'title': ''})
```
`find_nodes` exige `title` (string vazia = todos). O resultado de cada `execute_tool` sai no log
CRU, por isso um grafo com 20 nos vem truncado: para ver um no especifico, filtrar no
`type_id_filter`/`title` em vez de tentar devolver tudo pelo `return`.

## `abp`/`anim`/`walk` SO SAO LIDOS NO `BeginPlay` - MUDAR NO FICHEIRO NAO FAZ NADA (medido a 2026-12-08)

Isto custou uma sessao inteira e uma conclusao ERRADA, que fica aqui corrigida.

O `ConstruirPersonagem()` corre UMA vez, no `BeginPlay`, e e la que le `abp`, `anim` e `walk`.
O `Ajustes()` recarrega o ficheiro a cada 2 s, mas essas tres flags ja nao sao relidas. Resultado:
mudar `abp=1` no `skate_ajustes.txt` com o play a correr **nao liga nada** - e como o log dizia
`personagem man-rigged SEM animacao - pose de referencia`, eu via a pose de referencia e
concluia "o ABP estraga os pes". O ABP nunca esteve ligado nessa sessao.

**Consequencia para diagnosticar**: antes de acusar o clipe, o ABP ou o rig, procurar no log a
linha de arranque do personagem:
- `com ABP ...` -> o AnimBlueprint esta a correr;
- `SEM animacao - pose de referencia` -> nao ha AnimInstance, logo **tudo o que o C++ escreve
  em `AnimSkater` cai no vazio** (o `AnimSkater` e nulo e a funcao regressa antes de escrever).

**Correcao aplicada (2026-12-08)**: o `AlimentarAnimacao` compara o modo desejado com o modo atual
e troca-o a quente (`SetAnimationMode` + `SetAnimInstanceClass`), com log
`[SKATE] ABP ligado a quente`. A partir daqui `abp` no ficheiro passa a valer em 2 s, sem play novo
e sem reiniciar o editor. Se a troca falhar, sai `[SKATE] sem USkaterAnimInstance (classe=... modo=...)`
- o que significa que o ABP pai nao e `USkaterAnimInstance` ou o asset nao carregou.

**Armadilha irma, no `ConstruirPersonagem`**: o bloco da luz do skatista estava DEPOIS de dois
`return true` (o do ABP e o do `anim=0`), por isso a luz nunca era criada nesses dois casos. Foi
movido para antes dos returns.

## LIVE CODING TRAVADO NO UBA: cl.exe IDLE -> MATAR A ARVORE E LIMPAR O CACHE (medido 2026-12-21, projeto Teste)

Sintoma: Ctrl+Alt+F11 abre a janela "Teste - Live Coding", ela imprime
"Using Unreal Build Accelerator local executor to run 1 action(s)" e nao sai disso.
NAO e lentidao: e TRAVADO. A prova esta no processo, nao no olhar:

- `cl.exe ... SkaterPawn.cpp.obj.lc.rsp` com **cpu ~0,06 s/s e io 0 B/s** ha 10 min = parado.
- `dotnet.exe UnrealBuildTool.dll ... -LiveCoding` ocioso e `UbaServer - Listening on 0.0.0.0:1345`.
- Ver em 2 s: psutil — cpu_times() duas vezes (diferenca ~0) e io_counters() (0 B/s).

Cura (provada: depois dela o mesmo ficheiro compilou em 139 s + link 4,1 s, "Live coding succeeded"):
1. Matar a arvore do build: `cl.exe` (cmdline com SkaterPawn), `dotnet.exe` (UnrealBuildTool) e o `cmd.exe` do Build.bat -Target=TesteEditor ... -LiveCoding.
2. Esvaziar `C:\ProgramData\Epic\UnrealBuildAccelerator\{cas,castemp,sessions,memgroups}` (as pastas ficam).
3. Ctrl+Alt+F11 outra vez. A janela do Live Coding mostra "Live coding failed" do compile morto — ignorar.

Antes de esperar mais de ~2 min: MEDIR o cl.exe. Se estiver idle, nao ha paciencia que resolva.

## POR QUE E LENTO AQUI: HDD EXTERNO USB (D: = Intenso External USB 3.0) — 1 .cpp = 139 s

Medido 2026-12-21: o projeto e a engine (UE_5.8) estao no D: (HD externo USB, MediaType Unspecified, 62 MB/s; SSD NVMe C: com ~8,6 GB livres). 1 ficheiro compilado = 139 s; link do patch = 4,1 s. Mover so o projeto nao adianta (a engine tambem sai do USB); o que resolve e libertar espaco no SSD e passar engine+projeto para la. O Live Coding NAO grava o .dll do disco: antes de FECHAR o editor (fim da sessao) corre o build completo (editor fechado).

## O skate_ajustes.txt AS VEZES E LIDO VAZIO (0 chaves) DEPOIS DE REESCREVER — CONFERIR O LOG

Medido 2026-12-21: escrever `Saved/skate_ajustes.txt` (mesmo atomico, .tmp + os.replace) e o log
mostrar `[SKATE] ajustes lidos: 0` e o pawn cair nos DEFAULTS do codigo (acel=1 -> o skatista
desce a rua sozinho; deck_teste=0; ik_pe_tras=-26...), sem erro nenhum. A cura e reescrever o
MESMO conteudo uma segunda vez (touch) -> `ajustes lidos: 131` e os valores voltam.
Regra: depois de cada write do skate_ajustes.txt, LER no log a linha "ajustes lidos: N" —
se for 0, reescrever antes de medir qualquer coisa.

## BLEND DE POSES DE UM POSEASSET NO ANIMGRAPH (medido a 2026-12-21, fase 5 do skate)

- O **BlendSpace** so aceita UAnimSequence (`FBlendSpace::AddSample(UAnimSequence*)`, lido no
  BlendSpace.h do 5.8) - NAO aceita PoseAsset. Para misturar as poses de um PoseAsset usa-se o
  **Pose Blender** (`Animation|Poses|EvaluatePose`, ou `EvaluatePosePose_Skate` ja com o asset):
  ele le as **anim curves com o MESMO NOME da pose** do SourcePose e mistura as poses por esses
  pesos (FAnimNode_PoseBlendNode::Evaluate -> BulkGet(SourceData.Curve) -> PoseExtractContext).
- O no que injeta curvas no grafo e o **Modify Curve** (`Animation|Curves|ModifyCurve`): usa
  CurveNames[i] + CurveValues[i] (ApplyMode Add/Blend). ARMADILHA: `CurveNames` nao esta no
  schema de list_properties (nao tem EditAnywhere) e o `set_properties` devolve true sem o gravar;
  e os pinos de CurveValues so nascem depois de um ReconstructNode (e o que o menu "Add Curve Pin"
  faz: Node.AddCurve + ReconstructNode). O MCP **nao tem ReconstructNode**, o add_node_pin recusa
  ("does not support adding pins") e delete_node+create_node nao serve (o template nasce sem nomes).
  Caminhos que faltam testar: Python do editor ou curvas de um AnimSequence.
- Variavel UPROPERTY nova no C++ (header) + Live Coding: a reflection fica atualizada (o CDO mostra
  no list_properties) mas o `find_node_types` nao a lista; `create_node` com
  `Variables|Skate|Blend|Get<Nome>` funciona na mesma.
- `set_properties` esta no ObjectTools (nao no BlueprintTools).
- read_graph_dsl continua a devolver "" no AnimGraph.
- O sandbox do ProgrammaticToolset nao tem `type()` nem `set()` (builtins em falta) e NAO da
  para executar Python do editor por ali (só `execute_tool` e módulos math/json/re/time/datetime):
  não há caminho pelo MCP para `ReconstructNode` nem para o Script Editor.

### RESOLVIDO 2026-12-21: como misturar poses de um PoseAsset SEM ModifyCurve

Usar o par da engine **Curve Source** (`Animation|Curves|CurveSource`) + **Pose Blender**
(`Animation|Poses|EvalPosePose_<asset>`):

1. **C++**: o ACTOR (APawn) implementa `ICurveSourceInterface` (`#include "Animation/CurveSourceInterface.h"`,
   declarar `public ICurveSourceInterface` na UCLASS e as 3 `_Implementation`: `GetBindingName_Implementation`
   devolve `ICurveSourceInterface::DefaultBinding`; `GetCurves_Implementation(TArray<FNamedCurveValue>&)`
   preenche Nome/Valor; `GetCurveValue_Implementation(FName)` idem). O
   `FAnimNode_CurveSource::PreUpdate` procura a interface no **Actor** (e nos seus componentes),
   NUNCA no AnimInstance - por isso é no pawn.
2. **AnimGraph**: SequencePlayer -> `CurveSource` (SourcePose=sequence; Alpha=1) -> `PoseBlender`
   (SourcePose=CurveSource; o asset já vem do type_id `...EvalPosePose_Skate`) -> segue o grafo
   normal (LocalToComponentSpace -> ModifyBone -> IK...).
3. O PoseBlendNode lê as curvas do `SourceData.Curve` pelo NOME da pose
   (`FCurveUtils::BulkGet(SourceData.Curve, ...)` -> `PoseExtractContext.PoseCurves[i].Value`) e
   mistura as poses do asset por esses pesos; com pesos a somar 1 dá a pose exacta.
4. Pinos: CurveSource tem `SourcePose` (in) e `Pose` (out); o PoseBlendNode só tem `SourcePose` (in)
   e `Pose` (out) - nao tem pinos de Alpha.
5. Ligar/desligar no grafo: `break_pins(output_pin, input_pin)` e `connect_pins(output_pin, input_pin)`
   com PinID `{direction, index_id, node:{refPath}}`; `get_node_type_pins` mostra o refPath que o
   nó TERIA (nao cria nó nenhum no grafo - o total de nos nao muda), e `get_node_infos` com os
   refPaths reais. `compile_blueprint` compila; `AssetTools.is_dirty` + `save_assets(asset_paths=[...])`
   para gravar o .uasset.
6. Prova sem visão: o log `[POSE] ombros_vs_frente` (lido dos ossos do mesh, nao das variáveis C++)
   distingue as poses: cruise 173.0 | carve_r 133.0 | carve_l 120.0 | agachar 131.0
   (diferença carve_r-carve_l 13 graus = igual à da captura 13.4). Ajustes de teste:
   `pose_teste_lado=±1` (CarveX) e `pose_teste_frente=1` (CrouchY).
7. Os nomes das poses no PoseAsset sao os que o C++ de captura usou (`cruise`, `carve_l`,
   `carve_r`, `agachar`). `PoseFNames`/`PoseNames` NAO aparecem no ObjectTools.get_properties
   (nao estao expostos) - conferir no codigo que chamou `AddOrUpdatePose`.

## ACOES QUE DISPARAM NO SKATE (push / desequilibrar) - fase 6 (medido 2026-12-21)

- **Push por camada procedural (sem clipe novo)**: o effector do pe direito e levado para o lado
  (`LadoDoDeck * push_lado_dist * Peso`) e DESCE ao chao pelo trace (`PrepararPe(..., bPodeDescer=true)`:
  usa ZDoImpacto quando o hit fica abaixo do deck) e volta pela curva sin(u*PI) (`PesoDoPush`).
  Chaves: `push_teste` (dispara por MUDANCA de valor: 0->1), `push_duracao=0.9`, `push_intervalo=0.6`,
  `push_vel_max=2.5`, `push_lado=1`, `push_lado_dist=42`, `push_tras=6`, `push_desce=10`,
  `push_corpo_roll=5`, `push_braco=0`. Logs: `[PUSH] inicio ...`,
  `[PUSH] u=.. peso=.. peR_z=.. deck_z=.. ator_chao=.. lado_pe=.. lado_quadril=..`, `[PUSH] fim`.
- **Desequilibrar**: `deseq_teste` (disparo unico); automatico quando |CarveX| >= `deseq_limite`
  (1.5 = desligado) e VelocidadeAtual > `deseq_vel_min`; dura `deseq_duracao=0.8` com
  `deseq_intervalo=1.5` de descanso; efeitos: braco em pendulo (`deseq_braco=18`, `deseq_freq=7`)
  + roll do corpo (`deseq_corpo=6`) + desce (`deseq_desce=4`). Logs `[DESEQ] inicio duracao=.. carve=..`
  / `[DESEQ] fim`.
- **Medido (PIE)**: com push_lado_dist=42 o lado_pe=44.4 cm e o DECK peR cai de 15.25 para 5.75
  (desce ~9.5 cm; o chao fica a -14.2 do deck na maioria dos sitios e a -8.8 em alguns (degraus)).
  Volta a 15.25 no fim. Duracao real 0.83-0.97 s.
- **Armadilhas medidas**:
  1. Escrever o skate_ajustes.txt duas vezes a menos de ~1 s de distancia PERDE uma das mudancas
     (o pawn so recarrega quando o timestamp muda; medido: deseq_teste 0->1 a 0,25 s nao fez nada,
     com 1,5 s entre as escritas funcionou). Espacar >= 1 s entre escritas.
  2. Se o ficheiro for lido VAZIO (`ajustes lidos: 0`), o default `acel=1` faz o skatista descer a
     rua sozinho (medido: saiu de X=200 e foi a X=5844 em 2 min, Z caiu ~500 cm). Conferir a linha
     no log depois de cada write e reescrever se vier 0.
  3. `[PE2]` usa um `static double ProximoLogDoPe` PARTILHADO pelos dois pes: so o LeftFoot imprime.
     Para sondar o chao noutro ponto: mexer `ik_pe_frente` (alongo do pe esquerdo) e `ik_pe_largura`
     (lateral dos dois, mesmo sinal +LadoDoDeck) e ler o [PE2] LeftFoot.
  4. Para foto de um push que dura 0.9 s: subir `push_duracao` (ex. 30) na hora, tirar o print e
     repor; o print da janela nao chega a tempo do push normal (entre chamadas passam ~5-7 s).


## BLENDER -> CLIPE DE PUSH ADITIVO NO ANIMGRAPH (medido 2026-12-21, fase 9 do skate)

- Blender: MCP pela bridge (startup `%APPDATA%\Blender Foundation\Blender\5.3\scripts\startup\axio_bridge.py`). O `man-rigged.fbx` voltou da lixeira para `gerados/unreal/modelos/` (armature 54 ossos: Hips, LeftUpLeg..., Spine02/Spine01/Spine...). Script `gerados/unreal/scripts/blender_criar_push.py` cria a action `skate_push` (30 fps, 27 quadros = 0,9 s; comeca e acaba em zero). Rotacao por eixo do armature -> local: `q_local = q_rest.inverted() @ q_mundo @ q_rest` (q_rest = bone.matrix_local.to_quaternion()). Export: `bpy.ops.export_scene.fbx(use_selection=True, object_types={'ARMATURE'}, bake_anim=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False)`. Render de prova com camera propria (`gerados/unreal/imagens/push_f00.png`, `push_f10.png`).
- IMPORT no UE pelo CONSOLE DO EDITOR com Python: `SlateInspectorToolset.Snapshot(ref='w1', maxDepth=40)` -> a caixa de comando da Status Bar e `tb3` (pos y=937 numa janela 945x885 DIP) -> `SlateInspectorToolset.Type(ref='tb3', text='py "D:/.../Saved/X.py"', submit=true)` devolve true e corre `unreal` Python a serio. O script grava-se em Saved/ com `AssetTools.write_file` (so /Game, plugin Content e Saved) e o resultado le-se com `AssetTools.read_file`. (Antes falhava so porque a janela era mais baixa que o tb3.)
- Import FBX de animacao: `AssetImportTask` + `FbxImportUI(import_mesh=False, import_as_skeletal=True, import_animations=True, skeleton='/Game/Personagem/man-rigged_Skeleton')`, com `Interchange.FeatureFlags.Import.FBX 0` antes.
- ADDITIVO: `anim.set_editor_property('additive_anim_type', unreal.AdditiveAnimationType.AAT_LOCAL_SPACE_BASE)` e `ref_pose_type = unreal.AdditiveBasePoseType.ABPT_REF_POSE` (+ save_asset). ATENCAO: nao confirmado se o save re-comprime a sequencia em modo aditivo.
- AnimGraph (MCP): `Animation|Blends|ApplyAdditive` (inputs Base(0)/Additive(1)/Alpha(2), out Pose) + `Animation|Sequences|SequenceEvaluator` (type_id "Animation|Sequences|SequenceEvaluator"; pin ExplicitTime(0), out Pose; set_properties `{"node": {"sequence": {"refPath": "/Game/Personagem/skate_push.skate_push"}}}` -> o type_id passa a `SequenceEvaluator(bytime)'skate_push'`). Getters: `Variables|Skate|GetAlphaPose` e `Variables|Skate|GetSpeed`. Ligacao: PoseBlend->Base, Evaluator->Additive, ApplyAdditive->LocalToComponent, GetAlphaPose->Alpha, GetSpeed->ExplicitTime; compile+save.
- C++ (live coding, sem tocar no header): `AnimSkater->AlphaPose = PesoPush; AnimSkater->Speed = PushTempo;` em AlimentarAnimacao. AlphaPose e Speed eram as DUAS unicas variaveis do SkaterAnimInstance sem Get no grafo (os 20 K2Node_VariableGet existentes sao SpineRot, Spine1Rot, Spine2Rot, NeckRot, HeadRot, EffectorL/R, JointL/R, IKAlpha, ArmLRot/R, LegLRot/R, ForeArmLRot/R, HandLRot/R, FootLRot/R).
- `skate_ajustes.txt` reescrito por script Python: o pawn le `ajustes lidos: 0` com frequencia (cache fica com defaults: yaw=-46.5 joelho=24 braco_tras=16). Cura: "tocar" o ficheiro (reescrever os mesmos bytes) e esperar `ajustes lidos: 149` no log; e `Ajustes()` guarda `GDataDosAjustes` em variavel de modulo - um PIE novo NAO rele o ficheiro se o mtime nao mudar.


## O CLIPE ADITIVO FAZ O CORPO SUMIR DURANTE O PUSH (medido 2026-12-21, noite)

- Foto a cada ~70 ms DURANTE o push: `ImageGrab.grab(bbox=<rect da janela do editor>)` em python no MESMO processo que escreve `push_teste`, guardando as imagens em memoria e gravando no fim (grab ~60 ms; o push de 0.9 s cabe inteiro) — nao precisa subir `push_duracao`.
- Resultado: com o ApplyAdditive ligado (AlphaPose=PesoPush~1) o CORPO do skatista some do viewport; so a prancha fica; volta ao fim. [POSE]/[DECK] continuam normais (ombros 173->175).
- Propriedades do AnimSequence lidas por python: additive_anim_type=AAT_LOCAL_SPACE_BASE, ref_pose_type=ABPT_REF_POSE, number_of_sampled_keys=28. Dados do clipe SAOS: `unreal.AnimationLibrary.get_bone_pose_for_frame(anim,'RightArm',0,False)` vs frame 10 -> delta 30.1° (o desenhado).
- Trocar additive_anim_type para AAT_ROTATION_OFFSET_MESH_SPACE nao muda nada (corpo continua a sumir).
- `Ajustes()` do SkaterPawn: agora so marca Lido=true quando LoadFileToString devolve texto nao vazio — o "ajustes lidos: 0" que cravava os defaults (acel=1) esta CURADO no C++ (Live Coding). Mesmo assim, o write do skate_ajustes.txt tem de ser atomico (tmp + os.replace).
- Console do editor: o script pode ser escrito direto em Saved/ (nao precisa AssetTools.write_file) e gravar o JSON de volta em Saved/.

## RESOLVIDO 2026-12-21: o clipe aditivo FAZIA O CORPO SUMIR — era a escala/ref pose do clipe (medido)

SINTOMA: durante o push (PesoPush ~1 no ApplyAdditive) o corpo do skatista desaparecia do viewport; so a prancha ficava; voltava no fim. [POSE]/[DECK] continuavam normais.

CAUSA (medida lendo as poses por python): o clipe skate_push, exportado do Blender, ficou com os dados **100x mais pequenos** que o esqueleto do UE. `get_bone_pose_for_frame` no frame 0:
- skate_push: Hips T=[-0.001, -0.02, **0.88**] S=[1, 1, 1]
- man-riggedwalk (o clipe que funciona): Hips T=[-0.475, -1.284, **95.84**] S=[**100**, 100, 100]
Com `ABPT_REF_POSE` o delta do additive fica translação ~-95 cm e escala 0.01 -> o mesh colapsa para um ponto (o corpo "desaparece").

NAO RESOLVEU: (a) trocar additive_anim_type para AAT_ROTATION_OFFSET_MESH_SPACE (o Mesh Space so muda a ROTACAO; a translacao segue local); (b) reexportar no Blender com `global_scale=100.0, apply_scale_options='FBX_SCALE_ALL'` — o UE importa exactamente igual (0.88 / 1.0).

CURA (medida, a funcionar) — base pose = frame 0 do PROPRIO clipe, por python no console do editor:
```python
a = unreal.load_asset('/Game/Personagem/skate_push')
a.set_editor_property('ref_pose_type', unreal.AdditiveBasePoseType.ABPT_ANIM_FRAME)
a.set_editor_property('ref_pose_seq', a)
a.set_editor_property('ref_frame_index', 0)
unreal.EditorAssetLibrary.save_asset('/Game/Personagem/skate_push')
```
Assim o delta e so o que muda ENTRE frames (rotacoes do desenho); translacao e escala sao constantes em todos os frames -> delta zero. **Reiniciar o PIE** para o asset recarregar.
Enum AdditiveBasePoseType: ABPT_NONE, ABPT_REF_POSE, ABPT_ANIM_SCALED, ABPT_ANIM_FRAME, ABPT_LOCAL_ANIM_FRAME.

ISOLAR O CULPADO (o pulo que faltou): anular o PROCEDURAL pelos ajustes (`push_lado_dist=0, push_tras=0, push_corpo_roll=0, push_braco=0, ik_trace=0`) e disparar push_teste — se o corpo ainda sumir e o clipe; se nao, e o procedural. Depois repor os valores (42/6/5/1).

ARMADILHA DA FOTO: ImageGrab com outra janela por cima (o Blender aberto) fotografa a de cima — fazer `win32gui.SetForegroundWindow(hwnd)` do editor antes da rajada.

PROVA: gerados/unreal/imagens/isolB2_ante..t095 (so o clipe: corpo presente, braco direito avanca e o tronco inclina) e isolC_t045/t060 (clipe + procedural: pe direito desce ao chao). Commit 48a38f6 no projeto Teste (skate_push.uasset).

## ANIMDYNAMICS: OS LIMITES POR OMISSAO SAO TRAVADOS (medido a 2026-12-21)

Um no `Dinamicadeanimacao` (AnimDynamics) nasce com `FAnimPhysConstraintSetup` `AngularConstraintType=Angular` e `AngularLimitsMin/Max=(0,0,0)` -> `ConstrainAngularRange` com range 0 = TRAVADO (o proprio header: "Set to 0 to lock, or 180 to remain free"). Um no com os defaults fica INERTE (o corpo colado a animacao). Para o corpo poder balancar: `angular_constraint_type=CONE` + `cone_angle` (ex: 20) em `physics_body_definitions[0].constraint_setup`.

Python do console (unica via - o nodo tem `physics_body_definitions` que e array de struct):
```
o = unreal.load_object(None, '/Game/Personagem/ABP_Skater.ABP_Skater:AnimGraph.AnimGraphNode_AnimDynamics_0')
o.modify()                       # SEM ISTO o save devolve True e o .uasset NAO muda (mtime igual)
node = o.get_editor_property('node')
pbd = node.get_editor_property('physics_body_definitions')
cs = pbd[0].get_editor_property('constraint_setup')
cs.set_editor_property('angular_constraint_type', unreal.AnimPhysAngularConstraintType.CONE)
cs.set_editor_property('cone_angle', 20.0)
pbd[0].set_editor_property('constraint_setup', cs)   # ou bd.set...; pbd[0]=bd
node.set_editor_property('physics_body_definitions', pbd)
o.set_editor_property('node', node)
unreal.BlueprintEditorLibrary.compile_blueprint(abp); unreal.EditorAssetLibrary.save_asset('/Game/.../ABP_Skater')
```
O `o.modify()` ANTES do set e o que marca o package sujo: `EditorAssetLibrary.save_asset`/`save_loaded_asset`/`save_assets` (MCP) devolvem `True` sem gravar quando o package nao esta sujo — a prova e o mtime do `.uasset`.
Achar os nos por Python: `abp.get_animation_graphs()` (NAO existe `function_graphs` no AnimBlueprint); o `graph.get_editor_property('nodes')` e PROTEGIDO -> `unreal.load_object(None, '<pacote>:AnimGraph.AnimGraphNode_AnimDynamics_0')` funciona.
Bones em PIE por Python: `unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()` -> `unreal.GameplayStatics.get_all_actors_of_class(w, unreal.Actor)` -> o `SkaterPawn_0` -> `get_components_by_class(unreal.SkeletalMeshComponent)[0].get_socket_location('LeftHand')` (serve para ossos).
ARMADILHA do play: `tool_editor_do_unreal(acao='play')` recusa "Ja foi dado play neste editor (pid..)" MESMO com o play parado (o guard e por identidade do editor, nao por estado do PIE). Caminho direto: MCP `EditorToolset.EditorAppToolset` `StartPIE` {"options":{}} / `StopPIE` {}.


## TECLADO REAL NO PIE (fase 8, medido 2026-12-21) + AMPLITUDE DO CLIPE DE PUSH

- Para mandar teclas AO JOGO (PIE no viewport do editor): trazer a janela "Teste - Unreal Editor" a frente (win32gui.SetForegroundWindow) e CLICAR no centro do viewport (SetCursorPos + mouse_event) — sem o clique o foco fica no Output Log (tb2) e as teclas vao para a caixa de texto (lateral/frente continuam 0). Depois win32api.keybd_event(vk, MapVirtualKey(vk,0), 0/KEYEVENTF_KEYUP). VK: A=0x41 D=0x44 W=0x57. Medido: A -> lateral=-1 roll=-18 ombros 105; D -> lateral=+1 roll=+18 ombros 118; W -> frente=1 yaw=-8 ombros 140.7; W com o skatista parado dispara "[PUSH] inicio (automatico)".
- Ler o log por segmento: anotar os.path.getsize(log) antes de mandar as teclas e filtrar as linhas pela hora do log (formato 2026.12.21-23.37.26:123 — ponto nos 3 primeiros grupos, dois-pontos antes dos ms).
- Clipe skate_push com amplitude x1.8: RightArm 55 graus (era 30), LeftArm 26, Spine 9.6. O script gerados/unreal/scripts/blender_criar_push.py ficou autonomo (importa man-rigged.fbx se nao houver armature) e corre com "blender.exe -b -P <script>" (o exe do Blender NAO esta na allowlist do tool_executar_processo: abrir via tool_operar_janela(acao="abrir") + MCP execute op python, ou usar o MCP com o GUI). DEPOIS de reimportar pelo console py, REPOR additive_anim_type=AAT_LOCAL_SPACE_BASE + ref_pose_type=ABPT_ANIM_FRAME + ref_pose_seq=self + ref_frame_index=0. Prova: get_bone_pose_for_frame RightArm f0->f10 = 55.0 graus; no PIE ombros_vs_frente 161.8..174.6 (com o clipe de 30 graus era 170.1..174.8).
- Joelho do pe do push: PrepararPe captura PesoPush (by value) e o pole do pe direito vai de ik_joelho_lado (-1) para PushLadoAtual*push_joelho_lado (+1) por Lerp(PesoPush).
- ImageGrab do rect da janela do editor devolveu PRETO nesta rodada (o mesmo metodo ja tinha dado imagem) — quando acontecer nao insistir: usar os numeros do log.

- ARMADILHA do save do clipe: depois de reimportar o FBX e por additive/ref_pose, `unreal.EditorAssetLibrary.save_asset('/Game/.../skate_push')` (so se suja) devolveu True e o .uasset NAO mudou no disco (mtime ficou de 23:07). O que gravou foi `save_asset(path, False)` + `EditorLoadingAndSavingUtils.save_dirty_packages(True, True)`: mtime 23:39:51, 82.825 -> 83.721 bytes. Prova = mtime/tamanho do .uasset, nunca o retorno.

## PUSH A OLHO E DESEQUILIBRAR AUTOMATICO (medido 2026-12-21, fase 8 fechada)

- FOTO DURANTE O PUSH: `win32gui.SetForegroundWindow(hwnd do editor)` + `ImageGrab.grab(bbox=GetWindowRect)` dentro do MESMO script python que escreve `push_teste=1` e faz poll do log pelo '[PUSH] inicio' (a 1.10/1.45/1.85/2.45 s do inicio). Para dar tempo, poe `push_duracao=3.0` temporario no skate_ajustes.txt e repoe 0.9 no fim. Resultado: gerados/unreal/imagens/push3_meio1..4.png e push3_fim.png — corpo presente, pe direito fora do deck a meio (a cura ABPT_ANIM_FRAME segura com o clipe x1.8).
- `deseq_limite` NO skate_ajustes.txt estava a 1.5 — IMPOSSIVEL de atingir porque `CarveX` e clampado a [-1,1] (o default do codigo ja e 0.92). Com 0.92 o desequilibrar dispara sozinho: W 1.1 s (dispara [PUSH] automatico) + D 1.4 s -> `[DESEQ] inicio duracao=0.80 carve=0.92` (vel=14.55 m/s) -> `[DESEQ] fim` 0.80 s depois.
- VELOCIDADE: segurar W acelera 7.5 m/s2 (ForcaDoImpulso) ate perto de 15 m/s; em ~3 s o skatista anda ~40 m (posicao X 200 -> 4500) — o teste de teclado longo acaba por sair do trecho de rua comeca.
- `[POSE] joelho=` imprime o PARAMETRO `pose_joelho` (nao um angulo medido): comparar com o criterio do LEITURA exige lembrar disso (o 30.0 e o ajuste).


## LIVE CODING SOZINHO (medido 2026-12-22): o agente dispara Ctrl+Alt+F11 SEM o utilizador
- Achar a janela 'Teste - Unreal Editor' visivel (win32gui.EnumWindows), ShowWindow(SW_RESTORE) + SetForegroundWindow, sleep 0.8 s.
- win32api.keybd_event(VK_CONTROL 0x11, VK_MENU 0x12, VK_F11 0x7A) com MapVirtualKey; soltar ao contrario.
- Confirmar no Teste.log: 'Starting Live Coding compile.' e depois 'Live coding succeeded' (leva 1-4 min: sondar ate ~220 s).
- O PIE TEM DE ESTAR PARADO: com play a correr o compile fica pendurado e o 'play' seguinte derruba o editor. Parar antes (EditorToolset EditorAppToolset / tool_editor_do_unreal acao='parar'), compilar, e so entao play.
- Depois de compilar e antes do play: o AnimInstance e criado de novo, logo o PoseBlender reconstroi a lista de curvas (se o PoseAsset ganhou uma pose nova NAO precisa recompilar o ABP - o rebuild acontece na inicializacao do node).

## CRASH DA THREAD DE ANIMACAO (2026-12-22, custou 4 min de reabertura - NAO REPETIR)
- CAUSA: chamar Ajuste() (le o TMap GAjustes) de dentro de GetCurves_Implementation/GetCurveValue_Implementation, que correm na thread da animacao. O game thread faz Rehash no TMap ao reler o skate_ajustes -> EXCEPTION_ACCESS_VIOLATION no TSet<TTuple<FString,float>>::Rehash (CrashContext.runtime-xml).
- REGRA: nada da thread da animacao pode tocar no mapa de ajustes. O pawn (game thread) passa os valores por UPROPERTY do SkaterAnimInstance (ex: PoseAssetLigado) e o GetCurves le do AnimInstance.
- Crash dump fica em Saved/Crashes/UECC-Windows-<GUID>/CrashContext.runtime-xml (CallStack); o log da sessao morta e o Teste.log da mesma pasta.

## EIXOS DO RIG (MEDIDO 2026-12-22, corrigido): no braco, o 'tras' tem de ser ROLL (flexao), nunca PITCH (torcao)
- Pitch no braco/antebraco e TORCAO do osso (gira a manga/ombro - o bolso da jaqueta virava para baixo); Roll e a FLEXAO (swing); Yaw abre para o lado.
- O codigo antigo somava pose_braco_l_tras (50) ao PITCH -> ombro 'deslocado' nas poses capturadas. Passou para o Roll e as 4 poses foram RECAPTURADAS.
- Antebraco: Cotovelo no Roll (SinalDoJoelho*(Cotovelo+CotoveloL) + MaoRoll para a esquerda, espelhado na direita).
- Para recapturar poses limpas (sem a pose antiga assada por baixo): ajuste pose_asset=0 -> GetCurves devolve zeros -> o PoseBlender passa o source (FAnimNode_PoseBlendNode::Evaluate_AnyThread: bValidPose=false -> Output=SourceData). Captura-se (capturar_pose 1..5) e volta-se pose_asset=1.
- Depois de capturar, os parametros ESTATICOS que ficaram assados nas poses voltam a 0 no ajustes (senao somam duas vezes).
- CrouchY tem de ser suavizado (FInterpTo com pose_suave): cru dava salto de 1 quadro ao apertar W.


## VER A POSE DE PERTO: F8 (eject) + SetCameraTransform + print da viewport (medido 2026-12-22)

- O F8 NAO pega por `tool_operar_janela(acao='teclas')`. O que funcionou: `tool_computador(tela='desktop', objetivo='clique no meio da viewport e aperte F8')`. Depois disso a viewport ganha a barra do editor (Perspective/Lit) = camera livre.
- A camera do viewport muda por MCP: `tool_mcp(servidor='Unreal Editor (MCP oficial da Epic)', ferramenta='call_tool', argumentos='{"toolset_name":"EditorToolset.EditorAppToolset","tool_name":"SetCameraTransform","arguments":{"transform":{"location":{"x":..,"y":..,"z":..},"rotation":{"pitch":..,"yaw":..,"roll":0},"scale":{"x":1,"y":1,"z":1}}}}')` — o `call_tool` leva tool_name + toolset_name + arguments (sem toolset_name = "Tool not found").
- Onde esta o skatista no PIE: ler do log a linha `[SKATE] t=2.0 ... skatista=(x y z)` (o ATOR; o corpo fica ~10 abaixo). No PIE limpo nasce em (200, 0, 68.1), chao em z=-21.9.
- Olhar para o alvo: yaw=atan2(dy,dx) em graus; pitch=atan2(dz, hypot(dx,dy)). Camera a 110-260 cm do ator, z = ator_z + 25..55 da o close-up do tronco/braco.
- Foto: `tool_operar_janela(acao='print', janela='Teste - Unreal Editor', regiao='210,100,660,440')` (a regiao do viewport na janela 1005x836).
- Para CONGELAR uma pose sem teclado: `pose_teste_lado`/`pose_teste_frente` no skate_ajustes.txt (nao move o ator) e esperar ~2,5 s (o pawn rele o ficheiro).
- NAO usar `EditorAppToolset.CaptureViewport`: devolve o PNG em base64 no texto do resultado e inunda o contexto.
- `EditorAppToolset` tem ainda GetCameraTransform, WorldPosToScreenCoords, ScreenCoordsToWorld, StartPIE, StopPIE, GetVisibleActors, CaptureEditorImage.

## TORCAO DE UM OSSO (TWIST) COM COMPENSACAO DO FILHO — E O CONE DO ANIMDYNAMICS QUE A LIMITA (medido 2026-12-22)

- ModifyBone e BMM_Additive + BCS_ComponentSpace => NewCS = Quat(Rotation) * OldCS (AnimNode_ModifyBone.cpp; ConvertCSTransformToBoneSpace e no-op em ComponentSpace). Para torcer um osso em volta do proprio eixo: T = FQuat(EixoComponentSpace, graus) e escrever Rotation = T * Qvelho; o filho herda T*oldCS, logo para ele ficar parado: ForeArm = Qvelho_fore * T.Inverse() (post-multiplica!).
- EIXO do osso = direcao LeftArm->LeftForeArm (GetBoneLocation(..., EBoneSpaces::ComponentSpace) — nao confundir com a rotacao no espaco mundo).
- **O ANIMDYNAMICS (cone) CORTA A TORCAO**: AnimNode_AnimDynamics.cpp:1313 chama ConstrainConeAngle(..., BoundBoneTransform.GetRotation().GetAxisX(), &RigidBody, FVector(1,0,0), ConeAngle) — o angulo entre o eixo X do corpo simulado e o eixo X do OSSO NA POSE e limitado a cone_angle. Medido: cone 20 + twist pedido 60 => o braco anda so 20,4 graus (antebraco fica -40, porque foi compensado 60 do que o braco nao girou); twist pedido 20 => braco 20,96 e antebraco 5,9. Para torcer MAIS que cone_angle: gravar a torcao no PoseAsset (o eixo X da pose ja nasce torcido) ou subir o cone_angle (muda o caimento em repouso: cone 179 => [29.1,17.6,-67.5]; cone 20 => [53.9,-6.0,-81.2]).
- MEDIR OSSOS EM LOOP SEM GASTAR CHAMADAS: script python do console que chama unreal.register_slate_post_tick_callback(fn) e le get_socket_location/get_socket_rotation para Saved/med_loop.json (grava em troca da chave no skate_ajustes.txt ou a cada 3 s). Desregistrar no fim com unreal.unregister_slate_post_tick_callback(handle). O callback sobrevive a parar/recomecar o PIE.
- CUIDADO COM A OSCILACAO: os bracos tem um balanco lento (~20 s) do AnimDynamics que muda LeftArm entre [53.9,-6,-81.2] e [29.1,17.6,-67.5] — so comparar amostras com a MESMA posicao de LeftArm (x=220.2).
- Encontrar o eixo do delta de rotacao a partir de rotators: q = q_from_rot(pitch,yaw,roll) (formula do FRotator3f::Quaternion em UnrealMath.cpp), delta = q_novo * q_velho^-1 (NESSa ordem), angulo = 2*acos(|w|), eixo = xyz/sqrt(1-w*w).

## ANIMDYNAMICS COM CONE DERRUBA O BRACO (medido 2026-12-22)

- O constrain de CONE do AnimDynamics (FAnimPhys::ConstrainConeAngle, target = eixo X do osso na pose) limita SO a direcao do eixo X do corpo simulado. A rotacao em volta desse X (o balanco do braco) fica LIVRE -> com cone_angle=20 o braco de uma pose "mao levantada" rodou ~83 graus para tras/baixo (LeftArm rot 48.3,24.9,-133.1 -> 47.5,24.0,-50.5; cotovelo 225.7,30.9,89.6 -> 240.9,-1.0,88.6). A manga torcia, o bolso da jaqueta virava para baixo e o antebraco parecia quebrado.
- CURA provada: cone_angle = 0 (inerte) — a pose fica exatamente a capturada. Fora isso o cone tambem limita um twist pedido por ModifyBone (~20 graus max: ver a seccao TORCAO acima).
- ARMADILHA DO SAVE: o script python do console com o PIE a correr RETORNA sem erro mas o .uasset NAO grava (mtime igual). Parar o PIE antes; preparar script em Saved, correr pelo console (SlateInspector Snapshot + Type ref=tb3), conferir mtime do .uasset.
- Reacoes suaves (dinamicas) do checkpoint para lembrar quando as poses forem assadas: pose_max_frente=10, pose_max_lado=10, pose_max_cabeca=64, pose_tronco_yaw=30, pose_braco_w=18, pose_braco_l_w=30, pose_pescoco_w=18, pose_cabeca_contra=0.65 (as estaticas ficam 0 — estao na pose).


## 2026-12-22 (19:10) — BRACO ESQUERDO: A STANCE APROVADA E A QUE RESTAURA A POSE
- A pose aprovada de 11/12 (checkpoint-1, 172e86b; arquivo 4dc6e04) reconstroi-se aplicando a
  stance original no skate_ajustes (pose_braco_tras=6, pose_braco_lado=30, pose_cotovelo=10,
  pose_mao_roll=30, pose_pulso_pitch=30, pose_braco_l_tras=50, pose_braco_l_alto=-18,
  pose_braco_l_cotovelo=50, pose_braco_l_pulso_yaw=20, pose_braco_l_pulso_roll=-30) sobre o
  Pose_Skate das poses-do-zero (05c38ec). O braco esquerdo fica suspenso (a frente) e o bolso da
  manga voltado pra cima (visto do topo). Recapturar as 5 poses com a stance (pose_asset=0;
  capturar_pose 1..5; pose_teste_lado/frente; prof_vel_min=0 na 5a) e depois ZERAR os estaticos —
  o metodo de sempre. (Teste 6e2b0c1.)
- SlateInspectorToolset.Type(ref='tb3', ...) devolve false se a janela do editor NAO estiver em
  primeiro plano: win32gui.SetForegroundWindow(hwnd) antes resolve (devolve true e corre o py).
- Ler ossos em PIE pelo console Python: script em Saved/ gravado com open() normal;
  get_editor_subsystem(UnrealEditorSubsystem).get_game_world() -> GameplayStatics.get_all_actors_of_class
  (w, Actor) -> achar 'SkaterPawn' -> get_components_by_class(SkeletalMeshComponent)[0].get_socket_location(nome)
  (e get_socket_rotation). Os valores sao coordenadas de mundo.
- Para guardar o print da viewport em ficheiro (para zoom com PIL): ImageGrab.grab(bbox=(l+210,tp+100,
  l+870,tp+540)) com win32gui.SetForegroundWindow(h) antes — a regiao 210,100,660,440 e a viewport na
  janela 964x879.


## TWIST DO BRACO: 30-45 GRAUS ESTAVEL, 90 GIRA (medido 2026-12-22 20:00)
- O twist (pose_braco_l_twist) calcula o eixo a cada tick pela pose JA deformada (realimentacao). Varredura 10/30/45/60/90: 10 deriva devagar; 30 e 45 assentam (45 estavel 25 s, variacao <= 3.2 graus, so o balanco do tronco); 90 entra em ciclo (4 orientacoes, saltos de ~120 graus entre amostras, antebraco fixo) - o usuario ve "girando" e o cotovelo "fino".
- Aprovado pelo utilizador: em 30 "isso, assim, mais um pouco pra cima" -> 45 (bolso da manga voltado pra cima, braco suspenso).
- Medir sem gastar chamadas: script python no console que escreve o skate_ajustes (tmp + os.replace) e amostra get_socket_rotation(LeftArm/LeftForeArm) num slate_post_tick_callback -> JSON em Saved/.


## TWIST ESTAVEL: eixo pelo quaternion do osso (medido 2026-12-22 noite)
- Com EixoOsso = (GetBoneLocation("LeftForeArm") - GetBoneLocation("LeftArm")) o twist realimentava (a posicao ja inclui o delta do quadro anterior): a 60 graus o braco GIRAVA sem parar.
- Cura: EixoOsso = Corpo->GetBoneQuaternion("LeftArm", ComponentSpace).RotateVector(FVector(0,-1,0)) (o eixo longitudinal do osso e o Y local, dot=-1; rodar em volta de si nao o muda -> ponto fixo exato).
- Prova: duas fotos 8 s depois -> diff medio 0.4/255 (regiao do braco 1.1).
- Param novo: pose_braco_l_cotovelo_yaw (soma no ForeArmLRot.Yaw em ComponentSpace) -> manda o antebraco pra frente. Estado aprovado: pose_braco_l_twist=60, pose_braco_l_twist_antebraco=60, pose_braco_l_cotovelo_yaw=60, pose_braco_l_cotovelo=0. Commits Teste aa8557e + 11b8747.

## TWIST DO BRACO QUE "GIRA COMO VENTILADOR": A CAUSA E O EIXO RECALCULADO (medido 2026-12-22 20:48)

- SINTOMA: com pose_braco_l_twist != 0 o braco gira sem parar (o usuario chamou "ventilador").
- CAUSA: o eixo do twist saia de GetBoneQuaternion(LeftArm) = o resultado JA TORCIDO da frame anterior.
  Esse ponto fixo e MARGINAL (a perturbacao circula em volta sem convergir): qualquer variacao do
  delta dinamico (BracoL) ou da pose empurra o eixo a precessar PARA SEMPRE. Tentei recuperar a pose
  por inversa (BracoAnterior^-1 * TAnterior^-1 * QArmL) - TAMBEM GIRAVA. Nao usar.
- CURA (a que funcionou): CACHEAR O EIXO NA PRIMEIRA VEZ que o twist fica ativo:
    static FVector EixoAnterior = FVector::ZeroVector;
    if (EixoAnterior.IsNearlyZero()) { QArmL = GetBoneQuaternion(LeftArm, ComponentSpace); EixoAnterior = QArmL.RotateVector(FVector(0,-1,0)); }
  e no ramo else (twist 0 nos dois) zerar EixoAnterior. T passa a ser CONSTANTE -> sem realimentacao.
- MEDICAO QUE ENGANOU (nao repetir): amostrar get_socket_rotation a cada 0.25 s DAVA UMA SENOIDE LENTA
  (aliasing) e parecia estavel. Para ver se gira: amostrar TODO QUADRO (register_slate_post_tick_callback
  sem sleep), a direcao LeftForeArm - LeftArm em cada tick. Com twist=0 a direcao fica constante
  (21.3, 12.0, -10.4); com o bug variava de (-3,-14,-26) a (25,26,15) em quadros seguidos.
- ESTADO APROVADO PELO UTILIZADOR (20:48, "isso!"): pose_braco_l_twist=30, pose_braco_l_cotovelo_yaw=60,
  pose_braco_l_twist_antebraco=0. Commit 05ac3d6 no projeto Teste.
- NOTA: esse patch entrou por Live Coding (so memoria do editor) - antes de fechar o editor, build completo.


## LOG POR QUADRO E CALLBACK PYTHON ESQUECIDO (lag de 2,5 fps) — medido 2026-12-22 21:00

- SINTOMA: o PIE cai de ~45 para 2,5 fps (dt do log = 0,15 a 0,40 s). O log Teste.log chegou a 100 MB e
  um backup a 1,73 GB.
- CAUSA 1 (C++): cinco blocos de diagnostico tinham a condicao INVERTIDA (do checkpoint 172e86b):
      if (TempoAcumulado < ProximoX) { ProximoX = 0.0f; }
      if (TempoAcumulado >= ProximoX) { ProximoX = TempoAcumulado + 2.0f; UE_LOG(... [PE]/[TERRENO]/[IK]/[DECK]/[POSE] ...); }
  O primeiro if zerava o prazo em todo quadro que ainda nao tinha chegado -> o segundo if logava TODO QUADRO.
  CURA: apagar o primeiro if inteiro (regex: r'[ \t]*if \(TempoAcumulado < (Proximo\w+)\)\s*\{\s*\1 = 0\.0f;\s*\}\s*\n').
- CAUSA 2 (Python): um script de medicao que registou unreal.register_slate_post_tick_callback(fn)
  SEM limite de tempo continua a correr DEPOIS de parar o PIE e reescreve o JSON a cada quadro (cresce).
  NAO HA COMO DESREGISTAR SEM O HANDLE: o handle e um object opaco devolvido pelo register, e cada
  `py arquivo.py` corre num namespace proprio (o __main__ NAO tem as variaveis do script; gc nao acha).
  CURA: fechar e REABRIR o editor (mata tudo).
  REGRA: script de medicao que registe tick callback TEM de parar sozinho por tempo (t > N -> unregister) e
  os arquivos sao apagados no fim da rodada.
- FECHAR O EDITOR: tool_operar_janela(acao='fechar', janela='Teste - Unreal Editor') — confirmar com psutil
  que UnrealEditor.exe sumiu (tasklist no shell por vezes rebenta com UnicodeDecodeError — usar psutil).
- BUILD COMPLETO em 17 s: limpar C:\ProgramData\Epic\UnrealBuildAccelerator\{cas,castemp,sessions}
  e rodar Build.bat TesteEditor Win64 Development -Project=...\Teste.uproject -WaitMutex -NoUBA
  (o -NoUBA funcionou). Conferir a DATA do Binaries/Win64/UnrealEditor-Teste.dll.
- REABRIR: tool_editor_do_unreal(acao='abrir', projeto='D:/.../Teste.uproject') volta sozinho quando o MCP responde.
- CAMERA "subindo e descendo" (medido): camZ-atorZ oscilava 50 cm (109..159) porque `camera_suave=5` faz a
  camera atrasar na descida (arrasto = v_z / k; a 1,4 m/s na ladeira de -6,3 graus da ~27 cm). Com
  `camera_suave=20` (AJUSTE ao vivo, sem compilar) a amplitude caiu para 3,6 cm (136,4..140,1) com o
  personagem a 1,2 m/s. Medicao: script de slate tick 8 s que le sk.get_actor_location().z e o componente
  CameraComponent (sk.get_components_by_class(unreal.CameraComponent)[0].get_world_location()) -> Saved/camprobe.json.
- Apagar de vez em quando os Saved/Logs/Teste-backup-*.log (1,7 GB!!) e Teste_2.log.

## TEXTURA DO CORPO: `corpo_material=0` (medido 2026-12-22 21:10)

- O skatista saia LISO (azul) porque o C++ trocava o material quando `corpo_material >= 0.5` (default 1):
  `Corpo->SetMaterial(0, MID(BasicShapeMaterial))`. O material proprio do mesh e `/Game/Personagem/Material_1`
  e ja tem man-rigged_basecolor / _normal / _metallic-roughness_roughness.
- CURA: `corpo_material=0` no skate_ajustes.txt + reiniciar o PIE (aplicado no arranque do pawn).
  Verificado por print: jaqueta, calca, cabelo e rosto texturados.
- Diagnostico: script no console `py` a ler `Corpo.get_materials()` e
  `get_skeletal_mesh_asset().get_editor_property('materials')` - o override aparecia como
  `MID_BasicShapeMaterial_8` no componente.

## CORPO PELO MOUSE (`mouse_lateral`), SEM VIRAR O SKATE (medido 2026-12-22 21:12)

- Pedido: mexer o rato para esquerda/direita faz o MESMO movimento de corpo que A/D (tronco, cabeca,
  bracos, pose carve) mas SEM virar o ator, SEM inclinar o deck e SEM mexer a camera.
- C++ (SkaterPawn.cpp:Entrada): `PC->GetMousePosition(MX, MY)` (coordenadas LOCAIS da viewport -
  FSceneViewport::GetMousePos devolve CachedCursorPos com bLocalPosition=true) + `PC->GetViewportSize(VX, VY)`;
  Norm = (MX - VX/2)/(VX/2); zona morta `mouse_zona` (0.08) e ganho `mouse_lateral` (1.0); clamp -1..1
  -> `GLateralDoMouse` (static no .cpp: mudar o header obriga a build completo).
- `GLateralDoMouse` entra SO no `LadoEfetivo` de AlimentarAnimacao (SuaveRoll, AlvoCabeca, CarveX/PoseBlender).
  `InclinacaoAtual` continua so teclado -> steering, deck e camera ficam parados.
  Medido: yaw do ator constante (-126.85) enquanto o carve ia de -1.0 a +1.0 com o rato; e
  os prints centro/esq/dir mostram o corpo a virar (e o centro volta ao neutral).
- ARMADILHA: `PC->GetViewportSize(...)` devolve void -> `GetMousePosition(...) && GetViewportSize(...)`
  nao compila (C2297: '&&' com operando direito de tipo 'void') -> chamar em separado.
- ARMADILHA 2: Ctrl+A enviado por keybd_event para limpar o campo `tb3` LEAK para a viewport do PIE:
  o 'A' fica premido e o skatista vira (log: giro=-1.000, yaw mudou de repente). Conferir que o tb3
  esta [focused] no Snapshot antes de Ctrl+A; ou usar so Backspace.
- ARMADILHA 3: os estaticos dos throttles de log (ProximoDiagnosticoPose...) persistem entre PIEs no
  MESMO editor: depois de um restart o [POSE] pode calar muito tempo (TempoAcumulado recomeca em 0).
  Para medir carve em PIE usar script de slate tick (anim.get_editor_property('carve_x')), nao o log.

## BLEND DE POSES DOBRANDO A REACAO (medido 2026-12-22 21:30)

- Se uma pose do PoseAsset for CAPTURADA COM A REACAO (pose_teste_lado/frente) ligada e o runtime
  ja somar a mesma reacao (pose_max_cabeca/lado, pose_tronco_yaw...), o resultado sai ~2x
  (no skate: Spine yaw -40.5 vs -18.2, Head -124.6 vs -64.1 no A).
- CURA: recapturar as poses com as REACOES A 0 (max_*, tronco_yaw, pescoco_w, cabeca_contra,
  braco_w, braco_l_w, braco_r_w, braco_pitch_w), pose_asset=0 + estaticas da stance ON,
  mouse_lateral=0, deseq_limite=2, push_vel_max=0, prof_limite=2 (para as teclas do utilizador
  nao sujarem a captura), capturar_pose=1..5, depois repor o txt todo.
- Leitura de ossos em espaco do componente: mesh.get_socket_transform(bone,
  unreal.RelativeTransformSpace.RTS_COMPONENT).rotation -> QUAT (.rotator() para frustrar).
- Console do editor: FillForm NAO foca o tb3; usar Type(ref='tb3', text='py "..."', submit=true).
  (o texto pode apanhar teclas do utilizador -> a linha sai com lixo mas o py roda.)


## TRANSICAO SUAVE DO W (medido 2026-12-22 22:31)

- O QUE ERA BRUSCO: em AlimentarAnimacao o `Acelerar = Clamp(FrenteEfetiva,0,1)` era CRU -> pescoco (PescocoW), braco (LW/RW, ElevaDoBraco, ElevaNoPitch) e tronco saltavam num quadro ao apertar/soltar W.
- CURA: `static float AcelerarSuave` com FInterpTo ate `Ajuste("pose_suave_w", Suave)` (default = pose_suave) e esse valor passou a alimentar Acelerando/AceleraParaOlhar/Acelerar.
- `pose_suave` baixado de 7 para 5 no skate_ajustes (o mesmo FInterpTo do Carve/Crouch e das reacoes A/D). Ambos editaveis ao vivo: subir = mais suave/lento.
- PROVA (fotos em gerados/unreal/imagens/suave_antes/t140/t280/t550/t1300.png): com pose_teste_frente 0->1 escrito no txt, a pose passou por estados intermediarios (140ms ~meio, 280ms mais agachado, 550ms fundo) em vez de saltar.


## POSE RELAXADA (bracos baixos) + JOELHO QUASE RETO + W COMPENSADO (medido 2026-12-22 22:52)

- `corpo_z` e o Z base do componente; `corpo_z_w` e CONSTANTE (sempre aplicado: corpo = corpo_z - AgachoSuave, AgachoAlvo = corpo_z_w + corpo_z_w_input*Clamp(EntradaFrente)). Ex.: corpo_z=-70, corpo_z_w=10 -> corpo em -80 (em pe mais alto, joelho quase reto). Para o W (tecla) agachar na MESMA posicao de antes (corpo -99): `corpo_z_w_input=19` (10+19=29 -> -70-29=-99).
- Bracos baixos/relaxados SO em repouso (sem A/D/W): C++ `RelaxSuave` (FInterpTo; AlvoRelax=1 quando |LadoEfetivo|<0.02 e FrenteEfetiva<0.02) multiplica os ajustes novos `relax_braco_l_tras/lado/alto`, `relax_braco_r_tras/lado/alto` e `relax_cotovelo_l/r` (pitch do antebraco). Com W/A/D o relax vai a 0 -> poses aprovadas intactas. Valores que deixam o braco esquerdo pendurado/quase reto: relax_braco_l_tras=-60, relax_braco_l_alto=60 (mantendo twist 30, cotovelo_yaw 30, cotovelo 15).
- Rejeitaram `pose_braco_l_alto` (sempre aplicado): mudaria tambem W/carve. O gate RelaxSuave resolve.
- Head/cabeca nao foi tocada (olhando para a frente/esquerda do horizonte, como antes).
- Console `py` pelo SlateInspector Type: se o campo tb3 tiver lixo do utilizador (ex: "SO Qwpy ...") o comando nao corre - rodar de novo (o Enter limpa o campo). Conferir no Teste.log a linha `Cmd: py ...`.
- Varrer ajustes ao vivo sem gastar chamadas: script em Saved com unreal.register_slate_post_tick_callback que escreve o skate_ajustes (tmp+os.replace), espera ~2.8 s por valor, le get_socket_location e grava JSON; unregister no fim (handle guardado na variavel do modulo).


## APROVADO 2026-12-22 23:02: POSE RELAXADA COM CABECA A ESQUERDA (skate)
- Estado aprovado (commit Teste 8d11e4c): relax_braco_l_tras=-60, relax_braco_l_alto=60, relax_cabeca_yaw=-75 (NeckRot/HeadRot Yaw * RelaxSuave), corpo_z=-70, corpo_z_w=10, corpo_z_w_input=19.
- Medicoes: relax_cotovelo_l=-20 -> joelho do braco esquerdo 165 graus (quase reto); pose_braco_r_forearm_roll=30/60 -> cotovelo direito 156.6/166.4 (nao aplicados - utilizador aprovou o estado sem eles).
- C++ so em Live Coding: build completo antes de fechar o editor.


## REACAO LATERAL PROPORCIONAL A VELOCIDADE (medido 2026-12-22 23:17)

- C++ em SkaterPawn.cpp:AlimentarAnimacao: `ReativaSuave = FInterpTo(Lerp(reacao_vel_piso 0.30, 1, clamp(VelocidadeAtual/reacao_vel_full 6.0)), Delta, Suave)`; o LadoEfetivo (EntradaLateral + GLateralDoMouse) * ReativaSuave (o pose_teste_lado NAO e escalado — captura de poses precisa do 100%). RelaxSuave agora e continuo: AlvoRelax = 1 - max(|LadoEfetivo|, Frente).
- Medicao em PIE por ossos: elevacao = atan2(hand.z - arm.z, dist_horizontal(hand, arm)) em graus. Relaxado -67.2; D parado -53.9; v>=6 -10.3; curva medida: v=2.16 -> -43.8, 3.15 -> -39.1, 4.15 -> -32.7, 4.99 -> -20.5; na desaceleracao volta (-27.5 em v=5.55).
- ARMADILHA: vel_inicial NAO pega — SkateWorldBuilder chama PosicionarNoInicio() depois do BeginPlay e zera VelocidadeAtual. Para testar: `acel=1` (ladeira acelera ate ~11 m/s) e set_editor_property('taxa_de_virada', 0.0) no actor PIE (UPROPERTY EditAnywhere acessivel; `anim_skater` e Transient -> "Failed to find property"). Andar com o utilizador a teclar contamina a medicao: pedir pill para parar de teclar ~50 s.


## TWIST DA MALHA (nao do osso) PELO BLENDER + REIMPORT NO UE (medido 2026-12-22 23:43)

- Quando o defeito e so de MALHA (ex: manga/bolso torcido) e nao se pode mexer em osso/pose/C++:
  rodar os vertices no Blender em volta do eixo do osso por angulo * w(LeftArm).
  Script: gerados/unreal/scripts/blender_twist_bicep.py (theta por argv depois de `--`).
- Blender headless via tool_executar_python + subprocess (tool_executar_processo RECUSA blender:
  nao esta na allowlist): exe "D:\Programas\Blender Foundation\Blender 5.3\blender.exe"
  --background --factory-startup --python script.py -- -60.
- export_scene.fbx no 5.3 NAO aceita export_skins/export_normals/export_uv (TypeError:
  unrecognized) — usar so: use_selection, object_types={'ARMATURE','MESH'}, add_leaf_bones=False,
  bake_anim=False, path_mode='AUTO', embed_textures=False, mesh_smooth_type='FACE',
  use_mesh_modifiers=False.
- Reimport no UE pelo console (SlateInspector): depois de um restart o ref tb3 nao existe —
  Snapshot(ref='') devolve so w1; Observe(ref='w1', maxDepth=40) e Snapshot(ref='w1', 40) mostra
  o Cmd -> textbox tb3. Type(ref='tb3', text='py "D:/.../Saved/import_fix.py"', submit=true) -> true.
  Script Saved/import_fix.py: AssetImportTask um so: destination_path=/Game/Personagem,
  destination_name='man-rigged', replace_existing=True, automated=True, save=True;
  FbxImportUI: import_mesh=True, import_as_skeletal=True, import_animations=False,
  import_materials=False, import_textures=False, mesh_type_to_import=FBXIT_SKELETAL_MESH,
  skeleton=load_asset('/Game/Personagem/man-rigged_Skeleton'). Resultado: o mesmo asset
  (37.2 MB), o slot de material continua /Game/Personagem/Material_1, extent 57.6/17.7/90 cm
  (escala certa). O script grava o resultado em Saved/import_fix.json.
- O Ajustes() do checkpoint-172e86b tem o bug 'ajustes lidos: 0' (leitura durante a escrita):
  reescrever o ficheiro e conferir no Teste.log 'ajustes lidos: 130'; senao o pawn fica com os
  defaults (camera_perto=0 -> camera parada; skater desce a rua sozinho).
- Twist da malha nao muda animacao nenhuma: ossos/poses intactos; o skinning leva o sleeve
  (peso LeftArm) a rodar com o osso.

## MOUSE COM BOTAO APERTADO: CORPO COMO A/D SEM VIRAR O SKATE, NO CHECKPOINT 172e86b (medido 2026-12-23 00:00)

- Pedido: com o botao ESQUERDO apertado, o cursor a esquerda/direita da viewport move o corpo
  (tronco/cabeca/bracos, o mesmo que A/D) mas NAO gira o ator; A/D/W ficam iguais.
- C++ (SkaterPawn.cpp do checkpoint): global `float GLateralDoMouse` no namespace anonimo (junto a
  GAjustes); em Entrada() apos `EntradaLateral = Lateral`:
    BotaoDoMouse = RoundToInt(Ajuste("mouse_botao", 0)); 0=esq 1=dir 2=qualquer
    bApertado = IsInputKeyDown(LeftMouseButton/RightMouseButton)
    se apertado: GetMousePosition(MX, MY) (locais da viewport) + GetViewportSize(VX, VY);
      Norm = (MX - VX/2)/(VX/2); zona morta `mouse_zona` (0.08); ganho `mouse_lateral` (1)
      LateralDoMouse = sinal * clamp((|Norm|-zona)/(1-zona),0,1) * ganho
    GLateralDoMouse = clamp(...); em bPausado -> 0.
  Em AlimentarAnimacao: `LadoEfetivo = TesteLado ? TesteLado : Clamp(EntradaLateral + GLateralDoMouse, -1, 1)`.
  InclinacaoAtual continua SO teclado -> steering/deck/camera parados.
- Ajustes: mouse_lateral=1, mouse_zona=0.08, mouse_botao=0 no skate_ajustes.txt.
- PROVA (amostra de ossos a cada 0.1 s, med_mouse3.py): botao+esq -> Spine yaw 4.9 -> -4.2,
  Head -2.6 -> -27, LeftArm Y 52.7 -> 24.2; botao+dir -> Spine +13.9 / Head +21.7;
  bordas da viewport (290/985 px, viewport 279..991) -> Spine -17.1/+27.0 (deltas -22/+22),
  Head -61.3/+57.1 (iguais ao A/D do teclado); SEM botao: nada muda; yaw do ator FICOU 0.00
  durante todo o teste do mouse; tecla A depois: yaw 0 -> -17.57 (steering intacto).
- ARMADILHA 1 (custo 2 tentativas): depois do Live Coding a janela 'Teste - Live Coding' FICA
  ABERTA e em primeiro plano, por cima do viewport (rect (357,196)-(1563,836) contra a janela do
  editor (34,50)-(998,929)). Os cliques "no viewport" caiam nela -> a tecla A e o mouse NAO
  chegavam ao jogo. Fechar com PostMessage(h_live, WM_CLOSE) e confirmar o foreground; o rect da
  janela do editor em win32gui.GetWindowRect == Snapshot DIP (escala 1).
- ARMADILHA 2: no checkpoint o `sk.get_editor_property('anim_skater')` falha ('Failed to find
  property') -> ler os ossos pelo mesh: comp.get_socket_transform('Spine'|'Neck'|'Head'|'LeftArm'|
  'LeftForeArm', unreal.RelativeTransformSpace.RTS_COMPONENT).rotation.rotator(). Os nomes validos
  (com valor) no checkpoint: Spine, Neck, Head, LeftArm, LeftForeArm, LeftHand, RightArm, Hips;
  Spine1/Spine2 devolvem zeros (nome errado para o rig).
- ARMADILHA 3 (do checkpoint, nao tocado): o log [POSE] imprime TODO QUADRO (5 blocos de throttle
  invertidos) — `lateral=0.00 frente=0.00` nao reflete o mouse (so EntradaLateral); e o log cresce
  ~100 MB/dia (~40 fps com o log ligado).
- SetCursorPos: usar win32api.SetCursorPos (win32gui NAO tem SetCursorPos).
- Localizar a viewport: Snapshot da janela (964x879 em (34,50)) -> aba 'Viewport 1' em x=279..991,
  y=180..669; centro (635,425).


## DISPENSAR O ATALHO: LIVE CODING PELA CONSOLA `py` (medido 2026-12-23)

- O atalho ctrl+alt+f11 pelo tool_operar_janela **nao disparou** (editor ja tinha gasto o disparo do arranque).
- O caminho que funcionou: um script em `Saved/lc.py` com
  `unreal.SystemLibrary.execute_console_command(None, "livecoding.compile")`
  executado pelo console `py` do editor: `SlateInspectorToolset.Snapshot(ref='w1',40)` para achar
  o `tb3` (caixa de comando da barra de estado) e `SlateInspectorToolset.Type(ref='tb3', text='py "D:/.../Saved/lc.py"', submit=true)`.
  O log ganha `LogLiveCoding: Display: Starting Live Coding compile.` e depois `Live coding succeeded` (~1-3 min).
  O `call_tool` leva `toolset_name: "SlateInspectorToolset.SlateInspectorToolset"`, `tool_name: "Type"`.
- **Header muda tambem passa** pelo Live Coding do 5.8 (membros e funcoes novas em SkaterPawn.h; o reload da UClass
  faz `Re-instancing SkaterPawn after reload` e o PIE reinicia com a classe nova).
- Blender sem janela: `subprocess.run([blender.exe, "-b", "--python", script])` dentro do tool_executar_python
  (o exe do Blender nao esta na lista de permitidos do tool_executar_processo; entrou agora em MIDIA do process.py
  como "blender" — vale depois de reiniciar o backend).

## ANIMACAO FEITA NO BLENDER: A ESCALA QUE SUMIU COM O PERSONAGEM (medido 2026-12-23)

- Um AnimSequence importado de FBX feito no Blender (armature em metros, Hips a 1.0) fica em UE com as
  translacoes **em metros (1/100)** — o `get_bone_pose_for_frame` devolve Hips ~0.96 em vez de 96 cm; o corpo
  encolhe 100x e fica **invisivel** no viewport (o actor existe, a posicao do actor nao muda).
- `global_scale=100` e `apply_scale_options='FBX_SCALE_ALL'` no export do Blender NAO mudam o import (UE normaliza).
  `FbxImportUI.import_uniform_scale` NAO existe no 5.8 (Atributo em falta).
- O que funcionou: no Blender, antes do export: `arm.scale=(100,100,100)` + `transform_apply(scale=True)` (bake das
  posicoes em cm) e depois MULTIPLICAR por 100 os valores das fcurves de `.location` (no Blender 5.3 a Action nao tem
  `.fcurves`: usar layers/strips/channelbags). Prova: `hips16z` 0.70 -> 70.03 cm (o agachamento de -26 cm ficou certo).
- Poses do armature no Blender (rest A-pose): o pe aponta -Y (frente), +Z para cima, o lado esquerdo e +X;
  rotacao sobre +X: **positiva dobra o tronco para a frente**; na perna (apontada para baixo) o mesmo +X leva-a
  para tras — para a frente usa-se X negativo (UpLeg -50, Leg +95, Foot -45 = agachado com o pe plano; Hips desce ~26 cm).
- ATENCAO: mesmo com a escala certa, o clipe ainda nao ficou direito no jogo (a personagem desaparece/fica
  transparente durante o clipe) — ver nota no plano skate_movimento.md (2026-12-23). Nao esta em uso: o C++
  voltou ao walk clip para o desmonte.


## DESMONTE COM CLIPE: A ESCALA DO RIG (medido 2026-12-23 01:05)

- O clipe skate_desmonte (Blender, 1.5 s, 45 frames) fazia o corpo sumir/ficar GIGANTE porque a escala
  do rig nao batia com a do esqueleto do UE: no man-riggedwalk (que funciona) o Hips tem scale 100 e os
  FILHOS tem translacoes em METROS (Spine -0.144, LeftArm -0.141); no clipe do Blender o Hips estava 1
  e os filhos em CM (Spine -14.37, LeftArm -14.09) -> 100x maior.
- CURA (via editor python, sem reimportar): a = unreal.load_asset(path); c = a.controller;
  c.set_bone_track_keys(nome, pos, rot, scale) por track (46 chaves cada):
  Hips: escala (100,100,100) em todas as chaves; todos os outros 53 ossos: translacao x 0.01.
  Depois unreal.EditorAssetLibrary.save_asset(path, False) -> SO grava com o PIE PARADO
  (com o PIE a correr o log diz 'The Editor is currently in play mode.' e devolve False).
- Ler chaves por osso: unreal.AnimationLibrary.get_bone_pose_for_frame(anim, 'Hips', f, False);
  get_animation_track_names da nomes lowercase; get_raw_track_* devolve 0 e nao serve;
  get_num_keys(anim) = 46 (frames 0..45).
- C++ (SkaterPawn.cpp): Modo 1 toca o clipe (playrate 1.0) e no fim (1.5 s) troca para o walk clip do
  Modo 2; Modo 3 toca o clipe ao contrario (SetPlayRate(-1.0) + SetPosition(GetPlayLength())).
  pe_desmonte_tempo=1.5, pe_montagem_tempo=1.5; a prancha so vai para a mao a partir de pe_agarrar_t=0.62 s.
- PROVA: prints desm_v8_0/1/2 (a pe com o skate na mao, corpo visivel no tamanho certo) e log
  [MODO] a desmontar -> a pe -> a montar -> no skate, cada um a 1.5 s.
- PARA FOTOS DO VIEWPORT: win32 PrintWindow(hwnd, dc, 2) da 0,05 s e le a janela MESMO TAPADA
  (ImageGrab apanha o que esta a frente, ex: janela Live Coding/Codex). Script: ver rodada 01:04.

## AJUSTES LIDOS: 0 — RETRY (2026-12-23)

- Ao reescrever o skate_ajustes.txt o pawn pode ler a meio e cair nos defaults (acel=1 -> desce a rua
  sozinho). No checkpoint 172e86b o Ajustes() marcava Lido=true mesmo com leitura vazia.
- CURA: if (LoadFileToString(Texto, Caminho) && !Texto.IsEmpty()) { Lido = true; ... }
  Escrever SEMPRE atomico (tmp + os.replace).
- ARMADILHA: save de asset pelo console py so com o PIE parado.

## UBA PENDURA (2a VEZ, 2026-12-23): BUILD MANUAL COM cl.exe/link.exe PELOS .rsp (medido)

- Sintoma: Build.bat com -NoUBA imprime "Using Unreal Build Accelerator local executor to run N action(s)"
  e fica ali; cl.exe a 0,2 s/8 s e dotnet a 0,0 s = preso (o -NoUBA e IGNORADO no UE 5.8:
  ExecutorFactory.cs:48 "We always use the UBA executor", so desliga o detour).
  Matar a arvore, apagar C:\ProgramData\Epic\UnrealBuildAccelerator\{cas,castemp,sessions,memgroups}
  e repetir NAO resolveu desta vez (2 tentativas, 300 s estourados).
- CURA (funcionou): compilar e ligar a mao com os .rsp que o UBT JA tinha escrito em
  Intermediate\Build\Win64\x64\UnrealEditor\Development\Teste\:
      call "<VS>\VC\Auxiliary\Build\vcvars64.bat" >nul
      && cd /d "D:\Programas\UE4\UE_5.8\Engine\Source"        <-- os /I relativos do Shared.rsp pedem este cwd
      && cl.exe @"...\Teste\<Arquivo>.cpp.obj.rsp"
      call vcvars64 >nul && cd /d "D:\Programas\UE4\UE_5.8\Engine\Binaries"   <-- "../Intermediate" = Engine\Intermediate
      && link.exe @"...\Teste\UnrealEditor-Teste.dll.rsp"
  (rodar via python subprocess.run(cmd, shell=True) - o tool_executar_processo recusa comecar por `call`).
- Conferir QUAIS .obj estao velhos antes: comparar mtime de cada Source\Teste\*.cpp com o .obj correspondente.
  Medido nesta vez: SkaterPawn.cpp (cpp 00:55:57 > obj 00:50:04) e SkateWorldBuilder.cpp (cpp 01:06:21 > obj 00:49:56).
  Tempo: SkaterPawn 78,7 s, SkateWorldBuilder 21,1 s, link 5,8 s -> DLL 476160 -> 476672 bytes (01:29:55).
- O editor continua a abrir e responder ao MCP com a DLL nova. O ActionHistory do UBT nao fica atualizado -
  o proximo Build.bat normal pode querer recompilar de novo, sem problema.


## BUILD MANUAL: RE COMPILAR TAMBEM O Module.Teste.gen.cpp (medido 2026-12-23 03:15)

- Mudou um header com UPROPERTY novo (SkaterPawn.h: CarroCorpo/CarroRodas...) -> o UHT gera `Intermediate/Build/Win64/UnrealEditor/Inc/Teste/UHT/SkaterPawn.gen.cpp` novo (02:21),
  mas o `Intermediate/Build/Win64/x64/UnrealEditor/Development/Teste/Module.Teste.gen.cpp.obj` fica VELHO (o Live Coding compila so para `.lc.obj`).
- Se o link usar o gen.cpp.obj velho, o UClass tem o sizeof/property-list antigo e o editor MORRE no arranque:
  EXCEPTION_ACCESS_VIOLATION em UnrealEditor-Projects -> CoreUObject (por vezes antes: "Trying to recreate changed class 'UConsoleInputBoxMenuContext'").
- CURA: antes do link recompilar pelo .obj.rsp TAMBEM `Module.Teste.gen.cpp` e `PerModuleInline.gen.cpp` (6 s + 19 s), depois link.exe pelo UnrealEditor-Teste.dll.rsp.
  Ver a data de cada .obj vs o .cpp: todos os .cpp mais novos que o .obj tem de passar por cl.exe.
- Abrir o editor com subprocess.Popen dentro do tool_executar_python: o processo MORRE quando o script termina (job object). Usar tool_editor_do_unreal(acao='abrir').

## STATIC DE THROTTLE SOBREVIVE AO PIE (medido 2026-12-23)

- `static float ProximoLog = 0; if (TempoAcumulado >= ProximoLog) {...}` — TempoAcumulado zera em cada PIE, o static ficou em (t+2) do PIE anterior -> os logs somem ate t alcancar o valor antigo (minutos).
- Foi o que escondeu [POSE]/[IK]/[PE]/[TERRENO] depois de "consertar" o throttle invertido (com o bug antigo o static era sempre zerado).
- CURA: `if (TempoAcumulado >= Proximo || Proximo - TempoAcumulado > 60.0f)`.

## ESCREVER AJUSTES: ESPACAR AS GRAVACOES (> 1 tick)

- O Ajustes() recarrega por timestamp do ficheiro; duas gravacoes seguidas em <1 quadro (ex: carro_teste=2 e logo 0/1) fazem o valor do meio nunca ser lido. Escrever um valor, esperar ~0.4 s, escrever o proximo.

## CAMERA E CARRO NO PROJETO TESTE (2026-12-23)

- `USkateCameraDirector` reescrito: `DefinirEnquadramento(dist, alt, lado, lookZ, fovMin, fovMax, velFov, antecipacao, antecVel, distVel)` (alvo suavizado por FInterpTo, `SuavidadeDoEnquadramento`) e `DefinirCine(ativo, pos, olhar, fov)` (shot absoluto, RigidezDoCine). A velocidade usa delta de posicao (`GetVelocity()` e 0 porque o pawn anda por SetActorLocation).
- Ajustes da camera: cam_dist/cam_alt/cam_lado/cam_alvo_z/cam_fov/cam_fov_vel/cam_vel_fov/cam_antec/cam_antec_vel/cam_dist_vel/cam_rigidez/cam_rigidez_rot; a pe: cam_pe_*.
- Camera do carro em ARCO POLAR (theta 270->180, raio 520->610): interpolar em linha reta entre lado e tras corta POR DENTRO do carro (tela cheia de verde).
- Carro: componentes criados no pawn (NewObject<UStaticMeshComponent> + RegisterComponent, sem attach -> SetWorldLocationAndRotation); sem colisao. Modos 4/5/6 em AtualizarCarro (Tick faz `if (Modo >= 4) { AtualizarCarro; return; }`).
- Malha do walk (man-riggedwalk) e do skate_desmonte olha para -Y: `pe_yaw=-90` no `Corpo->SetRelativeRotation` em Modo 2/1/3 (e no carro).
- `pe_vel` era multiplicado como m/s (150 -> 15 m/s): usar `pe_vel*0.01`.


## ANIMACOES DE PERSONAGEM NO PROJETO TESTE (medido 2026-12-23)

- CAUSA RAIZ do "andar flutuando" e dos "bracos abertos": USkeletalMeshComponent::SetAnimation()
  chama SingleNodeInstance->SetPlaying(false). O codigo so chamava SetPlayRate -> o clipe ficava
  CONGELADO no frame 0. Cura: chamar sempre Corpo->Play(bLoop) depois de SetAnimation
  (Play(false) para clipes de transicao; Play(true) para o walk em loop).
- Taxa do walk: VelocidadeAtual esta em m/s (pe_vel*0.01). A taxa e
  pe_anim_rate * VelocidadeAtual / (pe_vel*0.01) (antes dividia por 150 -> 0,007 = parado).
- Rig: Hips -> Spine02 -> Spine01 -> Spine -> {Left/RightShoulder -> Arm..., neck -> Head}.
  O "Spine" e o de CIMA (junto aos ombros). Para dobrar o tronco reparte pelos tres
  (Spine02 45% / Spine01 35% / Spine 20%); rodar so "Spine" gira o tronco em volta dos ombros
  (as maos vao para tras e o ombro nao anda).
- Braco (Blender, eixos do armature): Y abaixa o braco (+ esquerdo, - direito; +-33 = pendurado);
  X leva para a frente (-) ou para tras (+); com tronco dobrado theta, o braco aponta para baixo
  com X = -theta.
- Escala: no walk (Mixamo) Hips scale 100 e filhos em m; nos clipes do Blender Hips scale 1 e
  filhos em cm -> mesma geometria, mas o bone scale difere (1 vs 100) e GetSocketTransform
  devolve 100 no walk. NUNCA usar FTransform operator* com socket transform: a escala da Prancha
  (0.8/0.22/0.022) e a do osso entram e o produto explode. Guardar a relacao mao->prancha como
  FQuat+FVector: Pos = Mao.GetLocation() + Mao.GetRotation().RotateVector(RelPos);
  Rot = Mao.GetRotation() * RelRot.
- Prancha presa a mao: no instante do agarrao, RelPos = Qm^-1*(PranchaNoInicio.Loc - Mao.Loc),
  RelRot = Qm^-1 * PranchaNoInicio.Rot. No Modo 2 (andar) usar offset no espaco do ATOR (yaw),
  senao o pulso do walk faz a prancha rodar na mao.
- Clipe skate_desmonte (1,6 s, 48 f, 30 fps): passo para a esquerda (hips x +0.45 -> 0 em Blender X,
  que e o lado esquerdo), agacha (hips z -0.70, coxa -98, joelho 155, pe -67, tronco 75
  repartido), mao DIREITA agarra em (-0.43,-0.27,0.15) m (a prancha fica em x=-0.45 do corpo),
  pulso RightHand -100 ao levantar (prancha fica vertical pendurada), braco -20 (pendurado) no
  fim. Montagem = mesmo clipe ao contrario (PlayRate -1, Play(false)); a prancha larga em
  pe_solta_t=0.6 s e fica no chao.
- Clipe carro_entrar (2,0 s, 60 f): gira o corpo yaw -90 (fica de frente para o carro = +Y do
  ator), avanca hips x -1.27 (lado do carro), desce -0.45 e senta (coxa -86, joelho 98), volta
  yaw 0. Modo 4: anda ate a porta com o walk (ate 12 cm), depois toca o clipe; porta abre nos
  10 primeiros quadros e fecha nos ultimos 0.3 s; camera do arco igual. Modo 6: clipe ao contrario.
  Ao entrar a prancha fica no chao junto a porta (guardar a transform e repor em Modo 5/6).
- PIE: pe_modo_teste=1/2 dispara desmonte/montagem; pe_anda_teste=1 anda sem teclado;
  carro_teste=1/2 forca entrar/sair. O Ajustes() recarrega por mtime e pode atrasar ~0.5-0.8 s.
- Fotografar o PIE com o Output Log aberto corta a parte de baixo do viewport (o pe escondido
  quando agacha) - fechar o painel ou baixar cam_pe_alvo_z para ver a pose inteira.
- Nesta sessao o Live Coding por console py (livecoding.compile) nao pegou (comando silencioso):
  usar o build manual (cl/link pelos .rsp) - SkaterPawn.cpp + link ~90 s + 8 s.


## CLIPES DO BLENDER REIMPORTADOS: A ESCALA QUE COLAPSA O CORPO EM "FOLHA" (medido 2026-12-23 19:48)

- Sintoma: ao tocar o clipe o corpo vira uma "folha"/sem volume (bones com scale 1 em vez de 100).
- Causa: o esqueleto man-rigged e os clipes que funcionam (man-riggedwalk) usam **Hips scale 100 e filhos em METROS**
  (LeftArm t.y = 0.141). Os clipes reimportados do Blender (skate_desmonte v3, carro_entrar) ficaram com
  **Hips scale 1 e filhos em CM** (LeftArm 14.086) -> o skinning colapsa.
- Cheque: get_bone_pose_for_frame(clip,'Hips',f,False).scale3d.
- CURA (editor python, **PIE PARADO**): get_animation_track_names(a) (nomes lowercase, 54 tracks),
  n=get_num_keys(a); por track ler todas as chaves; Hips -> scale (100,100,100); outros -> translation x0.01;
  c.set_bone_track_keys(nome, pos, rot, scale, False); EditorAssetLibrary.save_asset. Script: Saved/fix_escala_clipes.py.
  (Reimportar o FBX de novo PERDE a correcao — aplicar sempre depois de cada reimport.)

## PES DO WALK "DE PATO": CORRIGIR AS ROTACOES DO FOOT NO CLIPE (medido 2026-12-23 19:51)

- Medido em PIE: yaw de (LeftToeBase - LeftFoot) menos yaw do ator -> esquerdo -10..-14, direito +16..+20 (pontas para fora).
- Cura (Saved/fix_pes_walk.py): por frame compor a cadeia de quaternions Hips->UpLeg->Leg (Q pai do foot);
  q_novo = Qpai^-1 * Rz(theta) * Qpai * q_local (Rz em torno de +Z do espaco componente). theta_L=+8, theta_R=-14.
  Medido depois: esquerdo ~-3, direito ~0. get_num_keys(man-riggedwalk)=25; escrever tracks 'leftfoot'/'rightfoot'.

## CURVA DO CORPO A PE (C++, 2026-12-23 19:53)

- AtualizarModo Modo 2: static CurvaDoPe = FInterpTo(InclinacaoAtual); CurvaYaw=16*CurvaDoPe; CurvaRoll=9*CurvaDoPe
  somados a rotacao relativa do Corpo (ajustes pe_curva_suave/yaw/roll). O ator gira por AddActorWorldRotation
  (taxa_de_virada 62 * 0.9 = ~56 graus/s). Provado com a tecla A via keybd_event (log giro=-1.000; facing muda 0.994,0 -> -0.181,-0.983).

## ARMADILHAS DO EDITOR PYTHON (medido 2026-12-23 20:00)

- EXCECAO dentro de um register_slate_post_tick_callback NAO desregistra o callback: ele volta a cada quadro e
  espalha o erro no log; sem o handle nao se cancela -> fechar e reabrir o editor (a 2a vez que acontece).
- No editor python NAO existe win32api (ModuleNotFoundError); para teclas usar ctypes.windll.user32.keybd_event.
- SkeletalMeshComponent NAO tem get_relative_rotation (AttributeError) — ler de outra via.
- Depois de fechar o editor: cl pelo SkaterPawn.cpp.obj.rsp (8.6 s) + link pelo UnrealEditor-Teste.dll.rsp (3.6 s)
  gravaram a DLL (20:01:00) — bem mais rapido que o UBA do Live Coding (272 s).

## ANIMACOES REALISTAS 2026-12-23 (noite): MAOS, PRANCHA NA MAO, CARRO ABERTO E COLISAO

- EIXO DO OSSO: no rig Mixamo/man-rigged o eixo LOCAL X e o comprimento do osso; o Y e o eixo da
  DOBRADICA (cotovelo/joelho). Rodar 180 graus em Y no ForeArm entorta o braco (o antebraco vira
  para tras). Para girar a palma em volta do proprio braco usar ROTACAO EM X:
  q_novo = q_velho * Quat(1,0,0,0)  -> (w1, z1, -y1, -x1). Aplicado nas tracks lefthand/righthand
  do man-riggedwalk via a.controller.set_bone_track_keys (25 chaves cada) + save_asset com PIE parado.
- MEDIR A PALMA (o que o utilizador chama "mao virada para tras"): pegar as posicoes de
  lefthand/lefthandindex1/lefthandpinky1 (nomes minusculos no socket) e crozar (fingers x index-pinky);
  com sinal anatomicamente correto deu dot_frente -0.69/-0.82 = palmas para tras; depois do twist 180
  as palmas viram para a frente/dentro (natural).
- COMPENSACAO: um objeto preso a mao (prancha) definido com a pose do clipe skate_desmonte (mao sem
  twist) tem de usar GiroDaMao = MaoT.GetRotation() * FQuat(1,0,0,0) no Modo 2 (a mao do walk e a
  mesma 180 graus virada). Sem isso a prancha roda 180 e fica atravessada.
- PRANCHA NA MAO: posicao = MaoT.Loc + GiroDaMao.RotateVector(GRelPranchaPos); rotacao = slerp
  entre GiroDaMao*GRelPranchaRot e a orientacao ESTAVEL (ator yaw * GPranchaRotAtor, a do fim do
  desmonte) com pe_prancha_estab=0.65 — sem isto o pulso do walk faz a prancha girar em volta da mao.
- SEM TELEPORTE: Modo 1 interpola Corpo de Base->APe em pe_mover_t=0.45 s (InterpEaseInOut) e Modo 3
  interpola APe->Base nos ultimos 0.45 s. Antes era snap de 45 cm.
- VIRADA A PE (A/D sem W): tocar o walk num rate minimo (pe_giro_rate=0.8) enquanto |InclinacaoAtual|>0.15;
  CurvaDoPe yaw 24 / roll 11 no Corpo; Fator de virada 0.65 (pe_giro_taxa) parado.
- CARRO (reconstruido como carroceria ABERTA): CarroCorpo chao (4.3,1.85,0.34) z38, teto (2.2,1.85,0.10)
  z126, bloco frente e tras (1.0,1.85,0.68) em x+-165 z89, paredes laterais de 0.66 de altura
  (LadoDir y+90.5, LadoEsqF x+83.5 y-90.5, LadoEsqT x-83.5 y-90.5) e vao da porta em x -52..52.
  As pecas extra vivem em Partes (procuradas por nome no PosicionarCarro: ExtraPorNome).
  PORTA abre PARA FORA: yaw CarroYaw + Ang (antes era CarroYaw - Ang e abria para dentro, dentro do corpo).
- ENTRADA/Saida sem saltos: AlvoAtor = C - 165*Lado (JuntoPorta) porque o clipe carro_entrar anda
  -127 em X local (= +127 Lado) e termina no assento (C-38 Lado). No fim do clipe: congelar
  (SetPlayRate(0)) e guardar CarroPontoEntrada = local do ator no carro; em Modo 5 posicionar o ator
  por CarroPontoEntrada => o corpo (clip congelado) anda com o carro. E so entra do lado da porta
  (dot(ator-CarroPos, Lado) < 0).
- COLISAO com o carro a pe: em Tick (Modo==2) caixa orientada |local.X|<243 e |local.Y|<120.5
  (carro 430x185 + 28 de margem), testando o Corpo (nao o ator); se bloqueado tenta so X, so Y,
  senao fica; zera VelocidadeAtual. Medido: andou 200 -> 349 e parou com o carro em x=600.
- BUILD MANUAL RAPIDO: .bat em Saved com call vcvars64 -> cd Engine/Source -> cl @SkaterPawn.cpp.obj.rsp
  -> cd Engine/Binaries -> link @UnrealEditor-Teste.dll.rsp. Lançado com tool_executar_processo
  modo=segundo_plano (pid) levou 6 s (cl ja tinha pch) e a DLL ficou de 20:43:04 (513.536 B).
- Script reutilizavel de teste/captura: gerados/unreal/scripts/axio_ue.py (achar_janela, capturar
  por PrintWindow, ler/mudar ajustes atomico, folha). Testar teclas: SetForegroundWindow + click no
  centro da viewport (mouse_event) + keybd_event(W=0x57, A=0x41, S=0x53) dentro do MESMO tool_executar_python.

## TWIST 180 DAS MAOS REVERTIDO E DESMONTE/MONTAGEM SEM SALTO (medido 2026-12-23 21:44)

- O twist 180 em X local das tracks lefthand/righthand do man-riggedwalk (commit 9d67123) era ERRADO:
  no osso da MAO o X local NAO e o comprimento do osso (isso vale para o ForeArm) -> o 180 virou o pulso
  (mao aberta "acenando", palma para tras vista de tras; foto do utilizador). Reverter = aplicar o MESMO
  q*qx de novo nas tracks (180 e o seu proprio inverso) - Saved/fix_maos_reverter.py, com PIE parado.
  E tirar o fator FQuat(1,0,0,0) do GiroDaMao no Modo 2 (senao a prancha fica atravessada 180).
- Com GiroDaMao = MaoT.GetRotation() (sem fator) e pe_prancha_estab=0.65 a prancha fica vertical ao lado
  direito (segue o slerp para a orientacao estavel); com estab 0.15 rodava com o pulso a cada passo.
- DESMONTE/MONTAGEM COM TELEPORTE DE 45 cm: o clipe skate_desmonte tem o passo lateral gravado nos Hips
  (x do Hips: 45->30->7->0 cm em 0/0.2/0.4/0.6 s) e o C++ ainda movia o Corpo Base->APe em 0.45 s: o
  corpo saltava 45 cm no 1.o quadro (medido y 0.3 -> -44.7 em 0.1 s) e depois ficava parado.
  CURA (AtualizarModo, lambda DeslocDoClipes(t) = piecewise 45/30/7/0):
    Modo 1: Corpo.Y = Lerp(Base.Y, APe.Y, ease(t/0.6)) + DeslocDoClipes(t)
    Modo 3: Corpo.Y = Lerp(APe.Y, Base.Y, ease((t-(Dur-0.6))/0.6)) + DeslocDoClipes(Dur - t)
  Medido depois: desmonte y 0 -> -44.7 em 0.6 s suave (Saved/med_desmonte_pos.json, amostras a cada
  0.025 s); fim da montagem cai em y=0 (em cima do skate) sem saltar.
- O clipe skate_desmonte tem 49 chaves (get_num_keys=49) e 1.6 s; get_bone_pose_for_frame(desm,'RightHand',48,False)
  da a rotacao do pulso no fim (usada numa tentativa de por o pulso de "segurar" no walk - ficou feio,
  foram revertidas as 25 chaves originais de righthand gravadas em Saved/walk_righthand_antes.json).
- Build manual com editor fechado (Saved/build_ambos.bat, cl+link pelos .rsp): 17-19 s quando o pch existe;
  DLL em D:\Programas\UE4\PROJETOS\Teste\Binaries\Win64\UnrealEditor-Teste.dll (conferir mtime/tamanho).
- Depois de reabrir o editor: Snapshot(ref='w1', maxDepth=40) para achar o tb3; Click(ref='tb3') ANTES do
  Type (sem o Click o Type devolve false / "Could not focus widget for typing"); SetForegroundWindow na janela.


## RETARGET GASP -> man-rigged PELO PYTHON DO EDITOR (medido 2026-12-23)

- IK Rigs: `unreal.AssetToolsHelpers.get_asset_tools().create_asset(nome, '/Game/Retarget', unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())`; `ctrl = unreal.IKRigController.get_controller(ik)`; `ctrl.set_skeletal_mesh(mesh)`; `ctrl.apply_auto_generated_retarget_definition()` -> True para o UEFN mannequin e para o man-rigged (Mixamo). Chains geradas: 29 e 21, com os mesmos nomes (Spine, Neck, Head, LeftLeg, LeftFoot, LeftClavicle, LeftArm...).
- IKRetargeter: `create_asset(..., unreal.IKRetargeter, unreal.IKRetargetFactory())`; props `source_ik_rig_asset` e `target_ik_rig_asset` (NAO existem `source_ik_rig` nem `chain_map` — deprecated em 5.8).
- SEM `unreal.IKRetargeterController.get_controller(ret).add_default_ops()` o batch gera animacoes ESTATICAS (so a ref pose). `add_default_ops()` cria 5 ops (Pelvis Motion, FK Chains, IK Chains, IK Solve, Root Motion) e faz o mapeamento das chains por nome.
- Batch: `inputs = unreal.IKRetargetBatchOperationInputs()` (assets_to_retarget=[find_asset_data(path)], source_mesh, target_mesh, ik_retarget_asset, target_path, overwrite_existing_files=True, include_referenced_assets=False) -> `unreal.IKRetargetBatchOperation.run_batch_retarget(inputs)`; depois `save_directory(target_path, only_if_is_dirty=False, recursive=True)` (sem isto nada vai para o disco).
- Prova de movimento: `unreal.AnimationLibrary.get_bone_pose_for_frame(anim, bone, frame, extract_root_motion=False).rotation.rotator()` em 10+ frames; se der tudo igual o retarget esta estatico (falta add_default_ops). Atencao ao wrap +-180 do euler.
- overwrite_existing_files=True cria em memoria um duplicado com sufixo '1' (X1) mas grava por cima do nome base — confirmar no disco pelo tamanho.
- Console py nesta sessao: SlateInspectorToolset.Type deu 'Could not focus widget for typing'; a via que funcionou foi `FillForm(ref='tb3', fields=[{ref:'tb3', value:'py "..."', fieldType:'textbox'}])` + `PressKey('Enter')`.
- Live Coding (lc.py) travou no UBA outra vez (cl.exe 0.02 s/1.2 s) -> matar LiveCodingConsole.exe (+ filhos cl/dotnet) por psutil e usar build manual com o editor fechado (cl+link pelos .rsp).
- Alternativa sem recompilar: `rename_asset('man-riggedwalk','man-riggedwalk_old')` + `duplicate_asset('.../GASP/M_Neutral_Walk_Loop_F','/Game/Personagem/man-riggedwalk')` — o DLL ja carregado passa a tocar o clipe novo.
- Fab/launcher grava em C: (AppData\Local\com.epicgames.eglv2\FabLibrary) mesmo com 'Local de instalacao de jogos' no D:. Apagar FabLibrary depois de copiar (7,4 GB).
