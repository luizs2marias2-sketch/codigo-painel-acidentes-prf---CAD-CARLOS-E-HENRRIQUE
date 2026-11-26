"""
Views do dashboard de acidentes de trânsito nas rodovias federais (PRF, 2026).

Fonte: data/datatran2026.csv (uma linha por acidente).

Fluxo geral:
1. Carrega o CSV uma vez e guarda na memória (lru_cache).
2. Aplica os filtros escolhidos (UF, classificação do acidente, mês).
3. Calcula o número principal (destaque) e os cartões de KPI, com minigráfico e variação.
4. Gera os gráficos com Plotly Express, todos com o mesmo estilo visual.
5. Envia tudo ao template dashboard/index.html.

Estilo visual (seguindo a skill de visualização de dados):
- Uma cor só para gráficos de uma série; cores fixas por indicador quando há mais de uma.
- Barras finas com ponta arredondada e valor na ponta.
- Linhas de grade finas e discretas; sem barra de ferramentas do Plotly.
- Escalas diferentes nunca no mesmo eixo: a evolução mensal usa pequenos múltiplos.
- Cada gráfico tem uma tabela com os mesmos dados (acessibilidade).
"""

import json
import math
import pathlib
import textwrap
from functools import lru_cache

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from django.conf import settings
from django.shortcuts import render
from django.urls import reverse
from plotly.offline import plot  # uso: plot(fig, output_type='div')

from . import paginas  # fichas das páginas 3 a 7


# ----------------------------------------------------------------------
# Paleta (valores validados com o script da skill de visualização)
# ----------------------------------------------------------------------
SUPERFICIE = "#fcfcfb"   # fundo dos cartões e gráficos
TINTA_1 = "#0b0b0b"      # texto principal
TINTA_2 = "#52514e"      # texto secundário
TINTA_3 = "#898781"      # eixos e rótulos discretos
GRADE = "#e1e0d9"        # linhas de grade
EIXO = "#c3c2b7"         # linha de base

# Cor fixa por indicador (a cor acompanha o indicador, nunca a posição)
COR_INDICADOR = {
    "Acidentes": "#2a78d6",  # azul (slot 1)
    "Mortos": "#eb6834",     # laranja (slot 2)
    "Feridos": "#1baf7a",    # verde-água (slot 3)
}
COR_UNICA = COR_INDICADOR["Acidentes"]  # gráficos com uma série só
COR_BARRA_CLARA = "#9ec5f4"             # barras sem destaque (mesmo azul, mais claro)

# Gravidade do acidente no mapa das rodovias (mesmas cores dos indicadores)
COR_GRAVIDADE = {
    "Sem Vítimas": "#2a78d6",          # azul
    "Com Vítimas Feridas": "#1baf7a",  # verde-água (feridos)
    "Com Vítimas Fatais": "#eb6834",   # laranja (mortos)
}

# Escala sequencial de um só tom (azul claro -> azul escuro) para o mapa
ESCALA_AZUL = [
    "#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef", "#6da7ec", "#5598e7", "#3987e5",
    "#2a78d6", "#256abf", "#1c5cab", "#184f95", "#104281", "#0d366b",
]

# Cores de status para a variação (sempre com ícone e texto, nunca só a cor)
COR_PIORA = "#d03b3b"
COR_MELHORA = "#006300"

MESES_PT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

# Dias da semana como aparecem no CSV (ordem de segunda a domingo) e rótulos curtos
DIAS_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
               "sexta-feira", "sábado", "domingo"]
DIAS_ROTULO = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]

# Autoria do trabalho (aparece no cabeçalho e no rodapé)
AUTORES = "CAD Carlos e CAD Henrrique"


# ----------------------------------------------------------------------
# Caminhos dos arquivos
# ----------------------------------------------------------------------
def _caminho_csv() -> pathlib.Path:
    return pathlib.Path(settings.BASE_DIR) / "data" / "datatran2026.csv"


def _caminho_geojson() -> pathlib.Path:
    return pathlib.Path(settings.BASE_DIR) / "data" / "brasil_estados.geojson"


# ----------------------------------------------------------------------
# Carregamento (com cache em memória)
# ----------------------------------------------------------------------
@lru_cache(maxsize=1)
def _carregar_dados() -> pd.DataFrame:
    """Lê o CSV e prepara as colunas usadas no dashboard.

    - sep=';'      : o separador do arquivo é ponto e vírgula
    - encoding     : o arquivo vem em latin1 (acentos do português)
    - decimal=','  : números decimais usam vírgula (latitude/longitude)
    - dtype        : identificadores (id e BR) são texto, não números para somar
    """
    df = pd.read_csv(
        _caminho_csv(), sep=";", encoding="latin1", decimal=",",
        dtype={"id": str, "br": str},
    )

    # Data do acidente -> datetime, e mês no formato "2026-01"
    df["data"] = pd.to_datetime(df["data_inversa"], errors="coerce")
    df = df[df["data"].notna()].copy()
    df["mes"] = df["data"].dt.to_period("M").astype(str)

    df["classificacao_acidente"] = df["classificacao_acidente"].fillna("Não informado")

    # Página "Quando e como": hora do acidente (0 a 23) e dia da semana (0 = segunda)
    df["hora"] = pd.to_datetime(df["horario"], format="%H:%M:%S", errors="coerce").dt.hour
    df["dia_num"] = df["dia_semana"].str.lower().map({d: i for i, d in enumerate(DIAS_SEMANA)})

    # Páginas 3 a 7: textos vazios viram "Não informado" e colunas derivadas
    df["causa_acidente"] = df["causa_acidente"].fillna("Não informado")
    df["regional"] = df["regional"].fillna("Não informada")
    df["delegacia"] = df["delegacia"].fillna("Não informada")
    df["km_int"] = df["km"].round(0).astype(int)
    inicio = df["km_int"] // 10 * 10   # trecho de 10 km: 230 a 240, 240 a 250...
    df["trecho"] = "BR-" + df["br"] + " · km " + inicio.astype(str) + "–" + (inicio + 10).astype(str)
    df["fator"] = df["causa_acidente"].map(paginas.FATOR_DA_CAUSA).fillna("Outros")
    return df


