<p align="center">
  <img src="data/repositorio/axidesk-logo.jpg" alt="Axio Coder" width="88">
</p>

<h3 align="center">Axio Coder</h3>

<p align="center">
  <b>Agente de programação que vive dentro do próprio IDE.</b><br>
  Lê e edita código, corre processos, opera um navegador embutido,<br>
  controla programas nativos do Windows e gera modelos de engenharia.
</p>

<p align="center">
  <a href="https://github.com/Axidesk/Axio-Coder/releases"><img src="https://img.shields.io/github/v/release/Axidesk/Axio-Coder?label=release" alt="Release"></a>
  <img src="https://img.shields.io/badge/platform-Windows-0078D4" alt="Windows">
  <img src="https://img.shields.io/badge/python-3.12%2B-3776AB" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/electron-44-47848F" alt="Electron 44">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-663399" alt="AGPL-3.0"></a>
</p>

<br>

![A janela de trabalho do Axio Coder](data/repositorio/interface.jpg)

## Começar agora

Windows, com **Python 3.12+** e **Node.js** já instalados. Abra o Prompt de Comando (`Win+R` → `cmd`) e cole:

```bat
git clone https://github.com/Axidesk/Axio-Coder.git && cd Axio-Coder && python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt && npm install && npm run build:viewer && npm start
```

O Electron arranca o backend sozinho — não precisa abrir o Flask à parte.

Na primeira vez, abra **Configurações** e ligue uma chave (Google Gemini ou DeepSeek). Sem ela o agente não raciocina. As chaves ficam em `data/settings.json`, fora do git.

