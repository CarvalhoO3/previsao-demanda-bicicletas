[Read in English](README.en.md)

# Bicicletas compartilhadas: quantas por hora, e dá para prever amanhã?

**Pergunta de negócio:** quantas bicicletas a operação de um sistema de bicicletas compartilhadas precisa ter disponíveis em cada hora, e dá para prever a demanda do dia seguinte com erro aceitável?

**Resultado em 30 segundos**

- Às 17h de dia útil a média de 2012 foi 656 aluguéis, mas em 1 de cada 10 dias a demanda passou de **886**. Planejar pela média deixa esses dias sem bicicleta.
- Para prever o total do dia seguinte, repetir a semana anterior errou **17,3%** (WAPE). Uma regressão linear com o tempo do dia errou **16,8%**; sem saber o tempo, errou 28,9%.
- Com chuva fraca, a hora fica em **57,6%** do normal da mesma hora (42,4% a menos).

**[Ver o painel interativo](https://carvalhoo3.github.io/previsao-demanda-bicicletas/painel.html)**

![Aluguéis por hora em dia útil e fim de semana](graficos/curva_por_hora.png)

## O que eu faria com isso

1. **Ter bicicleta para o p90 nas horas de pico.** Em 2012 as horas de pico foram 8h, 17h e 18h em dia útil e 12h, 13h e 14h no fim de semana ou feriado. Às 17h de dia útil o p90 foi 886 aluguéis; às 8h, 754; às 13h do fim de semana, 686.
2. **Repor antes do pico, em horário diferente conforme o dia.** Em dia útil, deixar as estações cheias antes das 8h e antes das 17h. No fim de semana a curva é um morro só, então a reposição vai até o fim da manhã.
3. **Usar a semana anterior como previsão padrão e corrigir pelo tempo.** A regra "igual à semana passada" já erra pouco no total do dia (17,3%). A regressão só passou à frente quando recebeu o tempo do dia, e por pouco: 16,8% no dia e 22,8% por hora, contra 24,8% da semana anterior. Dia de chuva fraca pede menos reposição e é bom para puxar manutenção.
4. **Revisar a tendência de crescimento antes de confiar nela.** A demanda cresceu 64,9% de 2011 para 2012, e o modelo aprendeu esse ritmo. No 2º semestre de 2012 as duas versões da regressão previram demais (soma 14,2% acima da real com o tempo, 26,9% sem ele), enquanto a semana anterior ficou 2,9% acima.

## Dados

- **Fonte:** [Bike Sharing Dataset](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset), UCI Machine Learning Repository (DOI [10.24432/C5W894](https://doi.org/10.24432/C5W894)). São os aluguéis da Capital Bikeshare (Washington, EUA) somados por hora (`hour.csv`) e por dia (`day.csv`), com clima e calendário.
- **Licença:** Creative Commons Attribution 4.0 International ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), conforme a [página do conjunto na UCI](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset) (conferida em 14/12/2026). Uso livre com crédito.
- **Citação pedida pelos autores:** Fanaee-T, Hadi, and Gama, Joao. "Event labeling combining ensemble detectors and background knowledge". *Progress in Artificial Intelligence* (2013), pp. 1-15, Springer. [doi:10.1007/s13748-013-0040-3](https://doi.org/10.1007/s13748-013-0040-3).
- **Período:** 01/01/2011 a 31/12/2012. 17.379 horas com registro em 731 dias; faltam 165 horas no relógio (76 dias têm menos de 24 horas). O dia com mais falta é 29/10/2012, com 23 das 24 horas faltando, data do furacão Sandy.
- **Colunas usadas:** data, hora, estação, dia útil, dia da semana, clima (4 níveis), temperatura, umidade, aluguéis de usuários registrados (assinantes), casuais e total.

A base bruta fica fora do repositório, em `dados/`; o `analise.py` baixa da UCI se ela não estiver lá. Ficam versionados só os resultados.

## O que foi feito

1. **Conferência:** o script confere se total = registrados + casuais (0 diferenças), se há data e hora repetida (0), se a soma das horas bate com o total do dia (0 dias com diferença) e quantas horas faltam. Se uma conferência falhar, ele para.
2. **10 consultas SQL comentadas** na pasta [`sql/`](sql/), rodadas no SQLite:
   - `00_visao_geral.sql`: totais, horas que faltam, parte de registrados
   - `01_curva_por_hora.sql`: média e p90 por hora, em dia útil e fim de semana (p90 com `ROW_NUMBER` e `COUNT` em janela)
   - `02_curva_por_estacao.sql`: a mesma curva por estação do ano, para o filtro do painel
   - `03_usuarios_por_tipo_de_dia.sql`: registrados x casuais por tipo de dia
   - `04_efeito_do_clima.sql`: demanda de cada clima contra o normal da mesma hora
   - `05_temperatura.sql`: aluguéis por dia em faixas de 5 °C
   - `06_crescimento_mensal.sql`: cada mês de 2012 contra o mesmo mês de 2011 (`LAG`)
   - `07_picos_reposicao.sql`: horas de pico de 2012, com média, p90, máximo e `RANK`
   - `08_linha_de_base.sql`: a previsão ingênua, juntando cada hora com a mesma hora 7 dias antes
   - `09_erro_dos_modelos.sql`: MAE, WAPE e MAPE da linha de base e dos modelos, por hora e por dia
3. **Previsão em Python (numpy):** regressão linear por mínimos quadrados, testada contra o dado real. Treino em 2011 e no 1º semestre de 2012; teste no 2º semestre de 2012, que o modelo não viu.
4. **Gráficos** em [`graficos/`](graficos/) (matplotlib) e **painel interativo** [`painel.html`](painel.html), gerado pelo `analise.py` a partir de `painel_modelo.html`: escolha dia útil ou fim de semana e a estação do ano para ver a curva por hora, compare real x previsto dia a dia ou hora a hora numa semana do teste e ordene a tabela de horas de pico. Sem JavaScript, a página mostra as imagens e os números.
5. Os resultados de cada consulta ficam em CSV em `resultados/`; os números do texto, em `resultados/numeros.json`; os coeficientes, em `resultados/coeficientes_modelo.csv`; e a previsão hora a hora do teste, em `resultados/previsao_teste.csv`.

## SQL em destaque

**CTE com função de janela.** Chuva de madrugada derruba pouco porque quase ninguém pedala de madrugada. Para comparar climas de forma justa, cada hora é comparada com a média da mesma hora e tipo de dia (`sql/04_efeito_do_clima.sql`, resumido):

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

Resultado: com chuva fraca, a hora fica em 57,6% do normal; com tempo nublado, em 95,4%.

**LAG para comparar com o ano anterior** (`sql/06_crescimento_mensal.sql`, resumido):

```sql
WITH mensal AS (
    SELECT ano, mes, SUM(total) AS alugueis
    FROM dias
    GROUP BY ano, mes
)
SELECT
    ano, mes, alugueis,
    ROUND(100.0 * alugueis / LAG(alugueis) OVER (PARTITION BY mes ORDER BY ano) - 100, 1)
        AS variacao_pct
FROM mensal
ORDER BY ano, mes;
```

Resultado: todo mês de 2012 superou o mesmo mês de 2011, com alta de 41,3% (jun) a 157,4% (mar).

## A previsão (estatística)

- **Linha de base:** a demanda de uma hora é igual à da mesma hora na semana anterior. Feita em SQL (`08_linha_de_base.sql`).
- **Regressão linear:** uma coluna para cada hora em dia útil e em fim de semana (a curva típica), dia da semana, clima, temperatura e temperatura ao quadrado (frio e calor demais derrubam), umidade e uma tendência (dias desde o início, porque o sistema cresce). A regressão prevê o logaritmo da demanda, então cada coeficiente vira um efeito em %: na versão com o tempo, chuva fraca reduz a demanda prevista em 46,2% e a tendência soma 63,9% ao ano.
- **Duas versões:** com o tempo observado do dia (o melhor caso, como se a previsão do tempo acertasse) e sem o tempo (no lugar dele, a média do mesmo mês e hora no treino). A segunda é a previsão possível para quem não tem previsão do tempo.
- **Escolha da forma antes do teste:** prever o logaritmo ou a demanda direta? A escolha foi feita numa validação separada, treinando só com 2011 e medindo no 1º semestre de 2012. Na versão com o tempo, o WAPE foi 18,7% em log contra 32,3% na demanda direta. Só depois o modelo foi treinado de novo e medido no teste.

| No 2º semestre de 2012 | Semana anterior | Regressão com o tempo | Regressão sem o tempo |
|---|---:|---:|---:|
| Erro médio por hora (MAE) | 63,2 bicicletas | 58,2 bicicletas | 81,7 bicicletas |
| WAPE por hora | 24,8% | 22,8% | 32,1% |
| Erro médio por dia (MAE) | 1.036 aluguéis | 1.010 aluguéis | 1.734 aluguéis |
| WAPE por dia (previsão de amanhã) | 17,3% | 16,8% | 28,9% |

Em português simples: com o tempo do dia, a regressão erra 7,9% menos que a semana anterior por hora e 2,5% menos no total do dia. Sem o tempo, ela erra mais que a regra simples, porque a tendência aprendida em 2011 e no começo de 2012 empurrou a previsão para cima. Foram comparadas 4.337 horas e 184 dias (horas sem registro 7 dias antes ficam fora).

![Real x previsto no período de teste](graficos/real_x_previsto.png)

## Cuidados nas contas

- **WAPE como régua principal.** O MAPE (média dos erros em %) explode nas horas de madrugada, com 1 ou 2 aluguéis: um erro pequeno em bicicletas vira um erro enorme em %. Ele fica nas tabelas (44,1% por hora na versão com o tempo, 26,5% por dia), mas a régua é o WAPE, que divide o erro total pela demanda total.
- **Tempo observado no teste.** A versão com o tempo usa o clima que de fato aconteceu. Numa operação de verdade seria a previsão do tempo, que também erra; o erro dela tende a ser um pouco maior.
- **Aluguéis, não bicicletas paradas.** A base conta aluguéis iniciados em cada hora no sistema inteiro. Ela não diz quantas bicicletas estavam em cada estação nem de onde para onde foram; o p90 por hora é uma referência, não o tamanho exato da frota.
- **Temperatura.** A base guarda a temperatura dividida por 41 (o Readme do conjunto diz isso); aqui ela foi multiplicada de volta para °C. As faixas de 0 a 5 °C e de 35 a 40 °C têm 4 e 1 dia: números instáveis.
- **Chuva forte** aparece em só 3 horas. O número existe na tabela, mas não sustenta conclusão.
- **Horas que faltam** (165) não entram nas médias. Na comparação das previsões, uma hora sem a semana anterior sai de todas as colunas, para a disputa ser justa.
- Os números mostram associação, não causa.

## Conclusões

Números gerados pelo `analise.py` (também em `resultados/conclusoes.md`):

1. Volume: 3.292.679 aluguéis em 731 dias (jan/2011 a dez/2012), 81,2% deles feitos por usuários registrados. A demanda passou de 1,24 milhão em 2011 para 2,05 milhões em 2012, alta de 64,9%; mês a mês, a variação foi de 41,3% (jun) a 157,4% (mar).
2. Dois padrões de dia: em dia útil há dois picos, 8h (média de 477 aluguéis) e 17h (média de 525, 11,4% do dia); pelo horário, o provável é ida e volta do trabalho. No fim de semana e feriado a curva vira um morro só, com pico às 13h (média de 373).
3. Quem usa: os casuais são 13,2% dos aluguéis em dia útil e 31,7% no fim de semana ou feriado (média de 607 contra 1.371 por dia). O dia útil tem média de 4.585 aluguéis e o fim de semana, 4.330.
4. Clima e temperatura: comparando cada hora com o normal da mesma hora, a chuva fraca deixa a demanda em 57,6% do normal (42,4% a menos) e o tempo nublado em 95,4%. Entre as faixas de temperatura com 10 dias ou mais, a de 25 a 30 °C tem a maior média (5.718 aluguéis por dia) e a de 5 a 10 °C, a menor (1.695).
5. Horas de pico em 2012 (média de pelo menos 2 vezes a média das horas): 8h, 17h e 18h em dia útil e 12h, 13h e 14h no fim de semana ou feriado. Às 17h de dia útil a média foi de 656 aluguéis no sistema inteiro e em 1 de cada 10 dias passou de 886. É uma referência para planejar a reposição; a base não mostra o estoque de cada estação.
6. Previsão (jul/2012 a dez/2012, teste): repetir a semana anterior erra o total de aluguéis do dia em 17,3% (WAPE; 1.036 aluguéis por dia). A regressão com o tempo observado do dia erra 16,8% (1.010 por dia) e, sem saber o tempo, 28,9% (1.734), ou seja, não erra menos que a linha de base. Por hora, o WAPE é 22,8% com o tempo, 32,1% sem o tempo e 24,8% na linha de base. As duas versões previram demais no teste (soma da previsão contra a real: +14,2% com o tempo e +26,9% sem ele; +2,9% na linha de base), porque a tendência supõe que o crescimento continua.

## Como rodar

Precisa de Python 3.9 ou mais novo, com pandas, numpy e matplotlib:

```
python -m pip install pandas numpy matplotlib
```

Depois, dentro da pasta do projeto:

```
python -I analise.py
```

Na primeira vez o script baixa a base da UCI para `dados/`. Se preferir baixar à mão (PowerShell):

```powershell
mkdir dados
curl.exe -L -o dados\bike_sharing.zip "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip"
```

O comando gera `graficos/`, `resultados/` e `painel.html` em poucos segundos. O `-I` faz o Python ignorar pacotes instalados só para o seu usuário; se aparecer "No module named pandas", use um ambiente virtual ou rode sem o `-I`.

## Ferramentas

SQL (SQLite, com CTE e funções de janela), Python (pandas, numpy, matplotlib), HTML, CSS e JavaScript.
