"""
Análise por tipo de evento - acidentes nas rodovias federais (datatran2026.csv).

Como o arquivo não tem a coluna 'evento', o tipo de evento é a 'causa_acidente'.
- Vítimas     = mortos + feridos (feridos já inclui leves e graves)
- Ocorrências = número de acidentes registrados

Como executar (a partir da pasta PROVA_DASHBORD):
    venv/bin/python analise_causas.py
"""

from pathlib import Path

import pandas as pd

pd.set_option("display.width", 200)
pd.set_option("display.max_colwidth", 80)

CAMINHO_ARQUIVO = Path(__file__).parent / "data" / "datatran2026.csv"
TOP_N_DESTAQUE = 3

# ------------------------------------------------------------------
# Carregar os dados
# dtype: 'id' e 'br' são identificadores, então ficam como texto
# ------------------------------------------------------------------
print(f"Carregando {CAMINHO_ARQUIVO.name} ...")
df = pd.read_csv(
    CAMINHO_ARQUIVO, sep=";", encoding="latin1", decimal=",",
    dtype={"id": str, "br": str},
)

# Vítimas = mortos + feridos. Ocorrências = cada linha é um acidente.
df["vitimas"] = df["mortos"] + df["feridos"]
df["ocorrencias"] = 1

# ------------------------------------------------------------------
# 1. Tipos únicos de evento (causas de acidente)
# ------------------------------------------------------------------
causas_unicas = sorted(df["causa_acidente"].dropna().unique())
print("\n=== 1. TIPOS ÚNICOS DE EVENTO (CAUSAS) ===")
for i, causa in enumerate(causas_unicas, start=1):
    print(f"{i:>2}. {causa}")
print(f"Total de tipos: {len(causas_unicas)}")

# ------------------------------------------------------------------
# 2. Soma de vítimas e de ocorrências por tipo de evento
#    groupby agrupa por causa; sum() soma cada coluna dentro do grupo
# ------------------------------------------------------------------
resumo = (
    df.groupby("causa_acidente", as_index=False)[["vitimas", "ocorrencias"]]
    .sum()
)

# ------------------------------------------------------------------
# 3. Ordenar do maior para o menor número de ocorrências
# ------------------------------------------------------------------
resumo = resumo.sort_values("ocorrencias", ascending=False).reset_index(drop=True)
resumo.index = resumo.index + 1  # ranking começando em 1

# ------------------------------------------------------------------
# 4. Tabela formatada (separador de milhar com ponto)
# ------------------------------------------------------------------
tabela = resumo.copy()
tabela["ocorrencias"] = tabela["ocorrencias"].map(lambda x: f"{x:,.0f}".replace(",", "."))
tabela["vitimas"] = tabela["vitimas"].map(lambda x: f"{x:,.0f}".replace(",", "."))
tabela.columns = ["Causa do acidente", "Vítimas", "Ocorrências"]

print("\n=== 2 e 3. VÍTIMAS E OCORRÊNCIAS POR CAUSA (2026) ===")
print(tabela.to_string())

# ------------------------------------------------------------------
# Destaque dos 3 tipos de maior volume
# ------------------------------------------------------------------
print(f"\n=== DESTAQUE: TOP {TOP_N_DESTAQUE} CAUSAS DE MAIOR VOLUME ===")
for posicao, linha in resumo.head(TOP_N_DESTAQUE).iterrows():
    print(
        f"★ {posicao}º  {linha['causa_acidente']}: "
        f"{linha['ocorrencias']:,.0f} ocorrências, "
        f"{linha['vitimas']:,.0f} vítimas".replace(",", ".")
    )