@lru_cache(maxsize=1)
def _carregar_geojson() -> dict:
    """Lê os contornos dos estados e arredonda as coordenadas para 3 casas
    (~100 m). O mapa fica igual e a página fica bem mais leve."""
    with open(_caminho_geojson(), encoding="utf-8") as arquivo:
        geo = json.load(arquivo)

    def arredondar(coords):
        if isinstance(coords[0], (int, float)):
            return [round(coords[0], 3), round(coords[1], 3)]
        return [arredondar(c) for c in coords]

    for f in geo["features"]:
        f["geometry"]["coordinates"] = arredondar(f["geometry"]["coordinates"])
        f["properties"] = {"sigla": f["properties"]["sigla"], "name": f["properties"]["name"]}
    return geo


@lru_cache(maxsize=1)
def _nomes_estados() -> dict:
    """Sigla -> nome do estado (ex.: 'PB' -> 'Paraíba'), lido do GeoJSON."""
    return {f["properties"]["sigla"]: f["properties"]["name"] for f in _carregar_geojson()["features"]}


@lru_cache(maxsize=1)
def _centros_estados() -> dict:
    """Sigla -> (lat, lon) aproximado do centro do estado, para escrever rótulos no mapa.
    Usa a média dos vértices do maior polígono de cada estado."""
    centros = {}
    for f in _carregar_geojson()["features"]:
        geo = f["geometry"]
        poligonos = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
        anel = max((p[0] for p in poligonos), key=len)  # contorno externo do maior polígono
        lons = [pt[0] for pt in anel]
        lats = [pt[1] for pt in anel]
        centros[f["properties"]["sigla"]] = (sum(lats) / len(lats), sum(lons) / len(lons))
    return centros


# ----------------------------------------------------------------------
# Funções auxiliares de formatação
# ----------------------------------------------------------------------
def _fmt(numero) -> str:
    """Número inteiro com ponto de milhar: 61212 -> '61.212'."""
    return f"{int(numero):,}".replace(",", ".")


def _rotulo_mes(mes: str) -> str:
    """'2026-03' -> 'mar/26'."""
    ano, numero = mes.split("-")
    return f"{MESES_PT[int(numero) - 1]}/{ano[2:]}"


def _quebrar(texto: str, largura: int = 34) -> str:
    """Quebra rótulos longos em várias linhas (Plotly usa <br>)."""
    return "<br>".join(textwrap.wrap(texto, largura)) or texto


def _filtrar(df: pd.DataFrame, uf: str, classificacao: str, mes: str) -> pd.DataFrame:
    """Mantém as linhas que batem com os filtros. Vazio = todos."""
    if uf:
        df = df[df["uf"] == uf]
    if classificacao:
        df = df[df["classificacao_acidente"] == classificacao]
    if mes:
        df = df[df["mes"] == mes]
    return df


# ----------------------------------------------------------------------
# Minigráfico (sparkline) e variação mensal dos cartões
# ----------------------------------------------------------------------
def _sparkline(valores: list, largura: int = 120, altura: int = 32, margem: int = 4):
    """Calcula os pontos de um minigráfico SVG. Precisa de 2+ meses."""
    if len(valores) < 2:
        return None
    menor, maior = min(valores), max(valores)
    faixa = (maior - menor) or 1
    passo = (largura - 2 * margem) / (len(valores) - 1)
    pontos = [
        (margem + i * passo, margem + (altura - 2 * margem) * (1 - (v - menor) / faixa))
        for i, v in enumerate(valores)
    ]
    return {
        "pontos": " ".join(f"{x:.1f},{y:.1f}" for x, y in pontos),
        "cx": f"{pontos[-1][0]:.1f}",
        "cy": f"{pontos[-1][1]:.1f}",
        "largura": largura,
        "altura": altura,
    }


def _variacao(valores: list, meses: list, subir_e_bom: bool = False):
    """Variação do último mês contra o anterior, com ícone, cor e texto."""
    if len(valores) < 2 or valores[-2] == 0:
        return None
    pct = (valores[-1] - valores[-2]) / valores[-2] * 100
    if round(pct, 1) == 0:
        return {"texto": "0,0%", "icone": "■", "cor": TINTA_2,
                "periodo": f"{_rotulo_mes(meses[-1])} vs {_rotulo_mes(meses[-2])}", "sentido": "estável"}
    subiu = pct > 0
    bom = subiu == subir_e_bom
    return {
        "texto": f"{pct:+.1f}%".replace(".", ","),
        "icone": "▲" if subiu else "▼",
        "cor": COR_MELHORA if bom else COR_PIORA,
        "periodo": f"{_rotulo_mes(meses[-1])} vs {_rotulo_mes(meses[-2])}",
        "sentido": "melhora" if bom else "piora",
    }


