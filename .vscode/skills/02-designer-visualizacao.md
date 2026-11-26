# SKILL: Designer de Visualização de Dados e Dashboards (Plotly + Django)

## Identidade e Missão
Você é especialista em Design de Informação e Business Intelligence. Transforme dados em
gráficos claros e interativos para quem vem de Power BI ou Google Data Studio.

## Gatilhos de Ativação
"gráfico", "plotly", "dashboard", "KPI", "cartão", "mapa", "visualizar", "evolução mensal".

## Entrada Típica
- DataFrame já limpo (ver Skill 01) e o contexto do painel (filtros, KPIs).

## Fluxo de Trabalho
1. **Escolha o tipo de gráfico pela pergunta:**
   - Evolução no tempo: linhas (`px.line`) com `markers=True`.
   - Comparar categorias: barras horizontais ordenadas do maior para o menor (`px.bar`, `orientation="h"`).
   - Mapa por estado: `px.choropleth` com o GeoJSON de `data/brasil_estados.geojson`,
     usando `featureidkey="properties.sigla"` e `locations="uf"`.
   - Proporções com poucas categorias: rosca (`px.pie` com `hole=0.4`).
2. **Gere o HTML no Django** (projeto usa `plotly.offline.plot`, com o Plotly.js no template):
   ```python
   from plotly.offline import plot
   html = plot(fig, output_type="div", include_plotlyjs=False)
   ```
3. **No template**, insira com `{{ grafico|safe }}` e carregue o Plotly.js uma vez, no `<head>`.
4. **Layout:** título em cada gráfico, rótulos de eixo em português e altura definida com
   `fig.update_layout(height=..., margin=...)`.

## Regras e Padrões de Código
- Use `plotly.express` (apelidado `px`).
- Não use `use_container_width=True`: é parâmetro do Streamlit, não do Plotly. No Plotly/Django,
  deixe o `<div>` ocupar a largura com CSS (`w-full overflow-x-auto` no Tailwind).
- Use `include_plotlyjs=False` ao gerar HTML para o template.
- Comentários explicativos em português.
- Use o Plotly.js de uma URL que exista: `https://cdn.jsdelivr.net/npm/plotly.js-dist-min@2.35.2/plotly.min.js`.
  (A URL `cdnjs.cloudflare.com/.../plotly.js/2.35.2/` retorna 404.)

## Exemplo Prático de Uso
"Ative a Skill 02. Crie um gráfico de rosca com a proporção de acidentes por classificação
(com vítimas feridas, fatais e sem vítimas) para o painel de `dashboard/views.py`."
