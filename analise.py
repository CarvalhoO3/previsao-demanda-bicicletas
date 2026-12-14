"""
Bicicletas compartilhadas em Washington (Capital Bikeshare, 2011 e 2012):
quantas bicicletas a operação precisa por hora e se dá para prever a demanda
de amanhã com erro aceitável.

O que faz:
1. Baixa a base da UCI para dados/ (se ainda não estiver lá), confere e grava
   as tabelas horas e dias num banco SQLite (dados/bicicletas.sqlite, recriado
   a cada execução).
2. Roda as consultas da pasta sql/ e salva cada resultado em resultados/.
3. Ajusta a previsão: linha de base ingênua (mesma hora da semana anterior,
   calculada em SQL) contra uma regressão linear feita com numpy.
   Treino: 2011 e 1º semestre de 2012. Teste: 2º semestre de 2012.
4. Gera os gráficos em graficos/, resultados/numeros.json,
   resultados/conclusoes.md e painel.html (a partir de painel_modelo.html).

Como rodar:  python -I analise.py
"""
import html
import json
import os
import sqlite3
import sys
import urllib.request
import zipfile
from pathlib import Path
from string import Template

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PASTA = Path(__file__).resolve().parent
DADOS = PASTA / "dados"
SQL = PASTA / "sql"
GRAFICOS = PASTA / "graficos"
RESULTADOS = PASTA / "resultados"
BANCO = DADOS / "bicicletas.sqlite"
URL = "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip"

INICIO_TESTE = "2012-07-01"   # teste: 2º semestre de 2012
INICIO_VALIDACAO = "2012-01-01"  # só para escolher a forma do modelo, antes do teste
# consultas que dependem da tabela previsoes (gravada depois do modelo)
DEPOIS_DO_MODELO = {"09_erro_dos_modelos"}

ESTACOES = {1: "primavera", 2: "verão", 3: "outono", 4: "inverno"}
CLIMAS = {1: "Limpo ou poucas nuvens", 2: "Neblina ou nublado",
          3: "Chuva fraca ou neve fraca", 4: "Chuva forte, gelo ou neve"}
TIPO_DIA = {1: "dia útil", 0: "fim de semana ou feriado"}
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()

TINTA = "#1C2B26"
PETROLEO = "#0E6B6B"
OCRE = "#C7861A"
CINZA = "#A3ABA4"
GRADE = "#E6E0D3"

plt.rcParams.update({
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#b0b8c1",
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 12,
    "text.color": TINTA,
    "axes.labelcolor": "#444444",
    "xtick.color": "#444444",
    "ytick.color": "#444444",
})


# ---------- formatação no padrão brasileiro ----------

def br(valor, casas=1):
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def inteiro(valor):
    return br(round(float(valor)), 0)


def milhoes(valor):
    return br(valor / 1e6, 2) + (" milhão" if valor < 2e6 else " milhões")


# ---------- 1. dados ----------

def baixar():
    DADOS.mkdir(exist_ok=True)
    if (DADOS / "hour.csv").exists() and (DADOS / "day.csv").exists():
        return
    arquivo = DADOS / "bike_sharing.zip"
    if not arquivo.exists():
        print(f"Baixando {URL}")
        parcial = DADOS / "bike_sharing.zip.part"
        with urllib.request.urlopen(URL, timeout=60) as resposta, open(parcial, "wb") as f:
            f.write(resposta.read())
        if not zipfile.is_zipfile(parcial):
            parcial.unlink()
            raise SystemExit("O download não é um zip válido. Tente de novo ou baixe à mão (veja o README).")
        os.replace(parcial, arquivo)
    with zipfile.ZipFile(arquivo) as z:
        for nome in ("hour.csv", "day.csv", "Readme.txt"):
            (DADOS / nome).write_bytes(z.read(nome))


def preparar(df):
    """Nomes em português e temperatura em °C (a base divide por 41; sensação por 50)."""
    df = df.rename(columns={
        "dteday": "data", "season": "estacao", "yr": "ano", "mnth": "mes", "hr": "hora",
        "holiday": "feriado", "weekday": "dia_semana", "workingday": "dia_util",
        "weathersit": "clima", "hum": "umidade", "windspeed": "vento",
        "casual": "casuais", "registered": "registrados", "cnt": "total"})
    df["ano"] = df["ano"] + 2011
    df["temp_c"] = (df["temp"] * 41).round(2)
    df["sensacao_c"] = (df["atemp"] * 50).round(2)
    return df.drop(columns=["instant", "temp", "atemp"])


def carregar_banco():
    baixar()
    horas = preparar(pd.read_csv(DADOS / "hour.csv"))
    dias = preparar(pd.read_csv(DADOS / "day.csv"))
    horas["data_hora"] = horas["data"] + " " + horas["hora"].map("{:02d}:00:00".format)

    soma_horas = horas.groupby("data")["total"].sum()
    conf = {
        "linhas_horas": len(horas),
        "linhas_dias": len(dias),
        "dif_total_horas": int((horas["total"] != horas["casuais"] + horas["registrados"]).sum()),
        "dif_total_dias": int((dias["total"] != dias["casuais"] + dias["registrados"]).sum()),
        "repetidas": int(horas["data_hora"].duplicated().sum()),
        "dif_soma_dia": int((soma_horas != dias.set_index("data")["total"].reindex(soma_horas.index)).sum()),
        "dias_sem_horas": int((~dias["data"].isin(soma_horas.index)).sum()),
    }
    print("Conferência dos dados")
    for chave, valor in conf.items():
        print(f"  {chave}: {valor}")
    # se alguma conferência falhar, a análise para aqui
    assert conf["dif_total_horas"] == 0 and conf["dif_total_dias"] == 0, "total != casuais + registrados"
    assert conf["repetidas"] == 0, "data e hora repetidas"
    assert conf["dif_soma_dia"] == 0 and conf["dias_sem_horas"] == 0, "soma das horas != total do dia"
    por_dia = horas.groupby("data").size()
    incompletos = por_dia[por_dia < 24]
    print(f"  dias com menos de 24 horas: {len(incompletos)}; horas faltando: {int((24 - incompletos).sum())}")
    print("  dias com mais horas faltando: "
          + ", ".join(f"{d} ({24 - n} h)" for d, n in incompletos.sort_values().head(5).items()))
    print(f"  temperatura entre {horas['temp_c'].min()} e {horas['temp_c'].max()} °C; "
          f"clima: {horas['clima'].value_counts().sort_index().to_dict()}")

    BANCO.unlink(missing_ok=True)
    con = sqlite3.connect(BANCO)
    horas.to_sql("horas", con, index=False)
    dias.to_sql("dias", con, index=False)
    con.commit()
    return con, horas, incompletos, conf


