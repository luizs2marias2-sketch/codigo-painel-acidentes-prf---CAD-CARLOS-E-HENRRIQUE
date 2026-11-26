/*
 * Cálculos do painel estático (sem mexer na página).
 * Recebe os dados compactados (D) e os filtros escolhidos, e devolve os números
 * de cada cartão, gráfico e lista. É a versão em JavaScript da lógica de views.py.
 *
 * Funciona no navegador (window.Calculo) e no Node (module.exports), para testes.
 */
(function (raiz) {
    "use strict";

    const MESES_PT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

    // '2026-03' -> 'mar/26'
    function rotuloMes(mes) {
        const [ano, numero] = mes.split("-");
        return MESES_PT[Number(numero) - 1] + "/" + ano.slice(2);
    }

    // 61212 -> '61.212'
    function fmt(numero) {
        return Math.round(numero).toLocaleString("pt-BR");
    }

    // Quebra rótulos longos em linhas de até 'largura' caracteres (Plotly usa <br>)
    function quebrar(texto, largura = 34) {
        const palavras = String(texto).split(/\s+/);
        const linhas = [];
        let atual = "";
        for (const p of palavras) {
            if (!atual) atual = p;
            else if ((atual + " " + p).length <= largura) atual += " " + p;
            else { linhas.push(atual); atual = p; }
        }
        if (atual) linhas.push(atual);
        return linhas.join("<br>");
    }

    // Pontos do minigráfico SVG (precisa de 2+ meses), igual a _sparkline em views.py
    function sparkline(valores, largura = 120, altura = 32, margem = 4) {
        if (valores.length < 2) return null;
        const menor = Math.min(...valores), maior = Math.max(...valores);
        const faixa = (maior - menor) || 1;
        const passo = (largura - 2 * margem) / (valores.length - 1);
        const pontos = valores.map((v, i) => [
            margem + i * passo,
            margem + (altura - 2 * margem) * (1 - (v - menor) / faixa),
        ]);
        const ultimo = pontos[pontos.length - 1];
        return {
            pontos: pontos.map(([x, y]) => x.toFixed(1) + "," + y.toFixed(1)).join(" "),
            cx: ultimo[0].toFixed(1), cy: ultimo[1].toFixed(1), largura, altura,
        };
    }

    // Variação do último mês contra o anterior, igual a _variacao em views.py
    function variacao(valores, meses, subirEBom = false, cores) {
        const n = valores.length;
        if (n < 2 || valores[n - 2] === 0) return null;
        const pct = (valores[n - 1] - valores[n - 2]) / valores[n - 2] * 100;
        const periodo = rotuloMes(meses[n - 1]) + " vs " + rotuloMes(meses[n - 2]);
        if (Math.round(pct * 10) / 10 === 0) {
            return { texto: "0,0%", icone: "■", cor: cores.neutro, periodo, sentido: "estável" };
        }
        const subiu = pct > 0;
        const bom = subiu === subirEBom;
        return {
            texto: (subiu ? "+" : "") + pct.toFixed(1).replace(".", ",") + "%",
            icone: subiu ? "▲" : "▼",
            cor: bom ? cores.melhora : cores.piora,
            periodo,
            sentido: bom ? "melhora" : "piora",
        };
    }

    // Lista [nome, valor, código] ordenada do maior para o menor (empate: ordem alfabética)
    function ranking(contagens, nomes, limite) {
        const pares = [];
        contagens.forEach((v, i) => { if (v > 0) pares.push([nomes[i], v, i]); });
        pares.sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "pt-BR"));
        return limite ? pares.slice(0, limite) : pares;
    }

    /*
     * Aplica os filtros e soma tudo numa só passada pelos dados.
     * filtros = { uf, cls, mes } com o código da opção, ou -1 para "todos".
     * Devolve null quando nenhum acidente passa pelos filtros.
     */
    function calcular(D, filtros) {
        const c = D.col;
        const n = c.uf.length;
        const zeros = (k) => new Array(k).fill(0);
        const nm = D.dim.meses.length;

        // Somas por mês
        const mAcid = zeros(nm), mMort = zeros(nm), mFer = zeros(nm);
        const mPes = zeros(nm), mVei = zeros(nm), mFat = zeros(nm);
        // Contagens por causa, município, estado e BR
        const porCausa = zeros(D.dim.causas.length);
        const porMun = zeros(D.dim.municipios.length);
        const porUf = zeros(D.dim.ufs.length);
        const porBr = zeros(D.dim.brs.length);
        const mortosBr = zeros(D.dim.brs.length);

        let total = 0, mortos = 0, feridos = 0, pessoas = 0, veiculos = 0, comMortos = 0;
        const indices = [];  // linhas que passaram nos filtros (usadas no mapa de pontos)

        for (let i = 0; i < n; i++) {
            if (filtros.uf >= 0 && c.uf[i] !== filtros.uf) continue;
            if (filtros.cls >= 0 && c.cls[i] !== filtros.cls) continue;
            if (filtros.mes >= 0 && c.mes[i] !== filtros.mes) continue;

            indices.push(i);
            const mo = c.mortos[i], fe = c.feridos[i], pe = c.pessoas[i], ve = c.veiculos[i];
            const m = c.mes[i];
            total += 1; mortos += mo; feridos += fe; pessoas += pe; veiculos += ve;
            if (mo > 0) comMortos += 1;

            mAcid[m] += 1; mMort[m] += mo; mFer[m] += fe; mPes[m] += pe; mVei[m] += ve;
            if (mo > 0) mFat[m] += 1;

            porCausa[c.causa[i]] += 1;
            porMun[c.mun[i]] += 1;
            porUf[c.uf[i]] += 1;
            porBr[c.br[i]] += 1;
            mortosBr[c.br[i]] += mo;
        }
        if (total === 0) return null;

        // Só os meses que têm acidentes (como o groupby do Pandas)
        const presentes = [];
        for (let m = 0; m < nm; m++) if (mAcid[m] > 0) presentes.push(m);
        const daSerie = (arr) => presentes.map((m) => arr[m]);

        return {
            total, mortos, feridos, pessoas, veiculos, comMortos,
            meses: presentes.map((m) => D.dim.meses[m]),
            serie: {
                Acidentes: daSerie(mAcid), Mortos: daSerie(mMort), Feridos: daSerie(mFer),
                Pessoas: daSerie(mPes), Veiculos: daSerie(mVei), Fatais: daSerie(mFat),
            },
            causas: ranking(porCausa, D.dim.causas, 10),
            municipios: ranking(porMun, D.dim.municipios, 10),
            ufs: ranking(porUf, D.dim.ufs),
            brs: ranking(porBr, D.dim.brs, 10).map(([br, qtd, i]) => [br, qtd, mortosBr[i]]),
            indices,
        };
    }

    // 8.43 -> '8,4'
    function decimal(numero) {
        return numero.toFixed(1).replace(".", ",");
    }

    // Posição do primeiro maior valor de uma lista
    function posicaoMaior(lista) {
        let p = 0;
        for (let i = 1; i < lista.length; i++) if (lista[i] > lista[p]) p = i;
        return p;
    }

    /*
     * Página 2 - Quando e como: dia x hora, tipo de acidente, clima e fase do dia.
     * Mesmos filtros da página 1. Devolve null quando nada passa pelos filtros.
     */
    function calcularPerfil(D, filtros) {
        const c = D.col;
        const n = c.uf.length;
        const zeros = (k) => new Array(k).fill(0);
        const calor = Array.from({ length: 7 }, () => zeros(24));  // [dia][hora]
        const porTipo = zeros(D.dim.tipos.length), mortosTipo = zeros(D.dim.tipos.length);
        const porClima = zeros(D.dim.climas.length), porFase = zeros(D.dim.fases.length);
        let total = 0, mortos = 0;

        for (let i = 0; i < n; i++) {
            if (filtros.uf >= 0 && c.uf[i] !== filtros.uf) continue;
            if (filtros.cls >= 0 && c.cls[i] !== filtros.cls) continue;
            if (filtros.mes >= 0 && c.mes[i] !== filtros.mes) continue;
            total += 1; mortos += c.mortos[i];
            calor[c.dia[i]][c.hora[i]] += 1;
            porTipo[c.tipo[i]] += 1; mortosTipo[c.tipo[i]] += c.mortos[i];
            porClima[c.clima[i]] += 1;
            porFase[c.fase[i]] += 1;
        }
        if (total === 0) return null;

        const porHora = zeros(24), porDia = zeros(7);
        calor.forEach((linha, d) => linha.forEach((v, h) => { porHora[h] += v; porDia[d] += v; }));
        const horaPico = posicaoMaior(porHora), diaPico = posicaoMaior(porDia);
        const iNoite = D.dim.fases.indexOf("Plena Noite");
        const noite = iNoite >= 0 ? porFase[iNoite] : 0;

        // Tipos: todos, do mais comum ao menos comum, com mortos e taxa
        const tipos = ranking(porTipo, D.dim.tipos).map(([nome, qtd, i]) =>
            ({ nome, acidentes: qtd, mortos: mortosTipo[i], taxa: mortosTipo[i] / qtd * 100 }));

        // Letalidade só para tipos com 30+ acidentes (se sobrarem menos de 3, usa todos)
        let letais = tipos.filter((t) => t.acidentes >= 30);
        if (letais.length < 3) letais = tipos.slice();
        letais.sort((a, b) => b.taxa - a.taxa || a.nome.localeCompare(b.nome, "pt-BR"));

        // Hora de pico de cada dia (tabela)
        const picoDia = calor.map((linha, d) => (porDia[d] > 0 ? posicaoMaior(linha) : -1));

        return {
            total, mortos, calor, porHora, porDia, horaPico, diaPico, noite, picoDia,
            letalidade: mortos / total * 100,
            tipos,
            topTipos: tipos.slice(0, 10).map((t) => [t.nome, t.acidentes]),
            topLetais: letais.slice(0, 10).map((t) => [t.nome, t.taxa]),
            clima: ranking(porClima, D.dim.climas).map(([nome, qtd]) => [nome, qtd]),
            fase: ranking(porFase, D.dim.fases).map(([nome, qtd]) => [nome, qtd]),
        };
    }

    const Calculo = {
        MESES_PT, rotuloMes, fmt, decimal, quebrar, sparkline, variacao, ranking,
        calcular, calcularPerfil,
    };
    raiz.Calculo = Calculo;  // navegador: window.Calculo
    if (typeof module !== "undefined" && module.exports) module.exports = Calculo;  // Node (testes)
})(typeof window !== "undefined" ? window : globalThis);
