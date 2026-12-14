"""
Confere se cada número citado no README.md, README.en.md e painel.html (e no linkedin.txt,
se existir) aparece nos arquivos de resultados/ gerados pelo analise.py.

Como rodar (depois do analise.py):  python -I conferir_numeros.py
Sai com código 1 e lista os números sem origem, se houver algum.
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PASTA = Path(__file__).resolve().parent
RESULTADOS = PASTA / "resultados"
# tabelas linha a linha (milhares de valores) ficam fora: casariam com qualquer número
FORA = {"previsao_teste.csv", "08_linha_de_base.csv"}
# números de contexto, que não são resultado: horas do dia, anos da base, percentis,
# nível de confiança, quantidade de modelos, divisor da temperatura descrito no Readme da base
CONTEXTO = set(range(0, 25)) | {30, 35, 40, 41, 90, 95, 100, 2011, 2012, 2013}
NUMERO = re.compile(r"(?<![\w/.,])-?\d+(?:[.,]\d+)*(?![\w/])")


def valores_resultados():
    valores = set()
    for arquivo in RESULTADOS.glob("*.csv"):
        if arquivo.name in FORA:
            continue
        df = pd.read_csv(arquivo, encoding="utf-8-sig")
        for v in df.select_dtypes("number").to_numpy().ravel():
            if pd.notna(v):
                valores.add(float(v))
    textos = json.loads((RESULTADOS / "numeros.json").read_text(encoding="utf-8"))["texto"]
    for texto in textos.values():
        for token in NUMERO.findall(str(texto)):
            valores.update(leituras(token, "pt"))
    return valores


def leituras(token, idioma):
    """Valores possíveis de um número escrito: 3.292.679 e 17,3 (pt); 3,292,679 e 17.3 (en)."""
    milhar, decimal = (".", ",") if idioma == "pt" else (",", ".")
    sinal = -1 if token.startswith("-") else 1
    t = token.lstrip("-")
    saida = set()
    if re.fullmatch(rf"\d{{1,3}}(?:\{milhar}\d{{3}})+", t):
        saida.add(sinal * float(t.replace(milhar, "")))
    if t.count(decimal) == 1 and milhar not in t:
        saida.add(sinal * float(t.replace(decimal, ".")))
    if t.isdigit():
        saida.add(sinal * float(t))
    return saida


def casa(valor, escrito, alvo):
    casas = len(escrito.split(",")[-1]) if "," in escrito and not re.search(r",\d{3}$", escrito) else 0
    if "." in escrito and not re.search(r"\.\d{3}($|[.,])", escrito):
        casas = len(escrito.split(".")[-1])
    return any(abs(round(v, casas) - valor) < 1e-9 or abs(round(abs(v), casas) - abs(valor)) < 1e-9
               for v in alvo)


class Texto(HTMLParser):
    """Texto visível do painel, sem <script> e <style>."""
    def __init__(self):
        super().__init__()
        self.partes, self.pular = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.pular += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.pular -= 1

    def handle_data(self, data):
        if not self.pular:
            self.partes.append(data)


def limpar_markdown(texto):
    texto = re.sub(r"```.*?```", " ", texto, flags=re.S)          # blocos de código
    texto = re.sub(r"\]\([^)]*\)", "]", texto)                    # destino dos links
    texto = re.sub(r"https?://\S+|doi:\S+|10\.\d{4,}/\S+", " ", texto)
    texto = re.sub(r"`[^`]*`", " ", texto)                        # nomes de arquivo
    texto = re.sub(r"\d{2}/\d{2}/\d{4}", " ", texto)              # datas
    return texto


def main():
    alvo = valores_resultados()
    fontes = {"README.md": ("pt", limpar_markdown((PASTA / "README.md").read_text(encoding="utf-8"))),
              "README.en.md": ("en", limpar_markdown((PASTA / "README.en.md").read_text(encoding="utf-8")))}
    leitor = Texto()
    leitor.feed((PASTA / "painel.html").read_text(encoding="utf-8"))
    fontes["painel.html"] = ("pt", limpar_markdown(" ".join(leitor.partes)))
    if (PASTA / "linkedin.txt").exists():
        fontes["linkedin.txt"] = ("pt", limpar_markdown((PASTA / "linkedin.txt").read_text(encoding="utf-8")))

    problemas = 0
    for nome, (idioma, texto) in fontes.items():
        conferidos = 0
        for token in NUMERO.findall(texto):
            valores = leituras(token, idioma)
            if not valores:
                continue
            if any(abs(v) in CONTEXTO for v in valores):
                continue
            conferidos += 1
            if not any(casa(v, token, alvo) for v in valores):
                problemas += 1
                trecho = texto[max(0, texto.find(token) - 40): texto.find(token) + 40].replace("\n", " ")
                print(f"  {nome}: {token} sem origem em resultados/  (...{trecho}...)")
        print(f"{nome}: {conferidos} números conferidos")
    if problemas:
        print(f"\n{problemas} número(s) sem origem.")
        sys.exit(1)
    print("\nTodos os números têm origem em resultados/.")


if __name__ == "__main__":
    main()