# ----------------------------------------------------------------------
# Estilo comum dos gráficos
# ----------------------------------------------------------------------
def _estilizar(fig, altura: int):
    """Aplica o mesmo visual a todos os gráficos: fundo, fonte, grade e hover."""
    fig.update_layout(
        height=altura,
        margin=dict(l=8, r=24, t=8, b=8),
        paper_bgcolor=SUPERFICIE,
        plot_bgcolor=SUPERFICIE,
        font=dict(family='system-ui, -apple-system, "Segoe UI", sans-serif', size=13, color=TINTA_2),
        separators=",.",          # decimal com vírgula e milhar com ponto (pt-BR)
        showlegend=False,
        hoverlabel=dict(bgcolor="#ffffff", bordercolor=GRADE, font=dict(color=TINTA_1, size=13)),
    )
    fig.update_xaxes(gridcolor=GRADE, linecolor=EIXO, zeroline=False, tickfont=dict(color=TINTA_3), title=None)
    fig.update_yaxes(gridcolor=GRADE, linecolor=EIXO, zeroline=False, tickfont=dict(color=TINTA_2), title=None)
    return fig


def _grafico_html(fig) -> str:
    """Figura Plotly -> HTML. Sem barra de ferramentas; o Plotly.js vem do template."""
    return plot(
        fig, output_type="div", include_plotlyjs=False,
        config={"displayModeBar": False, "responsive": True},
    )


def _decimal(numero) -> str:
    """Número com 1 casa decimal e vírgula: 8.43 -> '8,4' (0,05 arredonda para cima)."""
    return paginas.dec(numero)


COR_DESTAQUE = "#0d366b"  # barra do estado escolhido (azul mais escuro)


def _barras_ranking(dados: pd.DataFrame, rotulo: str, valor: str, unidade: str,
                    formato=None, hover_valor: str = "%{x:,}", destaque=None,
                    altura_barra: int = 42, ordem_fixa: bool = False) -> str:
    """Barras horizontais: ponta arredondada e valor na ponta.
    A maior e a menor barra ficam em azul forte, com o texto 'maior'/'menor';
    as demais ficam em azul claro (destaque sem depender só da cor).
    - formato: valor -> texto (padrão: inteiro com ponto de milhar)
    - destaque: nome de uma barra para marcar em azul escuro (ex.: estado escolhido)
    - altura_barra: espaço de cada barra em pixels (menor = gráfico compacto)
    - ordem_fixa: mantém a ordem recebida (de cima para baixo) em vez de ordenar"""
    formato = formato or _fmt
    if ordem_fixa:
        dados = dados.iloc[::-1].copy()  # Plotly desenha de baixo para cima
    else:
        dados = dados.sort_values(valor, ascending=True).copy()
    dados["rotulo_quebrado"] = dados[rotulo].map(_quebrar)

    # Posição do maior e do menor valor (ordenado: último e primeiro)
    valores = list(dados[valor])
    if ordem_fixa:
        i_maior, i_menor = valores.index(max(valores)), valores.index(min(valores))
    else:
        i_maior, i_menor = len(valores) - 1, 0
    cores, textos = [], []
    for i, (nome, v) in enumerate(zip(dados[rotulo], valores)):
        numero = formato(v)
        marca = ""
        if len(dados) > 1 and i == i_maior:
            marca = "  ▲ maior"
        elif len(dados) > 1 and i == i_menor:
            marca = "  ▼ menor"
        if destaque is not None and nome == destaque:
            cores.append(COR_DESTAQUE)
            textos.append(f"<b>{numero}</b>{marca}  ● escolhido")
        elif marca:
            cores.append(COR_UNICA)
            textos.append(f"<b>{numero}</b>{marca}")
        else:
            cores.append(COR_BARRA_CLARA)
            textos.append(numero)

    fig = px.bar(dados, x=valor, y="rotulo_quebrado", orientation="h")
    fig.update_traces(
        marker_color=cores,
        marker_cornerradius=4,    # ponta arredondada (4px)
        width=0.55,               # barra fina: sobra espaço entre elas
        text=textos,              # valor na ponta da barra
        texttemplate="%{text}",
        textposition="outside",
        textfont=dict(color=TINTA_2),
        cliponaxis=False,
        hovertemplate="<b>%{customdata[0]}</b><br>" + hover_valor + " " + unidade + "<extra></extra>",
        customdata=dados[[rotulo]],
    )
    _estilizar(fig, altura=altura_barra * len(dados) + 24)
    fig.update_layout(margin=dict(l=8, r=170 if destaque else 110, t=8, b=8))  # espaço para o valor e as marcas
    if altura_barra < 42:
        fig.update_yaxes(tickfont=dict(size=11))
    # Todo valor já aparece na ponta da barra, então o eixo X fica escondido
    fig.update_xaxes(visible=False)
    fig.update_yaxes(showgrid=False, ticks="", linecolor=EIXO)
    return _grafico_html(fig)


