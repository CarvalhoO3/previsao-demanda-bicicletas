-- Pergunta: qual o tamanho da base e da operação?
-- Totais dos dois anos: aluguéis, horas registradas, horas que faltam no relógio
-- e a média de aluguéis por hora. Cada linha da tabela horas é uma hora do dia.
SELECT
    COUNT(*)                                                    AS horas_registradas,
    (julianday(MAX(data)) - julianday(MIN(data)) + 1) * 24      AS horas_no_periodo,
    (julianday(MAX(data)) - julianday(MIN(data)) + 1) * 24
        - COUNT(*)                                              AS horas_faltando,
    COUNT(DISTINCT data)                                        AS dias,
    MIN(data)                                                   AS primeiro_dia,
    MAX(data)                                                   AS ultimo_dia,
    SUM(total)                                                  AS alugueis,
    SUM(registrados)                                            AS registrados,
    SUM(casuais)                                                AS casuais,
    ROUND(100.0 * SUM(registrados) / SUM(total), 1)             AS pct_registrados,
    ROUND(AVG(total), 1)                                        AS media_por_hora,
    MAX(total)                                                  AS maior_hora
FROM horas;
