"""
Análise por tipo de evento - Banco VDE 2025 (Segurança Pública do Brasil).

Como executar (a partir da pasta projeto_vde_jp):
    venv/bin/python analise_eventos.py
"""

from pathlib import Path

import pandas as pd

pd.set_option("display.width", 200)

CAMINHO_ARQUIVO = Path(__file__).parent / "data" / "BancoVDE 2025.xlsx"
TOP_N_DESTAQUE = 3

print(f"Carregando {CAMINHO_ARQUIVO.name} ... (pode levar alguns minutos)")
df = pd.read_excel(CAMINHO_ARQUIVO)

# ------------------------------------------------------------------
# 1. Tipos únicos de evento
# ------------------------------------------------------------------
eventos_unicos = sorted(df["evento"].dropna().unique())
print("\n=== 1. TIPOS ÚNICOS DE EVENTO ===")
for i, evento in enumerate(eventos_unicos, start=1):
    print(f"{i:>2}. {evento}")
print(f"Total de tipos: {len(eventos_unicos)}")

# ------------------------------------------------------------------
# 2. Soma de vítimas e de ocorrências por evento
#    groupby agrupa as linhas pelo nome do evento;
#    sum() soma as colunas de cada grupo (ignora células vazias).
# ------------------------------------------------------------------
resumo = (
    df.groupby("evento")[["total_vitima", "total"]]
    .sum()
    .reset_index()
)

# ------------------------------------------------------------------
# 3. Ordenar do maior para o menor (pelo total de ocorrências)
# ------------------------------------------------------------------
resumo = resumo.sort_values("total", ascending=False).reset_index(drop=True)
resumo.index = resumo.index + 1  # ranking começando em 1

# ------------------------------------------------------------------
# 4. Tabela formatada com separador de milhar
# ------------------------------------------------------------------
tabela = resumo.copy()
tabela["total_vitima"] = tabela["total_vitima"].map(lambda x: f"{x:,.0f}".replace(",", "."))
tabela["total"] = tabela["total"].map(lambda x: f"{x:,.0f}".replace(",", "."))
tabela.columns = ["Evento", "Vítimas", "Ocorrências"]

print("\n=== 2 e 3. VÍTIMAS E OCORRÊNCIAS POR EVENTO (2025) ===")
print(tabela.to_string())

# ------------------------------------------------------------------
# Destaque dos 3 eventos de maior volume
# ------------------------------------------------------------------
print(f"\n=== DESTAQUE: TOP {TOP_N_DESTAQUE} EVENTOS DE MAIOR VOLUME ===")
for posicao, linha in resumo.head(TOP_N_DESTAQUE).iterrows():
    print(
        f"★ {posicao}º  {linha['evento']}: "
        f"{linha['total']:,.0f} ocorrências, "
        f"{linha['total_vitima']:,.0f} vítimas".replace(",", ".")
    )
