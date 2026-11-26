# Painel de Acidentes nas Rodovias Federais (2026)

Trabalho acadêmico elaborado por **CAD Carlos e CAD Henrrique**.

Dashboard em **Django + Pandas + Plotly** com os acidentes registrados pela
Polícia Rodoviária Federal (PRF) de 01/01 a 31/10/2026 (arquivo `datatran2026.csv`,
61.212 acidentes).

**Versão publicada (sem precisar instalar nada):**
https://luizs2marias2-sketch.github.io/painel-acidentes-prf---CAD-CARLOS-E-HENRRIQUE/

## Páginas do painel

| Página | Endereço local | O que mostra |
|---|---|---|
| Visão geral | `/` | Total de acidentes, mortos e feridos; evolução mês a mês; causas; municípios; mapa por estado e mapa dos pontos nas rodovias |
| Quando e como | `/perfil/` | Mapa de calor dia da semana x hora; tipos de acidente mais comuns e mais letais; clima e fase do dia |
| Vias e trechos | `/vias/` | Trechos de 10 km mais críticos, BRs mais letais, traçado da via e tipo de pista |
| Vítimas e gravidade | `/vitimas/` | Ilesos, feridos leves e graves e mortos; veículos por acidente |
| Regionais PRF | `/regionais/` | Superintendências regionais e delegacias da PRF |
| Comparar estados | `/estados/` | Os 27 estados lado a lado, com destaque para o estado escolhido |
| Causas por fator | `/fatores/` | As 69 causas agrupadas em condutor, pedestre, via, veículo, clima e animais |

Todas as páginas têm filtros por **estado**, **classificação do acidente** e **mês**.

## Como rodar no computador

Testado no Ubuntu (WSL2) com Python 3.14.

```bash
# 1. Baixar o projeto
git clone <endereço deste repositório>
cd <pasta do repositório>

# 2. Criar e ativar o ambiente virtual
python3 -m venv venv
source venv/bin/activate

# 3. Instalar as bibliotecas
pip install -r requirements.txt

# 4. Rodar o servidor
python manage.py runserver
```

Depois, abra http://127.0.0.1:8000/ no navegador. A primeira página demora alguns
segundos para abrir, porque o CSV é lido e preparado; as seguintes são rápidas.

## Estrutura do projeto

```
config/                 Configuração do Django (settings.py, urls.py)
dashboard/
  views.py              Leitura dos dados, filtros, cartões e gráficos (páginas 1 e 2)
  paginas.py            "Fichas" das páginas 3 a 7 (cartões e blocos de cada página)
  urls.py               Rotas das 7 páginas
  templates/dashboard/  HTML das páginas (Tailwind CSS)
  static/dashboard/img/ Brasão usado no cabeçalho
data/
  datatran2026.csv      Dados da PRF (separador ";", encoding latin1)
  brasil_estados.geojson  Contorno dos estados, usado nos mapas
exportacao/             JavaScript da versão estática (filtros calculados no navegador)
exportar_html.py        Gera a versão estática em docs/index.html (GitHub Pages)
explorar_datatran2026.py  Exploração inicial do CSV (linhas, colunas, tipos, nulos)
analise_causas.py       Ranking das causas de acidente
evolucao_mensal_2026.py Evolução mês a mês com groupby e pivot_table
.vscode/skills/         Skills de IA usadas no desenvolvimento
```

Os scripts `explorar_dados.py` e `analise_eventos.py` são da etapa inicial do curso,
feita com a planilha do Banco VDE 2025 (não incluída aqui), e não rodam sem ela.

## Gerar a versão estática (GitHub Pages)

```bash
python exportar_html.py
```

Cria `docs/index.html`: um único arquivo com os dados compactados e os filtros
calculados no navegador, que funciona sem servidor.

## Fonte dos dados

Polícia Rodoviária Federal, dados abertos de acidentes (`datatran2026`).
Os contornos dos estados vêm do projeto *click_that_hood* (Code for America).