def rodar_consultas(con, resultados, depois=False):
    RESULTADOS.mkdir(exist_ok=True)
    for arquivo in sorted(SQL.glob("*.sql")):
        if (arquivo.stem in DEPOIS_DO_MODELO) != depois:
            continue
        df = pd.read_sql_query(arquivo.read_text(encoding="utf-8"), con)
        df.to_csv(RESULTADOS / f"{arquivo.stem}.csv", index=False, encoding="utf-8-sig")
        resultados[arquivo.stem] = df
        if arquivo.stem not in ("08_linha_de_base", "02_curva_por_estacao"):
            print(f"\n{arquivo.name}\n{df.to_string(index=False)}")
    return resultados


# ---------- 2. previsão ----------

INICIO = pd.Timestamp("2011-01-01")


def climatologia(treino, df):
    """Troca o tempo observado pelo tempo "esperado": média do mesmo mês e hora no treino
    (temperatura, umidade e a parte das horas com cada clima). É o que se sabe sem
    previsão do tempo, então serve para prever amanhã sem usar informação do futuro."""
    ref = treino.assign(**{f"clima_{c}": (treino["clima"] == c).astype(float) for c in (2, 3, 4)})
    medias = (ref.groupby(["mes", "hora"])[["temp_c", "umidade", "clima_2", "clima_3", "clima_4"]]
              .mean().reset_index())
    saida = df.drop(columns=["temp_c", "umidade"]).merge(medias, on=["mes", "hora"], how="left")
    assert saida[["temp_c", "umidade"]].notna().all().all(), "mês e hora sem referência no treino"
    return saida


def matriz(df):
    """Colunas do modelo, todas explicáveis:
    - uma coluna para cada hora em dia útil e outra em fim de semana/feriado (48):
      a curva típica de cada tipo de dia;
    - dia da semana (segunda a sábado; domingo é a referência);
    - clima 2, 3 e 4 (limpo é a referência);
    - temperatura e temperatura ao quadrado (frio e calor demais andam junto com menos aluguéis);
    - umidade;
    - tendência: dias desde 01/01/2011 (o sistema crescendo)."""
    colunas, nomes = [], []
    for util in (1, 0):
        for h in range(24):
            colunas.append(((df["dia_util"] == util) & (df["hora"] == h)).astype(float))
            nomes.append(f"hora {h:02d}h, {TIPO_DIA[util]}")
    for d, nome in zip(range(1, 7), ["segunda", "terça", "quarta", "quinta", "sexta", "sábado"]):
        colunas.append((df["dia_semana"] == d).astype(float))
        nomes.append(f"dia da semana: {nome}")
    for c in (2, 3, 4):
        # tempo observado: 0 ou 1; tempo esperado (climatologia): a parte das horas com esse clima
        colunas.append(df[f"clima_{c}"] if f"clima_{c}" in df else (df["clima"] == c).astype(float))
        nomes.append(f"clima: {CLIMAS[c].lower()}")
    colunas += [df["temp_c"], df["temp_c"] ** 2, df["umidade"],
                (pd.to_datetime(df["data"]) - INICIO).dt.days]
    nomes += ["temperatura (°C)", "temperatura ao quadrado", "umidade (0 a 1)", "tendência (por dia)"]
    return np.column_stack(colunas), nomes


def ajustar(treino, log):
    """Mínimos quadrados. No log, guarda o fator de Duan (média de e^resíduo no treino),
    que corrige o viés para baixo ao voltar do log para aluguéis."""
    y = np.log1p(treino["total"]) if log else treino["total"].astype(float)
    x, nomes = matriz(treino)
    coef, *_ = np.linalg.lstsq(x, y, rcond=None)
    duan = float(np.mean(np.exp(y - x @ coef))) if log else 1.0
    return coef, nomes, duan


def prever(modelo, df, log, corrigir=True):
    """No log, corrigir=True aplica o fator de Duan (prevê a média); corrigir=False volta
    direto do log (fica perto da mediana, que é o que o erro absoluto premia)."""
    coef, _, duan = modelo
    p = matriz(df)[0] @ coef
    if not log:
        return np.clip(p, 0, None)
    return np.clip(np.exp(p) * (duan if corrigir else 1.0) - 1, 0, None)


# formas testadas na validação: (log?, fator de Duan?)
FORMAS = {"direta": (False, False), "log com Duan": (True, True), "log sem Duan": (True, False)}


def wape(real, previsto):
    return 100 * np.abs(real - previsto).sum() / real.sum()


def modelar(horas, base):
    """Duas variantes, as duas comparadas com a linha de base:
    - sem saber o tempo: clima, temperatura e umidade trocados pela média do mesmo mês e
      hora no treino. É a previsão de amanhã honesta (não usa o tempo que ainda não aconteceu).
    - com o tempo observado: usa o tempo que de fato fez. É o teto: o melhor caso, com uma
      previsão do tempo perfeita.
    A forma (demanda direta, log com fator de Duan ou log sem ele) é escolhida na validação
    (treino 2011, valida no 1º semestre de 2012) pelo WAPE, antes de olhar o teste."""
    treino_val = horas[horas["data"] < INICIO_VALIDACAO]
    validacao = horas[(horas["data"] >= INICIO_VALIDACAO) & (horas["data"] < INICIO_TESTE)]
    treino = horas[horas["data"] < INICIO_TESTE]
    teste = horas[horas["data"] >= INICIO_TESTE].copy()
    variantes = {
        "modelo": lambda tr, df: climatologia(tr, df),    # sem saber o tempo
        "modelo_tempo": lambda tr, df: df,                  # com o tempo observado
    }
    info = {"horas_treino": len(treino), "horas_teste": len(teste), "validacao": {}}
    linhas_coef = []
    for nome, preparar_x in variantes.items():
        escolha = {}
        for forma, (log, corrigir) in FORMAS.items():
            m = ajustar(preparar_x(treino_val, treino_val), log)
            escolha[forma] = wape(validacao["total"].values,
                                  prever(m, preparar_x(treino_val, validacao), log, corrigir))
        forma = min(escolha, key=escolha.get)
        log, corrigir = FORMAS[forma]
        info["validacao"][nome] = {**escolha, "escolhida": forma}
        print(f"\nValidação {nome}: " + ", ".join(f"{f} {br(v)}%" for f, v in escolha.items())
              + f" -> {forma}")
        m = ajustar(preparar_x(treino, treino), log)
        # a ordem das linhas do teste se mantém no merge da climatologia
        teste[nome] = prever(m, preparar_x(treino, teste), log, corrigir).round(1)
        info[nome] = {"log": log, "forma": forma, "duan": m[2], "coefs": dict(zip(m[1], m[0]))}
        for variavel, coef in zip(m[1], m[0]):
            linhas_coef.append({"variante": nome, "variavel": variavel, "coeficiente": coef})

    prev = base.merge(teste[["data_hora", "modelo", "modelo_tempo"]], on="data_hora", how="left")
    prev.to_csv(RESULTADOS / "previsao_teste.csv", index=False, encoding="utf-8-sig")

    coefs = pd.DataFrame(linhas_coef)
    # leitura em % só onde ela faz sentido sozinha: clima (contra limpo) e tendência (por ano).
    # hora e dia da semana são colineares (dia útil sai do dia da semana), então não viram "efeito".
    clima = coefs["variavel"].str.startswith("clima:")
    tend = coefs["variavel"] == "tendência (por dia)"
    coefs["efeito_pct"] = np.nan
    coefs.loc[clima, "efeito_pct"] = (np.expm1(coefs.loc[clima, "coeficiente"]) * 100).round(1)
    coefs.loc[tend, "efeito_pct"] = (np.expm1(coefs.loc[tend, "coeficiente"] * 365) * 100).round(1)
    coefs["leitura"] = np.where(clima, "% contra tempo limpo, mesma hora",
                                np.where(tend, "% ao ano", "sem leitura isolada"))
    coefs.to_csv(RESULTADOS / "coeficientes_modelo.csv", index=False, encoding="utf-8-sig")
    return prev, info


