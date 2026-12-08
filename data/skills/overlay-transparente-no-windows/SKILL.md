---
name: overlay-transparente-no-windows
description: Desenha uma seta/indicador por cima de qualquer programa no Windows sem roubar o rato nem o foco - e move-a suave. Usar quando o agente precisa de mostrar onde vai agir.
---

# Overlay transparente no Windows (Tk + Win32)

## A janela
- Tk `Toplevel`/`Tk` com `overrideredirect(True)`, `-topmost`, `-transparentcolor` numa cor-sentinela (ex. `#ff00fe`).
- Recebe `WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW`: os cliques atravessam, nunca apanha foco, não entra no Alt+Tab.
- **O HWND verdadeiro só existe depois de a janela aparecer.** `winfo_id()` antes disso devolve a janela interna do Tk e os estilos vão para o vazio. Usar `wm_frame()` (hex) ou `GetParent(winfo_id())` DEPOIS do primeiro `update()`.
- Título vazio, para não entrar no censo de janelas das ferramentas de UI Automation.

## O movimento — a armadilha medida (2026-12-08)
`SetWindowPos` chamado de **outra thread** custa **1,1 segundo por movimento** (o Windows envia mensagens à thread dona e espera que ela as processe). Medido: 40 movimentos = 45 s.

O caminho que dá **~10 ms por passo (100 fps)**:
- a thread DONA da janela (a do Tk) move-a, num laço curto (`time.sleep(0.008)`);
- quem quer mover só escreve o alvo partilhado e espera um `Event` curto (20 ms);
- `update_idletasks()` só de vez em quando (5 Hz) — `update()` a 83 Hz faz a janela layered piscar.

## Tamanho
Não usar o tamanho do cursor do sistema diretamente: `GetSystemMetrics(SM_CYCURSOR)` dá a CAIXA (32 px) e a seta desenhada ocupa ~66% dela. Usar a caixa como referência e desenhar a forma dentro.

## O que não vale a pena tentar no Tk
- **alpha por item**: não existe. `stipple` num `create_oval` lê-se como um disco maciço, não como um halo.
- **glow/blur**: não existe. A `drop-shadow` do CSS não tem equivalente.
- **pill de texto ao lado**: fica desproporcional e é lida como um bloco colado; preferir só a seta.

## Rede de segurança
A janela fecha por `__exit__`, por um `Timer` de teto e por `atexit`. Acrescentar **auto-fecho por inatividade** (45 s sem novo alvo): sem isso, uma exceção a meio deixa a seta viva no ecrã e ela "aparece e desaparece" para o utilizador sem dono.
