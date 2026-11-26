"""
Exploração inicial do arquivo datatran2026.csv (acidentes nas rodovias federais, 2026).

Como executar (a partir da pasta PROVA_DASHBORD):
    venv/bin/python explorar_datatran2026.py
"""

from pathlib import Path

import pandas as pd

# ------------------------------------------------------------------
# 0. Configurações de exibição do Pandas
# ------------------------------------------------------------------
pd.set_option("display.max_columns", None)  # mostra TODAS as colunas
pd.set_option("display.width", 250)         # largura máxima da linha no terminal

# Caminho do arquivo, montado a partir da pasta onde este script está
CAMINHO_ARQUIVO = Path(__file__).parent / "data" / "datatran2026.csv"

# ------------------------------------------------------------------
# 1. Carregar o arquivo
#    read_csv lê arquivos separados por vírgula/ponto e vírgula.
#    - sep=";"      o separador entre colunas é ponto e vírgula
#    - encoding     o arquivo usa latin1 para manter os acentos
#    - decimal=","  números decimais usam vírgula (ex.: -7,291548)
# ------------------------------------------------------------------
print(f"Carregando {CAMINHO_ARQUIVO.name} ...")
df = pd.read_csv(CAMINHO_ARQUIVO, sep=";", encoding="latin1", decimal=",")

# ------------------------------------------------------------------
# 2. Total de linhas e colunas
#    df.shape devolve (linhas, colunas)
# ------------------------------------------------------------------
linhas, colunas = df.shape
print("\n=== 2. TAMANHO DA TABELA ===")
print(f"Total de linhas : {linhas:,}".replace(",", "."))
print(f"Total de colunas: {colunas}")

# ------------------------------------------------------------------
# 3. Nomes das colunas e tipos de dados
#    df.dtypes mostra o tipo de cada coluna (texto, número inteiro, decimal...)
# ------------------------------------------------------------------
print("\n=== 3. COLUNAS E TIPOS DE DADOS ===")
print(df.dtypes.to_string())

# ------------------------------------------------------------------
# 4. Valores nulos/vazios por coluna
#    isnull() marca as células vazias com True; sum() conta os True de cada coluna
# ------------------------------------------------------------------
print("\n=== 4. VALORES NULOS POR COLUNA ===")
nulos = df.isnull().sum()
percentual = (nulos / linhas * 100).round(2)
resumo_nulos = pd.DataFrame({"qtd_nulos": nulos, "percentual_%": percentual})
print(resumo_nulos.to_string())

# ------------------------------------------------------------------
# 5. As 5 primeiras linhas, formatadas
#    head(5) pega as 5 primeiras; index=False esconde a numeração à esquerda
# ------------------------------------------------------------------
print("\n=== 5. PRIMEIRAS 5 LINHAS ===")
print(df.head(5).to_string(index=False))
