---
name: ferramentas-fora-do-path
description: Faz o processo achar um executavel que nao esta no PATH (o rustup e o caso medido). Usar quando um comando funcionar no shell do utilizador e falhar nas ferramentas.
author: Axio Coder
---
MEDIDO A 2026-10-02, no proprio Axio, a partir de um atrito real: para validar uma edicao de Rust eu chamei tool_executar_comando('cargo check') e o cmd.exe respondeu "'cargo' nao e reconhecido como um comando interno". O comando EXISTE, esta na allowlist (COMPILADORES em tools/process.py:151) e o cargo esta instalado.

O ESTADO DA MAQUINA: o rustup vive em `C:\Users\Rodrigo Salomao\.rustup\toolchains\stable-x86_64-pc-windows-msvc\bin\cargo.exe` (com o rustc ao lado) e NAO ha `~/.cargo/bin` nem `cargo` no PATH. Qualquer processo que eu lancar herda esse PATH e nao acha o cargo - foi assim que uma validacao de Rust custou duas chamadas a procura do caminho a mao.

A CURA (2026-10-02): `_pastas_de_toolchain()` em src/backend/services/process_manager.py:304, chamada por `montar_env_processo` (a MESMA funcao que ja poe o venv a frente do PATH). Devolve `~/.cargo/bin` (quando existe) e TODAS as pastas `~/.rustup/toolchains/<nome>/bin` que existirem, e elas entram no PATH de qualquer processo lancado pelas minhas ferramentas. PROVA (corrida a 2026-10-02): com o env montado, `shutil.which('cargo', path=env['PATH'])` devolve `...\.rustup\toolchains\stable-x86_64-pc-windows-msvc\bin\cargo.EXE`.
O QUE ISTO PASSA A POUPAR: nenhum comando de cargo/rustc volta a falhar por PATH, e nao preciso de descobrir o caminho a mao nem de o escrever no pedido.

O CAMINHO QUE JA EXISTIA E EU NAO USEI: `tool_executar_comando`/`tool_executar_processo` aceitam `caminhos_extra` ("pastas a por A FRENTE do PATH, separadas por ';'", tools/process.py:25 - o docstring cita LA o cargo do rustup como o exemplo). Para uma ferramenta fora do PATH que NAO seja do rustup, e este o parametro a usar - antes de sair a procurar o exe pelo disco.

O QUE NAO SE TOCOU: a tabela `_PASTAS_PLAUSIVEIS` de builds/kits.py:54 ja descreve os mesmos caminhos do rustup; ela serve `linguagens_instaladas()`, que corre `--version` de cada ferramenta e por isso NAO serve para montar o env de cada processo (seria pesado). Ficam duas listas do mesmo facto, de proposito, com este aviso: quem mudar uma, olhe para a outra.