> Instalação passo a passo, requisitos e resolução de problemas: [Instalação](#instalação).

## O que ele faz

- **Edita código por âncoras de texto**, nunca por número de linha, com desfazer, refazer e validação de sintaxe em cada gravação.
- **Mostra cada edição antes e depois** — diff lado a lado, a linha exata onde a mudança aconteceu, a um clique pelo log da sessão ou pelo histórico.
- **Devolve um ponto de restauro por tarefa.** Cada rodada que mexe em ficheiros fecha com um commit de uma linha escrita pelo agente, e o cartão da tarefa no histórico passa a ser o caminho de volta.
- **Corre processos longos** em cartões, com a saída a vivo e botão de parar, mais um terminal PTY interativo.
- **Opera um Chromium embutido de verdade**: carrega, clica, escreve, lê a consola, lê os pedidos falhados e extrai a geometria e as cores de cada elemento.
- **Controla qualquer programa nativo do Windows** pela camada de acessibilidade — encontra o botão pelo nome, não pelo píxel.
- **Lê e gera formatos de engenharia**: IFC, DXF, STEP, malhas 3D, PDF, DOCX, XLSX e PPTX, com leitor próprio para cada um.
- **Guarda memória do projeto**: notas, glossário de termos do utilizador e o histórico das sessões, recuperados por similaridade a cada rodada.
- **Cria sites** com scroll cinematográfico, imagens geradas e cena WebGL — a página do exemplo abaixo saiu deste mesmo agente.

## Vê o que constrói

O preview é um Chromium real. O agente carrega a página, clica, escreve nos campos, lê a consola e mede o que está pintado — e devolve o erro em vez de o adivinhar. O **modo inspecionar** serve os dois lados: com ele ligado, passar o rato por qualquer elemento mostra o seletor, a fonte, a cor e a localização no código (`src/frontend/index.html:487`, com ligação que abre o ficheiro naquela linha).

![O preview a navegar na web, com o modo inspecionar a ler um elemento](data/repositorio/navegador-no-preview-inspecionar.jpg)

## Cria sites com scroll cinematográfico

Uma página de apresentação a sério: camadas de imagem a profundidades diferentes, câmara a avançar com o scroll, texto a entrar em fase. A cena que abre este README nasceu assim — cinco fotogramas gerados pelo próprio agente, empilhados em WebGL, a 60 quadros por segundo.

![Site cinematográfico criado e testado no preview do Axio](data/repositorio/site.jpg)

Vídeo, imagens, áudio e modelos 3D entram no mesmo fluxo: o agente gera, abre no preview e **olha para o resultado** antes de dizer que está pronto.

## Opera programas nativos

Pela acessibilidade do Windows, o agente abre qualquer programa, encontra os controlos por nome, clica, escreve e arrasta. Foi assim que fez um foguete no Paint, traço a traço, e que compôs a cena abaixo — modelada no Blender, com o agente a ler a vista de volta para conferir antes de continuar.

![Agente a modelar no Blender](data/repositorio/blender.jpg)

Com o Blender e o Unreal ligados por MCP, o mesmo mecanismo cria geometria por script em vez de a desenhar à mão.

## Lê e gera formatos de engenharia

IFC, DXF, STEP, STL, malhas 3D, PDF, DOCX, XLSX e PPTX, cada um no seu leitor, com abas e ferramentas próprias. E gera: modelos paramétricos para IFC/STEP/STL, desenhos em DXF, documentos e planilhas.

## Vê o raciocínio enquanto acontece

O agente pensa em voz alta — o que está a considerar, o que testou, onde se enganou — e as ferramentas usadas vão sendo listadas ao lado, com os argumentos.

![Raciocínio e ferramentas usadas](data/repositorio/raciocinio.jpg)

## Instalação

**Requisitos**

| | |
|---|---|
| Sistema | Windows 10/11 — o terminal usa ConPTY e a operação de janelas usa UI Automation, ambos específicos do Windows |
| Python | 3.12 ou superior |
| Node.js | LTS recente |

**Passo a passo**

```bat
git clone https://github.com/Axidesk/Axio-Coder.git
cd Axio-Coder

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

npm install
npm run build:viewer
npm start
```

`npm run build:viewer` é obrigatório no primeiro arranque: o visualizador de formatos é gerado por esse passo e o resultado não vai no repositório. Só precisa repetir se mexer em `scripts/build_viewer.mjs` ou atualizar as bibliotecas de visualização.

**Chaves de API**

Abra **Configurações → APIs** e ligue o interruptor da chave que for usar:

- **Google Gemini** — a chave do AI Studio, ou o JSON da conta de serviço do Vertex AI
- **DeepSeek** — a chave da plataforma
- **Tavily** *(opcional)* — liga a busca na web

O mesmo sítio guarda o **cofre**: identidade, email e as contas dos sites usados, cada uma com a chave de API dela no mesmo cartão. Fica em `data/cofre.json`, fora do repositório, e o agente recebe sempre a versão tapada — para escrever uma senha num campo ele refere-a por nome e o valor é trocado no instante do gesto, sem passar pelo contexto da conversa.

**Problemas comuns**

- `npm start` abre a janela e o backend não responde → confira se a porta 5000 está livre.
- O visualizador de formatos dá erro ao abrir um ficheiro → falta correr `npm run build:viewer`.
- Nada acontece ao pedir uma tarefa → nenhuma chave está ligada em Configurações.

## Stack

| Camada | O que usa |
|---|---|
| Runtime | Python 3.14, Node.js |
| Interface | Electron 44, HTML5, CSS, ES Modules |
| Backend | Flask + Flask-SocketIO (local, porta 5000) |
| Editor | Monaco 0.56 |
| Terminal | xterm 6 + ConPTY (pywinpty) |
| 3D e CAD | three 0.186, web-ifc, @thatopen/components |
| Formatos (front) | pdfjs-dist, docx-preview, xlsx, dxf-viewer, pptx-renderer |
| Geometria (back) | ifcopenshell, cadquery, trimesh, shapely |
| Memória | ChromaDB + mempalace, embeddings locais |
| IA | Google Gemini, DeepSeek, Tavily |

## Contribuir

O projeto é escrito por um agente, mas as regras são de gente: uma alteração por assunto, mensagem de commit que diz o que mudou, e nenhum aviso de compilador silenciado — aviso novo corrige-se na fonte.

Abra uma issue descrevendo o que falhou, com o passo que reproduz. Pull requests são bem-vindos pelo mesmo caminho.

## Licença

[AGPL-3.0](LICENSE). Uso, modificação e distribuição são livres; se correres uma versão modificada como serviço, o código tem de ficar aberto.

---

<p align="center"><sub>Feito em Lisboa. Corre com DeepSeek — custa uma fração dos outros modelos.</sub></p>
