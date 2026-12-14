-- Pergunta: a curva por hora muda com a estação do ano?
-- Média de aluguéis por hora para cada combinação de estação, tipo de dia e hora.
-- Estação conforme a base: 1 primavera, 2 verão, 3 outono, 4 inverno
-- (hemisfério norte; a base marca a troca perto dos solstícios e equinócios).
-- É esta tabela que alimenta o filtro do painel.
SELECT
    estacao,
    dia_util,
    hora,
    COUNT(*)                     AS dias_observados,
    ROUND(AVG(total), 1)         AS media_total,
    ROUND(AVG(registrados), 1)   AS media_registrados,
    ROUND(AVG(casuais), 1)       AS media_casuais
FROM horas
GROUP BY estacao, dia_util, hora
ORDER BY estacao, dia_util DESC, hora;
