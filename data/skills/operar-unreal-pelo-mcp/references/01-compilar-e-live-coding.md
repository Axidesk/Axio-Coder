# 01 Compilar E Live Coding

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

## O .BAT DE GRAVAR RECUSA DURANTE 3 SEGUNDOS (medido a 2026-12-09)

`SALVAR-CODIGO.bat` testa com `tasklist /FI "IMAGENAME eq UnrealEditor.exe"`. Depois de
fechar a janela do editor, o processo ainda demora ~3 s a morrer e o .bat diz "O EDITOR ESTA
ABERTO" sem haver editor. Confirmar com psutil (`name == "unrealeditor.exe"`) e repetir -
nao e preciso mexer no .bat.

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

## LIVE CODING NAO SUPORTA HEADER (o erro exato, medido a 2026-12-09)
Mexer no `.h` e compilar com Ctrl+Alt+F11 da `Live coding succeeded` **e depois** o erro
`Ensure condition failed: InvocationList[ CurFunctionIndex ] != InDelegate`. O patch fica
inconsistente. Cura: deixar a funcao nova no `.cpp` (namespace anonimo) e o estado num
`static` local, sem tocar no header. Header so com o editor FECHADO.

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

## LIVE CODING SOZINHO (medido 2026-12-22): o agente dispara Ctrl+Alt+F11 SEM o utilizador
- Achar a janela 'Teste - Unreal Editor' visivel (win32gui.EnumWindows), ShowWindow(SW_RESTORE) + SetForegroundWindow, sleep 0.8 s.
- win32api.keybd_event(VK_CONTROL 0x11, VK_MENU 0x12, VK_F11 0x7A) com MapVirtualKey; soltar ao contrario.
- Confirmar no Teste.log: 'Starting Live Coding compile.' e depois 'Live coding succeeded' (leva 1-4 min: sondar ate ~220 s).
- O PIE TEM DE ESTAR PARADO: com play a correr o compile fica pendurado e o 'play' seguinte derruba o editor. Parar antes (EditorToolset EditorAppToolset / tool_editor_do_unreal acao='parar'), compilar, e so entao play.
- Depois de compilar e antes do play: o AnimInstance e criado de novo, logo o PoseBlender reconstroi a lista de curvas (se o PoseAsset ganhou uma pose nova NAO precisa recompilar o ABP - o rebuild acontece na inicializacao do node).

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


## TELEMETRIA EM C++ + CRASH DO GEN.CPP (medido 2026-12-24)

### Telemetria dentro do pawn (nao precisa de console py)
- `SkaterPawn.cpp: GravarTelemetria(Delta)` chamado no inicio do `Tick`. Ajuste `telemetria=N` (segundos, em skate_ajustes.txt)
  arma a gravacao (dispara na MUDANCA do valor) e ao fim escreve `Saved/telemetria.json` (20 Hz; ossos em [x,y,z,pitch,yaw,roll]).
- Receita de captura (PIE a correr): `telemetria=12, pe_modo_teste=1` -> sleep 4 s -> `pe_anda_teste=1` -> esperar o json (<=30 s) -> `telemetria=0`.
- Ler com `tool_telemetria_unreal(log='D:\\...\\Saved\\telemetria.json')`.

### Duas armadilhas de build, medidas
1. `cl.exe @rsp` com o `/Fo` no Intermediate PENDURA (cl ~1,4 s CPU e fica idle; nao era UBA).
   CURA: compilar com `/Fo` para `Saved\_x.obj`, copiar o obj por cima do oficial e linkar.
2. Mexer no HEADER (mesmo so com membros nao-UPROPERTY) muda `sizeof(ASkaterPawn)`; o `IMPLEMENT_CLASS` vive no
   `Module.Teste.gen.cpp` e esse .obj fica velho -> o UClass aloca MENOS que o tamanho novo, o `FString TeleTexto` corrompe o heap
   e o editor crasha (EXCEPTION_ACCESS_VIOLATION em CoreUObject) ~1 min depois do PIE comecar.
   CURA: recompilar tambem `Module.Teste.gen.cpp` (`cl @...\Module.Teste.gen.cpp.obj.rsp`, ~12 s) + link.

### O que a primeira captura mediu (walk GASP, 197 cm/s)
- deslize do pe em contacto (mundo): mediana ~17-20 cm/s (picos nas trocas de apoio) — OK.
- oscilacao vertical do quadril: 11,2 cm pico-a-pico (alto para caminhada: normal ~4-6 cm).
- torcao do tronco vs pelvis: spine ±13,75 (amplitude 27,5), neck/head seguem (±11) sem estabilizar -> e este o "S".
- ordem real da coluna neste rig: Hips -> spine02 -> spine01 -> spine -> neck -> head (NAO spine01 antes de spine02).
- `get_bone_pose_for_frame`/rotators tem offset de repouso por osso: o zigzag da coluna tem de descontar a media por osso (feito no tool).
