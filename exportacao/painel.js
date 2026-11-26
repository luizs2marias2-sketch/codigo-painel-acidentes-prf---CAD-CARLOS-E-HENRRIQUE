/*
 * Desenho do painel estático: lê os dados embutidos na página, monta os filtros
 * e redesenha cartões, gráficos (Plotly.js), listas e tabelas a cada mudança.
 * Os cálculos ficam em calculo.js (window.Calculo).
 */
(function () {
    "use strict";

    const C = window.Calculo;
    const D = JSON.parse(document.getElementById("dados").textContent);
    const P = D.paleta;  // cores (as mesmas de views.py)

    const CONFIG = { displayModeBar: false, responsive: true };
    const FONTE = 'system-ui, -apple-system, "Segoe UI", sans-serif';

    // ------------------------------------------------------------------
    // Utilidades
    // ------------------------------------------------------------------
    const $ = (id) => document.getElementById(id);

    // Escapa texto antes de colocar em HTML
    function esc(texto) {
        return String(texto).replace(/[&<>"']/g, (ch) => (
            { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]
        ));
    }

    // Layout comum de todos os gráficos (igual a _estilizar em views.py)
    function layoutBase(altura) {
        const eixo = (corTexto) => ({
            gridcolor: P.grade, linecolor: P.eixo, zeroline: false, automargin: true,
            tickfont: { color: corTexto }, title: { text: "" },
        });
        return {
            height: altura,
            margin: { l: 8, r: 24, t: 8, b: 8 },
            paper_bgcolor: P.superficie, plot_bgcolor: P.superficie,
            font: { family: FONTE, size: 13, color: P.tinta2 },
            separators: ",.",
            showlegend: false,
            hovermode: "closest",
            hoverlabel: { bgcolor: "#ffffff", bordercolor: P.grade, font: { color: P.tinta1, size: 13 } },
            xaxis: eixo(P.tinta3),
            yaxis: eixo(P.tinta2),
        };
    }

    // Minigráfico SVG
    function svgSpark(s, cor, classe, rotulo) {
        if (!s) return "";
        const aria = rotulo ? `role="img" aria-label="${esc(rotulo)}"` : 'aria-hidden="true"';
        return `<svg class="${classe}" width="${s.largura}" height="${s.altura}" viewBox="0 0 ${s.largura} ${s.altura}" ${aria}>
            <polyline points="${s.pontos}" fill="none" stroke="${cor}" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round" />
            <circle cx="${s.cx}" cy="${s.cy}" r="3.5" fill="${cor}" stroke="${P.superficie}" stroke-width="2" />
        </svg>`;
    }

    // Texto da variação (seta + percentual + período)
    function htmlVariacao(v, quebraLinha) {
        if (!v) return "<span></span>";
        return `<p class="text-xs leading-tight">
            <span class="font-semibold" style="color:${v.cor}">${v.icone} ${v.texto}</span>${quebraLinha ? "<br>" : " "}
            <span class="text-tinta3">${quebraLinha ? "" : "· "}${v.periodo}</span>
            <span class="sr-only">(${v.sentido})</span></p>`;
    }

    // ------------------------------------------------------------------
    // Filtros
    // ------------------------------------------------------------------
    const selUf = $("filtro-uf"), selCls = $("filtro-cls"), selMes = $("filtro-mes");

    function preencherFiltros() {
        D.dim.ufs.forEach((sigla, i) => selUf.add(new Option(`${sigla} · ${D.estados[sigla] || sigla}`, i)));
        D.dim.classificacoes.forEach((nome, i) => selCls.add(new Option(nome, i)));
        D.dim.meses.forEach((mes, i) => selMes.add(new Option(C.rotuloMes(mes), i)));
    }

    // Página ativa: "geral" (Visão geral) ou "perfil" (Quando e como acontecem)
    let pagina = "geral";

    // Filtros e página ficam no endereço (#pagina=perfil&uf=PB): dá para compartilhar o link
    function lerEndereco() {
        const p = new URLSearchParams(location.hash.slice(1));
        pagina = D.paginas.includes(p.get("pagina")) ? p.get("pagina") : "geral";
        selUf.value = String(D.dim.ufs.indexOf(p.get("uf")));
        selCls.value = String(D.dim.classificacoes.indexOf(p.get("classificacao")));
        selMes.value = String(D.dim.meses.indexOf(p.get("mes")));
        for (const s of [selUf, selCls, selMes]) if (s.selectedIndex < 0) s.value = "-1";
    }

    function gravarEndereco(f) {
        const p = new URLSearchParams();
        if (pagina !== "geral") p.set("pagina", pagina);
        if (f.uf >= 0) p.set("uf", D.dim.ufs[f.uf]);
        if (f.cls >= 0) p.set("classificacao", D.dim.classificacoes[f.cls]);
        if (f.mes >= 0) p.set("mes", D.dim.meses[f.mes]);
        const novo = p.toString();
        history.replaceState(null, "", novo ? "#" + novo : location.pathname + location.search);
    }

    function filtrosAtuais() {
        return { uf: Number(selUf.value), cls: Number(selCls.value), mes: Number(selMes.value) };
    }

    // ------------------------------------------------------------------
    // Cartões
    // ------------------------------------------------------------------
    const CORES_VARIACAO = { neutro: P.tinta2, melhora: P.melhora, piora: P.piora };

    function desenharDestaque(R) {
        $("destaque-valor").textContent = C.fmt(R.total);
        const v = C.variacao(R.serie.Acidentes, R.meses, false, CORES_VARIACAO);
        $("destaque-variacao").innerHTML = v
            ? `<span class="font-semibold" style="color:${v.cor}">${v.icone} ${v.texto}</span>
               <span class="text-tinta3">· ${v.periodo}</span><span class="sr-only">(${v.sentido})</span>`
            : "";
        const s = C.sparkline(R.serie.Acidentes, 220, 48);
        $("destaque-spark").innerHTML = s
            ? svgSpark(s, P.serie1, "w-full sm:w-[260px] h-auto", "Tendência mensal de acidentes") +
              '<p class="mt-1 text-xs text-tinta3">Acidentes por mês · o ponto marca o último mês</p>'
            : "";
    }

    function desenharCartoes(R) {
        const cor = D.paleta.indicador;
        const cartoes = [
            ["Pessoas mortas", R.mortos, "Mortos", `Em ${C.fmt(R.comMortos)} acidentes`, cor.Mortos],
            ["Acidentes com mortos", R.comMortos, "Fatais", "Ao menos uma vítima fatal", cor.Mortos],
            ["Pessoas feridas", R.feridos, "Feridos", "Feridos leves e graves", cor.Feridos],
            ["Pessoas envolvidas", R.pessoas, "Pessoas", "Condutores, passageiros e pedestres", cor.Acidentes],
            ["Veículos envolvidos", R.veiculos, "Veiculos", "Veículos nos acidentes", cor.Acidentes],
        ];
        $("cartoes").innerHTML = cartoes.map(([titulo, valor, serie, legenda, c]) => {
            const s = C.sparkline(R.serie[serie]);
            const v = C.variacao(R.serie[serie], R.meses, false, CORES_VARIACAO);
            return `<article class="relative overflow-hidden rounded-xl bg-superficie ring-1 ring-black/10 p-5 pt-6 flex flex-col">
                <span class="absolute inset-x-0 top-0 h-1" style="background:${c}" aria-hidden="true"></span>
                <p class="text-sm font-medium text-tinta2 flex items-center gap-2">
                    <span class="inline-block h-2.5 w-2.5 rounded-full" style="background:${c}" aria-hidden="true"></span>${titulo}
                </p>
                <p class="mt-1 text-3xl font-semibold tracking-tight text-tinta1">${C.fmt(valor)}</p>
                <p class="mt-1 text-xs text-tinta3">${legenda}</p>
                <div class="mt-auto pt-4 flex items-end justify-between gap-2">
                    ${htmlVariacao(v, true)}
                    ${svgSpark(s, c, "shrink-0 max-w-[55%] h-auto")}
                </div>
            </article>`;
        }).join("");
    }

    // ------------------------------------------------------------------
    // Evolução mensal: pequenos múltiplos com máximo e mínimo
    // ------------------------------------------------------------------
    function desenharMensal(R) {
        const nomes = Object.keys(D.paleta.indicador);  // Acidentes, Mortos, Feridos
        const meses = R.meses.map(C.rotuloMes);
        const espaco = 0.07, largura = (1 - 2 * espaco) / 3;
        const layout = layoutBase(320);
        layout.margin = { l: 8, r: 16, t: 36, b: 8 };
        layout.annotations = [];
        const traces = [];

        nomes.forEach((nome, k) => {
            const sufixo = k === 0 ? "" : String(k + 1);
            const valores = R.serie[nome];
            const n = valores.length;
            const textos = new Array(n).fill(""), posicoes = new Array(n).fill("top center");
            const tamanhos = new Array(n).fill(7);
            if (n > 1) {
                const iMax = valores.indexOf(Math.max(...valores));
                const iMin = valores.indexOf(Math.min(...valores));
                textos[iMax] = `<b>máx ${C.fmt(valores[iMax])}</b>`;
                textos[iMin] = `<b>mín ${C.fmt(valores[iMin])}</b>`;
                posicoes[iMin] = "bottom center";
                tamanhos[iMax] = tamanhos[iMin] = 12;
            }
            const cor = D.paleta.indicador[nome];
            traces.push({
                type: "scatter", mode: "lines+markers+text",
                x: meses, y: valores, xaxis: "x" + sufixo, yaxis: "y" + sufixo, name: nome,
                line: { width: 2, color: cor },
                marker: { size: tamanhos, color: cor, line: { width: 2, color: P.superficie } },
                text: textos, textposition: posicoes, textfont: { color: P.tinta1, size: 11 },
                cliponaxis: false,
                hovertemplate: "<b>%{x}</b><br>%{y:,}<extra></extra>",
            });

            // Eixos do painel k, com folga para os rótulos de máx/mín
            const menor = Math.min(...valores), maior = Math.max(...valores);
            const folga = (maior - menor) * 0.35 || maior * 0.1 || 1;
            const inicio = k * (largura + espaco);
            layout["xaxis" + sufixo] = {
                ...layoutBase(0).xaxis, domain: [inicio, inicio + largura], anchor: "y" + sufixo,
                showgrid: false, tickangle: 0, type: "category",
            };
            layout["yaxis" + sufixo] = {
                ...layoutBase(0).yaxis, anchor: "x" + sufixo, range: [menor - folga, maior + folga],
                tickformat: "~s", nticks: 5,
            };
            layout.annotations.push({
                text: `<b>${nome}</b>`, x: inicio + largura / 2, xref: "paper", y: 1, yref: "paper",
                yanchor: "bottom", showarrow: false, font: { size: 13, color: P.tinta1 },
            });
        });
        Plotly.react("grafico-mensal", traces, layout, CONFIG);

        $("tabela-mensal").innerHTML = R.meses.map((m, i) =>
            `<tr class="border-b border-grade/60"><td class="py-1.5 pr-4">${C.rotuloMes(m)}</td>
             <td class="py-1.5 pr-4 text-right">${C.fmt(R.serie.Acidentes[i])}</td>
             <td class="py-1.5 pr-4 text-right">${C.fmt(R.serie.Mortos[i])}</td>
             <td class="py-1.5 text-right">${C.fmt(R.serie.Feridos[i])}</td></tr>`).join("");
    }

    // ------------------------------------------------------------------
    // Rankings em barras (maior e menor em destaque)
    // ------------------------------------------------------------------
    /*
     * Barras horizontais (igual a _barras_ranking em views.py).
     * opcoes.formato: valor -> texto (padrão: inteiro) · opcoes.hover: formato no Plotly
     * opcoes.destaque: nome da barra em azul escuro (estado escolhido)
     * opcoes.compacto: barras mais baixas (para 27 estados) · opcoes.ordemFixa: não ordena
     */
    function desenharBarras(idDiv, idTabela, pares, unidade, opcoes = {}) {
        const formato = opcoes.formato || C.fmt;
        const hover = opcoes.hover || "%{x:,}";
        // Plotly desenha de baixo para cima: ordenado = menor embaixo; ordem fixa = invertida
        const ord = opcoes.ordemFixa ? pares.slice().reverse() : pares.slice().sort((a, b) => a[1] - b[1]);
        const n = ord.length;
        const valores = ord.map((p) => p[1]);
        const iMaior = opcoes.ordemFixa ? valores.indexOf(Math.max(...valores)) : n - 1;
        const iMenor = opcoes.ordemFixa ? valores.indexOf(Math.min(...valores)) : 0;
        const cores = [], textos = [];
        ord.forEach(([nome, valor], i) => {
            const numero = formato(valor);
            let marca = "";
            if (n > 1 && i === iMaior) marca = "  ▲ maior";
            else if (n > 1 && i === iMenor) marca = "  ▼ menor";
            if (opcoes.destaque != null && nome === opcoes.destaque) {
                cores.push(P.destaque); textos.push(`<b>${numero}</b>${marca}  ● escolhido`);
            } else if (marca) {
                cores.push(P.serie1); textos.push(`<b>${numero}</b>${marca}`);
            } else {
                cores.push(P.barraClara); textos.push(numero);
            }
        });
        const trace = {
            type: "bar", orientation: "h",
            x: ord.map((p) => p[1]),
            y: ord.map((p) => C.quebrar(p[0])),
            customdata: ord.map((p) => [p[0]]),
            marker: { color: cores, cornerradius: 4 },
            width: 0.55,
            text: textos, texttemplate: "%{text}", textposition: "outside",
            textfont: { color: P.tinta2 }, cliponaxis: false,
            hovertemplate: "<b>%{customdata[0]}</b><br>" + hover + " " + unidade + "<extra></extra>",
        };
        const layout = layoutBase((opcoes.compacto ? 26 : 42) * n + 24);
        layout.margin = { l: 8, r: opcoes.destaque != null ? 170 : 110, t: 8, b: 8 };
        layout.xaxis.visible = false;
        layout.yaxis = { ...layout.yaxis, showgrid: false, ticks: "", type: "category" };
        if (opcoes.compacto) layout.yaxis.tickfont = { color: P.tinta2, size: 11 };
        Plotly.react(idDiv, [trace], layout, CONFIG);

        if (idTabela) {
            $(idTabela).innerHTML = pares.map(([nome, valor]) =>
                `<tr class="border-b border-grade/60"><td class="py-1.5 pr-4">${esc(nome)}</td>
                 <td class="py-1.5 text-right num">${formato(valor)}</td></tr>`).join("");
        }
    }

    // ------------------------------------------------------------------
    // Páginas 3 a 7: desenho genérico de uma ficha (igual a ficha.html no Django)
    // ------------------------------------------------------------------
    function htmlTabela(t) {
        return `<table class="min-w-full text-sm">
            <thead class="text-left text-tinta2 border-b border-grade sticky top-0 bg-superficie"><tr>${
                t.cabecalho.map((h, k) => `<th class="py-2 pr-4 font-medium ${k ? "text-right" : ""}">${esc(h)}</th>`).join("")}</tr></thead>
            <tbody class="num text-tinta1">${t.linhas.map((l) => `<tr class="border-b border-grade/60">${
                l.map((v, k) => `<td class="py-1.5 pr-4 ${k ? "text-right" : ""}">${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody>
        </table>`;
    }

    function htmlSegmentos(titulo, partes) {
        const soma = partes.reduce((s, p) => s + p[1], 0) || 1;
        const visiveis = partes.filter((p) => p[1] > 0).map(([nome, valor, cor]) => {
            const p = valor / soma * 100;
            const claro = cor === "#9ec5f4" || cor === "#c3c2b7";
            return { nome, valor: C.fmt(valor), pct: C.decimal(p) + "%", largura: p.toFixed(4), cor,
                     corTexto: claro ? P.tinta1 : "#ffffff", rotulo: p >= 7 };
        });
        return `<div class="mt-4 flex h-7 w-full gap-0.5" role="img" aria-label="${esc(titulo)}">${visiveis.map((s) =>
            `<div class="h-7 rounded flex items-center px-2 overflow-hidden" title="${esc(s.nome)}: ${s.valor} (${s.pct})"
                  style="width:${s.largura}%;background:${s.cor};color:${s.corTexto}">${
                s.rotulo ? `<span class="text-xs font-semibold whitespace-nowrap">${s.pct}</span>` : ""}</div>`).join("")}</div>
            <ul class="mt-3 flex flex-wrap gap-x-5 gap-y-1.5">${visiveis.map((s) =>
                `<li class="flex items-center gap-2 text-sm text-tinta1"><span class="inline-block h-3 w-3 rounded-sm" style="background:${s.cor}"></span>
                 ${esc(s.nome)} <span class="text-tinta3 num">${s.valor} · ${s.pct}</span></li>`).join("")}</ul>`;
    }

    function desenharFicha(slug, F) {
        const cartoes = F.cartoes.map((c) =>
            `<article class="relative overflow-hidden rounded-xl bg-superficie ring-1 ring-black/10 p-5 pt-6">
                <span class="absolute inset-x-0 top-0 h-1" style="background:${c.cor}" aria-hidden="true"></span>
                <p class="text-sm font-medium text-tinta2 flex items-center gap-2">
                    <span class="inline-block h-2.5 w-2.5 rounded-full" style="background:${c.cor}" aria-hidden="true"></span>${esc(c.titulo)}
                </p>
                <p class="mt-1 text-3xl font-semibold tracking-tight text-tinta1 break-words">${esc(c.valor)}</p>
                <p class="mt-1 text-xs text-tinta3">${esc(c.legenda)}</p>
            </article>`).join("");

        const blocos = F.blocos.map((b) => {
            const g = b.grafico;
            let corpo = "";
            if (g && g.tipo === "segmentos") corpo = htmlSegmentos(b.titulo, g.partes);
            else if (g && g.pares.length) corpo = `<div id="g-${slug}-${b.id}" class="mt-3 w-full"></div>`;
            let tabela = "";
            if (b.tabela) {
                tabela = g
                    ? `<details class="mt-3"><summary class="cursor-pointer text-sm font-medium text-serie1 inline-flex items-center gap-1">
                         <span class="seta inline-block transition-transform">›</span> Ver dados em tabela</summary>
                         <div class="mt-2 overflow-x-auto">${htmlTabela(b.tabela)}</div></details>`
                    : `<div class="mt-2 overflow-x-auto max-h-[480px] overflow-y-auto">${htmlTabela(b.tabela)}</div>`;
            }
            return `<article class="rounded-xl bg-superficie ring-1 ring-black/10 p-5 min-w-0 ${b.largura === "inteira" ? "lg:col-span-2" : ""}">
                <h2 class="text-base font-semibold text-tinta1">${esc(b.titulo)}</h2>
                <p class="mt-0.5 text-sm text-tinta3">${esc(b.subtitulo)}</p>${corpo}${tabela}</article>`;
        }).join("");

        const aviso = F.aviso
            ? `<p class="rounded-lg bg-[#eef5fe] ring-1 ring-[#9ec5f4] px-4 py-3 text-sm text-[#0d366b]">${esc(F.aviso)}</p>` : "";
        $("pagina-" + slug).innerHTML = aviso +
            `<section class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">${cartoes}</section>
             <section class="grid grid-cols-1 lg:grid-cols-2 gap-6">${blocos}</section>`;

        // Depois do HTML pronto, desenha os gráficos de barras
        for (const b of F.blocos) {
            const g = b.grafico;
            if (!g || g.tipo !== "barras" || !g.pares.length) continue;
            const decimal = g.formato === "dec";
            desenharBarras(`g-${slug}-${b.id}`, null, g.pares, g.unidade, {
                formato: decimal ? C.decimal : C.fmt, hover: decimal ? "%{x:.1f}" : "%{x:,}",
                destaque: g.destaque, compacto: g.compacto, ordemFixa: g.ordem_fixa,
            });
        }
    }

    // ------------------------------------------------------------------
    // Página 2 - Quando e como os acidentes acontecem
    // ------------------------------------------------------------------
    const DIAS = D.dim.diasRotulo;  // Segunda ... Domingo

    function desenharPerfil(R) {
        const corAcid = D.paleta.indicador.Acidentes, corMortos = D.paleta.indicador.Mortos;
        const cartoes = [
            ["Horário de pico", `${R.horaPico}h às ${R.horaPico + 1}h`, `${C.fmt(R.porHora[R.horaPico])} acidentes nessa faixa`, corAcid],
            ["Dia com mais acidentes", DIAS[R.diaPico], `${C.fmt(R.porDia[R.diaPico])} acidentes`, corAcid],
            ["Acidentes à noite", `${C.decimal(R.noite / R.total * 100)}%`, `${C.fmt(R.noite)} em plena noite`, corAcid],
            ["Mortos a cada 100 acidentes", C.decimal(R.letalidade), `${C.fmt(R.mortos)} mortos no total`, corMortos],
        ];
        $("cartoes-perfil").innerHTML = cartoes.map(([titulo, valor, legenda, cor]) =>
            `<article class="relative overflow-hidden rounded-xl bg-superficie ring-1 ring-black/10 p-5 pt-6">
                <span class="absolute inset-x-0 top-0 h-1" style="background:${cor}" aria-hidden="true"></span>
                <p class="text-sm font-medium text-tinta2 flex items-center gap-2">
                    <span class="inline-block h-2.5 w-2.5 rounded-full" style="background:${cor}" aria-hidden="true"></span>${titulo}
                </p>
                <p class="mt-1 text-3xl font-semibold tracking-tight text-tinta1">${valor}</p>
                <p class="mt-1 text-xs text-tinta3">${legenda}</p>
            </article>`).join("");

        // Mapa de calor dia x hora, com máximo e mínimo marcados
        const horas = Array.from({ length: 24 }, (_, h) => h + "h");
        const escala = P.escalaAzul.map((cor, i) => [i / (P.escalaAzul.length - 1), cor]);
        const layout = layoutBase(320);
        layout.margin = { l: 8, r: 8, t: 8, b: 8 };
        layout.xaxis = { ...layout.xaxis, showgrid: false, tickangle: 0, tickfont: { color: P.tinta3, size: 11 }, type: "category" };
        layout.yaxis = { ...layout.yaxis, showgrid: false, autorange: "reversed", type: "category" };
        let pMax = [0, 0], pMin = [0, 0];
        R.calor.forEach((linha, d) => linha.forEach((v, h) => {
            if (v > R.calor[pMax[0]][pMax[1]]) pMax = [d, h];
            if (v < R.calor[pMin[0]][pMin[1]]) pMin = [d, h];
        }));
        layout.annotations = [
            [pMax, "▲ máx", "#ffffff"], [pMin, "▼ mín", P.tinta1],
        ].map(([[d, h], texto, cor]) => ({
            x: horas[h], y: DIAS[d], text: `<b>${texto}</b>`, showarrow: false, font: { color: cor, size: 10 },
        }));
        Plotly.react("grafico-calor", [{
            type: "heatmap", z: R.calor, x: horas, y: DIAS, colorscale: escala, xgap: 2, ygap: 2,
            hovertemplate: "<b>%{y}, %{x}</b><br>%{z:,} acidentes<extra></extra>",
            colorbar: {
                title: { text: "Acidentes", font: { color: P.tinta2, size: 12 } },
                thickness: 10, len: 0.8, outlinewidth: 0, tickfont: { color: P.tinta3 }, tickformat: "~s",
            },
        }], layout, CONFIG);
        $("tabela-dias").innerHTML = DIAS.map((dia, d) =>
            `<tr class="border-b border-grade/60"><td class="py-1.5 pr-4">${dia}</td>
             <td class="py-1.5 pr-4 text-right">${C.fmt(R.porDia[d])}</td>
             <td class="py-1.5 text-right">${R.picoDia[d] >= 0 ? R.picoDia[d] + "h" : "–"}</td></tr>`).join("");

        // Tipos de acidente: quantidade e letalidade
        desenharBarras("grafico-tipos", null, R.topTipos, "acidentes");
        desenharBarras("grafico-letalidade", null, R.topLetais, "mortos a cada 100 acidentes",
            { formato: C.decimal, hover: "%{x:.1f}" });
        $("tabela-tipos").innerHTML = R.tipos.map((t) =>
            `<tr class="border-b border-grade/60"><td class="py-1.5 pr-4">${esc(t.nome)}</td>
             <td class="py-1.5 pr-4 text-right">${C.fmt(t.acidentes)}</td>
             <td class="py-1.5 pr-4 text-right">${C.fmt(t.mortos)}</td>
             <td class="py-1.5 text-right">${C.decimal(t.taxa)}</td></tr>`).join("");

        // Clima e fase do dia
        desenharBarras("grafico-clima", null, R.clima, "acidentes");
        desenharBarras("grafico-fase", null, R.fase, "acidentes");
    }

    // ------------------------------------------------------------------
    // Mapa por estado + lista de estados
    // ------------------------------------------------------------------
    function desenharMapaEstados(R) {
        const siglas = R.ufs.map((p) => p[0]);
        const valores = R.ufs.map((p) => p[1]);
        const escala = P.escalaAzul.map((cor, i) => [i / (P.escalaAzul.length - 1), cor]);
        const traces = [{
            type: "choropleth", geojson: D.geojson, featureidkey: "properties.sigla",
            locations: siglas, z: valores, colorscale: escala,
            customdata: siglas.map((s) => D.estados[s] || s),
            marker: { line: { color: P.superficie, width: 1 } },
            hovertemplate: "<b>%{customdata}</b><br>%{z:,} acidentes<extra></extra>",
            colorbar: {
                title: { text: "Acidentes", font: { color: P.tinta2, size: 12 } },
                thickness: 10, len: 0.6, outlinewidth: 0, tickfont: { color: P.tinta3 }, tickformat: "~s",
            },
        }];
        if (R.ufs.length > 1) {
            const maior = R.ufs[0], menor = R.ufs[R.ufs.length - 1];
            const extremos = [[maior, "▲ maior"], [menor, "▼ menor"]];
            traces.push({
                type: "scattergeo", mode: "markers+text",
                lat: extremos.map(([p]) => D.centros[p[0]][0]),
                lon: extremos.map(([p]) => D.centros[p[0]][1]),
                text: extremos.map(([p, t]) => `<b>${p[0]}</b> ${t}<br>${C.fmt(p[1])}`),
                textposition: "middle right",
                marker: { size: 9, color: P.tinta1, line: { width: 2, color: P.superficie } },
                textfont: { color: P.tinta1, size: 12 },
                hoverinfo: "skip", showlegend: false,
            });
        }
        const layout = layoutBase(440);
        layout.margin = { l: 0, r: 0, t: 0, b: 0 };
        layout.geo = { fitbounds: "locations", visible: false, bgcolor: P.superficie };
        Plotly.react("grafico-mapa", traces, layout, CONFIG);

        const maiorValor = valores[0], menorValor = valores[valores.length - 1];
        $("lista-ufs").innerHTML = R.ufs.map(([sigla, valor], i) => {
            let marca = "";
            if (R.ufs.length > 1 && valor === maiorValor) marca = '<span class="ml-1 rounded-full bg-[#cde2fb] px-2 py-0.5 text-[11px] font-semibold text-[#0d366b]">▲ maior</span>';
            else if (R.ufs.length > 1 && valor === menorValor) marca = '<span class="ml-1 rounded-full bg-[#f0efec] px-2 py-0.5 text-[11px] font-semibold text-tinta2">▼ menor</span>';
            return `<li>
                <div class="flex items-baseline justify-between text-sm">
                    <span class="text-tinta1"><span class="text-tinta3 num">${i + 1}.</span> ${esc(D.estados[sigla] || sigla)} <span class="text-tinta3">(${sigla})</span>${marca}</span>
                    <span class="num text-tinta1">${C.fmt(valor)}</span>
                </div>
                <div class="mt-1 h-1.5 rounded-full bg-[#cde2fb]">
                    <div class="h-1.5 rounded-full bg-serie1" style="width:${(valor / maiorValor * 100).toFixed(1)}%"></div>
                </div>
            </li>`;
        }).join("");
    }

    // ------------------------------------------------------------------
    // Mapa das rodovias (um ponto por acidente) + ranking das BRs
    // ------------------------------------------------------------------
    function desenharRodovias(R) {
        const c = D.col;
        const grupos = {};  // classificação -> arrays do trace
        for (const nome of Object.keys(P.gravidade)) {
            grupos[nome] = { lat: [], lon: [], customdata: [] };
        }
        let latMin = 90, latMax = -90, lonMin = 180, lonMax = -180;
        for (const i of R.indices) {
            const nome = D.dim.classificacoes[c.cls[i]];
            const g = grupos[nome];
            if (!g) continue;  // "Não informado" não entra no mapa
            const lat = c.lat[i] / 1e4, lon = c.lon[i] / 1e4;
            g.lat.push(lat); g.lon.push(lon);
            g.customdata.push([D.dim.brs[c.br[i]], c.km[i], D.dim.municipios[c.mun[i]]]);
            if (lat < latMin) latMin = lat; if (lat > latMax) latMax = lat;
            if (lon < lonMin) lonMin = lon; if (lon > lonMax) lonMax = lon;
        }
        // Fatais por último = desenhados por cima
        const traces = Object.keys(P.gravidade).map((nome) => ({
            type: "scattermap", mode: "markers", name: nome,
            lat: grupos[nome].lat, lon: grupos[nome].lon, customdata: grupos[nome].customdata,
            marker: { size: 5, opacity: 0.65, color: P.gravidade[nome] },
            hovertemplate: "<b>BR-%{customdata[0]} · km %{customdata[1]}</b><br>%{customdata[2]}<extra>" + nome + "</extra>",
        }));

        const extensao = Math.max(lonMax - lonMin, (latMax - latMin) * 1.2, 0.5);
        const zoom = Math.max(2.5, Math.min(9, Math.log2(520 * 360 / (512 * extensao)) - 0.1));
        const layout = layoutBase(520);
        layout.margin = { l: 0, r: 0, t: 0, b: 0 };
        layout.showlegend = true;
        layout.legend = {
            orientation: "h", x: 0.01, y: 0.99, xanchor: "left", yanchor: "top",
            bgcolor: "rgba(252,252,251,0.92)", bordercolor: P.grade, borderwidth: 1,
            font: { color: P.tinta1, size: 12 }, itemsizing: "constant",
        };
        layout.map = {
            style: "carto-positron",
            center: { lat: (latMin + latMax) / 2, lon: (lonMin + lonMax) / 2 },
            zoom,
        };
        Plotly.react("grafico-rodovias", traces, layout, CONFIG);

        const maior = R.brs.length ? R.brs[0][1] : 1;
        $("lista-brs").innerHTML = R.brs.map(([br, qtd, mortos], i) => `<li>
            <div class="flex items-baseline justify-between text-sm">
                <span class="text-tinta1"><span class="text-tinta3 num">${i + 1}.</span>
                    <span class="font-semibold">BR-${esc(br)}</span>
                    ${i === 0 ? '<span class="ml-1 rounded-full bg-[#cde2fb] px-2 py-0.5 text-[11px] font-semibold text-[#0d366b]">▲ maior</span>' : ""}
                </span>
                <span class="num text-tinta1">${C.fmt(qtd)}</span>
            </div>
            <div class="mt-1 h-1.5 rounded-full bg-[#cde2fb]">
                <div class="h-1.5 rounded-full bg-serie1" style="width:${(qtd / maior * 100).toFixed(1)}%"></div>
            </div>
            <p class="mt-0.5 text-xs text-tinta3">${C.fmt(mortos)} mortos</p>
        </li>`).join("");
    }

    // ------------------------------------------------------------------
    // Redesenho geral
    // ------------------------------------------------------------------
    // Mostra a aba ativa e esconde a outra
    function mostrarPagina() {
        for (const nome of D.paginas) {
            const ativa = nome === pagina;
            $("pagina-" + nome).classList.toggle("hidden", !ativa);
            const aba = $("aba-" + nome);
            aba.classList.toggle("bg-plano", ativa);
            aba.classList.toggle("text-tinta1", ativa);
            aba.classList.toggle("text-white/85", !ativa);
            aba.setAttribute("aria-selected", ativa ? "true" : "false");
        }
    }

    function desenhar() {
        const f = filtrosAtuais();
        gravarEndereco(f);
        mostrarPagina();
        $("limpar").classList.toggle("hidden", f.uf < 0 && f.cls < 0 && f.mes < 0);

        // Em "Comparar estados" o filtro de estado só escolhe o destaque: os dados vêm sem ele
        const R = C.calcular(D, pagina === "estados" ? { ...f, uf: -1 } : f);
        $("sem-dados").classList.toggle("hidden", R !== null);
        $("conteudo").classList.toggle("hidden", R === null);
        if (!R) { $("periodo").textContent = ""; return; }

        const periodo = R.meses.length === 1
            ? C.rotuloMes(R.meses[0])
            : `${C.rotuloMes(R.meses[0])} a ${C.rotuloMes(R.meses[R.meses.length - 1])}`;
        $("periodo").textContent = " · " + periodo;

        // Desenha só a página visível (a outra é desenhada quando o usuário trocar de aba)
        if (pagina === "perfil") {
            desenharPerfil(C.calcularPerfil(D, f));
        } else if (pagina !== "geral") {
            desenharFicha(pagina, window.Paginas.ficha(pagina, D, f));
        } else {
            desenharDestaque(R);
            desenharCartoes(R);
            desenharMensal(R);
            desenharBarras("grafico-causas", "tabela-causas", R.causas.map((p) => [p[0], p[1]]), "acidentes");
            desenharBarras("grafico-municipios", "tabela-municipios", R.municipios.map((p) => [p[0], p[1]]), "acidentes");
            desenharMapaEstados(R);
            desenharRodovias(R);
        }
        // Gráficos desenhados enquanto a aba estava escondida precisam reajustar a largura
        if (window.Plotly && Plotly.Plots && window.requestAnimationFrame) {
            requestAnimationFrame(() => {
                document.querySelectorAll("#pagina-" + pagina + " .js-plotly-plot")
                    .forEach((div) => Plotly.Plots.resize(div));
            });
        }
    }

    preencherFiltros();
    lerEndereco();
    for (const s of [selUf, selCls, selMes]) s.addEventListener("change", desenhar);
    for (const nome of D.paginas) {
        $("aba-" + nome).addEventListener("click", () => { pagina = nome; desenhar(); });
    }
    $("limpar").addEventListener("click", () => {
        selUf.value = selCls.value = selMes.value = "-1";
        desenhar();
    });
    window.addEventListener("hashchange", () => { lerEndereco(); desenhar(); });
    desenhar();
})();