# ---------- 2b. incerteza ----------

SEMENTE = 2012
REPETICOES = 10_000


def p90_posicao(valores):
    """Mesma regra do SQL: valor na posição ceil(0,9 * n) da lista ordenada."""
    v = np.sort(valores)
    return v[(9 * len(v) + 9) // 10 - 1]


def incerteza(prev, horas, ano_pico, hora_pico):
    """Intervalos de 95% por bootstrap e um teste para a comparação dos modelos.
    - Dias seguidos têm erros parecidos (uma semana chuvosa puxa vários dias), então o
      bootstrap sorteia semanas inteiras do teste, e não dias soltos.
    - Teste: troca de sinal por semana (permutação). Se os dois métodos fossem igualmente
      bons, a diferença de erro de cada semana teria a mesma chance de ser + ou -.
    - Vantagem por hora (redução do erro em %): mesmo sorteio de semanas, com o erro de cada hora.
    - p90 da hora de pico: bootstrap dos dias úteis do ano mais recente, também por semanas
      inteiras do calendário, pela mesma razão."""
    rng = np.random.default_rng(SEMENTE)
    comp = prev[prev[["linha_de_base", "modelo", "modelo_tempo"]].notna().all(axis=1)]
    d = comp.groupby("data")[["real", "linha_de_base", "modelo", "modelo_tempo"]].sum().reset_index()
    d["semana"] = (pd.to_datetime(d["data"]) - pd.to_datetime(d["data"].min())).dt.days // 7
    semanas = d["semana"].unique()
    real = d.groupby("semana")["real"].sum().reindex(semanas).values
    erro = {c: (d["real"] - d[c]).abs().groupby(d["semana"]).sum().reindex(semanas).values
            for c in ("linha_de_base", "modelo_tempo", "modelo")}
    sorteio = rng.integers(0, len(semanas), size=(REPETICOES, len(semanas)))
    soma_real = real[sorteio].sum(axis=1)
    boot = {c: 100 * e[sorteio].sum(axis=1) / soma_real for c, e in erro.items()}
    sinais = rng.choice([-1, 1], size=(REPETICOES, len(semanas)))

    def p_valor(dif):
        return float((np.abs(sinais @ dif) >= abs(dif.sum()) - 1e-9).mean())

    pontual = {c: 100 * e.sum() / real.sum() for c, e in erro.items()}
    linhas = []
    for c, nome in (("linha_de_base", "semana anterior"), ("modelo_tempo", "regressão com o tempo"),
                    ("modelo", "regressão sem o tempo")):
        lo, hi = np.percentile(boot[c], [2.5, 97.5])
        linhas.append({"medida": f"WAPE por dia: {nome}", "valor": pontual[c],
                       "ic95_de": lo, "ic95_ate": hi, "p_valor": np.nan})
    for a, b, nome in (("linha_de_base", "modelo_tempo", "semana anterior menos regressão com o tempo"),
                       ("modelo", "linha_de_base", "regressão sem o tempo menos semana anterior")):
        lo, hi = np.percentile(boot[a] - boot[b], [2.5, 97.5])
        linhas.append({"medida": f"diferença de WAPE por dia (pontos): {nome}",
                       "valor": pontual[a] - pontual[b], "ic95_de": lo, "ic95_ate": hi,
                       "p_valor": p_valor(erro[a] - erro[b])})

    pico = horas[(horas["ano"] == ano_pico) & (horas["dia_util"] == 1) & (horas["hora"] == hora_pico)]
    v = pico["total"].values
    semana_pico = ((pd.to_datetime(pico["data"]) - pd.Timestamp(f"{ano_pico}-01-01")).dt.days // 7).values
    blocos = [v[semana_pico == s] for s in np.unique(semana_pico)]
    sorteio_pico = rng.integers(0, len(blocos), size=(REPETICOES, len(blocos)))
    p90s = np.array([p90_posicao(np.concatenate([blocos[i] for i in linha])) for linha in sorteio_pico])
    lo, hi = np.percentile(p90s, [2.5, 97.5])
    linhas.append({"medida": f"p90 dos aluguéis às {hora_pico}h de dia útil em {ano_pico}",
                   "valor": float(p90_posicao(v)), "ic95_de": lo, "ic95_ate": hi, "p_valor": np.nan})

    # vantagem por hora: 1 - erro da regressão com o tempo / erro da semana anterior (MAE e WAPE
    # por hora dão a mesma razão, porque as horas comparadas são as mesmas)
    comp_semana = (pd.to_datetime(comp["data"]) - pd.to_datetime(d["data"].min())).dt.days // 7
    erro_h = {c: (comp["real"] - comp[c]).abs().groupby(comp_semana).sum().reindex(semanas).values
              for c in ("linha_de_base", "modelo_tempo")}
    boot_h = 100 * (1 - erro_h["modelo_tempo"][sorteio].sum(axis=1) / erro_h["linha_de_base"][sorteio].sum(axis=1))
    lo, hi = np.percentile(boot_h, [2.5, 97.5])
    linhas.append({"medida": "redução do erro por hora (%): regressão com o tempo contra semana anterior",
                   "valor": 100 * (1 - erro_h["modelo_tempo"].sum() / erro_h["linha_de_base"].sum()),
                   "ic95_de": lo, "ic95_ate": hi,
                   "p_valor": p_valor(erro_h["linha_de_base"] - erro_h["modelo_tempo"])})

    tabela = pd.DataFrame(linhas)
    tabela["semanas_ou_dias"] = [len(semanas)] * 5 + [len(blocos), len(semanas)]
    tabela.round(4).to_csv(RESULTADOS / "10_incerteza.csv", index=False, encoding="utf-8-sig")
    print(f"\nIncerteza ({REPETICOES} sorteios, semente {SEMENTE})\n{tabela.round(3).to_string(index=False)}")
    return tabela


# ---------- 3. gráficos ----------

def salvar(fig, nome):
    fig.tight_layout()
    fig.savefig(GRAFICOS / nome, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def eixo_limpo(ax):
    ax.grid(axis="y", color=GRADE)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: br(v, 0)))


def grafico_curva(curva, periodo):
    fig, eixos = plt.subplots(1, 2, figsize=(12, 4.4), sharey=True)
    for ax, util in zip(eixos, (1, 0)):
        c = curva[curva["dia_util"] == util]
        ax.fill_between(c["hora"], 0, c["media_registrados"], color=PETROLEO, alpha=0.9,
                        label="registrados")
        ax.fill_between(c["hora"], c["media_registrados"], c["media_total"], color=OCRE,
                        alpha=0.9, label="casuais")
        ax.plot(c["hora"], c["p90_total"], color=TINTA, linewidth=1.2, linestyle=(0, (3, 3)),
                label="p90 (1 em cada 10 dias passou disso)")
        ax.set_xticks(range(0, 24, 3))
        ax.set_xticklabels([f"{h}h" for h in range(0, 24, 3)])
        ax.set_xlim(0, 23)
        eixo_limpo(ax)
        ax.set_title(TIPO_DIA[util].capitalize(), fontsize=12)
    eixos[0].set_ylabel("aluguéis por hora (média)")
    eixos[1].legend(frameon=False, fontsize=9, loc="upper left")
    fig.suptitle(f"Aluguéis por hora do dia ({periodo}): dois picos em dia útil, um no fim de semana",
                 x=0.01, ha="left", fontsize=13, fontweight="bold")
    salvar(fig, "curva_por_hora.png")


def grafico_usuarios(usu):
    fig, ax = plt.subplots(figsize=(9, 3))
    y = range(len(usu))
    ax.barh(y, usu["media_dia_registrados"], color=PETROLEO, height=0.55, label="registrados")
    ax.barh(y, usu["media_dia_casuais"], left=usu["media_dia_registrados"], color=OCRE,
            height=0.55, label="casuais")
    for i, r in enumerate(usu.itertuples()):
        ax.text(r.media_dia_total, i, f"  {inteiro(r.media_dia_total)} por dia, "
                f"{br(r.pct_casuais)}% casuais", va="center", fontsize=9.5)
    ax.set_yticks(list(y))
    ax.set_yticklabels([TIPO_DIA[u].capitalize() for u in usu["dia_util"]])
    ax.invert_yaxis()
    ax.set_xlim(0, usu["media_dia_total"].max() * 1.6)
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(frameon=False, fontsize=9, loc="upper center", bbox_to_anchor=(0.5, 0), ncol=2)
    ax.set_title("Média de aluguéis por dia, por tipo de usuário")
    salvar(fig, "usuarios_por_tipo_de_dia.png")


def grafico_clima_temp(clima, temp):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw={"width_ratios": [1, 1.3]})
    nomes = [CLIMAS[c].replace(" ou ", "\nou ") for c in clima["clima"]]
    cores = [PETROLEO if v >= 100 else CINZA for v in clima["indice_vs_normal"]]
    topo1 = max(clima["indice_vs_normal"].max(), 100)
    a1.bar(range(len(clima)), clima["indice_vs_normal"], color=cores, width=0.6)
    for x, (v, h) in enumerate(zip(clima["indice_vs_normal"], clima["horas"])):
        a1.text(x, v + topo1 * 0.02, f"{br(v)}\n({inteiro(h)} h)", ha="center", fontsize=9,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.5))
    a1.axhline(100, color=TINTA, linewidth=1, linestyle=(0, (3, 3)))
    a1.set_xticks(range(len(clima)))
    a1.set_xticklabels(nomes, fontsize=8.5)
    a1.set_ylim(0, topo1 * 1.26)
    eixo_limpo(a1)
    a1.set_title("Demanda contra o normal da mesma hora\n(100 = normal)", fontsize=11.5)
    rot = [f"{a}-{b}" for a, b in zip(temp["faixa_de"], temp["faixa_ate"])]
    topo2 = temp["media_dia_total"].max()
    a2.bar(range(len(temp)), temp["media_dia_total"], color=PETROLEO, width=0.65)
    for x, (v, d) in enumerate(zip(temp["media_dia_total"], temp["dias"])):
        a2.text(x, v + topo2 * 0.01, f"{inteiro(v)}\n{d} {'dia' if d == 1 else 'dias'}",
                ha="center", fontsize=8.5)
    a2.set_xticks(range(len(temp)))
    a2.set_xticklabels(rot)
    a2.set_xlabel("temperatura média do dia (°C)")
    a2.set_ylim(0, topo2 * 1.25)
    eixo_limpo(a2)
    a2.set_title("Aluguéis por dia, por faixa de temperatura", fontsize=11.5)
    salvar(fig, "clima_e_temperatura.png")


