-- Pergunta: quanto a demanda cresceu de 2011 para 2012?
-- Aluguéis por mês e variação contra o mesmo mês do ano anterior (LAG por mês).
WITH mensal AS (
    SELECT
        ano, mes,
        SUM(total)        AS alugueis,
        SUM(registrados)  AS registrados,
        SUM(casuais)      AS casuais
    FROM dias
    GROUP BY ano, mes
)
SELECT
    ano, mes, alugueis, registrados, casuais,
    LAG(alugueis) OVER (PARTITION BY mes ORDER BY ano)          AS alugueis_ano_anterior,
    ROUND(100.0 * alugueis / LAG(alugueis) OVER (PARTITION BY mes ORDER BY ano) - 100, 1)
                                                                AS variacao_pct
FROM mensal
ORDER BY ano, mes;
