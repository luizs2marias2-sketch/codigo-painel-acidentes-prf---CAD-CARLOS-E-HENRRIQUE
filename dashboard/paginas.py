"""
Fichas das páginas 3 a 7 do painel.

Cada função recebe a tabela já filtrada e devolve uma "ficha" (dicionário) com:
- cartoes: [{titulo, valor, legenda, cor}]
- blocos:  [{id, titulo, subtitulo, largura, grafico, tabela}]
    grafico = {tipo: "barras", pares: [[nome, valor]], unidade, formato: "int"|"dec",
               destaque: nome|None, compacto: bool, ordem_fixa: bool}
            | {tipo: "segmentos", partes: [[nome, valor, cor]]}
            | None (bloco só com tabela)
    tabela  = {cabecalho: [...], linhas: [[texto, ...]]} | None

A MESMA ficha é calculada em JavaScript (exportacao/paginas.js) para a versão
do GitHub. Os testes comparam as duas, campo a campo.
"""

from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

# Cores (as mesmas de views.py)
AZUL = "#2a78d6"
LARANJA = "#eb6834"
VERDE_AGUA = "#1baf7a"

# Partes do "O que aconteceu com as pessoas": escala de um tom (claro = menos grave)
CORES_DESFECHO = {
    "Ilesos": "#9ec5f4",
    "Feridos leves": "#5598e7",
    "Feridos graves": "#1c5cab",
    "Mortos": "#0d366b",
    "Não informado": "#c3c2b7",
}

# Agrupamento das 69 causas em fatores
FATORES = ["Condutor", "Pedestre", "Via e sinalização", "Veículo", "Clima e ambiente", "Animais", "Outros"]
_CAUSAS_POR_FATOR = {
    "Condutor": [
        "Acessar a via sem observar a presença dos outros veículos", "Ausência de reação do condutor",
        "Condutor Dormindo", "Condutor deixou de manter distância do veículo da frente",
        "Condutor desrespeitou a iluminação vermelha do semáforo",
        "Condutor não acionou o farol baixo durante o dia em rodovias de pista simples",
        "Condutor usando celular", "Conversão proibida", "Deixar de acionar o farol da motocicleta (ou similar)",
        "Desrespeitar a preferência no cruzamento", "Estacionar ou parar em local proibido", "Frear bruscamente",
        "Ingestão de substâncias psicoativas pelo condutor", "Ingestão de álcool pelo condutor",
        "Mal súbito do condutor", "Manobra de mudança de faixa", "Participar de racha",
        "Reação tardia ou ineficiente do condutor", "Retorno proibido",
        "Trafegar com motocicleta (ou similar) entre as faixas", "Transitar na calçada",
        "Transitar na contramão", "Transitar no Acostamento", "Ultrapassagem Indevida",
        "Velocidade Incompatível", "Suicídio (presumido)", "Transtornos Mentais (exceto suicidio)",
    ],
    "Pedestre": [
        "Entrada inopinada do pedestre", "Pedestre - Ingestão de álcool/ substâncias psicoativas",
        "Pedestre andava na pista", "Pedestre cruzava a pista fora da faixa",
    ],
    "Via e sinalização": [
        "Acesso irregular", "Acostamento em desnível", "Acumulo de areia ou detritos sobre o pavimento",
        "Acumulo de água sobre o pavimento", "Acumulo de óleo sobre o pavimento",
        "Afundamento ou ondulação no pavimento", "Ausência de sinalização", "Curva acentuada",
        "Declive acentuado", "Deficiência do Sistema de Iluminação/Sinalização", "Demais falhas na via",
        "Desvio temporário", "Faixas de trânsito com largura insuficiente", "Falta de acostamento",
        "Falta de elemento de contenção que evite a saída do leito carroçável", "Iluminação deficiente",
        "Objeto estático sobre o leito carroçável", "Pista Escorregadia", "Pista esburacada",
        "Redutor de velocidade em desacordo", "Restrição de visibilidade em curvas horizontais",
        "Restrição de visibilidade em curvas verticais", "Semáforo com defeito", "Sinalização encoberta",
        "Sinalização mal posicionada",
        "Área urbana sem a presença de local apropriado para a travessia de pedestres",
    ],
    "Veículo": [
        "Avarias e/ou desgaste excessivo no pneu", "Carga excessiva e/ou mal acondicionada",
        "Demais falhas mecânicas ou elétricas", "Faróis desregulados", "Modificação proibida",
        "Problema com o freio", "Problema na suspensão",
    ],
    "Clima e ambiente": ["Chuva", "Demais Fenômenos da natureza", "Fumaça", "Neblina"],
    "Animais": ["Animais na Pista"],
}
FATOR_DA_CAUSA = {causa: fator for fator, causas in _CAUSAS_POR_FATOR.items() for causa in causas}


