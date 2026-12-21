# tool_ler_texto_imagem

Lê o TEXTO escrito numa imagem ou numa página de PDF — print, prancha, planta,
documento fotografado, painel de interface — e devolve cada trecho com a caixa (em %
da imagem) e a confiança.

É o caminho para tirar as COTAS de uma prancha ou o texto de um print em vez de
adivinhar pela forma das letras. Não descreve cenas nem mede geometria: para isso use
`tool_ver_imagem` e `tool_medir_referencia`.

## Motor

- `auto` (padrão): RapidOCR local; se a leitura sair vazia ou com confiança baixa, cai
  para o OCR da API DeepSeek (e avisa no relatório).
- `local`: só o RapidOCR.
- `deepseek`: força o OCR da API (pago; bom para manuscrito, scan torto, letra pequena).

## Armadilhas medidas

- O RapidOCR é um DETETOR: um recorte apertado em cima do texto às vezes devolve NADA.
  O caminho normal é a imagem INTEIRA; `regiao` serve para isolar uma zona carregada.
- Em imagem gerada por IA o texto é pseudo-texto (formas de letra sem palavras).
- O relato mostra a confiança POR TRECHO (a média engana).

## Parâmetros

- `caminho_relativo` (obrigatório): imagem ou PDF (no projeto).
- `pagina`: página do PDF (1 = primeira).
- `regiao`: `x0,y0,x1,y1` em % da imagem, para ler só uma zona.
- `motor`: `auto` | `local` | `deepseek`.
