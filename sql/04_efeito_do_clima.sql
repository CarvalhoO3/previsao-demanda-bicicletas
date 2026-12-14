-- Pergunta: quanto o tempo ruim derruba a demanda?
-- Para comparar climas sem misturar efeito da hora (chuva de madrugada pesa menos),
-- compara cada hora com a média da MESMA hora e tipo de dia (janela AVG ... OVER).
-- indice = média de (aluguéis da hora / média da mesma hora e tipo de dia) x 100.
-- 100 = demanda normal; 60 = 40% abaixo do normal.
WITH comparada AS (
    SELECT
        clima, total,
        AVG(total) OVER (PARTITION BY dia_util, hora) AS normal_da_hora
    FROM horas
)
SELECT
    clima,
    CASE clima
        WHEN 1 THEN 'Limpo ou poucas nuvens'
        WHEN 2 THEN 'Neblina ou nublado'
        WHEN 3 THEN 'Chuva fraca ou neve fraca'
        WHEN 4 THEN 'Chuva forte, gelo ou neve'
    END                                               AS descricao,
    COUNT(*)                                          AS horas,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_horas,
    ROUND(AVG(total), 1)                              AS media_por_hora,
    ROUND(100.0 * AVG(total / normal_da_hora), 1)     AS indice_vs_normal
FROM comparada
GROUP BY clima
ORDER BY clima;
