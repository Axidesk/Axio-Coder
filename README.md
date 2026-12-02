<p align="center">
  <img src="data/repositorio/hero.jpg" alt="Axio Coder">
</p>

<p align="center">
  <a href="https://github.com/Axidesk/Axio-Coder/releases"><img src="https://img.shields.io/github/v/release/Axidesk/Axio-Coder?label=release" alt="Release"></a>
  <img src="https://img.shields.io/badge/platform-Windows-0078D4" alt="Windows">
  <img src="https://img.shields.io/badge/python-3.12%2B-3776AB" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/electron-44-47848F" alt="Electron 44">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-663399" alt="AGPL-3.0"></a>
</p>

**Agente de IA que vive dentro do IDE — e trabalha em equipe.** Lê o código, edita por âncoras de
texto, corre processos, opera um navegador de verdade e confere o que fez antes de dizer que está
pronto. Comanda subagentes em paralelo, instala servidores MCP e guarda receitas em skills.

Feito para rodar com **DeepSeek**: custa uma fração dos modelos fechados, e é isso que torna viável
ter vários agentes a trabalhar ao mesmo tempo.

![Site cinematográfico criado, aberto e testado no preview do próprio Axio](data/repositorio/site.jpg)

## Instalar

Windows 10/11. Abra o **Prompt de Comando** (`Win+R` → `cmd`).

**1. Pré-requisitos** — se já tem Git, Python 3.12+ e Node.js, vá para o passo 2.

Com o `winget` (Windows 10/11 com o App Installer):

```bat
winget install --id Git.Git -e --source winget
winget install --id Python.Python.3.12 -e --source winget
winget install --id OpenJS.NodeJS.LTS -e --source winget
```

**Sem `winget`** — o Windows Sandbox, o Windows Server e as instalações LTSC não trazem o App
Installer, e aí o comando acima responde `'winget' is not recognized`. Baixe os instaladores
oficiais com o `curl`, que já faz parte do Windows:

```bat
curl -L -o "%TEMP%\git.exe" https://github.com/git-for-windows/git/releases/download/v2.56.1.windows.2/Git-2.56.1.2-64-bit.exe
"%TEMP%\git.exe" /VERYSILENT /NORESTART

curl -L -o "%TEMP%\python.exe" https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe
"%TEMP%\python.exe" /quiet InstallAllUsers=1 PrependPath=1

curl -L -o "%TEMP%\node.msi" https://nodejs.org/dist/v26.14.0/node-v26.14.0-x64.msi
msiexec /i "%TEMP%\node.msi" /qn /norestart
```