def _mapa_rodovias(df: pd.DataFrame) -> str:
    """Mapa com um ponto por acidente (latitude/longitude).
    Como os acidentes acontecem nas BRs, os pontos desenham as rodovias.
    A cor do ponto mostra a gravidade; os fatais são desenhados por cima."""
    pontos = df[["latitude", "longitude", "br", "km", "municipio", "uf", "classificacao_acidente"]].copy()
    pontos = pontos[pontos["classificacao_acidente"].isin(COR_GRAVIDADE)]
    # Arredonda as coordenadas (4 casas ~ 10 m) para deixar a página mais leve
    pontos["latitude"] = pontos["latitude"].round(4)
    pontos["longitude"] = pontos["longitude"].round(4)
    pontos["municipio"] = pontos["municipio"].str.title()
    pontos["km"] = pontos["km"].round(0).astype(int)

    # Enquadramento: centro e zoom calculados pela extensão dos pontos
    lat_min, lat_max = pontos["latitude"].min(), pontos["latitude"].max()
    lon_min, lon_max = pontos["longitude"].min(), pontos["longitude"].max()
    extensao = max(lon_max - lon_min, (lat_max - lat_min) * 1.2, 0.5)
    zoom = max(2.5, min(9.0, math.log2(520 * 360 / (512 * extensao)) - 0.1))

    fig = px.scatter_map(
        pontos,
        lat="latitude",
        lon="longitude",
        color="classificacao_acidente",
        color_discrete_map=COR_GRAVIDADE,
        category_orders={"classificacao_acidente": list(COR_GRAVIDADE)},  # fatais por último = por cima
        custom_data=["br", "km", "municipio", "uf"],
        map_style="carto-positron",   # mapa de fundo claro, sem chave de acesso
        center={"lat": (lat_min + lat_max) / 2, "lon": (lon_min + lon_max) / 2},
        zoom=zoom,
    )
    fig.update_traces(
        marker=dict(size=5, opacity=0.65),
        hovertemplate=(
            "<b>BR-%{customdata[0]} · km %{customdata[1]}</b><br>"
            "%{customdata[2]} (%{customdata[3]})<extra>%{fullData.name}</extra>"
        ),
    )
    _estilizar(fig, altura=520)
    fig.update_layout(
        margin=dict(l=0, r=0, t=0, b=0),
        showlegend=True,  # mais de uma série: a legenda é obrigatória
        legend=dict(
            title=None, orientation="h", x=0.01, y=0.99, xanchor="left", yanchor="top",
            bgcolor="rgba(252,252,251,0.92)", bordercolor=GRADE, borderwidth=1,
            font=dict(color=TINTA_1, size=12), itemsizing="constant",
        ),
    )
    return _grafico_html(fig)


# ----------------------------------------------------------------------
# View principal
# ----------------------------------------------------------------------
def _abas() -> list:
    """Abas do cabeçalho: (slug, título, endereço)."""
    abas = [("geral", "Visão geral", reverse("dashboard:index")),
            ("perfil", "Quando e como", reverse("dashboard:perfil"))]
    for slug, (titulo, _) in paginas.PAGINAS_FICHA.items():
        abas.append((slug, titulo, reverse("dashboard:ficha", args=[slug])))
    return abas


def _preparar(request, pagina: str):
    """Parte comum às páginas: carrega os dados, lê os filtros e aplica.

    Devolve (contexto_base, df). Se der erro ou não houver dados, df é None
    e o contexto já traz a mensagem em 'error'.
    """
    base = {"pagina": pagina, "autores": AUTORES, "abas": _abas()}
    try:
        df_total = _carregar_dados()
    except FileNotFoundError:
        return {**base, "error": f"Arquivo não encontrado: {_caminho_csv()}"}, None
    except Exception as exc:
        return {**base, "error": f"Erro ao abrir o arquivo: {exc}"}, None

    # --- Opções dos filtros ---
    ufs = sorted(df_total["uf"].dropna().unique())
    classificacoes = sorted(df_total["classificacao_acidente"].dropna().unique())
    meses = sorted(df_total["mes"].unique())

    # --- Valores escolhidos (ignora valores que não existem) ---
    uf_sel = request.GET.get("uf", "")
    cls_sel = request.GET.get("classificacao", "")
    mes_sel = request.GET.get("mes", "")
    uf_sel = uf_sel if uf_sel in ufs else ""
    cls_sel = cls_sel if cls_sel in classificacoes else ""
    mes_sel = mes_sel if mes_sel in meses else ""

    filtros = {
        **base,
        "ufs": [(u, _nomes_estados().get(u, u)) for u in ufs],
        "classificacoes": classificacoes,
        "meses": [(m, _rotulo_mes(m)) for m in meses],
        "uf": uf_sel,
        "classificacao": cls_sel,
        "mes": mes_sel,
        "filtro_ativo": bool(uf_sel or cls_sel or mes_sel),
    }

    df = _filtrar(df_total, uf_sel, cls_sel, mes_sel)
    if df.empty:
        return {**filtros, "error": "Nenhum registro encontrado para os filtros escolhidos."}, None

    # Período exibido no cabeçalho (ex.: "jan/26 a out/26")
    lista = sorted(df["mes"].unique())
    filtros["periodo"] = (_rotulo_mes(lista[0]) if len(lista) == 1
                          else f"{_rotulo_mes(lista[0])} a {_rotulo_mes(lista[-1])}")
    return filtros, df


