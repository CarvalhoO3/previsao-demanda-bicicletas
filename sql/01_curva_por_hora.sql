-- Pergunta: como a demanda se espalha pelas horas em dia útil e em fim de semana/feriado?
-- Média de aluguéis por hora do dia, separada em registrados e casuais, nos dois anos.
-- O percentil 90 (p90) é o valor que a demanda passou em 1 de cada 10 dias naquela hora:
-- é calculado com ROW_NUMBER e COUNT como funções de janela, porque o SQLite não tem
-- função de percentil. p90 = valor na posição ceil(0,9 * n) da lista ordenada.
WITH ordenado AS (
    SELECT
        dia_util, hora, total, registrados, casuais,
        ROW_NUMBER() OVER (PARTITION BY dia_util, hora ORDER BY total) AS posicao,
        COUNT(*)     OVER (PARTITION BY dia_util, hora)                AS n
    FROM horas
)
SELECT
    dia_util,
    hora,
    n                                                       AS dias_observados,
    ROUND(AVG(total), 1)                                    AS media_total,
    ROUND(AVG(registrados), 1)                              AS media_registrados,
    ROUND(AVG(casuais), 1)                                  AS media_casuais,
    MAX(CASE WHEN posicao = (9 * n + 9) / 10 THEN total END) AS p90_total,
    -- parte da demanda do dia que cai nesta hora
    ROUND(100.0 * SUM(total) / SUM(SUM(total)) OVER (PARTITION BY dia_util), 1) AS pct_do_dia
FROM ordenado
GROUP BY dia_util, hora
ORDER BY dia_util DESC, hora;