# ----------------------------------------------------------------------
# Formatação (igual à do JavaScript, para as fichas baterem)
# ----------------------------------------------------------------------
def fmt(n) -> str:
    """Inteiro com ponto de milhar: 61212 -> '61.212'."""
    return f"{int(round(n)):,}".replace(",", ".")


def dec(n) -> str:
    """1 casa decimal com vírgula, arredondando 0,05 para cima (como o JavaScript)."""
    return str(Decimal(float(n)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)).replace(".", ",")


def pct(parte, todo) -> str:
    return dec(parte / todo * 100) + "%" if todo else "0,0%"


# ----------------------------------------------------------------------
# Rankings (empate: ordem alfabética simples, igual ao JavaScript)
# ----------------------------------------------------------------------
def ranking(contagem: pd.Series, limite=None) -> list:
    """Série {nome: valor} -> [[nome, valor]] do maior para o menor."""
    pares = sorted(((str(k), int(v)) for k, v in contagem.items() if v > 0), key=lambda p: (-p[1], p[0]))
    return [list(p) for p in pares[:limite]] if limite else [list(p) for p in pares]


def tabela_taxa(df: pd.DataFrame, coluna: str) -> pd.DataFrame:
    """Acidentes, mortos e mortos a cada 100 acidentes por categoria."""
    t = df.groupby(coluna).agg(acidentes=("id", "count"), mortos=("mortos", "sum"))
    t["taxa"] = t["mortos"] / t["acidentes"] * 100
    return t


def ranking_taxa(df: pd.DataFrame, coluna: str, minimo: int, limite=None) -> list:
    """Categorias com mais mortos a cada 100 acidentes, só as com 'minimo'+ acidentes
    (se sobrarem menos de 3, usa todas)."""
    t = tabela_taxa(df, coluna)
    filtro = t[t["acidentes"] >= minimo]
    if len(filtro) < 3:
        filtro = t
    pares = sorted(((str(k), float(v)) for k, v in filtro["taxa"].items()), key=lambda p: (-p[1], p[0]))
    return [list(p) for p in (pares[:limite] if limite else pares)]


def barras(pares, unidade="acidentes", formato="int", destaque=None, compacto=False, ordem_fixa=False) -> dict:
    return {"tipo": "barras", "pares": pares, "unidade": unidade, "formato": formato,
            "destaque": destaque, "compacto": compacto, "ordem_fixa": ordem_fixa}


def bloco(id_, titulo, subtitulo, grafico=None, tabela=None, largura="metade") -> dict:
    return {"id": id_, "titulo": titulo, "subtitulo": subtitulo, "largura": largura,
            "grafico": grafico, "tabela": tabela}


def cartao(titulo, valor, legenda, cor=AZUL) -> dict:
    return {"titulo": titulo, "valor": valor, "legenda": legenda, "cor": cor}