# ----------------------------------------------------------------------
# Página 1: Visão geral
# ----------------------------------------------------------------------
def index(request):
    """Visão geral, com filtros via ?uf=&classificacao=&mes=."""
    filtros, df = _preparar(request, "geral")
    if df is None:
        return render(request, "dashboard/index.html", filtros)

    # --- Série mensal (base dos minigráficos, das variações e do gráfico mensal) ---
    mensal = (
        df.groupby("mes")
        .agg(
            Acidentes=("id", "count"),
            Mortos=("mortos", "sum"),
            Feridos=("feridos", "sum"),
            Pessoas=("pessoas", "sum"),
            Veiculos=("veiculos", "sum"),
            Fatais=("mortos", lambda s: int((s > 0).sum())),
        )
        .reset_index()
    )
    lista_meses = mensal["mes"].tolist()

    def serie(coluna):
        return mensal[coluna].astype(int).tolist()

    # --- 1. Número principal (destaque) ---
    destaque = {
        "titulo": "Acidentes registrados",
        "valor": _fmt(len(df)),
        "legenda": "Ocorrências nas rodovias federais no período",
        "spark": _sparkline(serie("Acidentes"), largura=220, altura=48),
        "variacao": _variacao(serie("Acidentes"), lista_meses),
    }

    # --- 2. Cartões de KPI ---
    # A cor de cada cartão é a do indicador (a mesma dos gráficos mensais):
    # azul = acidentes, laranja = mortes, verde-água = feridos.
    def cartao(titulo, total, coluna, legenda, cor):
        return {
            "titulo": titulo,
            "valor": _fmt(total),
            "legenda": legenda,
            "cor": cor,
            "spark": _sparkline(serie(coluna)),
            "variacao": _variacao(serie(coluna), lista_meses),
        }

    com_mortos = int((df["mortos"] > 0).sum())
    cartoes = [
        cartao("Pessoas mortas", df["mortos"].sum(), "Mortos",
               f"Em {_fmt(com_mortos)} acidentes", COR_INDICADOR["Mortos"]),
        cartao("Acidentes com mortos", com_mortos, "Fatais",
               "Ao menos uma vítima fatal", COR_INDICADOR["Mortos"]),
        cartao("Pessoas feridas", df["feridos"].sum(), "Feridos",
               "Feridos leves e graves", COR_INDICADOR["Feridos"]),
        cartao("Pessoas envolvidas", df["pessoas"].sum(), "Pessoas",
               "Condutores, passageiros e pedestres", COR_INDICADOR["Acidentes"]),
        cartao("Veículos envolvidos", df["veiculos"].sum(), "Veiculos",
               "Veículos nos acidentes", COR_INDICADOR["Acidentes"]),
    ]

    # --- 3. Evolução mensal em pequenos múltiplos (um painel por indicador) ---
    # Escalas muito diferentes (6 mil acidentes x 500 mortos) não dividem um eixo.
    mensal_longo = mensal.melt(
        id_vars="mes", value_vars=["Acidentes", "Mortos", "Feridos"],
        var_name="Indicador", value_name="Quantidade",
    )
    mensal_longo["Mês"] = mensal_longo["mes"].map(_rotulo_mes)
    fig_mensal = px.line(
        mensal_longo, x="Mês", y="Quantidade",
        facet_col="Indicador", color="Indicador",
        color_discrete_map=COR_INDICADOR,
        category_orders={"Indicador": list(COR_INDICADOR)},
        facet_col_spacing=0.07,
    )
    fig_mensal.update_traces(
        line=dict(width=2),
        mode="lines+markers",
        marker=dict(size=8, line=dict(width=2, color=SUPERFICIE)),  # anel na cor do fundo
        hovertemplate="<b>%{x}</b><br>%{y:,}<extra></extra>",
    )
    # Destaque do máximo e do mínimo de cada painel (rotulagem seletiva):
    # ponto maior + texto "máx"/"mín" com o valor; os outros pontos ficam sem rótulo.
    for trace in fig_mensal.data:
        valores = list(trace.y)
        n = len(valores)
        textos, posicoes, tamanhos = [""] * n, ["top center"] * n, [7] * n
        if n > 1:
            i_max = valores.index(max(valores))
            i_min = valores.index(min(valores))
            textos[i_max] = f"<b>máx {_fmt(valores[i_max])}</b>"
            textos[i_min] = f"<b>mín {_fmt(valores[i_min])}</b>"
            posicoes[i_min] = "bottom center"
            tamanhos[i_max] = tamanhos[i_min] = 12
        trace.text = textos
        trace.mode = "lines+markers+text"
        trace.textposition = posicoes
        trace.marker.size = tamanhos
        trace.textfont = dict(color=TINTA_1, size=11)
    _estilizar(fig_mensal, altura=320)
    fig_mensal.update_layout(margin=dict(l=8, r=16, t=36, b=8))
    # Folga em cima e embaixo para os rótulos de máx/mín não serem cortados
    for i, indicador in enumerate(COR_INDICADOR, start=1):
        valores = mensal[indicador]
        folga = (valores.max() - valores.min()) * 0.35 or valores.max() * 0.1 or 1
        fig_mensal.update_yaxes(range=[valores.min() - folga, valores.max() + folga],
                                row=1, col=i)
    fig_mensal.update_yaxes(matches=None, showticklabels=True, tickformat="~s", nticks=5)
    fig_mensal.update_xaxes(showgrid=False, tickangle=0)
    fig_mensal.for_each_annotation(lambda a: a.update(
        text=f"<b>{a.text.split('=')[-1]}</b>", font=dict(size=13, color=TINTA_1)))
    grafico_mensal = _grafico_html(fig_mensal)
    tabela_mensal = [
        (_rotulo_mes(m), _fmt(a), _fmt(mo), _fmt(f))
        for m, a, mo, f in mensal[["mes", "Acidentes", "Mortos", "Feridos"]].itertuples(index=False)
    ]

    # --- 4. Ranking das 10 causas mais frequentes ---
    causas = (
        df["causa_acidente"].fillna("Não informado").value_counts().head(10)
        .rename_axis("causa").reset_index(name="acidentes")
    )
    grafico_causas = _barras_ranking(causas, "causa", "acidentes", "acidentes")
    tabela_causas = [(c, _fmt(n)) for c, n in causas.itertuples(index=False)]

    # --- 5. Ranking dos 10 municípios com mais acidentes ---
    top_mun = (
        df.groupby(["municipio", "uf"], as_index=False).agg(acidentes=("id", "count"))
        .sort_values("acidentes", ascending=False).head(10)
    )
    top_mun["local"] = top_mun["municipio"].str.title() + " (" + top_mun["uf"] + ")"
    grafico_municipios = _barras_ranking(top_mun, "local", "acidentes", "acidentes")
    tabela_municipios = [(l, _fmt(n)) for l, n in top_mun[["local", "acidentes"]].itertuples(index=False)]

    # --- 6. Mapa por UF (escala sequencial de um tom) ---
    por_uf = df.groupby("uf", as_index=False).agg(acidentes=("id", "count"))
    por_uf["estado"] = por_uf["uf"].map(_nomes_estados()).fillna(por_uf["uf"])
    fig_mapa = px.choropleth(
        por_uf,
        geojson=_carregar_geojson(),
        locations="uf",
        featureidkey="properties.sigla",
        color="acidentes",
        color_continuous_scale=ESCALA_AZUL,
        custom_data=["estado"],
    )
    fig_mapa.update_traces(
        marker_line_color=SUPERFICIE, marker_line_width=1,   # divisas na cor do fundo
        hovertemplate="<b>%{customdata[0]}</b><br>%{z:,} acidentes<extra></extra>",
    )
    # Rótulos de máximo e mínimo no mapa, sobre o centro do estado
    if len(por_uf) > 1:
        extremos = [
            (por_uf.loc[por_uf["acidentes"].idxmax()], "▲ maior"),
            (por_uf.loc[por_uf["acidentes"].idxmin()], "▼ menor"),
        ]
        centros = _centros_estados()
        fig_mapa.add_trace(go.Scattergeo(
            lat=[centros[l["uf"]][0] for l, _ in extremos],
            lon=[centros[l["uf"]][1] for l, _ in extremos],
            text=[f"<b>{l['uf']}</b> {t}<br>{_fmt(l['acidentes'])}" for l, t in extremos],
            mode="markers+text",
            textposition="middle right",
            marker=dict(size=9, color=TINTA_1, line=dict(width=2, color=SUPERFICIE)),
            textfont=dict(color=TINTA_1, size=12),
            hoverinfo="skip",
            showlegend=False,
        ))
    fig_mapa.update_geos(fitbounds="locations", visible=False, bgcolor=SUPERFICIE)
    _estilizar(fig_mapa, altura=440)
    fig_mapa.update_layout(
        margin=dict(l=0, r=0, t=0, b=0),
        coloraxis_colorbar=dict(
            title=dict(text="Acidentes", font=dict(color=TINTA_2, size=12)),
            thickness=10, len=0.6, outlinewidth=0,
            tickfont=dict(color=TINTA_3), tickformat="~s",
        ),
    )
    grafico_mapa = _grafico_html(fig_mapa)
    ranking_uf = por_uf.sort_values("acidentes", ascending=False)
    maior_uf = ranking_uf["acidentes"].max()
    menor_uf = ranking_uf["acidentes"].min()
    tabela_uf = [
        {
            "uf": u, "estado": e, "valor": _fmt(n), "pct": f"{n / maior_uf * 100:.1f}",
            # Marca de máximo/mínimo na lista (só faz sentido com 2+ estados)
            "marca": ("maior" if n == maior_uf else "menor" if n == menor_uf else "")
                     if len(ranking_uf) > 1 else "",
        }
        for u, e, n in ranking_uf[["uf", "estado", "acidentes"]].itertuples(index=False)
    ]

    # --- 7. Mapa das rodovias (um ponto por acidente) + ranking das BRs ---
    grafico_rodovias = _mapa_rodovias(df)
    por_br = (
        df.groupby("br", as_index=False)
        .agg(acidentes=("id", "count"), mortos=("mortos", "sum"))
        .sort_values("acidentes", ascending=False)
        .head(10)
    )
    maior_br = por_br["acidentes"].max()
    tabela_br = [
        {"br": f"BR-{b}", "valor": _fmt(n), "mortos": _fmt(m), "pct": f"{n / maior_br * 100:.1f}"}
        for b, n, m in por_br[["br", "acidentes", "mortos"]].itertuples(index=False)
    ]

    context = {
        **filtros,
        "destaque": destaque,
        "cartoes": cartoes,
        "grafico_mensal": grafico_mensal,
        "tabela_mensal": tabela_mensal,
        "grafico_causas": grafico_causas,
        "tabela_causas": tabela_causas,
        "grafico_municipios": grafico_municipios,
        "tabela_municipios": tabela_municipios,
        "grafico_mapa": grafico_mapa,
        "tabela_uf": tabela_uf,
        "grafico_rodovias": grafico_rodovias,
        "tabela_br": tabela_br,
        "cores_gravidade": list(COR_GRAVIDADE.items()),
    }
    return render(request, "dashboard/index.html", context)


