"""
Gera a versão estática do dashboard COM FILTROS, em um único arquivo HTML,
pronta para publicar no GitHub Pages (pasta docs/).

Como executar (a partir da pasta PROVA_DASHBORD):
    venv/bin/python exportar_html.py

Resultado: docs/index.html
- Abre direto no navegador, sem precisar do Django.
- Os dados vão dentro da página, em formato compacto, e os filtros
  (estado, classificação e mês) são calculados no navegador em JavaScript.
- Precisa de internet para carregar Tailwind, Plotly.js e o mapa de fundo.

Como funciona a compactação:
- Textos que se repetem (estado, causa, município...) viram um número (código),
  e a lista de nomes vai uma vez só em "dim" (dimensões).
- Latitude/longitude vão como inteiros (x 10.000), com 4 casas (~10 m).
"""

import base64
import os
from pathlib import Path

import django

# Prepara o Django para usar o template e as funções de views.py
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

import pandas as pd  # noqa: E402
from django.template.loader import render_to_string  # noqa: E402

from dashboard import paginas, views  # noqa: E402

PASTA = Path(__file__).parent
PASTA_SAIDA = PASTA / "docs"
ARQUIVO_SAIDA = PASTA_SAIDA / "index.html"


def codificar(serie: pd.Series, ordem: list) -> list:
    """Troca cada texto pelo seu código (posição na lista 'ordem')."""
    posicao = {valor: i for i, valor in enumerate(ordem)}
    return [posicao[v] for v in serie]


def montar_dados() -> dict:
    """Monta o dicionário com os dados compactados que vai dentro da página."""
    df = views._carregar_dados().copy()
    df["causa_acidente"] = df["causa_acidente"].fillna("Não informado")
    df["mun"] = df["municipio"].str.title() + " (" + df["uf"] + ")"

    # Listas de nomes (dimensões): cada código aponta para uma posição aqui
    dim = {
        "ufs": sorted(df["uf"].unique()),
        "classificacoes": sorted(df["classificacao_acidente"].unique()),
        "meses": sorted(df["mes"].unique()),
        "causas": sorted(df["causa_acidente"].unique()),
        "municipios": sorted(df["mun"].unique()),
        "brs": sorted(df["br"].unique(), key=lambda b: (len(b), b)),
        # Página 2 (Quando e como)
        "tipos": sorted(df["tipo_acidente"].unique()),
        "climas": sorted(df["condicao_metereologica"].unique()),
        "fases": sorted(df["fase_dia"].unique()),
        "diasRotulo": views.DIAS_ROTULO,
        # Páginas 3 a 7
        "usos": sorted(df["uso_solo"].unique()),
        "pistas": sorted(df["tipo_pista"].unique()),
        "tracados": sorted(df["tracado_via"].unique()),
        "regionais": sorted(df["regional"].unique()),
        "delegacias": sorted(df["delegacia"].unique()),
        "fatores": paginas.FATORES,
    }
    # Fator de cada causa, na mesma ordem de dim["causas"]
    dim["fatorDaCausa"] = [paginas.FATOR_DA_CAUSA.get(c, "Outros") for c in dim["causas"]]

    # Colunas (uma lista por coluna, todas do mesmo tamanho)
    col = {
        "uf": codificar(df["uf"], dim["ufs"]),
        "cls": codificar(df["classificacao_acidente"], dim["classificacoes"]),
        "mes": codificar(df["mes"], dim["meses"]),
        "causa": codificar(df["causa_acidente"], dim["causas"]),
        "mun": codificar(df["mun"], dim["municipios"]),
        "br": codificar(df["br"], dim["brs"]),
        "km": df["km_int"].tolist(),  # km arredondado (o mesmo usado nos trechos)
        "mortos": df["mortos"].astype(int).tolist(),
        "feridos": df["feridos"].astype(int).tolist(),
        "pessoas": df["pessoas"].astype(int).tolist(),
        "veiculos": df["veiculos"].astype(int).tolist(),
        "lat": (df["latitude"] * 1e4).round(0).astype(int).tolist(),
        "lon": (df["longitude"] * 1e4).round(0).astype(int).tolist(),
        # Página 2: dia da semana (0 = segunda), hora (0-23), tipo, clima e fase do dia
        "dia": df["dia_num"].astype(int).tolist(),
        "hora": df["hora"].astype(int).tolist(),
        "tipo": codificar(df["tipo_acidente"], dim["tipos"]),
        "clima": codificar(df["condicao_metereologica"], dim["climas"]),
        "fase": codificar(df["fase_dia"], dim["fases"]),
        # Páginas 3 a 7
        "uso": codificar(df["uso_solo"], dim["usos"]),
        "pista": codificar(df["tipo_pista"], dim["pistas"]),
        "tracado": codificar(df["tracado_via"], dim["tracados"]),
        "regional": codificar(df["regional"], dim["regionais"]),
        "delegacia": codificar(df["delegacia"], dim["delegacias"]),
        "leves": df["feridos_leves"].astype(int).tolist(),
        "graves": df["feridos_graves"].astype(int).tolist(),
        "ilesos": df["ilesos"].astype(int).tolist(),
        "ignorados": df["ignorados"].astype(int).tolist(),
    }

    # Paleta: as mesmas cores de views.py
    paleta = {
        "superficie": views.SUPERFICIE, "tinta1": views.TINTA_1, "tinta2": views.TINTA_2,
        "tinta3": views.TINTA_3, "grade": views.GRADE, "eixo": views.EIXO,
        "serie1": views.COR_UNICA, "barraClara": views.COR_BARRA_CLARA, "destaque": views.COR_DESTAQUE,
        "indicador": views.COR_INDICADOR, "gravidade": views.COR_GRAVIDADE,
        "escalaAzul": views.ESCALA_AZUL, "piora": views.COR_PIORA, "melhora": views.COR_MELHORA,
    }

    return {
        "dim": dim,
        "col": col,
        "estados": views._nomes_estados(),
        "centros": {s: [round(a, 3), round(b, 3)] for s, (a, b) in views._centros_estados().items()},
        "geojson": views._carregar_geojson(),
        "paleta": paleta,
        "paginas": ["geral", "perfil"] + list(paginas.PAGINAS_FICHA),
    }


