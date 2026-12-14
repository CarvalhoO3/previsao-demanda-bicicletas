[Ler em português](README.md)

# Washington bike share: notebook of an hour-by-hour forecast

The operating question: how many rentals to expect in the busiest hour, and can tomorrow's total be forecast better than by repeating last week?

At 5 pm on working days the 2012 average was 656 rentals across the system, but on 1 in 10 days demand went above **886** (95% interval: 856 to 901). Planning by the average hides exactly those peak days. For tomorrow's total, the simplest rule (repeat last week) had **17.26%** error and my regression, given the day's weather, **16.82%**. The 0.43 point gap has a 95% interval of -3.9 to 4.9 and p = 0.85: a tie. Without the weather the regression had **28.9%**, a clear loss (p < 0.01).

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

The version without weather over-forecast the test period by 26.9% in total (14.2% with weather, 2.9% for last week). My reading is that the trend learned in a year of 64.9% growth assumed the growth would continue; I did not test that on its own.

## Win or tie?

Six months of test data are not much to separate 16.8% from 17.3%. I resampled the 27 test weeks with replacement 10,000 times (block bootstrap; whole weeks, because neighbouring days have similar errors) and ran a sign-flip permutation test on the weekly error differences. Hour by hour, the regression with weather has 7.9% less error than last week (95% interval: -8.5% to 21.7%; p = 0.33), another tie. The p90 interval at 5 pm (856 to 901) comes from the same week-block bootstrap over the 53 weeks of 2012.

| Daily WAPE, test period | Value | 95% interval |
|---|---:|---:|
| Last week | 17.3% | 13.3% to 22.6% |
| Regression with weather | 16.8% | 13.2% to 21.7% |
| Regression without weather | 28.9% | 22.5% to 37.5% |
| Last week minus regression with weather | 0.43 pt | -3.9 to 4.9 (p = 0.85) |
| Regression without weather minus last week | 11.6 pt | 5.9 to 17.7 (p < 0.01) |

Results in [`resultados/10_incerteza.csv`](resultados/10_incerteza.csv).

## For the team that restocks the stations

Use the 90th percentile of rentals as the volume reference at peak hours (8 am, 5 pm and 6 pm on working days; 12 pm to 2 pm on weekends), restock before each peak, and use last week as the default forecast adjusted by the weather forecast. The data counts rentals for the whole system, not bikes per station, so the 90th percentile is a volume reference.

## Choices I made, including what failed

- I started with MAPE and dropped it: night hours with 1 or 2 rentals turn any miss into hundreds of percent. WAPE weights each hour by volume.
- Direct demand was my first model form and it lost on validation (32.3% WAPE against 18.7% for log with Duan). The form was fixed before opening the test period.
- The 165 missing hours stay out of the averages instead of being filled with estimates.

## What I would do next

- Replace observed weather with the previous evening's weather forecast, to measure the error operations would actually face.
- Try a damped trend or monthly refits, since the fixed trend was the weak point of the no-weather version.
- Redo the analysis with Capital Bikeshare's own trip data, which has start and end stations, to get to restocking per station.

## Limits

The data counts rentals started per hour across the whole system, not bikes per station. The weather version uses observed weather, so its real error would likely be a bit higher. Heavy rain shows up in only 3 hours. Rain and fewer rentals move together in the data, but this dataset alone cannot isolate the weather's effect.

## How to run

```
python -m pip install pandas numpy matplotlib
python -I analise.py
```

The script downloads the data into `dados/` on the first run and writes `graficos/`, `resultados/` and `painel.html`; the bootstrap uses a fixed seed, so numbers repeat. `python -I conferir_numeros.py` checks that every number in both READMEs and the dashboard exists in `resultados/`. Built with SQL (SQLite, CTEs and window functions), Python (pandas, numpy, matplotlib), HTML, CSS and JavaScript. Code under the [MIT license](LICENSE); data under the authors' CC BY 4.0.