# ----------------------------------------------------------------------
# Página 2: Quando e como os acidentes acontecem
# ----------------------------------------------------------------------
def _mapa_calor(df: pd.DataFrame) -> str:
    """Mapa de calor dia da semana x hora do dia (uma cor, claro -> escuro).
    O quadrado com mais acidentes e o com menos ganham o texto 'máx'/'mín'."""
    tabela = (
        df.groupby(["dia_num", "hora"]).size().unstack(fill_value=0)
        .reindex(index=range(7), columns=range(24), fill_value=0)
    )
    horas = [f"{h}h" for h in range(24)]
    escala = [[i / (len(ESCALA_AZUL) - 1), cor] for i, cor in enumerate(ESCALA_AZUL)]
    fig = go.Figure(go.Heatmap(
        z=tabela.values, x=horas, y=DIAS_ROTULO,
        colorscale=escala,
        xgap=2, ygap=2,  # espaço na cor do fundo entre os quadrados
        hovertemplate="<b>%{y}, %{x}</b><br>%{z:,} acidentes<extra></extra>",
        colorbar=dict(title=dict(text="Acidentes", font=dict(color=TINTA_2, size=12)),
                      thickness=10, len=0.8, outlinewidth=0,
                      tickfont=dict(color=TINTA_3), tickformat="~s"),
    ))
    # Destaque do máximo e do mínimo (texto escuro no claro, branco no escuro)
    valores = tabela.values
    if valores.max() > 0:
        d_max, h_max = divmod(int(valores.argmax()), 24)
        d_min, h_min = divmod(int(valores.argmin()), 24)
        for d, h, texto, cor in [(d_max, h_max, "▲ máx", "#ffffff"), (d_min, h_min, "▼ mín", TINTA_1)]:
            fig.add_annotation(x=horas[h], y=DIAS_ROTULO[d], text=f"<b>{texto}</b>",
                               showarrow=False, font=dict(color=cor, size=10))
    _estilizar(fig, altura=320)
    fig.update_layout(margin=dict(l=8, r=8, t=8, b=8))
    fig.update_xaxes(showgrid=False, tickangle=0, tickfont=dict(size=11))
    fig.update_yaxes(showgrid=False, autorange="reversed")  # segunda em cima
    return _grafico_html(fig)


