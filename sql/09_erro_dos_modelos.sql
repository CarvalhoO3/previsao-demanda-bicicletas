-- Pergunta: os modelos erram menos que a linha de base?
-- Roda depois que o analise.py grava a tabela previsoes (teste: 2º semestre de 2012).
-- Duas variantes do modelo:
--   modelo       = sem saber o tempo (média do mesmo mês e hora no treino): a previsão de amanhã honesta;
--   modelo_tempo = com o tempo observado: o teto, como se a previsão do tempo fosse perfeita.
-- Só entram horas que têm as três previsões, para a comparação ser justa.
-- MAE   = erro absoluto médio (aluguéis por hora ou por dia).
-- WAPE  = soma dos erros absolutos / soma da demanda real (erro em % do volume).
-- MAPE  = média dos erros percentuais; nas horas de madrugada, com 1 ou 2 aluguéis,
--         qualquer erro vira centenas de %, por isso o WAPE é a régua principal.
-- O nível "dia" soma as horas de cada dia antes de medir: é a previsão de amanhã.
WITH horaria AS (
    SELECT 'hora' AS nivel, real, linha_de_base, modelo, modelo_tempo
    FROM previsoes
    WHERE linha_de_base IS NOT NULL AND modelo IS NOT NULL AND modelo_tempo IS NOT NULL
),
diaria AS (
    SELECT 'dia' AS nivel, SUM(real) AS real, SUM(linha_de_base) AS linha_de_base,
           SUM(modelo) AS modelo, SUM(modelo_tempo) AS modelo_tempo
    FROM previsoes
    WHERE linha_de_base IS NOT NULL AND modelo IS NOT NULL AND modelo_tempo IS NOT NULL
    GROUP BY data
),
juntas AS (SELECT * FROM horaria UNION ALL SELECT * FROM diaria)
SELECT
    nivel,
    COUNT(*)                                                           AS casos,
    ROUND(AVG(real), 1)                                                AS media_real,
    ROUND(AVG(ABS(real - linha_de_base)), 1)                           AS mae_linha_de_base,
    ROUND(AVG(ABS(real - modelo)), 1)                                  AS mae_modelo,
    ROUND(AVG(ABS(real - modelo_tempo)), 1)                            AS mae_modelo_tempo,
    ROUND(100.0 * SUM(ABS(real - linha_de_base)) / SUM(real), 1)       AS wape_linha_de_base,
    ROUND(100.0 * SUM(ABS(real - modelo)) / SUM(real), 1)              AS wape_modelo,
    ROUND(100.0 * SUM(ABS(real - modelo_tempo)) / SUM(real), 1)        AS wape_modelo_tempo,
    ROUND(100.0 * AVG(ABS(real - linha_de_base) / NULLIF(real, 0)), 1) AS mape_linha_de_base,
    ROUND(100.0 * AVG(ABS(real - modelo) / NULLIF(real, 0)), 1)        AS mape_modelo,
    ROUND(100.0 * AVG(ABS(real - modelo_tempo) / NULLIF(real, 0)), 1)  AS mape_modelo_tempo,
    ROUND(100.0 * (1 - AVG(ABS(real - modelo)) / AVG(ABS(real - linha_de_base))), 1)
                                                                       AS melhora_modelo_pct,
    ROUND(100.0 * (1 - AVG(ABS(real - modelo_tempo)) / AVG(ABS(real - linha_de_base))), 1)
                                                                       AS melhora_modelo_tempo_pct
FROM juntas
GROUP BY nivel
ORDER BY nivel DESC;
