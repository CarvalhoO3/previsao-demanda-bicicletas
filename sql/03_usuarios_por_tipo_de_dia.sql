-- Pergunta: quem usa a bicicleta em dia útil e quem usa no fim de semana?
-- Total por dia (tabela dias) de registrados (assinantes) e casuais (avulsos),
-- com a média diária e a parte de cada grupo.
SELECT
    dia_util,
    COUNT(*)                                          AS dias,
    ROUND(AVG(total), 0)                              AS media_dia_total,
    ROUND(AVG(registrados), 0)                        AS media_dia_registrados,
    ROUND(AVG(casuais), 0)                            AS media_dia_casuais,
    ROUND(100.0 * SUM(casuais) / SUM(total), 1)       AS pct_casuais
FROM dias
GROUP BY dia_util
ORDER BY dia_util DESC;