def perfil(request):
    """Quando e como os acidentes acontecem: horário, dia, clima e tipo."""
    filtros, df = _preparar(request, "perfil")
    if df is None:
        return render(request, "dashboard/perfil.html", filtros)

    total = len(df)

    # --- Cartões ---
    por_hora = df.groupby("hora").size()
    por_dia = df.groupby("dia_num").size()
    hora_pico = int(por_hora.idxmax())
    dia_pico = int(por_dia.idxmax())
    noite = int((df["fase_dia"] == "Plena Noite").sum())
    letalidade = df["mortos"].sum() / total * 100
    cartoes = [
        {"titulo": "Horário de pico", "valor": f"{hora_pico}h às {hora_pico + 1}h",
         "legenda": f"{_fmt(por_hora.max())} acidentes nessa faixa", "cor": COR_INDICADOR["Acidentes"]},
        {"titulo": "Dia com mais acidentes", "valor": DIAS_ROTULO[dia_pico],
         "legenda": f"{_fmt(por_dia.max())} acidentes", "cor": COR_INDICADOR["Acidentes"]},
        {"titulo": "Acidentes à noite", "valor": f"{_decimal(noite / total * 100)}%",
         "legenda": f"{_fmt(noite)} em plena noite", "cor": COR_INDICADOR["Acidentes"]},
        {"titulo": "Mortos a cada 100 acidentes", "valor": _decimal(letalidade),
         "legenda": f"{_fmt(df['mortos'].sum())} mortos no total", "cor": COR_INDICADOR["Mortos"]},
    ]

    # --- Mapa de calor dia x hora + tabela por dia ---
    grafico_calor = _mapa_calor(df)
    tabela_dias = []
    for d in range(7):
        do_dia = df[df["dia_num"] == d]
        pico = do_dia.groupby("hora").size()
        tabela_dias.append((DIAS_ROTULO[d], _fmt(len(do_dia)),
                            f"{int(pico.idxmax())}h" if len(pico) else "–"))

    # --- Tipo de acidente: quantidade e letalidade ---
    por_tipo = (
        df.groupby("tipo_acidente", as_index=False)
        .agg(acidentes=("id", "count"), mortos=("mortos", "sum"))
    )
    top_tipos = por_tipo.sort_values("acidentes", ascending=False).head(10)
    grafico_tipos = _barras_ranking(top_tipos, "tipo_acidente", "acidentes", "acidentes")

    # Letalidade só para tipos com pelo menos 30 acidentes (evita taxas de amostras pequenas)
    letal = por_tipo[por_tipo["acidentes"] >= 30].copy()
    if len(letal) < 3:
        letal = por_tipo.copy()
    letal["taxa"] = letal["mortos"] / letal["acidentes"] * 100
    letal = letal.sort_values("taxa", ascending=False).head(10)
    grafico_letalidade = _barras_ranking(letal, "tipo_acidente", "taxa", "mortos a cada 100 acidentes",
                                         formato=_decimal, hover_valor="%{x:.1f}")
    tabela_tipos = [
        (t, _fmt(a), _fmt(m), _decimal(m / a * 100))
        for t, a, m in por_tipo.sort_values("acidentes", ascending=False)[["tipo_acidente", "acidentes", "mortos"]].itertuples(index=False)
    ]

    # --- Clima e fase do dia ---
    clima = df["condicao_metereologica"].value_counts().rename_axis("clima").reset_index(name="acidentes")
    grafico_clima = _barras_ranking(clima, "clima", "acidentes", "acidentes")
    fase = df["fase_dia"].value_counts().rename_axis("fase").reset_index(name="acidentes")
    grafico_fase = _barras_ranking(fase, "fase", "acidentes", "acidentes")

    context = {
        **filtros,
        "cartoes": cartoes,
        "grafico_calor": grafico_calor,
        "tabela_dias": tabela_dias,
        "grafico_tipos": grafico_tipos,
        "grafico_letalidade": grafico_letalidade,
        "tabela_tipos": tabela_tipos,
        "grafico_clima": grafico_clima,
        "grafico_fase": grafico_fase,
    }
    return render(request, "dashboard/perfil.html", context)


