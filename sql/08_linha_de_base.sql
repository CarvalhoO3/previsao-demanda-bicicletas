-- Pergunta: quanto erra a previsão mais simples possível?
-- Linha de base ingênua: a demanda de uma hora é igual à da mesma hora na semana
-- anterior (7 dias antes). Junta a tabela com ela mesma, deslocando a data e hora.
-- Período de teste: 2º semestre de 2012. Horas sem registro 7 dias antes ficam
-- com base vazia e saem da comparação.
SELECT
    t.data_hora,
    t.data,
    t.hora,
    t.dia_util,
    t.total            AS real,
    a.total            AS linha_de_base
FROM horas AS t
LEFT JOIN horas AS a
       ON a.data_hora = datetime(t.data_hora, '-7 days')
WHERE t.data >= '2012-07-01'
ORDER BY t.data_hora;
