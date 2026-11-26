"""
Exploração inicial do Banco VDE 2025 (Segurança Pública do Brasil).

Como executar (a partir da pasta projeto_vde_jp):
    venv/bin/python explorar_dados.py
"""

from pathlib import Path

import pandas as pd

# ------------------------------------------------------------------
# 0. Configurações de exibição do Pandas
# ------------------------------------------------------------------
pd.set_option("display.max_columns", None)  # mostra TODAS as colunas
pd.set_option("display.width", 200)         # largura máxima da linha no terminal

# Caminho do arquivo, montado a partir da pasta onde este script está
CAMINHO_ARQUIVO = Path(__file__).parent / "data" / "BancoVDE 2025.xlsx"

# ------------------------------------------------------------------
# 1. Carregar o arquivo
# ------------------------------------------------------------------
print(f"Carregando {CAMINHO_ARQUIVO.name} ... (pode levar alguns segundos)")
df = pd.read_excel(CAMINHO_ARQUIVO)

# ------------------------------------------------------------------
# 2. Total de linhas e colunas
# ------------------------------------------------------------------
linhas, colunas = df.shape
print("\n=== 2. TAMANHO DA TABELA ===")
print(f"Total de linhas : {linhas:,}".replace(",", "."))
print(f"Total de colunas: {colunas}")

# ------------------------------------------------------------------
# 3. Nomes das colunas e tipos de dados
# ------------------------------------------------------------------
print("\n=== 3. COLUNAS E TIPOS DE DADOS ===")
print(df.dtypes.to_string())

# ------------------------------------------------------------------
# 4. Valores nulos/vazios por coluna
# ------------------------------------------------------------------
print("\n=== 4. VALORES NULOS POR COLUNA ===")
nulos = df.isnull().sum()
percentual = (nulos / linhas * 100).round(2)
resumo_nulos = pd.DataFrame({"qtd_nulos": nulos, "percentual_%": percentual})
print(resumo_nulos.to_string())

# ------------------------------------------------------------------
# 5. As 5 primeiras linhas, formatadas
# ------------------------------------------------------------------
print("\n=== 5. PRIMEIRAS 5 LINHAS ===")
print(df.head(5).to_string(index=False))