Estas são as versões de 02/12/2026. Para as atuais, os endereços oficiais são
[git-for-windows/git/releases/latest](https://github.com/git-for-windows/git/releases/latest),
[python.org/downloads/windows](https://www.python.org/downloads/windows/) e
[nodejs.org/en/download](https://nodejs.org/en/download).

Se o Python ou o Node falharem por permissão, abra o Prompt como **administrador**:
`InstallAllUsers` e o `msiexec` precisam disso.

Feche e reabra o Prompt depois de instalar: o `PATH` só é lido numa janela nova. Confira:

```bat
git --version
python --version
node --version
```

**2. Clonar e arrancar**

```bat
git clone https://github.com/Axidesk/Axio-Coder.git
cd Axio-Coder
"Axio Coder.bat"
```

O `Axio Coder.bat` faz o resto: cria o ambiente Python, instala as dependências, compila o
visualizador de formatos e abre o programa. Demora alguns minutos na primeira vez; depois abre
em segundos.

**3. Atalho na área de trabalho** — botão direito no `Axio Coder.bat` →
**Enviar para → Área de trabalho (criar atalho)**. Daí em diante são dois cliques.

> Sem Git instalado? **Code → Download ZIP**, extraia e corra o mesmo `Axio Coder.bat`.

**4. Ligar um modelo** — na primeira abertura, vá a **Configurações → APIs** e ative a chave que
for usar. Sem chave o agente não raciocina. As chaves ficam em `data/settings.json`, fora do git.

## O que ele faz

- **Edita por âncoras de texto** — nunca por número de linha — com diff lado a lado, desfazer e
  validação de sintaxe em cada gravação.
- **Corre processos longos** em cartões com a saída a vivo e botão de parar, mais um terminal PTY
  interativo.
- **Opera um Chromium embutido**: carrega a página, clica, escreve, lê a consola, lê os pedidos
  falhados e mede a geometria e as cores do que está pintado.
- **Controla programas nativos do Windows** pela camada de acessibilidade — encontra o botão pelo
  nome, não pelo pixel.
- **Lê e gera formatos de engenharia**: IFC, DXF, STEP, STL, PDF, DOCX, XLSX e PPTX.
- **Gera imagem, vídeo, voz e sites** — e abre no preview para olhar o resultado antes de entregar.
- **Comanda equipes de agentes** em paralelo, cada um com o seu território de arquivos e as suas
  ferramentas.
- **Estende-se por MCP** — Blender, Unreal, sistema de arquivos, banco de dados e o que o catálogo
  oficial tiver, com login e cadeado de permissões.
- **Guarda receitas em skills** que viajam com o repositório e entram no contexto quando o assunto
  aparece.
- **Guarda memória do projeto**: notas, glossário e histórico das sessões, recuperados por
  similaridade a cada rodada.
- **Devolve um ponto de restauro por tarefa**: cada rodada que mexe em arquivos fecha com um commit
  de uma linha, e o cartão da tarefa é o caminho de volta.

## Cria sites cinematográficos

Camadas de imagem a profundidades diferentes, câmera a avançar com o scroll, texto a entrar em fase.
A cena que abre este README saiu daqui: cinco fotogramas gerados pelo próprio agente, empilhados
em WebGL, a 60 quadros por segundo.

## Opera programas nativos

Pela acessibilidade do Windows, o agente abre qualquer programa, encontra os controles por nome,
clica, escreve e arrasta. Foi assim que modelou a cena abaixo no Blender — e leu a vista de volta
para conferir antes de continuar.

![Agente a modelar no Blender](data/repositorio/blender.jpg)

## Vê o raciocínio enquanto acontece

O agente pensa em voz alta e as ferramentas vão sendo listadas com os argumentos, ao lado da árvore
de arquivos e do log da sessão.

![Raciocínio e ferramentas usadas](data/repositorio/raciocinio.jpg)

## Cada tarefa é um ponto de restauro

O histórico não é uma lista de conversas: é uma pilha de tarefas. Cada rodada vira um cartão com o
que ela tocou — quantos arquivos, quantas ferramentas, quanto tempo — e fecha com um commit de uma
linha, que aparece ao lado no painel de git. Dá para ver o que estava feito, o que ficou por enviar e
voltar atrás sem procurar nada.

![Histórico de tarefas, cada uma com o ponto de restauro](data/repositorio/pilha-de-tarefas.jpg)

## Chaves e cofre

**Google Gemini** (chave do AI Studio ou JSON da conta de serviço do Vertex), **DeepSeek** e
**Tavily** (busca na web). O mesmo painel guarda o cofre de credenciais: identidade, e-mail e as
contas dos sites, cada uma com a chave dela no mesmo cartão. O agente recebe sempre a versão
tapada — para escrever uma senha num campo, ele refere-a por nome e o valor é trocado no instante
do gesto, sem passar pelo contexto da conversa.

## Problemas comuns

| Sintoma | Causa |
|---|---|
| `git`/`python`/`npm` não é reconhecido | Falta o pré-requisito, ou o Prompt não foi reaberto depois de instalar |
| A janela abre e o backend não responde | Porta 5000 ocupada |
| O visualizador de formatos dá erro | Falta correr `npm run build:viewer` |
| Nada acontece ao pedir uma tarefa | Nenhuma chave ativa em Configurações |

## Stack

| Camada | O que usa |
|---|---|
| Runtime | Python 3.12+, Node.js |
| Interface | Electron 44, HTML5, CSS, ES Modules |
| Backend | Flask + Flask-SocketIO (local, porta 5000) |
| Editor | Monaco |
| Terminal | xterm + ConPTY (pywinpty) |
| 3D e CAD | three, web-ifc, @thatopen/components |
| Formatos | ifcopenshell, cadquery, trimesh, shapely, pdfjs, docx-preview, xlsx |
| Memória | ChromaDB + mempalace, embeddings locais |
| IA | DeepSeek, Google Gemini, Tavily |

## Contribuir

Uma alteração por assunto, mensagem de commit que diz o que mudou, e nenhum aviso de compilador
silenciado — aviso novo corrige-se na fonte. Abra uma issue com o passo que reproduz o problema;
pull requests são bem-vindos pelo mesmo caminho.

## Licença

[AGPL-3.0](LICENSE). Uso, modificação e distribuição são livres; se correr uma versão modificada
como serviço, o código tem de ficar aberto.

<p align="center"><sub>Feito em Lisboa. Roda com DeepSeek — custa uma fração dos outros modelos.</sub></p>