def grafico_crescimento(mensal, ano_a, ano_b):
    fig, ax = plt.subplots(figsize=(10, 4))
    a = mensal[mensal["ano"] == ano_a].set_index("mes")["alugueis"].reindex(range(1, 13))
    b = mensal[mensal["ano"] == ano_b].set_index("mes")
    x = np.arange(12)
    ax.bar(x - 0.2, a.values, width=0.38, color=CINZA, label=str(ano_a))
    ax.bar(x + 0.2, b["alugueis"].reindex(range(1, 13)).values, width=0.38, color=PETROLEO, label=str(ano_b))
    topo = mensal["alugueis"].max()
    for mes, linha in b.iterrows():
        v = linha["variacao_pct"]
        if pd.notna(v):
            ax.text(mes - 1 + 0.2, linha["alugueis"] + topo * 0.012,
                    f"+{br(v, 0)}%" if v >= 0 else f"{br(v, 0)}%", ha="center", fontsize=8.5)
    ax.set_xticks(x)
    ax.set_xticklabels(MESES)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: br(v / 1000, 0) + " mil"))
    ax.set_ylim(0, topo * 1.15)
    ax.grid(axis="y", color=GRADE)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    ax.set_title(f"Aluguéis por mês (rótulo: variação de {ano_b} sobre {ano_a})")
    salvar(fig, "crescimento_mensal.png")


