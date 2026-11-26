"""
Evolução mês a mês dos indicadores de acidentes nas rodovias federais (2026).

Fonte: data/datatran2026.csv (uma linha por acidente, 01/jan a 31/out de 2026).

Indicadores (equivalentes possíveis no arquivo da PRF):
- Ocorrências de trânsito : número de acidentes no mês
- Acidentes com mortos    : acidentes com vítimas fatais no mês
- Pessoas feridas         : soma da coluna 'feridos' no mês

Como executar (a partir da pasta PROVA_DASHBORD):
    venv/bin/python evolucao_mensal_2026.py
"""

from pathlib import Path

import pandas as pd

CAMINHO_ARQUIVO = Path(__file__).parent / "data" / "datatran2026.csv"


def carregar() -> pd.DataFrame:
    """Lê o CSV. 'id' e 'br' ficam como texto (são identificadores)."""
    return pd.read_csv(
        CAMINHO_ARQUIVO, sep=";", encoding="latin1", decimal=",",
        dtype={"id": str, "br": str},
    )


def evolucao_mensal(df: pd.DataFrame) -> pd.DataFrame:
    """Devolve uma tabela: linhas = meses, colunas = indicadores."""

    # --------------------------------------------------------------
    # 1. Converter data_inversa para datetime
    #    errors="coerce": datas inválidas viram NaT (vazio), sem parar o script.
    # --------------------------------------------------------------
    df = df.copy()
    df["data"] = pd.to_datetime(df["data_inversa"], errors="coerce")
    df = df[df["data"].notna()].copy()

    # Mês com o primeiro dia (ex.: 2026-03-01), usado para agrupar
    df["mes"] = df["data"].dt.to_period("M").dt.to_timestamp()

    # --------------------------------------------------------------
    # 2. Uma coluna por indicador, com o valor de cada linha (acidente)
    #    where(condição, 0) mantém o valor só quando a condição é verdadeira.
    # --------------------------------------------------------------
    df["Ocorrências de trânsito"] = 1  # cada linha é um acidente
    df["Acidentes com mortos"] = (df["mortos"] > 0).astype(int)
    df["Pessoas feridas"] = df["feridos"]
    indicadores = ["Ocorrências de trânsito", "Acidentes com mortos", "Pessoas feridas"]

    # --------------------------------------------------------------
    # 3. groupby("mes"): cria um grupo por mês e soma cada indicador dentro dele.
    #    O resultado tem uma linha por mês.
    # --------------------------------------------------------------
    soma_por_mes = df.groupby("mes")[indicadores].sum().reset_index()

    # --------------------------------------------------------------
    # 4. melt + pivot_table: monta a tabela final
    #    melt transforma as colunas de indicador em linhas (mês, indicador, valor).
    #    pivot_table faz o caminho inverso: meses nas linhas e indicadores nas colunas.
    #    aggfunc="sum" soma os valores que caírem na mesma célula.
    # --------------------------------------------------------------
    longo = soma_por_mes.melt(id_vars="mes", var_name="indicador", value_name="quantidade")
    tabela = longo.pivot_table(
        index="mes",
        columns="indicador",
        values="quantidade",
        aggfunc="sum",
        fill_value=0,
    )

    # Mostra todos os meses do período, do primeiro até o último mês com dados.
    # Assim, meses sem registros aparecem com zero, e não somem da tabela.
    meses = pd.date_range(tabela.index.min(), tabela.index.max(), freq="MS")
    tabela = tabela.reindex(meses, fill_value=0)
    tabela.index = tabela.index.strftime("%m/%Y")
    tabela.index.name = "Mês"
    return tabela[indicadores]


def main():
    if not CAMINHO_ARQUIVO.exists():
        print(f"Arquivo não encontrado: {CAMINHO_ARQUIVO}")
        return

    print("Carregando datatran2026.csv ...")
    tabela = evolucao_mensal(carregar())

    pd.set_option("display.width", 200)
    print("\n=== EVOLUÇÃO MENSAL (2026) ===")
    print(tabela.to_string())
    print("\nTotal no período:")
    print(tabela.sum().astype(int).to_string())


if __name__ == "__main__":
    main()