# ----------------------------------------------------------------------
# Página 3 - Vias e trechos críticos
# ----------------------------------------------------------------------
def ficha_vias(df: pd.DataFrame) -> dict:
    total = len(df)
    trechos = tabela_taxa(df, "trecho")
    top_trechos = ranking(trechos["acidentes"], 15)
    mortos_br = df.groupby("br")["mortos"].sum()
    br_mortes = ranking(mortos_br, 1)
    acid_br = df.groupby("br").size()

    urbano = df[df["uso_solo"] == "Sim"]
    rural = df[df["uso_solo"] == "Não"]
    simples = df[df["tipo_pista"] == "Simples"]
    taxa = lambda d: d["mortos"].sum() / len(d) * 100 if len(d) else 0.0  # noqa: E731

    tt = top_trechos[0][0] if top_trechos else "–"
    cartoes = [
        cartao("Trecho mais crítico", tt.split(" · ")[0],
               (tt.split(" · ")[1] + " · " if " · " in tt else "") + f"{fmt(top_trechos[0][1]) if top_trechos else 0} acidentes"),
        cartao("Rodovia com mais mortes", f"BR-{br_mortes[0][0]}" if br_mortes else "–",
               f"{fmt(br_mortes[0][1])} mortos em {fmt(acid_br[br_mortes[0][0]])} acidentes" if br_mortes else "Nenhuma morte",
               LARANJA),
        cartao("Acidentes em área urbana", pct(len(urbano), total),
               f"Mortos a cada 100: urbano {dec(taxa(urbano))} · rural {dec(taxa(rural))}"),
        cartao("Acidentes em pista simples", pct(len(simples), total),
               f"Mortos a cada 100 na pista simples: {dec(taxa(simples))}", LARANJA),
    ]

    linhas_trechos = [[nome, fmt(qtd), fmt(trechos.loc[nome, "mortos"])] for nome, qtd in top_trechos]
    tracado = df["tracado_via"].str.split(";").explode().value_counts()
    blocos = [
        bloco("trechos", "Trechos com mais acidentes", "Faixas de 10 km de cada BR · as 15 com mais ocorrências",
              barras(top_trechos), {"cabecalho": ["Trecho", "Acidentes", "Mortos"], "linhas": linhas_trechos},
              largura="inteira"),
        bloco("trechos-mortes", "Trechos com mais mortes", "Faixas de 10 km · as 10 com mais mortos",
              barras(ranking(trechos["mortos"], 10), unidade="mortos")),
        bloco("brs-letais", "Rodovias mais letais", "Mortos a cada 100 acidentes · BRs com 100 ou mais ocorrências",
              barras([[f"BR-{n}", v] for n, v in ranking_taxa(df, "br", 100, 10)],
                     unidade="mortos a cada 100 acidentes", formato="dec")),
        bloco("tracado", "Traçado da via", "Um acidente pode ter mais de um traçado (ex.: curva em declive)",
              barras(ranking(tracado))),
        bloco("pista", "Letalidade por tipo de pista", "Mortos a cada 100 acidentes",
              barras(ranking_taxa(df, "tipo_pista", 1), unidade="mortos a cada 100 acidentes", formato="dec")),
    ]
    return {"cartoes": cartoes, "blocos": blocos}


# ----------------------------------------------------------------------
# Página 4 - Vítimas e gravidade
# ----------------------------------------------------------------------
def ficha_vitimas(df: pd.DataFrame) -> dict:
    total = len(df)
    pessoas = int(df["pessoas"].sum())
    partes = [
        ["Ilesos", int(df["ilesos"].sum())],
        ["Feridos leves", int(df["feridos_leves"].sum())],
        ["Feridos graves", int(df["feridos_graves"].sum())],
        ["Mortos", int(df["mortos"].sum())],
        ["Não informado", int(df["ignorados"].sum())],
    ]
    soma = sum(v for _, v in partes)
    cartoes = [
        cartao("Pessoas envolvidas", fmt(pessoas), f"Em {fmt(total)} acidentes"),
        cartao("Saíram ilesas", pct(partes[0][1], soma), f"{fmt(partes[0][1])} pessoas", VERDE_AGUA),
        cartao("Feridos graves", fmt(partes[2][1]), f"{dec(partes[2][1] / soma * 100 if soma else 0)} a cada 100 envolvidos", LARANJA),
        cartao("Pessoas por acidente", dec(pessoas / total), f"{dec(df['veiculos'].sum() / total)} veículos por acidente"),
    ]

    faixas = df["veiculos"].clip(upper=4)
    nomes_veic = {1: "1 veículo", 2: "2 veículos", 3: "3 veículos", 4: "4 ou mais"}
    por_veic = [[nomes_veic[k], int((faixas == k).sum())] for k in (1, 2, 3, 4)]
    graves_causa = ranking(df.groupby("causa_acidente")["feridos_graves"].sum(), 10)
    mortos_tipo = ranking(df.groupby("tipo_acidente")["mortos"].sum(), 10)

    blocos = [
        bloco("desfecho", "O que aconteceu com as pessoas envolvidas", "Cada bloco é proporcional ao número de pessoas",
              {"tipo": "segmentos", "partes": [[n, v, CORES_DESFECHO[n]] for n, v in partes]},
              {"cabecalho": ["Situação", "Pessoas", "% do total"],
               "linhas": [[n, fmt(v), pct(v, soma)] for n, v in partes]},
              largura="inteira"),
        bloco("veiculos", "Acidentes por número de veículos", "Quantos veículos se envolveram em cada acidente",
              barras(por_veic, ordem_fixa=True)),
        bloco("graves-causa", "Causas com mais feridos graves", "As 10 causas com mais feridos graves",
              barras(graves_causa, unidade="feridos graves")),
        bloco("mortos-tipo", "Tipos de acidente com mais mortos", "Total de mortos por tipo de acidente",
              barras(mortos_tipo, unidade="mortos"), largura="inteira"),
    ]
    return {"cartoes": cartoes, "blocos": blocos}


