-- Pergunta: em que horas a demanda de aluguéis aperta e pede reposição planejada?
-- Usa só o ano mais recente da base (o nível atual de demanda). Para cada hora e tipo
-- de dia: média, p90 (1 em cada 10 dias passou disso) e quanto a hora pesa sobre a média
-- das horas daquele tipo de dia. Hora de pico = média de pelo menos 2 vezes a média das
-- horas do tipo de dia. RANK ordena as horas pela média.
-- Atenção: são aluguéis iniciados no sistema inteiro; a base não mostra estoque por estação.
WITH ordenado AS (
    SELECT
        ano, dia_util, hora, total,
        ROW_NUMBER() OVER (PARTITION BY dia_util, hora ORDER BY total) AS posicao,
        COUNT(*)     OVER (PARTITION BY dia_util, hora)                AS n
    FROM horas
    WHERE ano = (SELECT MAX(ano) FROM horas)
),
por_hora AS (
    SELECT
        MAX(ano)                                                 AS ano,
        dia_util, hora,
        AVG(total)                                               AS media,
        MAX(CASE WHEN posicao = (9 * n + 9) / 10 THEN total END) AS p90,
        MAX(total)                                               AS maximo
    FROM ordenado
    GROUP BY dia_util, hora
)
SELECT
    ano,
    dia_util,
    hora,
    ROUND(media, 0)                                                   AS media,
    p90,
    maximo,
    ROUND(media / AVG(media) OVER (PARTITION BY dia_util), 2)         AS vezes_a_media,
    CASE WHEN media >= 2 * AVG(media) OVER (PARTITION BY dia_util)
         THEN 1 ELSE 0 END                                            AS pico,
    RANK() OVER (PARTITION BY dia_util ORDER BY media DESC)           AS posicao
FROM por_hora
ORDER BY dia_util DESC, hora;