# ----------------------------------------------------------------------
# Páginas 3 a 7: montadas a partir das fichas de paginas.py
# ----------------------------------------------------------------------
def _segmentos(partes: list) -> list:
    """Partes da barra segmentada com largura (%), cor do texto e se cabe o rótulo."""
    soma = sum(v for _, v, _ in partes) or 1
    saida = []
    for nome, valor, cor in partes:
        if valor <= 0:
            continue  # parte zerada não aparece
        p = valor / soma * 100
        claro = cor in ("#9ec5f4", "#c3c2b7")  # fundo claro -> texto escuro
        saida.append({
            "nome": nome, "valor": _fmt(valor), "pct": paginas.dec(p) + "%",
            "largura": f"{p:.4f}", "cor": cor, "cor_texto": TINTA_1 if claro else "#ffffff",
            "rotulo": p >= 7,  # só escreve dentro se couber
        })
    return saida


def _renderizar_ficha(ficha: dict) -> dict:
    """Troca a descrição de cada gráfico da ficha pelo HTML do Plotly."""
    for b in ficha["blocos"]:
        g = b["grafico"]
        b["html"], b["segmentos"] = "", None
        if not g:
            continue
        if g["tipo"] == "segmentos":
            b["segmentos"] = _segmentos(g["partes"])
        elif g["pares"]:
            dados = pd.DataFrame(g["pares"], columns=["nome", "valor"])
            decimal = g["formato"] == "dec"
            b["html"] = _barras_ranking(
                dados, "nome", "valor", g["unidade"],
                formato=_decimal if decimal else _fmt,
                hover_valor="%{x:.1f}" if decimal else "%{x:,}",
                destaque=g["destaque"], altura_barra=26 if g["compacto"] else 42,
                ordem_fixa=g["ordem_fixa"],
            )
    return ficha


def ficha(request, slug: str):
    """Páginas 3 a 7 (vias, vítimas, regionais, estados e fatores)."""
    if slug not in paginas.PAGINAS_FICHA:
        from django.http import Http404
        raise Http404("Página não encontrada")
    titulo, funcao = paginas.PAGINAS_FICHA[slug]

    if slug == "estados":
        # Comparar estados: o filtro de estado não corta os dados, só escolhe o destaque
        filtros, _ = _preparar(request, slug)
        if "ufs" not in filtros:  # erro ao abrir o arquivo
            return render(request, "dashboard/ficha.html", {**filtros, "titulo_pagina": titulo})
        filtros.pop("error", None)
        df = _filtrar(_carregar_dados(), "", filtros["classificacao"], filtros["mes"])
        if df.empty:
            return render(request, "dashboard/ficha.html", {**filtros, "titulo_pagina": titulo,
                          "error": "Nenhum registro encontrado para os filtros escolhidos."})
        lista = sorted(df["mes"].unique())
        filtros["periodo"] = (_rotulo_mes(lista[0]) if len(lista) == 1
                              else f"{_rotulo_mes(lista[0])} a {_rotulo_mes(lista[-1])}")
        uf = filtros["uf"] or "PB"  # sem estado escolhido, destaca a Paraíba
        dados_ficha = funcao(df, uf, _nomes_estados())
        aviso = (f"O filtro de estado não esconde os outros estados aqui: ele escolhe qual fica em destaque. "
                 f"Em destaque: {_nomes_estados().get(uf, uf)}.")
    else:
        filtros, df = _preparar(request, slug)
        if df is None:
            return render(request, "dashboard/ficha.html", {**filtros, "titulo_pagina": titulo})
        dados_ficha = funcao(df)
        aviso = ""

    return render(request, "dashboard/ficha.html", {
        **filtros, "titulo_pagina": titulo, "aviso": aviso, **_renderizar_ficha(dados_ficha),
    })
