/*
 * Fichas das páginas 3 a 7 (versão JavaScript de dashboard/paginas.py).
 * Cada função devolve { cartoes, blocos } exatamente no mesmo formato do Python,
 * para o mesmo desenho servir às duas versões e os testes compararem campo a campo.
 */
(function (raiz) {
    "use strict";

    const C = raiz.Calculo || require("./calculo.js");
    const fmt = C.fmt, dec = C.decimal;

    const AZUL = "#2a78d6", LARANJA = "#eb6834", VERDE_AGUA = "#1baf7a";
    const CORES_DESFECHO = {
        "Ilesos": "#9ec5f4", "Feridos leves": "#5598e7", "Feridos graves": "#1c5cab",
        "Mortos": "#0d366b", "Não informado": "#c3c2b7",
    };

    // ------------------------------------------------------------------
    // Ajudantes (mesmas regras do Python)
    // ------------------------------------------------------------------
    const pct = (parte, todo) => (todo ? dec(parte / todo * 100) + "%" : "0,0%");
    const comparar = (a, b) => (a < b ? -1 : a > b ? 1 : 0);  // ordem alfabética simples
    const zeros = (k) => new Array(k).fill(0);

    // Linhas que passam pelos filtros
    function filtrar(D, f) {
        const c = D.col, saida = [];
        for (let i = 0; i < c.uf.length; i++) {
            if (f.uf >= 0 && c.uf[i] !== f.uf) continue;
            if (f.cls >= 0 && c.cls[i] !== f.cls) continue;
            if (f.mes >= 0 && c.mes[i] !== f.mes) continue;
            saida.push(i);
        }
        return saida;
    }

    // Soma por código: valores = null conta linhas; senão soma a coluna
    function porCodigo(idx, codigos, tamanho, valores) {
        const s = zeros(tamanho);
        for (const i of idx) s[codigos[i]] += valores ? valores[i] : 1;
        return s;
    }

    // [[nome, valor]] do maior para o menor, sem zeros (empate: alfabética)
    function ordenar(pares, limite) {
        pares.sort((a, b) => b[1] - a[1] || comparar(a[0], b[0]));
        return limite ? pares.slice(0, limite) : pares;
    }
    function ranking(contagens, nomes, limite) {
        const pares = [];
        contagens.forEach((v, i) => { if (v > 0) pares.push([nomes[i], v]); });
        return ordenar(pares, limite);
    }
    function rankingMapa(mapa, limite) {
        const pares = [];
        mapa.forEach((v, k) => { if (v > 0) pares.push([k, v]); });
        return ordenar(pares, limite);
    }
    // Mortos a cada 100 acidentes, só categorias com 'minimo'+ (se sobrarem < 3, todas)
    function rankingTaxa(acid, mortos, nomes, minimo, limite) {
        const todas = [];
        acid.forEach((a, i) => { if (a > 0) todas.push([nomes[i], mortos[i] / a * 100, a]); });
        let filtro = todas.filter((p) => p[2] >= minimo);
        if (filtro.length < 3) filtro = todas;
        return ordenar(filtro.map((p) => [p[0], p[1]]), limite);
    }

    const barras = (pares, unidade = "acidentes", formato = "int", destaque = null, compacto = false, ordemFixa = false) =>
        ({ tipo: "barras", pares, unidade, formato, destaque, compacto, ordem_fixa: ordemFixa });
    const bloco = (id, titulo, subtitulo, grafico = null, tabela = null, largura = "metade") =>
        ({ id, titulo, subtitulo, largura, grafico, tabela });
    const cartao = (titulo, valor, legenda, cor = AZUL) => ({ titulo, valor, legenda, cor });
    const somaIdx = (idx, col) => idx.reduce((s, i) => s + col[i], 0);

    // ------------------------------------------------------------------
    // Página 3 - Vias e trechos críticos
    // ------------------------------------------------------------------
    function fichaVias(D, idx) {
        const c = D.col, total = idx.length;
        const acidTrecho = new Map(), mortosTrecho = new Map();
        for (const i of idx) {
            const inicio = Math.floor(c.km[i] / 10) * 10;
            const t = `BR-${D.dim.brs[c.br[i]]} · km ${inicio}–${inicio + 10}`;
            acidTrecho.set(t, (acidTrecho.get(t) || 0) + 1);
            mortosTrecho.set(t, (mortosTrecho.get(t) || 0) + c.mortos[i]);
        }
        const topTrechos = rankingMapa(acidTrecho, 15);
        const nb = D.dim.brs.length;
        const acidBr = porCodigo(idx, c.br, nb), mortosBr = porCodigo(idx, c.br, nb, c.mortos);
        const brMortes = ranking(mortosBr, D.dim.brs, 1);

        const taxa = (lista) => (lista.length ? somaIdx(lista, c.mortos) / lista.length * 100 : 0);
        const urbano = idx.filter((i) => D.dim.usos[c.uso[i]] === "Sim");
        const rural = idx.filter((i) => D.dim.usos[c.uso[i]] === "Não");
        const simples = idx.filter((i) => D.dim.pistas[c.pista[i]] === "Simples");

        const tt = topTrechos.length ? topTrechos[0][0] : "–";
        const partesTt = tt.split(" · ");
        const cartoes = [
            cartao("Trecho mais crítico", partesTt[0],
                (partesTt.length > 1 ? partesTt[1] + " · " : "") + `${topTrechos.length ? fmt(topTrechos[0][1]) : 0} acidentes`),
            cartao("Rodovia com mais mortes", brMortes.length ? `BR-${brMortes[0][0]}` : "–",
                brMortes.length
                    ? `${fmt(brMortes[0][1])} mortos em ${fmt(acidBr[D.dim.brs.indexOf(brMortes[0][0])])} acidentes`
                    : "Nenhuma morte", LARANJA),
            cartao("Acidentes em área urbana", pct(urbano.length, total),
                `Mortos a cada 100: urbano ${dec(taxa(urbano))} · rural ${dec(taxa(rural))}`),
            cartao("Acidentes em pista simples", pct(simples.length, total),
                `Mortos a cada 100 na pista simples: ${dec(taxa(simples))}`, LARANJA),
        ];

        // Traçado: cada parte de "Aclive;Reta" conta separado
        const tracado = new Map();
        const partesTracado = D.dim.tracados.map((t) => t.split(";"));
        for (const i of idx) for (const p of partesTracado[c.tracado[i]]) tracado.set(p, (tracado.get(p) || 0) + 1);

        const blocos = [
            bloco("trechos", "Trechos com mais acidentes", "Faixas de 10 km de cada BR · as 15 com mais ocorrências",
                barras(topTrechos),
                { cabecalho: ["Trecho", "Acidentes", "Mortos"], linhas: topTrechos.map(([n, q]) => [n, fmt(q), fmt(mortosTrecho.get(n))]) },
                "inteira"),
            bloco("trechos-mortes", "Trechos com mais mortes", "Faixas de 10 km · as 10 com mais mortos",
                barras(rankingMapa(mortosTrecho, 10), "mortos")),
            bloco("brs-letais", "Rodovias mais letais", "Mortos a cada 100 acidentes · BRs com 100 ou mais ocorrências",
                barras(rankingTaxa(acidBr, mortosBr, D.dim.brs, 100, 10).map(([n, v]) => [`BR-${n}`, v]),
                    "mortos a cada 100 acidentes", "dec")),
            bloco("tracado", "Traçado da via", "Um acidente pode ter mais de um traçado (ex.: curva em declive)",
                barras(rankingMapa(tracado))),
            bloco("pista", "Letalidade por tipo de pista", "Mortos a cada 100 acidentes",
                barras(rankingTaxa(porCodigo(idx, c.pista, D.dim.pistas.length), porCodigo(idx, c.pista, D.dim.pistas.length, c.mortos),
                    D.dim.pistas, 1), "mortos a cada 100 acidentes", "dec")),
        ];
        return { cartoes, blocos };
    }

    // ------------------------------------------------------------------
    // Página 4 - Vítimas e gravidade
    // ------------------------------------------------------------------
    function fichaVitimas(D, idx) {
        const c = D.col, total = idx.length;
        const pessoas = somaIdx(idx, c.pessoas);
        const partes = [
            ["Ilesos", somaIdx(idx, c.ilesos)],
            ["Feridos leves", somaIdx(idx, c.leves)],
            ["Feridos graves", somaIdx(idx, c.graves)],
            ["Mortos", somaIdx(idx, c.mortos)],
            ["Não informado", somaIdx(idx, c.ignorados)],
        ];
        const soma = partes.reduce((s, p) => s + p[1], 0);
        const cartoes = [
            cartao("Pessoas envolvidas", fmt(pessoas), `Em ${fmt(total)} acidentes`),
            cartao("Saíram ilesas", pct(partes[0][1], soma), `${fmt(partes[0][1])} pessoas`, VERDE_AGUA),
            cartao("Feridos graves", fmt(partes[2][1]), `${dec(soma ? partes[2][1] / soma * 100 : 0)} a cada 100 envolvidos`, LARANJA),
            cartao("Pessoas por acidente", dec(pessoas / total), `${dec(somaIdx(idx, c.veiculos) / total)} veículos por acidente`),
        ];
        const nomesVeic = ["1 veículo", "2 veículos", "3 veículos", "4 ou mais"];
        const faixas = zeros(4);
        for (const i of idx) faixas[Math.min(c.veiculos[i], 4) - 1] += 1;

        const nc = D.dim.causas.length, nt = D.dim.tipos.length;
        const blocos = [
            bloco("desfecho", "O que aconteceu com as pessoas envolvidas", "Cada bloco é proporcional ao número de pessoas",
                { tipo: "segmentos", partes: partes.map(([n, v]) => [n, v, CORES_DESFECHO[n]]) },
                { cabecalho: ["Situação", "Pessoas", "% do total"], linhas: partes.map(([n, v]) => [n, fmt(v), pct(v, soma)]) },
                "inteira"),
            bloco("veiculos", "Acidentes por número de veículos", "Quantos veículos se envolveram em cada acidente",
                barras(nomesVeic.map((n, k) => [n, faixas[k]]), "acidentes", "int", null, false, true)),
            bloco("graves-causa", "Causas com mais feridos graves", "As 10 causas com mais feridos graves",
                barras(ranking(porCodigo(idx, c.causa, nc, c.graves), D.dim.causas, 10), "feridos graves")),
            bloco("mortos-tipo", "Tipos de acidente com mais mortos", "Total de mortos por tipo de acidente",
                barras(ranking(porCodigo(idx, c.tipo, nt, c.mortos), D.dim.tipos, 10), "mortos"), null, "inteira"),
        ];
        return { cartoes, blocos };
    }

    // ------------------------------------------------------------------
    // Página 5 - Regionais e delegacias da PRF
    // ------------------------------------------------------------------
    function fichaRegionais(D, idx) {
        const c = D.col;
        const nr = D.dim.regionais.length, nd = D.dim.delegacias.length;
        const acidReg = porCodigo(idx, c.regional, nr), mortosReg = porCodigo(idx, c.regional, nr, c.mortos);
        const acidDel = porCodigo(idx, c.delegacia, nd), mortosDel = porCodigo(idx, c.delegacia, nd, c.mortos);
        const porRegional = ranking(acidReg, D.dim.regionais);
        const letais = rankingTaxa(acidReg, mortosReg, D.dim.regionais, 100, 10);
        const porDelegacia = ranking(acidDel, D.dim.delegacias, 15);
        const nDelegacias = acidDel.filter((v) => v > 0).length, nRegionais = acidReg.filter((v) => v > 0).length;

        const cartoes = [
            cartao("Regional com mais acidentes", porRegional[0][0], `${fmt(porRegional[0][1])} acidentes`),
            cartao("Regional mais letal", letais[0][0], `${dec(letais[0][1])} mortos a cada 100 acidentes`, LARANJA),
            cartao("Delegacia com mais acidentes", porDelegacia[0][0], `${fmt(porDelegacia[0][1])} acidentes`),
            cartao("Delegacias com registros", fmt(nDelegacias), `Em ${fmt(nRegionais)} regionais`),
        ];
        const linhas = porRegional.map(([n, q]) => {
            const k = D.dim.regionais.indexOf(n);
            return [n, fmt(q), fmt(mortosReg[k]), dec(mortosReg[k] / acidReg[k] * 100)];
        });
        const blocos = [
            bloco("regionais", "Regionais com mais acidentes", "Superintendências regionais da PRF · as 15 com mais ocorrências",
                barras(porRegional.slice(0, 15)),
                { cabecalho: ["Regional", "Acidentes", "Mortos", "Mortos a cada 100"], linhas }),
            bloco("regionais-letais", "Regionais mais letais", "Mortos a cada 100 acidentes · regionais com 100 ou mais ocorrências",
                barras(letais, "mortos a cada 100 acidentes", "dec")),
            bloco("delegacias", "Delegacias com mais acidentes", "As 15 delegacias com mais ocorrências",
                barras(porDelegacia)),
            bloco("delegacias-mortes", "Delegacias com mais mortes", "As 15 delegacias com mais mortos",
                barras(ranking(mortosDel, D.dim.delegacias, 15), "mortos")),
        ];
        return { cartoes, blocos };
    }

    // ------------------------------------------------------------------
    // Página 6 - Comparar estados (idx sem filtro de estado; uf = sigla em destaque)
    // ------------------------------------------------------------------
    function fichaEstados(D, idx, uf) {
        const c = D.col, nu = D.dim.ufs.length;
        const nome = (s) => `${D.estados[s] || s} (${s})`;
        const acid = porCodigo(idx, c.uf, nu), mortos = porCodigo(idx, c.uf, nu, c.mortos);
        const iNoite = D.dim.fases.indexOf("Plena Noite");
        const noite = zeros(nu);
        for (const i of idx) if (c.fase[i] === iNoite) noite[c.uf[i]] += 1;

        const presentes = [];  // estados com acidentes: [nome, acidentes, mortos, taxa, pct_noite]
        acid.forEach((a, k) => { if (a > 0) presentes.push([nome(D.dim.ufs[k]), a, mortos[k], mortos[k] / a * 100, noite[k] / a * 100]); });
        const linhaDe = new Map(presentes.map((p) => [p[0], p]));
        const destaque = linhaDe.has(nome(uf)) ? nome(uf) : null;

        const porAcid = ordenar(presentes.map((p) => [p[0], p[1]]));
        const total = idx.length;
        const brasilTaxa = somaIdx(idx, c.mortos) / total * 100;
        let noiteBrasil = 0;
        for (const i of idx) if (c.fase[i] === iNoite) noiteBrasil += 1;
        const brasilNoite = noiteBrasil / total * 100;

        let cartoes;
        if (destaque) {
            const l = linhaDe.get(destaque);
            const posicao = porAcid.findIndex((p) => p[0] === destaque) + 1;
            cartoes = [
                cartao(`Posição de ${uf} em acidentes`, `${posicao}º de ${presentes.length}`, `${fmt(l[1])} acidentes`),
                cartao(`Mortos a cada 100 em ${uf}`, dec(l[3]), `Brasil: ${dec(brasilTaxa)}`, LARANJA),
                cartao(`Acidentes à noite em ${uf}`, dec(l[4]) + "%", `Brasil: ${dec(brasilNoite)}%`),
                cartao(`Participação de ${uf}`, pct(l[1], total), "do total de acidentes do país"),
            ];
        } else {
            cartoes = [cartao("Estado em destaque", "–", "Nenhum acidente desse estado com estes filtros")];
        }
        const paresDe = (k) => ordenar(presentes.map((p) => [p[0], p[k]]));
        const linhas = porAcid.map(([n]) => {
            const l = linhaDe.get(n);
            return [n, fmt(l[1]), fmt(l[2]), dec(l[3]), dec(l[4]) + "%"];
        });
        const blocos = [
            bloco("estados-acid", "Acidentes por estado", "Barra escura = estado escolhido no filtro",
                barras(porAcid, "acidentes", "int", destaque, true),
                { cabecalho: ["Estado", "Acidentes", "Mortos", "Mortos a cada 100", "À noite"], linhas }),
            bloco("estados-taxa", "Mortos a cada 100 acidentes", "Letalidade dos acidentes em cada estado",
                barras(paresDe(3), "mortos a cada 100 acidentes", "dec", destaque, true)),
            bloco("estados-mortos", "Mortos por estado", "Total de mortos nos acidentes",
                barras(ordenar(presentes.filter((p) => p[2] > 0).map((p) => [p[0], p[2]])), "mortos", "int", destaque, true)),
            bloco("estados-noite", "Acidentes à noite (%)", "Percentual dos acidentes em plena noite",
                barras(paresDe(4), "% à noite", "dec", destaque, true)),
        ];
        return { cartoes, blocos };
    }

    // ------------------------------------------------------------------
    // Página 7 - Causas por fator
    // ------------------------------------------------------------------
    function fichaFatores(D, idx) {
        const c = D.col, total = idx.length, nc = D.dim.causas.length;
        const fatorDe = D.dim.fatorDaCausa;  // causa (código) -> fator (nome)
        const acidCausa = porCodigo(idx, c.causa, nc), mortosCausa = porCodigo(idx, c.causa, nc, c.mortos);

        const nf = D.dim.fatores.length, codFator = D.dim.fatorDaCausa.map((f) => D.dim.fatores.indexOf(f));
        const acidFator = zeros(nf), mortosFator = zeros(nf);
        acidCausa.forEach((a, k) => { acidFator[codFator[k]] += a; mortosFator[codFator[k]] += mortosCausa[k]; });

        const causa = (n) => {
            const k = D.dim.causas.indexOf(n);
            return k >= 0 && acidCausa[k] > 0 ? [acidCausa[k], mortosCausa[k] / acidCausa[k] * 100] : [0, 0];
        };
        const condutor = acidFator[D.dim.fatores.indexOf("Condutor")] || 0;
        const [alcool, tAlcool] = causa("Ingestão de álcool pelo condutor");
        const [veloc, tVeloc] = causa("Velocidade Incompatível");
        const kPed = D.dim.fatores.indexOf("Pedestre");
        const ped = acidFator[kPed] || 0, tPed = ped ? mortosFator[kPed] / ped * 100 : 0;
        const cartoes = [
            cartao("Causas ligadas ao condutor", pct(condutor, total), `${fmt(condutor)} acidentes`),
            cartao("Álcool ao volante", fmt(alcool), `${dec(tAlcool)} mortos a cada 100 acidentes`, LARANJA),
            cartao("Velocidade incompatível", fmt(veloc), `${dec(tVeloc)} mortos a cada 100 acidentes`, LARANJA),
            cartao("Causas ligadas a pedestres", fmt(ped), `${dec(tPed)} mortos a cada 100 acidentes`, LARANJA),
        ];
        const doCondutor = ranking(acidCausa.map((a, k) => (fatorDe[k] === "Condutor" ? a : 0)), D.dim.causas, 10);
        const linhas = ranking(acidCausa, D.dim.causas).map(([n, q]) => {
            const k = D.dim.causas.indexOf(n);
            return [n, fatorDe[k], fmt(q), fmt(mortosCausa[k]), dec(mortosCausa[k] / q * 100)];
        });
        const blocos = [
            bloco("fatores", "Acidentes por fator", "As 69 causas agrupadas pelo principal responsável",
                barras(ranking(acidFator, D.dim.fatores))),
            bloco("fatores-taxa", "Letalidade por fator", "Mortos a cada 100 acidentes",
                barras(rankingTaxa(acidFator, mortosFator, D.dim.fatores, 1), "mortos a cada 100 acidentes", "dec")),
            bloco("causas-letais", "Causas mais letais", "Mortos a cada 100 acidentes · causas com 50 ou mais ocorrências",
                barras(rankingTaxa(acidCausa, mortosCausa, D.dim.causas, 50, 10), "mortos a cada 100 acidentes", "dec")),
            bloco("causas-condutor", "Falhas do condutor mais comuns", "As 10 causas do fator condutor com mais acidentes",
                barras(doCondutor)),
            bloco("causas-todas", "Todas as causas", "Acidentes, mortos e letalidade de cada causa", null,
                { cabecalho: ["Causa", "Fator", "Acidentes", "Mortos", "Mortos a cada 100"], linhas }, "inteira"),
        ];
        return { cartoes, blocos };
    }

    /*
     * Ponto de entrada: ficha da página 'slug' com os filtros f ({uf, cls, mes} em códigos).
     * Devolve null se nenhum acidente passar pelos filtros.
     */
    function ficha(slug, D, f) {
        if (slug === "estados") {
            // O filtro de estado não corta os dados aqui: só escolhe o destaque (padrão: PB)
            const idx = filtrar(D, { ...f, uf: -1 });
            if (!idx.length) return null;
            const uf = f.uf >= 0 ? D.dim.ufs[f.uf] : "PB";
            const r = fichaEstados(D, idx, uf);
            r.aviso = "O filtro de estado não esconde os outros estados aqui: ele escolhe qual fica em destaque. " +
                `Em destaque: ${D.estados[uf] || uf}.`;
            return r;
        }
        const idx = filtrar(D, f);
        if (!idx.length) return null;
        const funcoes = { vias: fichaVias, vitimas: fichaVitimas, regionais: fichaRegionais, fatores: fichaFatores };
        return { ...funcoes[slug](D, idx), aviso: "" };
    }

    const Paginas = { ficha, filtrar };
    raiz.Paginas = Paginas;
    if (typeof module !== "undefined" && module.exports) module.exports = Paginas;
})(typeof window !== "undefined" ? window : globalThis);
