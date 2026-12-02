# tool_ver_video

Um modelo de texto nao abre um ficheiro de video. Esta ferramenta transforma o video
no que ele consegue olhar: **folhas de contacto** - uma imagem com varias celulas, cada
uma com o numero e o tempo gravado por baixo.

## Por que folha e nao um ficheiro por quadro

Cada imagem custa ao modelo o mesmo que qualquer outra (~384 tokens, porque a API reduz
tudo a ~800x800). Uma folha com 12 celulas custa o preco de UMA imagem e mostra 12
momentos. Extrair 300 quadros e entrega-los um a um custaria 300 imagens - e o detalhe
que se ganha era o que a API descartaria de qualquer forma na reducao.

## Os tres modos

| modo | o que faz | quando usar |
|---|---|---|
| `mapa` (padrao) | segue os cortes de cena e o movimento; se nao houver cortes, distribui `maximo` momentos pelo video | primeiro contacto com um video que nao se conhece |
| `denso` | uma faixa (`inicio` a `fim`) a 1 quadro por segundo | depois do mapa, para ver de perto o trecho que interessa |
| `quadro` | um instante exato (`alvo`), em tamanho real, sem grade | ler texto na tela, ver a expressao, o detalhe fino |

`denso` comprime sozinho quando a faixa nao cabe em `maximo`: uma faixa de 30 s com
`maximo=12` passa a um quadro a cada 2,5 s, e a resposta diz o espacamento usado.

## O audio: ouvir a fala

Nos modos `mapa` e `denso` a ferramenta **transcreve a fala** do video automaticamente,
quando existe faixa de audio. A transcricao corre localmente com `faster-whisper`
(modelo Whisper da OpenAI, execucao CTranslate2 na GPU) - sem API, sem chave, sem custo.

A resposta traz cada trecho com o tempo:

```
FALA (transcricao automatica, whisper small, lingua pt):
  [0:00.0] Agora o Axio consegue ouvir a fala dos videos e transcrever tudo com os tempos certos.
  [0:12.3] ...
```

- Sem fala detectada: a resposta diz `FALA: ha audio, mas nenhuma voz detectada` - nao e falha.
- Modelo por omissao: `small` (melhor equilibrio precisao/velocidade). `tiny` e mais rapido e
  mais impreciso; `medium` e mais preciso e mais lento. O modelo fica em cache na primeira vez.
- A GPU e usada quando disponivel; sem GPU cai para CPU/int8 sozinho.
- O modo `quadro` **nao** transcreve (e um instante visual; transcrever o video todo para um
  quadro seria desperdicio).

## Parametros

- `caminho_relativo` - ficheiro dentro do projeto (ou caminho absoluto permitido).
- `modo` - `mapa`, `denso`, `quadro`.
- `inicio` / `fim` - aceitam segundos (`83.5`) ou `m:ss` (`1:23.5`). Vazio = do inicio ao fim.
- `alvo` - instante exacto do modo `quadro`.
- `maximo` - quantos quadros no total (1 a 36). Acima de 12 saem **varias folhas**, uma imagem cada.
- `colunas` - 3 a 6 (padrao 4). Menos colunas = celula maior.
- `modelo_audio` - `tiny`, `base`, `small` (padrao) ou `medium`. So afeta a transcricao.

## O que a resposta traz, alem das imagens

- medidas reais do ficheiro (resolucao, fps, duracao, quadros);
- **cortes de cena** detectados, com o tempo de cada um;
- **picos de movimento** ditos em relacao a media daquele video (`1.4x a media`), porque o
  valor absoluto nao se le - `0.02` pode ser muito para um plano parado e pouco para uma queda;
- **trecho mais agitado**, que e onde a media do movimento e maior numa janela de 0,6 s
  (o pico de um quadro isolado denuncia um corte, nao um trecho de acao);
- a lista `01=0:00.0 | 02=0:00.4 | ...` para cruzar o numero da celula com o tempo.

## Armadilhas medidas

- **A folha e reduzida pela API.** Uma folha de 4 colunas a ~1200 px chega ao modelo com
  celulas de ~230 px. Da para ver composicao, enquadramento e movimento; **nao da para ler
  texto pequeno**. Para texto, `modo='quadro'` no instante certo.
- **Cortes de cena nao existem num plano continuo.** A resposta diz `nenhum corte nitido
  (plano continuo)` - nao e falha, e o resultado. Nesse caso os tempos passam a ser uniformes.
- **O movimento e medido num proxy de 64x36 a 8 amostras por segundo.** Uma mudanca que dure
  menos de ~125 ms pode escapar. Para acao muito rapida, `denso` num trecho curto.
- **A pasta de trabalho e temporaria e apaga-se no fim.** So as folhas ficam, em
  `.axio/prints/video_<nome>_<hora>_N.png` - o utilizador pode abri-las tambem.
- **Video longo demora.** A varredura de movimento decodifica o ficheiro inteiro uma vez;
  um video de 1 h leva minutos. Para um trecho, passe `inicio`/`fim` no modo `denso`.

## Custo

Zero. Nao usa API nenhuma: ffmpeg (proxy, quadros e audio), OpenCV (medidas) e
faster-whisper (transcricao, GPU local), todos ja instalados. O unico custo e o das
imagens entregues - uma por folha.