# ----------------------------------------------------------------------
# Página 5 - Regionais e delegacias da PRF
# ----------------------------------------------------------------------
def ficha_regionais(df: pd.DataFrame) -> dict:
    regionais = tabela_taxa(df, "regional")
    por_regional = ranking(regionais["acidentes"])
    letais = ranking_taxa(df, "regional", 100, 10)
    delegacias = tabela_taxa(df, "delegacia")
    por_delegacia = ranking(delegacias["acidentes"], 15)

    cartoes = [
        cartao("Regional com mais acidentes", por_regional[0][0], f"{fmt(por_regional[0][1])} acidentes"),
        cartao("Regional mais letal", letais[0][0], f"{dec(letais[0][1])} mortos a cada 100 acidentes", LARANJA),
        cartao("Delegacia com mais acidentes", por_delegacia[0][0], f"{fmt(por_delegacia[0][1])} acidentes"),
        cartao("Delegacias com registros", fmt(len(delegacias)), f"Em {fmt(len(regionais))} regionais"),
    ]
    linhas = [[nome, fmt(qtd), fmt(regionais.loc[nome, "mortos"]), dec(regionais.loc[nome, "taxa"])]
              for nome, qtd in por_regional]
    blocos = [
        bloco("regionais", "Regionais com mais acidentes", "Superintendências regionais da PRF · as 15 com mais ocorrências",
              barras(por_regional[:15]),
              {"cabecalho": ["Regional", "Acidentes", "Mortos", "Mortos a cada 100"], "linhas": linhas}),
        bloco("regionais-letais", "Regionais mais letais", "Mortos a cada 100 acidentes · regionais com 100 ou mais ocorrências",
              barras(letais, unidade="mortos a cada 100 acidentes", formato="dec")),
        bloco("delegacias", "Delegacias com mais acidentes", "As 15 delegacias com mais ocorrências",
              barras(por_delegacia)),
        bloco("delegacias-mortes", "Delegacias com mais mortes", "As 15 delegacias com mais mortos",
              barras(ranking(delegacias["mortos"], 15), unidade="mortos")),
    ]
    return {"cartoes": cartoes, "blocos": blocos}


# ----------------------------------------------------------------------
# Página 6 - Comparar estados (o filtro de estado escolhe o DESTAQUE)
# ----------------------------------------------------------------------
def ficha_estados(df: pd.DataFrame, uf: str, nomes: dict) -> dict:
    """df: filtrado só por classificação e mês (todos os estados)."""
    nome = lambda s: f"{nomes.get(s, s)} ({s})"  # noqa: E731
    t = tabela_taxa(df, "uf")
    t["noite"] = df.assign(n=(df["fase_dia"] == "Plena Noite").astype(int)).groupby("uf")["n"].sum()
    t["pct_noite"] = t["noite"] / t["acidentes"] * 100
    t.index = [nome(s) for s in t.index]
    destaque = nome(uf) if nome(uf) in t.index else None

    por_acid = ranking(t["acidentes"])
    total = len(df)
    brasil_taxa = df["mortos"].sum() / total * 100
    brasil_noite = (df["fase_dia"] == "Plena Noite").sum() / total * 100
    if destaque:
        linha = t.loc[destaque]
        posicao = [n for n, _ in por_acid].index(destaque) + 1
        cartoes = [
            cartao(f"Posição de {uf} em acidentes", f"{posicao}º de {len(t)}", f"{fmt(linha['acidentes'])} acidentes"),
            cartao(f"Mortos a cada 100 em {uf}", dec(linha["taxa"]), f"Brasil: {dec(brasil_taxa)}", LARANJA),
            cartao(f"Acidentes à noite em {uf}", dec(linha["pct_noite"]) + "%", f"Brasil: {dec(brasil_noite)}%"),
            cartao(f"Participação de {uf}", pct(linha["acidentes"], total), "do total de acidentes do país"),
        ]
    else:
        cartoes = [cartao("Estado em destaque", "–", "Nenhum acidente desse estado com estes filtros")]

    def taxa_pares(coluna):
        return [list(p) for p in sorted(((str(k), float(v)) for k, v in t[coluna].items()), key=lambda p: (-p[1], p[0]))]

    linhas = [[n, fmt(t.loc[n, "acidentes"]), fmt(t.loc[n, "mortos"]), dec(t.loc[n, "taxa"]), dec(t.loc[n, "pct_noite"]) + "%"]
              for n, _ in por_acid]
    blocos = [
        bloco("estados-acid", "Acidentes por estado", "Barra escura = estado escolhido no filtro",
              barras(por_acid, destaque=destaque, compacto=True),
              {"cabecalho": ["Estado", "Acidentes", "Mortos", "Mortos a cada 100", "À noite"], "linhas": linhas}),
        bloco("estados-taxa", "Mortos a cada 100 acidentes", "Letalidade dos acidentes em cada estado",
              barras(taxa_pares("taxa"), unidade="mortos a cada 100 acidentes", formato="dec", destaque=destaque, compacto=True)),
        bloco("estados-mortos", "Mortos por estado", "Total de mortos nos acidentes",
              barras(ranking(t["mortos"]), unidade="mortos", destaque=destaque, compacto=True)),
        bloco("estados-noite", "Acidentes à noite (%)", "Percentual dos acidentes em plena noite",
              barras(taxa_pares("pct_noite"), unidade="% à noite", formato="dec", destaque=destaque, compacto=True)),
    ]
    return {"cartoes": cartoes, "blocos": blocos}