def desenhar_previsao(ax, diario, fino=False):
    datas = pd.to_datetime(diario["data"])
    ax.plot(datas, diario["linha_de_base"], color=OCRE, linewidth=1.1 if fino else 1.3,
            linestyle=(0, (4, 2)), label="semana anterior" if fino else "linha de base (mesmo dia da semana anterior)")
    ax.plot(datas, diario["modelo"], color=CINZA, linewidth=1.1 if fino else 1.3,
            label="modelo sem o tempo")
    ax.plot(datas, diario["modelo_tempo"], color=PETROLEO, linewidth=1.5 if fino else 1.8,
            label="modelo com o tempo")
    ax.plot(datas, diario["real"], color=TINTA, linewidth=1.4 if fino else 1.6, label="real")
    ax.grid(axis="y", color=GRADE)
    ax.set_axisbelow(True)
    ax.set_ylim(0, diario[["real", "modelo", "modelo_tempo", "linha_de_base"]].max().max() * 1.3)


def grafico_previsao(diario, rotulo_teste):
    fig, ax = plt.subplots(figsize=(12, 4.2))
    desenhar_previsao(ax, diario)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: br(v, 0)))
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%m/%Y"))
    ax.legend(frameon=False, fontsize=9, loc="upper left", ncol=4)
    ax.set_title(f"Aluguéis por dia no período de teste ({rotulo_teste}): real x previsto")
    salvar(fig, "real_x_previsto.png")


