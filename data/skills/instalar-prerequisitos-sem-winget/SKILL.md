---
name: instalar-prerequisitos-sem-winget
description: Instala Git, Python e Node numa maquina Windows que nao tem winget (Sandbox, Server, LTSC), com os instaladores oficiais. Usar quando o comando responder "'winget' is not recognized".
author: Axio Coder
---

MEDIDO A 2026-12-02, no Windows Sandbox (`C:\Users\WDAGUtilityAccount`): os tres comandos do README responderam `'winget' is not recognized as an internal or external command`. O winget NAO faz parte do Windows — e o App Installer, um pacote a parte que o Sandbox, o Windows Server e as instalacoes LTSC nao trazem.

NAO PERDER TEMPO A INSTALAR O WINGET A MAO: sao o msixbundle do DesktopAppInstaller, as VCLibs e um ficheiro de licenca assinado. Tres pacotes para ganhar o mesmo que uma linha de curl.

O CAMINHO QUE FUNCIONA: o `curl.exe` existe em qualquer Windows 10/11 (System32, desde 1803) e tambem dentro do Sandbox. Baixa-se o instalador oficial e corre-se em silencio, no cmd:

```bat
cd /d "%TEMP%"

echo === GIT ===
curl -L -o git.exe https://github.com/git-for-windows/git/releases/download/v2.56.1.windows.2/Git-2.56.1.2-64-bit.exe
dir git.exe
start /wait git.exe /VERYSILENT /NORESTART
dir "C:\Program Files\Git\cmd\git.exe"

echo === PYTHON ===
curl -L -o python.exe https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe
dir python.exe
start /wait python.exe /quiet InstallAllUsers=1 PrependPath=1
dir "C:\Program Files\Python312\python.exe"

echo === NODE ===
curl -L -o node.msi https://nodejs.org/dist/v26.14.0/node-v26.14.0-x64.msi
dir node.msi
start /wait msiexec /i node.msi /qn /norestart
dir "C:\Program Files\nodejs\node.exe"
```

**O `start /wait` NAO E ENFEITE — e a razao de o bloco acima falhar colado de uma vez.** Instalador de Windows e programa de interface (subsistema GUI), mesmo em modo silencioso: o cmd NAO espera por ele e salta para a linha seguinte. Colado tudo junto, o Git, o Python e o `msiexec` instalam ao mesmo tempo, a competir pelo mesmo registo e pelo mesmo `PATH` — e o resultado e instalacao pela metade, sem erro nenhum no ecra. O `start /wait` obriga o cmd a esperar cada um terminar.

**O `dir` a seguir a cada `start /wait` e a prova de que ficou instalado**, sem depender do `PATH`: se o ficheiro existe no caminho, instalou; se nao existe, o instalador falhou e a mensagem do Windows esta por tras da janela.

PROVAR SEM `PATH` (a sessao atual so ve o `PATH` novo numa janela nova):

```bat
"C:\Program Files\Git\cmd\git.exe" --version
"C:\Program Files\Python312\python.exe" --version
"C:\Program Files\nodejs\node.exe" --version
```

Se estes tres respondem e o `git --version` sozinho nao, e so o `PATH`: fechar o cmd e abrir outro.

Se a maquina tiver winget, ele e mais simples (`winget install --id Git.Git -e --source winget`, e o mesmo para `Python.Python.3.12` e `OpenJS.NodeJS.LTS`). Nao vale a pena escrever as versoes do winget: ele resolve a ultima sozinho.

COMO DESCOBRIR A VERSAO ATUAL — nunca escrever de memoria (as tres fontes foram confirmadas a 2026-12-02):

- **Git**: API oficial `https://api.github.com/repos/git-for-windows/git/releases/latest` -> pegar o asset cujo nome casa `^Git-.*-64-bit\.exe$`. O nome repete a versao com ponto trocado: tag `v2.56.1.windows.2` -> ficheiro `Git-2.56.1.2-64-bit.exe`.
- **Node**: `https://nodejs.org/dist/index.json` -> primeiro item com `lts != false` -> `https://nodejs.org/dist/<versao>/node-<versao>-x64.msi`.
- **Python**: listar `https://www.python.org/ftp/python/` e ir de tras para a frente no ramo desejado. AS ULTIMAS VERSOES DE UM RAMO EM MANUTENCAO DE SEGURANCA NAO PUBLICAM BINARIO WINDOWS: a pasta existe e o `.exe` responde 404. Medido: 3.12.16 e 3.13.18 deram 404; as ultimas com binario eram 3.12.10 e 3.13.17 (3.14.10 tambem tinha). Escolher a versao pelo numero mais alto da pasta da 404 — tem de se testar com um HEAD.

ARMADILHAS MEDIDAS:

- **O `PATH` so e lido numa janela nova.** Fechar e reabrir o Prompt depois de instalar, senao `git`/`python`/`node` continuam "nao reconhecidos" e parece que a instalacao falhou.
- **`InstallAllUsers=1` e `msiexec /qn` precisam de administrador.** Sem isso a instalacao falha por permissao. No Sandbox o `WDAGUtilityAccount` ja e admin; num PC normal, abrir o Prompt como administrador.
- **No Git o silencioso e `/VERYSILENT /NORESTART`** (e nao `/quiet`, que e do Python).
- **`curl -o NUL` nao serve para testar**: `NUL` e nome de dispositivo reservado e o redirecionamento engana a medicao. Para provar que a URL responde, usar HEAD (`curl -sIL`) ou pedir o `Content-Length` sem escrever ficheiro.
- **Conferir no fim, sempre**: `git --version`, `python --version`, `node --version`. Instalador que corre sem erro e download que existe nao provam que o programa ficou no PATH.

O QUE ISTO PASSA A POUPAR: uma rodada inteira a descobrir por que o README falha num ambiente limpo — e a tentacao de "instalar o winget" como primeiro reflexo.
