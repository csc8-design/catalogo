/* Busca do catálogo CBMaq: tolerante a acento, espaço, traço, letra a mais ou a menos.
   Ordem dos resultados: referência exata > referência que começa igual > referência parecida > nome. */
(function (raiz) {
  function norm(s) { return (s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase(); }
  function compacto(s) { return norm(s).replace(/[^a-z0-9]/g, ''); }

  // distância de edição limitada (para quando não passar de "max", devolve max+1)
  function dist(a, b, max) {
    // distância de edição com troca de vizinhos (1243 x 1234 = 1 erro); para quando passa de "max"
    if (Math.abs(a.length - b.length) > max) return max + 1;
    var d = [], i, j;
    for (i = 0; i <= a.length; i++) { d[i] = [i]; }
    for (j = 0; j <= b.length; j++) d[0][j] = j;
    for (i = 1; i <= a.length; i++) {
      var menor = i;
      for (j = 1; j <= b.length; j++) {
        var c = a[i - 1] === b[j - 1] ? 0 : 1;
        var v = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + c);
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) v = Math.min(v, d[i - 2][j - 2] + 1);
        d[i][j] = v; if (v < menor) menor = v;
      }
      if (menor > max) return max + 1;
    }
    return d[a.length][b.length];
  }

  // prepara cada produto uma vez: [referencia, nome, _, slug, codigo, estoque]
  function preparar(p) {
    var nome = norm(p[1] + ' ' + (p[6] || '') + ' ' + (p[7] || ''));   // nome + categoria + tipo de peça
    return {
      p: p,
      refs: [compacto(p[0]), compacto(p[4] || '')].filter(Boolean),
      nome: nome,
      nomeC: norm(p[1]).replace(/[^a-z0-9]/g, ''),
      palavras: nome.split(/[^a-z0-9]+/).filter(Boolean)
    };
  }

  function pontuaRef(q, refs) {
    var melhor = 0;
    refs.forEach(function (r) {
      var s = 0;
      if (r === q) s = 1000;                                             // exata
      else if (q.length >= 3 && r.indexOf(q) === 0) s = 900 - (r.length - q.length);  // 1234 -> 1234A
      else if (r.length >= 3 && q.indexOf(r) === 0) s = 850 - (q.length - r.length);  // 1234AX -> 1234A
      else if (q.length >= 4 && r.indexOf(q) > -1) s = 700;              // trecho da referência
      else if (q.length >= 4) {
        var max = q.length >= 8 ? 2 : 1, d = dist(q, r, max);
        if (d <= max) s = 650 - d * 60;                                   // uma letra trocada/sobrando/faltando
        else if (r.length > q.length) {                                   // parecida com o começo da referência
          var d2 = dist(q, r.slice(0, q.length), max);
          if (d2 <= max) s = 560 - d2 * 60;
        }
      }
      if (s > melhor) melhor = s;
    });
    return melhor;
  }

  // palavras que não ajudam a diferenciar peças
  var VAZIAS = {de:1, do:1, da:1, dos:1, das:1, para:1, pra:1, com:1, e:1, o:1, a:1, p:1, em:1, no:1, na:1};

  // a palavra digitada combina com alguma palavra do nome?
  //  - curtas (até 3 letras, ex.: "ar", "24v"): só palavra inteira igual
  //  - médias: igual ou começo de palavra ("hidrau" -> "hidraulica")
  //  - 5+ letras: aceita 1 erro de digitação (mesma 1ª letra); 9+ aceita 2
  function combina(t, it) {
    var ws = it.palavras, i, w;
    for (i = 0; i < ws.length; i++) { w = ws[i]; if (w === t) return 2; }
    if (t.length <= 3) return 0;
    for (i = 0; i < ws.length; i++) { w = ws[i]; if (w.indexOf(t) === 0) return 2; }
    if (t.length < 5) return 0;
    var max = t.length >= 9 ? 2 : 1;
    for (i = 0; i < ws.length; i++) {
      w = ws[i];
      if (w[0] !== t[0] && !(w[0] === 'h' && w[1] === t[0])) continue;    // 1ª letra igual (ou "h" mudo: idraulica)
      if (w[0] === 'h' && t[0] !== 'h') w = w.slice(1);
      if (dist(t, w, max) <= max) return 1;
      if (w.length > t.length && dist(t, w.slice(0, t.length), max) <= max) return 1;
    }
    return 0;
  }

  // sinônimos usados no balcão de peças
  var SINONIMOS = {arranque: ['partida'], partida: ['arranque'], dagua: ['agua'], retentor: ['retentor', 'vedador'], vedador: ['retentor'],
    oring: ['anel'], gaxeta: ['junta'], cardan: ['cruzeta'], cruzeta: ['cardan'], escapamento: ['silenciador'], silenciador: ['escapamento']};

  function pontuaNome(termos, qC, it) {
    var ts = termos.filter(function (t) { return !VAZIAS[t]; });
    if (!ts.length) return 0;
    if (qC.length >= 6 && it.nomeC.indexOf(qC) > -1) return 500;          // frase inteira ("bombahidraulica")
    var exatas = 0;
    for (var i = 0; i < ts.length; i++) {
      var c = combina(ts[i], it);
      if (!c && SINONIMOS[ts[i]]) SINONIMOS[ts[i]].forEach(function (x) { if (!c && combina(x, it)) c = 1; });
      if (!c) return 0;                                                   // TODAS as palavras precisam combinar
      if (c === 2) exatas++;
    }
    return exatas === ts.length ? 450 : 380 - (ts.length - exatas) * 20;
  }

  function buscar(lista, texto, limite) {
    var q = norm(texto).trim();
    if (!q) return [];
    var qC = q.replace(/[^a-z0-9]/g, '');
    var termos = q.split(/[^a-z0-9]+/).filter(function (t) { return t.length >= 1; });
    var res = [];
    for (var i = 0; i < lista.length; i++) {
      var it = lista[i];
      var s = Math.max(qC ? pontuaRef(qC, it.refs) : 0, pontuaNome(termos, qC, it));
      // termos que são referências misturados com nome (ex.: "filtro 1234")
      if (!s && termos.length > 1) {
        var tr = termos.filter(function (t) { return /\d/.test(t) && t.length >= 3; });
        tr.forEach(function (t) { var r = pontuaRef(t, it.refs); if (r >= 560) s = Math.max(s, r - 100); });
      }
      if (s) res.push([s, it.p]);
    }
    res.sort(function (a, b) { return b[0] - a[0] || b[1][5] - a[1][5] || (a[1][1] < b[1][1] ? -1 : 1); });  // mais parecido; empate: mais estoque
    return res.slice(0, limite || 100).map(function (x) { return x[1]; });
  }

  raiz.CatalogoBusca = { preparar: preparar, buscar: buscar, norm: norm };

  // ----- ligação com a página (só no navegador) -----
  if (typeof document === 'undefined') return;
  var cfg = window.CBMAQ || {}, R = cfg.raiz || '';
  var q = document.getElementById('q'); if (!q) return;
  // botão "Pesquise sua peça": sobe até a busca do topo e já deixa pronta para digitar
  var irBusca = document.getElementById('ir-busca');
  if (irBusca) irBusca.addEventListener('click', function () {
    window.scrollTo({ top: 0, behavior: 'smooth' });
    q.focus({ preventScroll: true });
    var cx = q.form || q; cx.classList.remove('destaque'); void cx.offsetWidth; cx.classList.add('destaque');
  });
  var ul = document.getElementById('resultados'); if (!ul) return;   // páginas sem resultados: a busca do topo leva para a inicial
  var info = document.getElementById('info');
  var na = document.getElementById('nao-achou'), naWa = document.getElementById('nao-achou-wa');
  var dados = null, carregando = false, rolar = false;
  function esc(s) { var d = document.createElement('div'); d.textContent = s; return d.innerHTML; }
  function etiquetas(p) {
    var cat = p[6] || '', tipo = p[7] || '', s = '';
    if (cat && tipo && cat.toLowerCase() === tipo.toLowerCase()) tipo = '';
    if (cat) s += '<span class="tag"><small>Categoria:</small> ' + esc(cat) + '</span>';
    if (tipo) s += '<span class="tag"><small>Tipo de peça:</small> ' + esc(tipo) + '</span>';
    return s ? '<div class="tags">' + s + '</div>' : '';
  }
  function linha(p) {
    var m = encodeURIComponent((cfg.tpl || '').replace('{produto}', p[1]).replace('{codigo}', p[0]).replace('{referencia}', p[0]));
    return '<li><div class="info"><a class="nome" href="' + R + 'p/' + p[3] + '.html"><span class="ref">' + esc(p[0]) + '</span> ' + esc(p[1]) + '</a>' + etiquetas(p) + '</div>' +
      (p[5] > 0 ? '<span class="estoque">' + p[5].toLocaleString('pt-BR') + ' em estoque</span>' : '') +
      '<a class="btn-wa mini" target="_blank" rel="noopener" href="https://wa.me/' + cfg.wa + '?text=' + m + '">' + (cfg.ico || '') + '<span>Consultar</span></a></li>';
  }
  var fCat = document.getElementById('f-cat'), fTipo = document.getElementById('f-tipo'), fLimpar = document.getElementById('f-limpar');
  function filtro() { return { c: fCat ? fCat.value : '', t: fTipo ? fTipo.value : '' }; }
  // mostra no "Tipo de peça" só os tipos que existem na categoria escolhida (e vice-versa)
  function ajustarOpcoes() {
    if (!dados || !fCat || !fTipo) return;
    var f = filtro(), tipos = {}, cats = {};
    dados.forEach(function (it) {
      if (!f.c || it.p[6] === f.c) tipos[it.p[7]] = 1;
      if (!f.t || it.p[7] === f.t) cats[it.p[6]] = 1;
    });
    [].forEach.call(fTipo.options, function (o) { o.hidden = !!o.value && !tipos[o.value]; });
    [].forEach.call(fCat.options, function (o) { o.hidden = !!o.value && !cats[o.value]; });
  }
  var caixaFiltros = document.getElementById('filtros');
  function mostrar() {
    var t = q.value.trim(), f = filtro(), fixo = document.getElementById('nao-achou-fixo');
    if (fLimpar) fLimpar.hidden = !(f.c || f.t);
    // os produtos só aparecem com uma busca digitada; os filtros só refinam a busca
    if (caixaFiltros) caixaFiltros.hidden = !t;
    document.body.classList.toggle('buscando', !!t);   // durante a busca, esconde banner e números
    if (!t) { ul.innerHTML = ''; info.textContent = ''; na.hidden = true; if (fixo) fixo.style.display = ''; return; }
    if (fixo) fixo.style.display = 'none';
    if (!dados) {
      info.textContent = 'Carregando…';
      if (!carregando) { carregando = true; fetch(R + 'busca.json').then(function (r) { return r.json(); }).then(function (j) { dados = j.map(preparar); mostrar(); }); }
      return;
    }
    ajustarOpcoes();
    var base = (f.c || f.t) ? dados.filter(function (it) { return (!f.c || it.p[6] === f.c) && (!f.t || it.p[7] === f.t); }) : dados;
    var res = buscar(base, t, 200);
    info.textContent = res.length ? (res.length >= 200 ? 'Mostrando os 200 resultados mais parecidos — digite mais detalhes para refinar' : res.length + ' resultado(s)') : '';
    ul.innerHTML = res.map(linha).join('');
    if (rolar) { rolar = false; (info || ul).scrollIntoView({ block: 'start' }); }   // veio de outra página: mostra os resultados
    na.hidden = res.length > 0;
    if (!res.length && naWa) naWa.href = 'https://wa.me/' + cfg.wa + '?text=' + encodeURIComponent('Olá! Procurei a peça "' + t + '" no catálogo da ' + (cfg.empresa || '') + ' e não encontrei. Vocês conseguem verificar a disponibilidade?');
  }
  var tm; q.addEventListener('input', function () { clearTimeout(tm); tm = setTimeout(mostrar, 150); });
  if (q.form) q.form.addEventListener('submit', function (e) { e.preventDefault(); clearTimeout(tm); rolar = true; mostrar(); q.blur(); });
  if (fCat) fCat.addEventListener('change', mostrar);
  if (fTipo) fTipo.addEventListener('change', mostrar);
  if (fLimpar) fLimpar.addEventListener('click', function () { fCat.value = ''; fTipo.value = ''; mostrar(); });
  var u = new URLSearchParams(location.search).get('q'); if (u) { q.value = u; rolar = true; mostrar(); }
})(typeof window !== 'undefined' ? window : globalThis);