# ----------------------------------------------------------------------
# Página 7 - Causas por fator
# ----------------------------------------------------------------------
def ficha_fatores(df: pd.DataFrame) -> dict:
    total = len(df)
    por_fator = ranking(df.groupby("fator").size())
    taxa_fator = ranking_taxa(df, "fator", 1)
    causas = tabela_taxa(df, "causa_acidente")

    def causa(nome):
        if nome in causas.index:
            return int(causas.loc[nome, "acidentes"]), float(causas.loc[nome, "taxa"])
        return 0, 0.0

    condutor = int((df["fator"] == "Condutor").sum())
    alcool, t_alcool = causa("Ingestão de álcool pelo condutor")
    veloc, t_veloc = causa("Velocidade Incompatível")
    pedestre = df[df["fator"] == "Pedestre"]
    t_ped = pedestre["mortos"].sum() / len(pedestre) * 100 if len(pedestre) else 0.0
    cartoes = [
        cartao("Causas ligadas ao condutor", pct(condutor, total), f"{fmt(condutor)} acidentes"),
        cartao("Álcool ao volante", fmt(alcool), f"{dec(t_alcool)} mortos a cada 100 acidentes", LARANJA),
        cartao("Velocidade incompatível", fmt(veloc), f"{dec(t_veloc)} mortos a cada 100 acidentes", LARANJA),
        cartao("Causas ligadas a pedestres", fmt(len(pedestre)), f"{dec(t_ped)} mortos a cada 100 acidentes", LARANJA),
    ]
    do_condutor = ranking(df[df["fator"] == "Condutor"].groupby("causa_acidente").size(), 10)
    linhas = [[n, FATOR_DA_CAUSA.get(n, "Outros"), fmt(causas.loc[n, "acidentes"]), fmt(causas.loc[n, "mortos"]),
               dec(causas.loc[n, "taxa"])] for n, _ in ranking(causas["acidentes"])]
    blocos = [
        bloco("fatores", "Acidentes por fator", "As 69 causas agrupadas pelo principal responsável",
              barras(por_fator)),
        bloco("fatores-taxa", "Letalidade por fator", "Mortos a cada 100 acidentes",
              barras(taxa_fator, unidade="mortos a cada 100 acidentes", formato="dec")),
        bloco("causas-letais", "Causas mais letais", "Mortos a cada 100 acidentes · causas com 50 ou mais ocorrências",
              barras(ranking_taxa(df, "causa_acidente", 50, 10), unidade="mortos a cada 100 acidentes", formato="dec")),
        bloco("causas-condutor", "Falhas do condutor mais comuns", "As 10 causas do fator condutor com mais acidentes",
              barras(do_condutor)),
        bloco("causas-todas", "Todas as causas", "Acidentes, mortos e letalidade de cada causa", None,
              {"cabecalho": ["Causa", "Fator", "Acidentes", "Mortos", "Mortos a cada 100"], "linhas": linhas},
              largura="inteira"),
    ]
    return {"cartoes": cartoes, "blocos": blocos}


# Páginas novas: slug -> (título da aba, função)
PAGINAS_FICHA = {
    "vias": ("Vias e trechos", ficha_vias),
    "vitimas": ("Vítimas e gravidade", ficha_vitimas),
    "regionais": ("Regionais PRF", ficha_regionais),
    "estados": ("Comparar estados", ficha_estados),
    "fatores": ("Causas por fator", ficha_fatores),
}
