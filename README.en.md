[Ler em português](README.md)

# Washington bike share: notebook of an hour-by-hour forecast

At 5 pm on working days the 2012 average was 656 rentals across the system, but on 1 in 10 days demand went above **886**. Planning by the average hides exactly those peak days. For the second question, forecasting tomorrow's total, the simplest rule (repeat last week) had **17.3%** error; my regression only beat it when it knew the day's weather (**16.8%**), and without the weather it had **28.9%**.

The sections follow the order in which I answered the questions. Each step is also in the [interactive dashboard](https://carvalhoo3.github.io/previsao-demanda-bicicletas/painel.html) (in Portuguese).

![Rentals per hour, working day and weekend](graficos/curva_por_hora.png)

## Can the data be trusted?

[Bike Sharing Dataset](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset), UCI Machine Learning Repository: Capital Bikeshare (Washington, DC) rentals by hour and day, 2011 and 2012, with weather. License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), as stated on the UCI page (checked on 14/12/2026). Citation: Fanaee-T and Gama (2013), Progress in Artificial Intelligence, [doi:10.1007/s13748-013-0040-3](https://doi.org/10.1007/s13748-013-0040-3).

The script stops if any check fails (totals, duplicates, hourly sums vs daily totals). There are 3,292,679 rentals in 17,379 hours over 731 days; 165 clock hours are missing. The worst day is 29/10/2012, with 23 of 24 hours empty: the day of Hurricane Sandy.

## What a day looks like

Working days have two peaks (8 am and 5 pm); weekends have a single hill peaking at 1 pm. In light rain an hour runs at 57.6% of the normal for that same hour, measured with a CTE and `AVG() OVER (PARTITION BY dia_util, hora)` in [`sql/04_efeito_do_clima.sql`](sql/04_efeito_do_clima.sql).

## A baseline before any model

The baseline, written in SQL, says an hour's demand equals the same hour one week earlier. Training: 2011 and H1 2012. Test: H2 2012. The model form (direct demand, log with Duan's factor, log without it) was chosen on a separate validation period before looking at the test; log with Duan won.

## Without the weather, the regression lost

| H2 2012 (test) | Last week | Regression with weather | Regression without weather |
|---|---:|---:|---:|
| WAPE per hour | 24.8% | 22.8% | 32.1% |
| WAPE per day | 17.3% | 16.8% | 28.9% |

The version without weather over-forecast the test period by 26.9% in total (14.2% with weather, 2.9% for last week): the trend learned in a year of 64.9% growth assumed the growth would continue.

## For the team that restocks the stations

Use the 90th percentile of rentals as the volume reference at peak hours (8 am, 5 pm and 6 pm on working days; 12 pm to 2 pm on weekends), restock before each peak, and use last week as the default forecast adjusted by the weather forecast. The data counts rentals for the whole system, not bikes per station, so the 90th percentile is a volume reference.

## How to run

```
python -m pip install pandas numpy matplotlib
python -I analise.py
```

The script downloads the data into `dados/` on the first run and writes `graficos/`, `resultados/` and `painel.html`. Built with SQL (SQLite, CTEs and window functions), Python (pandas, numpy, matplotlib), HTML, CSS and JavaScript.
