---
name: iterar-cena-unreal-sem-editor
description: "Itera uma cena em Unreal C++ sem abrir o editor: corre em -game, le a janela, prova por numeros. Usar quando for preciso construir/afinar cena, camara ou movimento num projeto UE e o editor demora minutos a abrir."
author: Axio Coder
---

MEDIDO A 2026-12-04 num projeto UE 5.8 (skate cinematografico, GTX 1660 Ti 6 GB).
O editor levava minutos e travava no splash; o jogo abria em 20 s.

## 1. NAO ABRIR O EDITOR PARA ITERAR

```
UnrealEditor.exe "<projeto>.uproject" -game -windowed -ResX=1280 -ResY=720
```

`-game` corre o jogo direto, com o mesmo render. Foi assim que seis iteracoes
couberam numa rodada. O editor so se abre quando e preciso posicionar coisa a mao.

## 2. O JOGO MORRE SE FOR LANCADO PELO SCRIPT (armadilha medida)

`tool_executar_python` + `subprocess.Popen` -> o processo morre quando o script
termina: o Axio mata a arvore do filho. Medido: o jogo corria 6 s e desaparecia
sem um erro no log (a ultima linha era a minha, em t=6.0).

O caminho certo para deixar um programa VIVO:

```
tool_operar_janela(acao='abrir', alvo='"C:\...\UnrealEditor.exe" "C:\...\x.uproject" -game -windowed')
```

Ele devolve "pid aberto, mas sem janela em 30s" — e normal: o UE demora mais.
Confirmar depois com `acao='janelas'` e so entao `tool_capturar_print`.

## 3. QUATRO BUGS QUE SO APARECEM A MEDIR

| sintoma | causa real |
|---|---|
| cena amontoada num espaco de metro e meio | **Unidades**: o motor posiciona em CENTIMETROS. Escrever metros e nao multiplicar por 100 poe tudo a 1%. |
| ator nascia a 483 m de altura | idem: o "chao" estava a 483 unidades = 4,83 m noutro sitio |
| camera lê velocidade zero | **`GetVelocity()` so funciona em ator movido por fisica**. Pawn movido por codigo devolve zero — usar a velocidade que o proprio pawn guarda. |
| movel nunca arranca | uma linha a zerar velocidade abaixo de um limiar (anti-ruido) mata qualquer aceleracao por quadro: 0.0005 e zerado, para sempre |

Regra: escala 1 no Unreal = 1 METRO = 100 unidades.

## 4. PROVAR PELA JANELA, NAO PELO CODIGO

Compilar nao prova nada. A ordem:

1. `tool_operar_janela(acao='abrir')` e esperar a janela;
2. `tool_capturar_print(janela='<titulo>')` e OLHAR;
3. `UE_LOG` com os numeros que interessam (distancia, altura, FOV) e ler o
   `Saved/Logs/<Projeto>.log` — o log diz o que a imagem nao diz.

Os `LogPython: Error` de `ToolsetRegistry` no arranque sao do motor, nao do projeto:
nao perseguir.

## 5. VRAM ANTES DE ABRIR

`nvidia-smi --query-gpu=memory.free --format=csv` antes. Com menos de ~1 GB livre
o editor trava no splash e o jogo morre. Fechar Chrome/Electron/WhatsApp primeiro.
Para o JOGO correr, `-ResX=1280 -ResY=720` chega; nao subir a resolucao num portatil
com 6 GB partilhados com o sistema.

## 6. DAR AO UTILIZADOR UM BOTAO, NAO UM CAMINHO

Quem quer testar nao quer abrir IDE. Criar atalho (pywin32, que o WScript.Shell por
subprocess falhou com FileNotFoundException):

```python
import win32com.client
s = win32com.client.Dispatch("WScript.Shell").CreateShortCut(alvo_lnk)
s.Targetpath = exe; s.Arguments = '"%s" -game -windowed -ResX=1280 -ResY=720' % uproj
s.WorkingDirectory = pasta; s.save()
```

Depois PROVAR: abrir pelo atalho e tirar print da janela.

## 7. A COPIA DO CODIGO NAO E UM PROJETO JOGAVEL

Copiar `Source/` e o `.uproject` para outra pasta NAO cria um projeto que abre:
sem `Content` e sem modulos compilados, o UE responde "Missing <Projeto> Modules"
e mostra um mapa vazio (a cena por omissao do motor). Quem manda abrir a copia
perde a confianca no trabalho.

Copias de referencia ficam so com o FONTE (`Source/`, `Config/`, `.uproject`) e um
`LEIA-ME.txt` a dizer onde esta o projeto que corre. Os `Binaries/`, `Intermediate/`
e `DerivedDataCache/` de uma copia sao centenas de MB de lixo (507 MB medidos).
