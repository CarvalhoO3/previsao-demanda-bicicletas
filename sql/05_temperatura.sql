-- Pergunta: em que temperatura a demanda é maior?
-- Dias agrupados em faixas de 5 °C da temperatura média do dia (tabela dias).
-- A temperatura vem normalizada na base (dividida por 41); temp_c já está em °C.
-- CAST corta para o zero; somar 100 antes e tirar depois faz o arredondamento para baixo
-- (FLOOR) também com temperatura negativa.
SELECT
    CAST((temp_c + 100) / 5 AS INTEGER) * 5 - 100       AS faixa_de,
    CAST((temp_c + 100) / 5 AS INTEGER) * 5 - 95        AS faixa_ate,
    COUNT(*)                                          AS dias,
    ROUND(AVG(total), 0)                              AS media_dia_total,
    ROUND(AVG(registrados), 0)                        AS media_dia_registrados,
    ROUND(AVG(casuais), 0)                            AS media_dia_casuais
FROM dias
GROUP BY faixa_de
ORDER BY faixa_de;