def main():
    print("Montando os dados...")
    dados = montar_dados()

    pasta_js = PASTA / "exportacao"
    # Brasão vai dentro da página (base64), para o HTML funcionar sozinho no GitHub
    brasao = PASTA / "dashboard" / "static" / "dashboard" / "img" / "brasao_pmpb.png"
    html = render_to_string("dashboard/estatico.html", {
        "brasao_base64": base64.b64encode(brasao.read_bytes()).decode("ascii"),
        "autores": views.AUTORES,
        "dados": dados,
        "js_calculo": (pasta_js / "calculo.js").read_text(encoding="utf-8"),
        "js_paginas": (pasta_js / "paginas.js").read_text(encoding="utf-8"),
        "js_painel": (pasta_js / "painel.js").read_text(encoding="utf-8"),
        # Abas: (slug, título) na mesma ordem do Django
        "abas": [("geral", "Visão geral"), ("perfil", "Quando e como")]
                + [(slug, titulo) for slug, (titulo, _) in paginas.PAGINAS_FICHA.items()],
        "cores_gravidade": list(views.COR_GRAVIDADE.items()),
        "gerado_em": pd.Timestamp.now().strftime("%d/%m/%Y"),
    })

    PASTA_SAIDA.mkdir(exist_ok=True)
    ARQUIVO_SAIDA.write_text(html, encoding="utf-8")
    tamanho = ARQUIVO_SAIDA.stat().st_size / 1e6
    print(f"Pronto: {ARQUIVO_SAIDA} ({tamanho:.1f} MB, {len(dados['col']['uf']):,} acidentes)")


if __name__ == "__main__":
    main()
