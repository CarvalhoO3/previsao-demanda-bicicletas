[Read in English](README.en.md)

# Bicicletas de Washington: caderno de uma previsão hora a hora

A pergunta de operação: quantos aluguéis esperar na hora mais cheia, e dá para prever o total de amanhã melhor do que repetindo a semana passada?

Às 17h de dia útil, a média de 2012 foi de 656 aluguéis no sistema inteiro, mas em 1 de cada 10 dias a demanda passou de **886** (intervalo de 95%: 856 a 901). Planejar pela média esconde justamente esses dias de pico. Na previsão do dia seguinte, a regra mais simples (repetir a semana anterior) errou **17,26%** e a minha regressão, com o tempo do dia em mãos, **16,82%**. A diferença de 0,43 ponto tem intervalo de 95% de -3,9 a 4,9 e p = 0,85: é um empate. Sem o tempo do dia, a regressão errou **28,9%**, e essa derrota é clara (p < 0,01).

Este README segue a ordem em que fui respondendo as perguntas. O resultado de cada etapa está no [painel interativo](https://carvalhoo3.github.io/previsao-demanda-bicicletas/painel.html), onde dá para trocar dia útil por fim de semana, escolher a estação do ano e comparar real x previsto numa semana do teste.

![Aluguéis por hora em dia útil e fim de semana](graficos/curva_por_hora.png)

## A base aguenta?

Usei o [Bike Sharing Dataset](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset) do UCI Machine Learning Repository (DOI [10.24432/C5W894](https://doi.org/10.24432/C5W894)): aluguéis da Capital Bikeshare, em Washington (EUA), somados por hora (`hour.csv`) e por dia (`day.csv`), com clima e calendário. A licença é a Creative Commons Attribution 4.0 International ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), conforme a [página do conjunto na UCI](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset), conferida em 14/12/2026: uso livre com crédito. Os autores pedem esta citação: Fanaee-T, Hadi, and Gama, Joao. "Event labeling combining ensemble detectors and background knowledge". *Progress in Artificial Intelligence* (2013), pp. 1-15, Springer. [doi:10.1007/s13748-013-0040-3](https://doi.org/10.1007/s13748-013-0040-3).

Antes de qualquer conta, o `analise.py` confere quatro coisas e para se uma falhar: total igual a registrados mais casuais (0 diferenças), data e hora repetidas (0), soma das horas igual ao total do dia (0 dias com diferença) e horas que faltam. De 01/01/2011 a 31/12/2012 são 17.379 horas com registro em 731 dias. Faltam 165 horas no relógio, espalhadas por 76 dias. O pior dia é 29/10/2012, com 23 das 24 horas vazias: é a data do furacão Sandy.

Colunas que entraram: data, hora, estação do ano, dia útil, dia da semana, clima (4 níveis), temperatura, umidade e aluguéis de registrados (assinantes), casuais e total. A base baixada fica em `dados/`, fora do git; o script baixa da UCI se ela não estiver lá.

## Como é o dia de quem pedala?

São 3.292.679 aluguéis, 81,2% de usuários registrados. A demanda foi de 1,24 milhão em 2011 para 2,05 milhões em 2012, alta de 64,9%, e todo mês de 2012 superou o mesmo mês de 2011 (de 41,3% em junho a 157,4% em março).

O dia útil tem dois picos, 8h (média de 477 aluguéis) e 17h (525, ou 11,4% do dia); pelo horário, o provável é ida e volta do trabalho. No fim de semana e feriado a curva vira um morro só, com pico às 13h (média de 373). Os casuais são 13,2% dos aluguéis em dia útil e 31,7% no fim de semana. O dia útil tem média de 4.585 aluguéis e o fim de semana, 4.330.

Para o clima, comparar a média de cada tipo de tempo engana: na madrugada a chuva aparece pouco no número porque quase ninguém pedala nesse horário. Então cada hora foi comparada com a média da mesma hora e do mesmo tipo de dia ([`sql/04_efeito_do_clima.sql`](sql/04_efeito_do_clima.sql), resumido):

```sql
WITH comparada AS (
    SELECT
        clima, total,
        AVG(total) OVER (PARTITION BY dia_util, hora) AS normal_da_hora
    FROM horas
)
SELECT
    clima,
    COUNT(*)                                           AS horas,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_horas,
    ROUND(AVG(total), 1)                               AS media_por_hora,
    ROUND(100.0 * AVG(total / normal_da_hora), 1)      AS indice_vs_normal
FROM comparada
GROUP BY clima
ORDER BY clima;
```

Com chuva fraca, a hora fica em 57,6% do normal (42,4% a menos); com tempo nublado, em 95,4%. Na temperatura, entre as faixas com 10 dias ou mais, a de 25 a 30 °C tem a maior média (5.718 aluguéis por dia) e a de 5 a 10 °C, a menor (1.695).

As horas de pico de 2012 (média de pelo menos 2 vezes a média das horas) foram 8h, 17h e 18h em dia útil e 12h, 13h e 14h no fim de semana ou feriado. O p90 sai de `ROW_NUMBER` e `COUNT` em janela ([`sql/01_curva_por_hora.sql`](sql/01_curva_por_hora.sql)), e o `RANK` de [`sql/07_picos_reposicao.sql`](sql/07_picos_reposicao.sql) ordena os picos: 886 às 17h de dia útil, 754 às 8h e 686 às 13h do fim de semana.

## Uma régua antes do modelo

Antes de ajustar qualquer coisa, montei em SQL a previsão mais boba possível: a demanda de uma hora é igual à da mesma hora 7 dias antes ([`sql/08_linha_de_base.sql`](sql/08_linha_de_base.sql)). Qualquer modelo precisa ganhar dela para valer o esforço.

A separação ficou assim: treino em 2011 e no 1º semestre de 2012, teste no 2º semestre de 2012 (jul a dez), que o modelo não vê. A régua de erro é o WAPE, o erro total dividido pela demanda total. O MAPE, média dos erros em %, explode nas horas de madrugada com 1 ou 2 aluguéis; ele fica nas tabelas (44,1% por hora e 26,5% por dia na versão com o tempo), mas não decide nada.

## Log ou demanda direta?

A regressão linear (mínimos quadrados com numpy) tem uma coluna para cada hora em dia útil e em fim de semana, dia da semana, clima, temperatura e temperatura ao quadrado (nos extremos de frio e calor a demanda é menor), umidade e uma tendência em dias desde o início, porque o sistema cresce.

Testei três formas numa validação separada, treinando só com 2011 e medindo no 1º semestre de 2012: demanda direta, logaritmo com o fator de Duan (que corrige a volta do log para a média) e logaritmo sem ele. Na versão com o tempo, o WAPE foi 32,3% na demanda direta, 18,7% no log com Duan e 20,6% no log sem Duan. O log com Duan ganhou nas duas versões do modelo, e só depois disso o modelo foi treinado de novo e medido no teste. No log, cada coeficiente vira um efeito em %: com o tempo, chuva fraca reduz a demanda prevista em 46,2%, e a tendência soma 63,9% ao ano.

## Sem o tempo do dia, a regressão perdeu

Rodei duas versões. Uma recebe o tempo que de fato aconteceu (o melhor caso, como se a previsão do tempo acertasse). A outra não sabe o tempo e usa no lugar a média do mesmo mês e hora no treino, que é o que teria quem não olha a previsão do tempo.

| 2º semestre de 2012 (teste) | Semana anterior | Regressão com o tempo | Regressão sem o tempo |
|---|---:|---:|---:|
| Erro médio por hora (MAE) | 63,2 bicicletas | 58,2 bicicletas | 81,7 bicicletas |
| WAPE por hora | 24,8% | 22,8% | 32,1% |
| Erro médio por dia (MAE) | 1.036 aluguéis | 1.010 aluguéis | 1.734 aluguéis |
| WAPE por dia (previsão de amanhã) | 17,3% | 16,8% | 28,9% |

A versão sem o tempo errou mais que a regra de uma linha, por hora e por dia. A soma das previsões dá uma pista: ela ficou 26,9% acima da demanda real, contra 14,2% na versão com o tempo e 2,9% na semana anterior. Minha leitura é que a tendência aprendida no ano em que a demanda cresceu 64,9% supôs que o ritmo continuaria; não testei isso separadamente. Com o tempo do dia, a regressão erra 7,9% menos que a semana anterior por hora (intervalo de 95%: -8,5% a 21,7%; p = 0,33, outro empate) e 2,5% menos no total do dia. Foram comparadas 4.337 horas e 184 dias; uma hora sem registro 7 dias antes sai de todas as colunas, para a disputa ser justa.

## Ganhou ou empatou?

Seis meses de teste são poucos para separar 16,8% de 17,3%. Para medir isso, sorteei com reposição as 27 semanas do teste, 10.000 vezes, e recalculei o WAPE de cada método a cada sorteio (bootstrap). Sorteei semanas inteiras e não dias soltos porque dias vizinhos erram parecido: uma semana chuvosa derruba vários dias seguidos. O teste de hipótese troca ao acaso o sinal da diferença de erro de cada semana; se os dois métodos fossem igualmente bons, qualquer sinal seria tão provável quanto o observado.

| WAPE por dia no teste | Valor | Intervalo de 95% |
|---|---:|---:|
| Semana anterior | 17,3% | 13,3% a 22,6% |
| Regressão com o tempo | 16,8% | 13,2% a 21,7% |
| Regressão sem o tempo | 28,9% | 22,5% a 37,5% |
| Semana anterior menos regressão com o tempo | 0,43 ponto | -3,9 a 4,9 (p = 0,85) |
| Regressão sem o tempo menos semana anterior | 11,6 pontos | 5,9 a 17,7 (p < 0,01) |

A conclusão honesta: com o tempo do dia, a regressão empata com a regra de uma linha; sem ele, perde. O mesmo bootstrap por semanas, aplicado aos dias úteis das 53 semanas de 2012, dá o intervalo do p90 das 17h (856 a 901). Tudo está em [`resultados/10_incerteza.csv`](resultados/10_incerteza.csv).

![Real x previsto no período de teste](graficos/real_x_previsto.png)

## Para a equipe que reabastece as estações

1. Usar o p90 dos aluguéis como referência de volume nas horas de pico: 886 às 17h de dia útil, 754 às 8h, 686 às 13h do fim de semana. A base conta aluguéis do sistema inteiro; quantas bicicletas isso pede por estação depende de estoque e duração das viagens, que ela não tem.
2. Reposição antes de cada pico. Em dia útil, estações cheias antes das 8h e antes das 17h; no fim de semana, como a curva é um morro só, a reposição vai até o fim da manhã.
3. A semana anterior como previsão padrão, ajustada pela previsão do tempo. Dia de chuva fraca pede menos reposição e é bom para puxar manutenção.
4. Revisar o ritmo de crescimento com dado novo antes de confiar na tendência da regressão.

## Escolhas que fiz e o que deu errado

- Comecei medindo o erro pelo MAPE e desisti: nas horas de madrugada, com 1 ou 2 aluguéis, qualquer erro vira centenas de por cento. Troquei pelo WAPE, que pesa cada hora pelo volume.
- Montei a linha de base antes do modelo, em SQL, para ter uma régua. Foi ela que mostrou que a regressão sem o tempo do dia não servia.
- A primeira forma que tentei, a demanda direta, perdeu na validação (32,3% de WAPE contra 18,7% no log com Duan). Escolhi a forma antes de abrir o teste para não ajustar o modelo ao resultado.
- Deixei as 165 horas que faltam fora das médias em vez de preencher com estimativa; preencher criaria aluguéis que não aconteceram.
- Nos intervalos, sorteei semanas e não dias, porque sortear dias soltos fingiria mais informação do que seis meses têm.

## O que eu faria a seguir

- Trocar o tempo observado pela previsão do tempo da véspera, para medir o erro que a operação teria de fato.
- Testar uma tendência que desacelera, ou recalcular o modelo todo mês, já que a tendência fixa foi o ponto fraco da versão sem o tempo.
- Repetir a análise com os dados abertos de viagens da própria Capital Bikeshare, que trazem estação de origem e destino, para chegar à reposição por estação.

## O que este caderno ainda não responde

- A base conta aluguéis iniciados por hora no sistema inteiro. Ela não diz quantas bicicletas havia em cada estação nem de onde para onde foram, então o p90 é uma referência de volume, sem ser o tamanho exato da frota.
- O teste da versão com o tempo usa o clima observado. Na operação seria a previsão do tempo, que também erra, e o erro do modelo tende a subir um pouco.
- A temperatura vem dividida por 41 (o Readme do conjunto diz isso) e foi multiplicada de volta para °C. As faixas de 0 a 5 °C e de 35 a 40 °C têm 4 e 1 dia, números instáveis.
- Chuva forte aparece em só 3 horas: está na tabela, mas não sustenta conclusão.
- As 165 horas que faltam ficam fora das médias.
- Chuva e menos aluguéis andam juntos nos dados; a base sozinha não permite separar o que é efeito do clima do que é efeito de outra coisa que mudou no mesmo dia.

## Para rodar

Python 3.9 ou mais novo, com pandas, numpy e matplotlib. Na pasta do projeto:

```
python -m pip install pandas numpy matplotlib
python -I analise.py
```

Na primeira vez o script baixa a base para `dados/`. Para baixar à mão (PowerShell):

```powershell
mkdir dados
curl.exe -L -o dados\bike_sharing.zip "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip"
```

Em poucos segundos saem as 10 consultas de [`sql/`](sql/) em CSV na pasta `resultados/`, os intervalos em `resultados/10_incerteza.csv` (semente fixa, então os números se repetem), os coeficientes, a previsão hora a hora do teste, os gráficos em [`graficos/`](graficos/) e o `painel.html`, montado a partir de `painel_modelo.html`. Depois, `python -I conferir_numeros.py` confere se cada número deste README e do painel existe nos arquivos de `resultados/`.

Feito com SQL (SQLite, CTE e funções de janela), Python (pandas, numpy, matplotlib), HTML, CSS e JavaScript. O código está sob a [licença MIT](LICENSE); os dados seguem a CC BY 4.0 dos autores.
