# tool_telemetria_unreal

O "olho matematico" para animacao e camera no Unreal: le um log por quadro (JSON ou CSV) e
devolve numeros e janelas de anomalia, em vez de prints para adivinhar o que o osso fez.

## Uso

```
tool_telemetria_unreal(log='D:\\Programas\\UE4\\PROJETOS\\Teste\\Saved\\telemetria.json')
tool_telemetria_unreal(log='...\\depois.json', comparar_com='...\\antes.json')
tool_telemetria_unreal(log='...', limiares='deslize=10,roll=1.5,folga=5')
```

Caminhos fora do projeto do Axio sao aceites (`permitir_extra`).

## Formato do log (JSON)

`{"fps": 20, "frames": [ {...}, ... ]}` (ou uma lista simples de quadros).

Cada quadro:

```json
{"t": 0.25,
 "bones": {"Hips": [x, y, z, pitch, yaw, roll],
           "spine01": {"loc": [x,y,z], "rot": [pitch,yaw,roll]},
           "LeftFoot": [x, y, z]},
 "camera": {"rot": [pitch, yaw, roll]},
 "clearances": {"Hand_R|skate": 9.0},
 "penetrations": {"antebraco|malha": 0.0}}
```

- `bones`: lista `[x,y,z]` (so posicao), `[x,y,z, pitch,yaw,roll]` ou objeto com `loc`/`rot`.
- `camera`: `{"rot": [p, y, r]}` ou lista de 3 (rotaçao) / 6 (pos+rot).
- `clearances` (ou `folgas`): distancia par a par; `penetrations` (ou `penetracoes`): profundidade.
- Unidades: as mesmas do log (cm se o Unreal estiver em cm). Graus para rotacoes.

CSV: uma linha por osso e por instante, colunas `t,bone,x,y,z,pitch,yaw,roll` (ou `rx,ry,rz`);
`bone=camera` e tratado como a camara.

## O que mede

- `deslize do pe`: velocidade horizontal do pe enquanto esta na faixa mais baixa da serie
  (apoio) — o "pe patina no chao".
- `coluna em S`: zigzag medio (graus) das dobradiças de yaw entre os ossos da cadeia
  (pelvis/hips -> spine01 -> spine02 -> spine -> neck -> head) e a reversao da torçao
  acumulada por segundo.
- `jerk angular`: derivada terceira das rotacoes (graus/s3) — denuncia chicote/estalo.
- `roll da camera`: maximo absoluto do roll (contra o horizonte).
- `folga` e `penetracao`: minimo por par e contagem de quadros com sobreposiçao.

## Limiares (padrao)

`deslize=15  zigzag=2  reversao=6  jerk=1500  roll=2  folga=3` — passados em
`limiares='deslize=10,roll=1.5'`.

## Saida

Resumo compacto: tabela de metricas (OK/RUIM) + top N janelas de anomalia (0.5 s cada),
ordenadas por gravidade, com o pior valor, o instante e o osso/par. Com `comparar_com`
traz a tabela A x B com delta percentual e marca melhor/pior.

## Ponte no Unreal

Ver `gerados/unreal/scripts/telemetria_pie.py`: registra um tick callback, amostra os ossos
+ camera a ~20 Hz durante N segundos e grava no formato acima.


## SECAO MARCHA (2026-12-24)

Quando o log tem Hips + pernas + dedos (telemetria C++ do pawn: 30 ossos), o relatorio ganha
uma secao MARCHA (src/backend/tools/telemetria_marcha.py) com: velocidade, cadencia, deslize do pe
no contacto, rotacao da pelve e dos ombros (pico-a-pico), contra-rotacao, obliquidade da pelve,
bobbing vertical (detrend), sway lateral, balanco do braco, joelho maximo, orientacao da palma
(plano da mao: frente/direita/cima + lado do indicador) e dobra do pulso. Cada numero vem
classificado contra referencias (Perry 'Normal Gait'; Fang & Jiang 2020 PMC7350916).
Com comparar_com, a secao MARCHA A -> B mostra o delta de cada metrica.