def imagem_linkedin(diario, t):
    """Imagem 1080 x 1350 para o post: o número principal e o gráfico que prova."""
    fig = plt.figure(figsize=(7.2, 9), dpi=150, facecolor="#F3EFE6")
    fig.text(0.07, 0.935, "Previsão da demanda de bicicletas compartilhadas", fontsize=13,
             fontweight="bold", color=TINTA)
    fig.text(0.07, 0.908, f"Washington, Capital Bikeshare · teste: {t['teste_rotulo']}",
             fontsize=10, color="#4C5A54")
    fig.text(0.07, 0.785, f"{t['d_wape_base']}%", fontsize=72, fontweight="bold", color=PETROLEO)
    fig.text(0.07, 0.74, "de erro ao repetir a semana anterior no total do dia", fontsize=14, color=TINTA)
    fig.text(0.07, 0.71, f"A regressão com o tempo do dia erra {t['d_wape_modelo_tempo']}%; "
             f"sem o tempo, {t['d_wape_modelo']}%.", fontsize=11, color="#4C5A54")
    ax = fig.add_axes([0.12, 0.2, 0.82, 0.44], facecolor="#FBF9F4")
    desenhar_previsao(ax, diario, fino=True)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: br(v / 1000, 0) + " mil"))
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%m/%y"))
    ax.legend(frameon=False, fontsize=9, loc="upper left", ncol=2)
    ax.set_title("Aluguéis por dia: real x previsto", fontsize=12)
    fig.text(0.07, 0.1, f"Teste no {t['teste_rotulo']}, que o modelo não viu.\n"
             "Regressão linear (numpy) + SQL (SQLite).", fontsize=10, color="#4C5A54")
    fig.text(0.07, 0.04, "Luan Carvalho · github.com/CarvalhoO3/previsao-demanda-bicicletas",
             fontsize=10.5, fontweight="bold", color=TINTA)
    fig.savefig(PASTA / "linkedin-imagem.png", dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


# ---------- 4. números e conclusões ----------

def data_br(iso):
    a, m, d = iso.split("-")
    return f"{d}/{m}/{a}"


def mes_ano(iso):
    a, m, _ = iso.split("-")
    return f"{MESES[int(m) - 1]}/{a}"


def lista_horas(hs):
    if not hs:
        return "nenhuma"
    return ", ".join(f"{x}h" for x in hs[:-1]) + (" e " if len(hs) > 1 else "") + f"{hs[-1]}h"


def linha_de(df, coluna, valor):
    """Uma linha pelo valor de uma coluna, com erro claro se ela não existir."""
    achou = df[df[coluna] == valor]
    if achou.empty:
        raise SystemExit(f"Resultado sem {coluna} = {valor}: confira a base e as consultas.")
    return achou.iloc[0]


def calcular_numeros(r, info, incompletos, conf, prev, horas):
    g = r["00_visao_geral"].iloc[0]
    curva = r["01_curva_por_hora"]
    usu = r["03_usuarios_por_tipo_de_dia"]
    clima = r["04_efeito_do_clima"]
    temp = r["05_temperatura"]
    mensal = r["06_crescimento_mensal"]
    picos = r["07_picos_reposicao"]
    erro = r["09_erro_dos_modelos"]

    util = curva[curva["dia_util"] == 1]
    fds = curva[curva["dia_util"] == 0]
    pico_tarde = util.loc[util["media_total"].idxmax()]
    manha = util[util["hora"] < 12]
    pico_manha = manha.loc[manha["media_total"].idxmax()]
    pico_fds = fds.loc[fds["media_total"].idxmax()]

    ano_pico = int(picos["ano"].max())
    pu = picos[picos["dia_util"] == 1]
    pf = picos[picos["dia_util"] == 0]
    maior_u = pu.loc[pu["media"].idxmax()]
    maior_f = pf.loc[pf["media"].idxmax()]

    anos = mensal.groupby("ano")["alugueis"].sum()
    ano_a, ano_b = int(anos.index.min()), int(anos.index.max())
    cresc = (anos[ano_b] / anos[ano_a] - 1) * 100
    var_b = mensal[(mensal["ano"] == ano_b) & mensal["variacao_pct"].notna()]
    todo_mes_cresceu = bool((var_b["variacao_pct"] > 0).all()) and len(var_b) == 12

    melhor_temp = temp.loc[temp["media_dia_total"].idxmax()]
    temp_validas = temp[temp["dias"] >= 10]
    melhor_valida = temp_validas.loc[temp_validas["media_dia_total"].idxmax()]
    pior_valida = temp_validas.loc[temp_validas["media_dia_total"].idxmin()]
    poucos_dias = temp[temp["dias"] < 10]

    h, d = linha_de(erro, "nivel", "hora"), linha_de(erro, "nivel", "dia")
    c_tempo = info["modelo_tempo"]["coefs"]
    chuva = "clima: chuva fraca ou neve fraca"
    forte = linha_de(clima, "clima", 4) if (clima["clima"] == 4).any() else None

    # dias com mais horas faltando (calculado, não digitado)
    piores = incompletos.sort_values().head(2)
    faltas = [f"{data_br(dia)} ({24 - n} das 24 horas)" for dia, n in piores.items()]

    teste_ini, teste_fim = r["08_linha_de_base"]["data"].min(), r["08_linha_de_base"]["data"].max()
    meses_teste = (int(teste_fim[:4]) - int(teste_ini[:4])) * 12 + int(teste_fim[5:7]) - int(teste_ini[5:7]) + 1
    val = info["validacao"]

    t = {
        "periodo": f"{mes_ano(g['primeiro_dia'])} a {mes_ano(g['ultimo_dia'])}",
        "primeiro_dia": data_br(g["primeiro_dia"]),
        "ultimo_dia": data_br(g["ultimo_dia"]),
        "ano_a": str(ano_a),
        "ano_b": str(ano_b),
        "alugueis": inteiro(g["alugueis"]),
        "alugueis_curto": milhoes(g["alugueis"]),
        "alugueis_mi": br(g["alugueis"] / 1e6, 2),
        "horas": inteiro(g["horas_registradas"]),
        "horas_faltando": inteiro(g["horas_faltando"]),
        "dias": inteiro(g["dias"]),
        "dias_incompletos": inteiro(len(incompletos)),
        "dias_mais_faltas": " e ".join(faltas),
        "conf_dif_total": str(conf["dif_total_horas"] + conf["dif_total_dias"]),
        "conf_repetidas": str(conf["repetidas"]),
        "conf_dif_soma_dia": str(conf["dif_soma_dia"]),
        "pct_registrados": br(g["pct_registrados"]),
        "alugueis_ano_a": milhoes(anos[ano_a]),
        "alugueis_ano_b": milhoes(anos[ano_b]),
        "crescimento": br(cresc),
        "var_mes_min": br(var_b["variacao_pct"].min()),
        "var_mes_min_mes": MESES[int(var_b.loc[var_b["variacao_pct"].idxmin(), "mes"]) - 1],
        "var_mes_max": br(var_b["variacao_pct"].max()),
        "var_mes_max_mes": MESES[int(var_b.loc[var_b["variacao_pct"].idxmax(), "mes"]) - 1],
        "todo_mes_frase": (f"Todo mês de {ano_b} superou o mesmo mês de {ano_a}."
                           if todo_mes_cresceu else
                           f"Nem todo mês de {ano_b} superou o mesmo mês de {ano_a}."),
        "pico_tarde_hora": f"{int(pico_tarde['hora'])}h",
        "pico_tarde_media": inteiro(pico_tarde["media_total"]),
        "pico_tarde_pct": br(pico_tarde["pct_do_dia"]),
        "pico_manha_hora": f"{int(pico_manha['hora'])}h",
        "pico_manha_media": inteiro(pico_manha["media_total"]),
        "pico_fds_hora": f"{int(pico_fds['hora'])}h",
        "pico_fds_media": inteiro(pico_fds["media_total"]),
        "media_dia_util": inteiro(linha_de(usu, "dia_util", 1)["media_dia_total"]),
        "media_dia_fds": inteiro(linha_de(usu, "dia_util", 0)["media_dia_total"]),
        "pct_casuais_util": br(linha_de(usu, "dia_util", 1)["pct_casuais"]),
        "pct_casuais_fds": br(linha_de(usu, "dia_util", 0)["pct_casuais"]),
        "casuais_util": inteiro(linha_de(usu, "dia_util", 1)["media_dia_casuais"]),
        "casuais_fds": inteiro(linha_de(usu, "dia_util", 0)["media_dia_casuais"]),
        "clima_nublado_indice": br(linha_de(clima, "clima", 2)["indice_vs_normal"]),
        "clima_chuva_indice": br(linha_de(clima, "clima", 3)["indice_vs_normal"]),
        "clima_chuva_queda": br(100 - linha_de(clima, "clima", 3)["indice_vs_normal"]),
        "clima_chuva_pct_horas": br(linha_de(clima, "clima", 3)["pct_horas"]),
        "clima_forte_horas": inteiro(forte["horas"]) if forte is not None else "0",
        "temp_melhor": f"{int(melhor_valida['faixa_de'])} a {int(melhor_valida['faixa_ate'])} °C",
        "temp_melhor_media": inteiro(melhor_valida["media_dia_total"]),
        "temp_pior": f"{int(pior_valida['faixa_de'])} a {int(pior_valida['faixa_ate'])} °C",
        "temp_pior_media": inteiro(pior_valida["media_dia_total"]),
        "temp_poucos_dias": "; ".join(f"{int(x.faixa_de)} a {int(x.faixa_ate)} °C com {x.dias} "
                                       f"{'dia' if x.dias == 1 else 'dias'}" for x in poucos_dias.itertuples()) or "nenhuma",
        "temp_maior_geral_igual": "sim" if melhor_temp["faixa_de"] == melhor_valida["faixa_de"] else "não",
        "ano_pico": str(ano_pico),
        "picos_util": lista_horas(pu[pu["pico"] == 1]["hora"].tolist()),
        "picos_fds": lista_horas(pf[pf["pico"] == 1]["hora"].tolist()),
        "pu_hora": f"{int(maior_u['hora'])}h",
        "pu_media": inteiro(maior_u["media"]),
        "pu_p90": inteiro(maior_u["p90"]),
        "pu_max": inteiro(maior_u["maximo"]),
        "pu_manha_p90": inteiro(linha_de(pu, "hora", int(pico_manha["hora"]))["p90"]),
        "pf_hora": f"{int(maior_f['hora'])}h",
        "pf_media": inteiro(maior_f["media"]),
        "pf_p90": inteiro(maior_f["p90"]),
        "teste_rotulo": f"{mes_ano(teste_ini)} a {mes_ano(teste_fim)}",
        "teste_meses": str(meses_teste),
        "teste_dias": inteiro(d["casos"]),
        "horas_treino": inteiro(info["horas_treino"]),
        "horas_teste": inteiro(info["horas_teste"]),
        "horas_comparadas": inteiro(h["casos"]),
        "dias_comparados": inteiro(d["casos"]),
        "val_sem_direta": br(val["modelo"]["direta"]),
        "val_sem_log_duan": br(val["modelo"]["log com Duan"]),
        "val_sem_log": br(val["modelo"]["log sem Duan"]),
        "val_com_direta": br(val["modelo_tempo"]["direta"]),
        "val_com_log_duan": br(val["modelo_tempo"]["log com Duan"]),
        "val_com_log": br(val["modelo_tempo"]["log sem Duan"]),
        "forma_sem": info["modelo"]["forma"],
        "forma_com": info["modelo_tempo"]["forma"],
        "duan_com": br(info["modelo_tempo"]["duan"], 3),
        "ef_chuva": br(-np.expm1(c_tempo[chuva]) * 100) if info["modelo_tempo"]["log"] else "",
        "ef_tendencia_ano": br(np.expm1(c_tempo["tendência (por dia)"] * 365) * 100)
                             if info["modelo_tempo"]["log"] else "",
    }
    for nivel, linha, inteiro_ou_dec in (("h", h, lambda v: br(v)), ("d", d, inteiro)):
        t[f"{nivel}_media"] = inteiro_ou_dec(linha["media_real"])
        for chave, coluna in (("base", "linha_de_base"), ("modelo", "modelo"), ("modelo_tempo", "modelo_tempo")):
            t[f"{nivel}_mae_{chave}"] = inteiro_ou_dec(linha[f"mae_{coluna}"])
            t[f"{nivel}_wape_{chave}"] = br(linha[f"wape_{coluna}"])
            t[f"{nivel}_mape_{chave}"] = br(linha[f"mape_{coluna}"])
        t[f"{nivel}_melhora"] = br(linha["melhora_modelo_pct"])
        t[f"{nivel}_melhora_tempo"] = br(linha["melhora_modelo_tempo_pct"])
    # quanto da vantagem sobre a linha de base vem de saber o tempo
    t["d_ganho_tempo_pp"] = br(d["wape_modelo"] - d["wape_modelo_tempo"])
    t["d_vantagem_pp"] = br(d["wape_linha_de_base"] - d["wape_modelo"])
    # viés: soma prevista contra soma real no teste, nas horas comparadas
    comp = prev[prev[["linha_de_base", "modelo", "modelo_tempo"]].notna().all(axis=1)]
    for chave, coluna in (("base", "linha_de_base"), ("modelo", "modelo"), ("modelo_tempo", "modelo_tempo")):
        v = (comp[coluna].sum() / comp["real"].sum() - 1) * 100
        t[f"d_vies_{chave}"] = ("+" if v >= 0 else "") + br(v)
    sem_bate_base = d["wape_modelo"] < d["wape_linha_de_base"]
    t["sem_tempo_frase"] = ("erra menos que a linha de base" if sem_bate_base
                            else "não erra menos que a linha de base")

    inc = incerteza(prev, horas, ano_pico, int(maior_u["hora"])).set_index("medida")
    linhas_inc = inc.index.tolist()
    for chave, posicao in (("ic_base", 0), ("ic_tempo", 1), ("ic_sem", 2)):
        x = inc.iloc[posicao]
        t[f"{chave}_de"], t[f"{chave}_ate"] = br(x["ic95_de"]), br(x["ic95_ate"])
    for chave, posicao in (("dif_tempo", 3), ("dif_sem", 4)):
        x = inc.iloc[posicao]
        t[f"{chave}"] = br(x["valor"])
        t[f"{chave}_de"], t[f"{chave}_ate"] = br(x["ic95_de"]), br(x["ic95_ate"])
        t[f"{chave}_p"] = ("= " + br(x["p_valor"], 2)) if x["p_valor"] >= 0.01 else "< 0,01"
    x = inc.iloc[5]
    t["pu_p90_de"], t["pu_p90_ate"] = inteiro(x["ic95_de"]), inteiro(x["ic95_ate"])
    t["ic_semanas"] = str(int(inc.iloc[0]["semanas_ou_dias"]))
    t["ic_semanas_pico"] = str(int(x["semanas_ou_dias"]))
    x = inc.iloc[6]
    assert linhas_inc[6].startswith("redução do erro por hora"), "ordem inesperada em 10_incerteza"
    t["h_melhora_tempo_de"], t["h_melhora_tempo_ate"] = br(x["ic95_de"]), br(x["ic95_ate"])
    t["h_melhora_tempo_p"] = ("= " + br(x["p_valor"], 2)) if x["p_valor"] >= 0.01 else "< 0,01"
    # com duas casas, para a diferença bater com a conta de quem lê
    t["d_wape_base_2"] = br(inc.iloc[0]["valor"], 2)
    t["d_wape_modelo_tempo_2"] = br(inc.iloc[1]["valor"], 2)
    t["dif_tempo_2"] = br(inc.iloc[3]["valor"], 2)
    t["ic_repeticoes"] = inteiro(REPETICOES)
    assert linhas_inc[5].startswith("p90"), "ordem inesperada em 10_incerteza"
    empate = inc.iloc[3]["ic95_de"] < 0 < inc.iloc[3]["ic95_ate"]
    t["dif_tempo_leitura"] = "inclui o zero: na prática, empate" if empate else "não inclui o zero"

    conclusoes = [
        f"Volume: {t['alugueis']} aluguéis em {t['dias']} dias ({t['periodo']}), "
        f"{t['pct_registrados']}% deles feitos por usuários registrados. "
        f"A demanda passou de {t['alugueis_ano_a']} em {ano_a} para {t['alugueis_ano_b']} em {ano_b}, "
        f"alta de {t['crescimento']}%; mês a mês, a variação foi de {t['var_mes_min']}% "
        f"({t['var_mes_min_mes']}) a {t['var_mes_max']}% ({t['var_mes_max_mes']}).",
        f"Dois padrões de dia: em dia útil há dois picos, {t['pico_manha_hora']} "
        f"(média de {t['pico_manha_media']} aluguéis) e {t['pico_tarde_hora']} "
        f"(média de {t['pico_tarde_media']}, {t['pico_tarde_pct']}% do dia); pelo horário, o "
        f"provável é ida e volta do trabalho. No fim de semana e feriado a curva vira um morro só, "
        f"com pico às {t['pico_fds_hora']} (média de {t['pico_fds_media']}).",
        f"Quem usa: os casuais são {t['pct_casuais_util']}% dos aluguéis em dia útil "
        f"e {t['pct_casuais_fds']}% no fim de semana ou feriado (média de {t['casuais_util']} "
        f"contra {t['casuais_fds']} por dia). O dia útil tem média de {t['media_dia_util']} "
        f"aluguéis e o fim de semana, {t['media_dia_fds']}.",
        f"Clima e temperatura: comparando cada hora com o normal da mesma hora, a chuva fraca "
        f"deixa a demanda em {t['clima_chuva_indice']}% do normal ({t['clima_chuva_queda']}% "
        f"a menos) e o tempo nublado em {t['clima_nublado_indice']}%. Entre as faixas de "
        f"temperatura com 10 dias ou mais, a de {t['temp_melhor']} tem a maior média "
        f"({t['temp_melhor_media']} aluguéis por dia) e a de {t['temp_pior']}, a menor "
        f"({t['temp_pior_media']}).",
        f"Horas de pico em {ano_pico} (média de pelo menos 2 vezes a média das horas): "
        f"{t['picos_util']} em dia útil e {t['picos_fds']} no fim de semana ou feriado. "
        f"Às {t['pu_hora']} de dia útil a média foi de {t['pu_media']} aluguéis no sistema "
        f"inteiro e em 1 de cada 10 dias passou de {t['pu_p90']}. É uma referência para planejar "
        f"a reposição; a base não mostra o estoque de cada estação.",
        f"Previsão ({t['teste_rotulo']}, teste): repetir a semana anterior erra o total de "
        f"aluguéis do dia em {t['d_wape_base']}% (WAPE; {t['d_mae_base']} aluguéis por dia). "
        f"A regressão com o tempo observado do dia erra {t['d_wape_modelo_tempo']}% "
        f"({t['d_mae_modelo_tempo']} por dia) e, sem saber o tempo, {t['d_wape_modelo']}% "
        f"({t['d_mae_modelo']}), e assim {t['sem_tempo_frase']}. Por hora, o WAPE é "
        f"{t['h_wape_modelo_tempo']}% com o tempo, {t['h_wape_modelo']}% sem o tempo e "
        f"{t['h_wape_base']}% na linha de base. As duas versões previram demais no teste "
        f"(soma da previsão contra a real: {t['d_vies_modelo_tempo']}% com o tempo e "
        f"{t['d_vies_modelo']}% sem ele; {t['d_vies_base']}% na linha de base), o que combina com uma "
        f"tendência que supõe o crescimento continuando.",
        f"Incerteza (bootstrap de {t['ic_semanas']} semanas do teste, intervalo de 95%): a "
        f"semana anterior erra {t['d_wape_base']}% ({t['ic_base_de']}% a {t['ic_base_ate']}%) e a "
        f"regressão com o tempo, {t['d_wape_modelo_tempo']}% ({t['ic_tempo_de']}% a "
        f"{t['ic_tempo_ate']}%). A vantagem da regressão é de {t['dif_tempo_2']} ponto "
        f"({t['dif_tempo_de']} a {t['dif_tempo_ate']}; p {t['dif_tempo_p']} no teste de troca de "
        f"sinal por semana). Sem o tempo, a regressão erra {t['dif_sem']} pontos a mais que a "
        f"semana anterior ({t['dif_sem_de']} a {t['dif_sem_ate']}; p {t['dif_sem_p']}). O p90 das "
        f"{t['pu_hora']} de dia útil fica entre {t['pu_p90_de']} e {t['pu_p90_ate']} aluguéis "
        f"(bootstrap de {t['ic_semanas_pico']} semanas de {ano_pico}). Por hora, a regressão com o "
        f"tempo erra {t['h_melhora_tempo']}% menos que a semana anterior ({t['h_melhora_tempo_de']}% "
        f"a {t['h_melhora_tempo_ate']}%; p {t['h_melhora_tempo_p']}).",
    ]
    return t, conclusoes


# ---------- 5. painel ----------

def registros(df):
    return json.loads(df.to_json(orient="records"))


def gerar_painel(t, conclusoes, r, prev):
    curva = r["01_curva_por_hora"]
    est = r["02_curva_por_estacao"]
    prev = prev[prev["linha_de_base"].notna()].copy()
    # dias do teste, cada um com as 24 horas (null onde a hora falta)
    dias_teste = []
    for data, grupo in prev.groupby("data"):
        g = grupo.set_index("hora").reindex(range(24))
        lista = lambda col: [None if pd.isna(v) else int(round(float(v))) for v in g[col]]
        dias_teste.append({"d": data, "u": int(grupo["dia_util"].iloc[0]), "r": lista("real"),
                           "b": lista("linha_de_base"), "m": lista("modelo"), "t": lista("modelo_tempo")})
    dados = {
        "curvas": {
            "todas": registros(curva[["dia_util", "hora", "media_total", "media_registrados",
                                      "media_casuais", "p90_total", "pct_do_dia", "dias_observados"]]),
            "estacoes": registros(est),
        },
        "estacoes": ESTACOES,
        "usuarios": registros(r["03_usuarios_por_tipo_de_dia"]),
        "clima": registros(r["04_efeito_do_clima"]),
        "temperatura": registros(r["05_temperatura"]),
        "mensal": registros(r["06_crescimento_mensal"]),
        "picos": registros(r["07_picos_reposicao"]),
        "erro": registros(r["09_erro_dos_modelos"]),
        "teste": dias_teste,
    }
    valores = {chave: html.escape(str(valor)) for chave, valor in t.items()}
    for n, c in enumerate(conclusoes, start=1):
        valores[f"achado{n}"] = html.escape(c)
    # "</" e "<!--" escapados para o JSON não fechar nem confundir a tag <script>
    valores["dados_json"] = (json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
                             .replace("</", "<\\/").replace("<!--", "<\\!--"))
    modelo = Template((PASTA / "painel_modelo.html").read_text(encoding="utf-8"))
    (PASTA / "painel.html").write_text(modelo.substitute(valores), encoding="utf-8")


def main():
    GRAFICOS.mkdir(exist_ok=True)
    con, horas, incompletos, conf = carregar_banco()
    r = rodar_consultas(con, {})

    prev, info = modelar(horas, r["08_linha_de_base"])
    prev.to_sql("previsoes", con, index=False)
    rodar_consultas(con, r, depois=True)
    con.close()

    t, conclusoes = calcular_numeros(r, info, incompletos, conf, prev, horas)
    completos = prev[prev[["linha_de_base", "modelo", "modelo_tempo"]].notna().all(axis=1)]
    diario = completos.groupby("data")[["real", "linha_de_base", "modelo", "modelo_tempo"]].sum().reset_index()
    grafico_curva(r["01_curva_por_hora"], t["periodo"])
    grafico_usuarios(r["03_usuarios_por_tipo_de_dia"])
    grafico_clima_temp(r["04_efeito_do_clima"], r["05_temperatura"])
    grafico_crescimento(r["06_crescimento_mensal"], int(t["ano_a"]), int(t["ano_b"]))
    grafico_previsao(diario, t["teste_rotulo"])

    (RESULTADOS / "numeros.json").write_text(
        json.dumps({"texto": t, "conferencias": conf, "conclusoes": conclusoes},
                   ensure_ascii=False, indent=2),
        encoding="utf-8")
    (RESULTADOS / "conclusoes.md").write_text(
        "\n".join(f"{i}. {c}" for i, c in enumerate(conclusoes, start=1)) + "\n",
        encoding="utf-8")
    gerar_painel(t, conclusoes, r, prev)
    imagem_linkedin(diario, t)

    print("\nConclusões")
    for i, c in enumerate(conclusoes, start=1):
        print(f"  {i}. {c}")
    print("\nPronto: graficos/, resultados/, painel.html e linkedin-imagem.png atualizados.")


if __name__ == "__main__":
    main()
