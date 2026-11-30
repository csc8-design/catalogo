#!/usr/bin/env python3
"""
Gerador do catálogo estático CBMAQ.

Lê  config.json  +  produtos.csv (ou .xlsx)  e gera a pasta  site/  pronta para
publicar (Netlify, Cloudflare Pages, GitHub Pages, hospedagem comum...).

Gera automaticamente:
  - index.html ........... página inicial com busca, categorias e destaques
  - produtos/N.html ...... lista completa de todos os produtos (paginada)
  - quem-somos.html ...... página institucional
  - p/<slug>.html ........ uma página leve por produto (é o que o Google indexa)
  - sitemap.xml, robots.txt, busca.json

Uso:  python3 gerar_site.py  [arquivo_produtos]
Colunas aceitas (cabeçalho, ; ou , como separador): referencia, codigo, nome,
marca, categoria, aplicacao, imagem, estoque.  Obrigatórias: nome + referencia (ou codigo).
A REFERÊNCIA é o campo principal: vem sempre na frente do nome, no título da
página, no endereço (URL) e na busca.
"""
import csv, hashlib, json, html, os, re, shutil, sys, unicodedata
from datetime import date
from urllib.parse import quote

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "site")
CFG = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
E = html.escape
# Endereço fixo de cada produto: uma vez criado, a URL da referência nunca muda
# (mesmo que o nome do produto seja editado), para não perder posição no Google.
ARQ_URLS = os.path.join(BASE, "urls_fixas.json")
VERSAO = "1"  # definido em gerar()

def ler_json(caminho, padrao):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


URLS = ler_json(ARQ_URLS, {})


# ---------------------------------------------------------------- dados
def slug(txt):
    txt = unicodedata.normalize("NFKD", str(txt)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", txt.lower()).strip("-")[:90] or "item"


def num_estoque(v):
    v = str(v or "").strip()
    if not v:
        return 0
    if "," in v and "." in v:
        v = v.replace(".", "")
    try:
        return max(0, int(float(v.replace(",", "."))))
    except ValueError:
        return 0


def ler_produtos(caminho):
    if caminho.lower().endswith((".xlsx", ".xls")):
        import openpyxl  # pip install openpyxl
        ws = openpyxl.load_workbook(caminho, read_only=True).active
        linhas = list(ws.iter_rows(values_only=True))
        cab = [str(c or "").strip().lower() for c in linhas[0]]
        regs = [dict(zip(cab, [("" if v is None else str(v)) for v in l])) for l in linhas[1:]]
    else:
        raw = open(caminho, encoding="utf-8-sig").read()
        sep = ";" if raw.split("\n", 1)[0].count(";") >= raw.split("\n", 1)[0].count(",") else ","
        regs = list(csv.DictReader(raw.splitlines(), delimiter=sep))
        regs = [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in regs]

    produtos, vistos, por_ref = [], set(), {}
    for r in regs:
        cod, nome = r.get("codigo", "").strip(), re.sub(r"^[\s\-–—.]+", "", r.get("nome", "")).strip()
        ref = r.get("referencia", "").strip() or cod
        if not ref or not nome:
            continue
        chave = ref.upper()
        igual = por_ref.get((chave, nome.lower()))
        if igual:                       # linha repetida no banco: junta numa página só
            igual["estoque"] += num_estoque(r.get("estoque", ""))
            continue
        s = URLS.get(chave) or slug(f"{ref}-{nome}")
        base_s, i = s, 2
        while s in vistos:
            s, i = f"{base_s}-{i}", i + 1
        vistos.add(s)
        URLS.setdefault(chave, s)
        produtos.append({
            "referencia": ref, "ref_compacta": re.sub(r"[^0-9A-Za-z]", "", ref).upper(),
            "codigo": cod, "nome": nome, "slug": s,
            "marca": r.get("marca", "").strip(),
            "categoria": r.get("categoria", "").strip(),          # "Categoria" no site (pode ficar vazia)
            "tipo": r.get("tipo", "").strip(),                    # "Tipo de peça" no site (pode ficar vazio)
            "aplicacao": r.get("aplicacao", "").strip(),
            "imagem": r.get("imagem", "").strip(),
            "estoque": num_estoque(r.get("estoque", "")),
        })
        por_ref[(chave, nome.lower())] = produtos[-1]
    produtos.sort(key=lambda p: (p["nome"].lower(), p["referencia"]))
    return produtos


def fmt(n):
    return f"{n:,}".replace(",", ".")


def link_whats(p=None):
    if p:
        msg = CFG["mensagem_whatsapp"].format(produto=p["nome"], referencia=p["referencia"], codigo=p["referencia"])
    else:
        msg = f"Olá! Vim pelo catálogo da {CFG['empresa']} e gostaria de fazer uma consulta."
    return f"https://wa.me/{CFG['whatsapp']}?text={quote(msg)}"


# ---------------------------------------------------------------- layout
ICON_WA_PATH = '<path fill="currentColor" d="M16 3a13 13 0 0 0-11.2 19.6L3 29l6.6-1.7A13 13 0 1 0 16 3zm0 23.6c-2 0-3.9-.5-5.6-1.5l-.4-.2-3.9 1 1-3.8-.3-.4A10.6 10.6 0 1 1 16 26.6zm5.8-7.9c-.3-.2-1.9-.9-2.2-1-.3-.1-.5-.2-.7.2l-1 1.2c-.2.2-.4.2-.7.1a8.7 8.7 0 0 1-4.3-3.8c-.3-.6.3-.5.9-1.7.1-.2 0-.4 0-.6l-1-2.4c-.3-.6-.5-.5-.7-.5h-.6c-.2 0-.6.1-.9.4-.3.3-1.2 1.1-1.2 2.8s1.2 3.2 1.4 3.5c.2.2 2.4 3.6 5.8 5 2.1.9 3 1 4 .8.7-.1 1.9-.8 2.2-1.5.3-.8.3-1.4.2-1.5l-.6-.4z"/>'
# o desenho fica uma vez por página (SPRITE) e cada botão só referencia: páginas bem mais leves
SPRITE = f'<svg width="0" height="0" style="position:absolute" aria-hidden="true"><symbol id="i-wa" viewBox="0 0 32 32">{ICON_WA_PATH}</symbol></svg>'
ICON_WA = '<svg width="20" height="20" aria-hidden="true"><use href="#i-wa"/></svg>'


def ico(d):
    return f'<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{d}</svg>'


I_FONE = ico('<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="3" y="14" width="4" height="6" rx="1.5"/><rect x="17" y="14" width="4" height="6" rx="1.5"/>')
I_MAIL = ico('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>')
I_LOJA = ico('<path d="M4 10v10h16V10M3 6l2-3h14l2 3v2a3 3 0 0 1-6 0 3 3 0 0 1-6 0 3 3 0 0 1-6 0z"/><path d="M10 20v-5h4v5"/>')
I_HORA = ico('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>')
I_MENU = '<svg viewBox="0 0 28 20" width="30" height="22" aria-hidden="true"><path d="M2 3h24M2 10h18M2 17h24" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/></svg>'


I_INSTA = ico('<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r=".8" fill="currentColor"/>')
I_SITE = ico('<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/>')


SEO = json.load(open(os.path.join(BASE, "seo.json"), encoding="utf-8")) if os.path.exists(os.path.join(BASE, "seo.json")) else {"marcas": [], "maquinas": []}


def url_marca(nome):
    return f"marcas/pecas-{slug(nome)}.html"


def url_maquina(nome):
    return f"maquinas/pecas-para-{slug(nome)}.html"


def links_menu(r):
    return (f'<a href="{r}index.html">Início</a><a href="{r}produtos/1.html">Todos os produtos</a>'
            f'<a href="{r}marcas.html">Marcas</a><a href="{r}maquinas.html">Máquinas</a>'
            f'<a href="{r}quem-somos.html">Quem Somos</a><a href="{link_whats()}" target="_blank" rel="noopener">Contato</a>'
            f'<a href="{E(CFG["site_oficial"])}" target="_blank" rel="noopener">Site oficial</a>'
            + (f'<a href="{E(CFG["loja_online"])}" target="_blank" rel="noopener">Loja Online</a>' if CFG.get("loja_online") else "")
            + (f'<a href="{E(CFG["mercado_livre"])}" target="_blank" rel="noopener">Mercado Livre</a>' if CFG.get("mercado_livre") else ""))


I_FACE = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path fill="currentColor" d="M14 8.5V6.8c0-.8.2-1.3 1.4-1.3H17V2.3c-.3 0-1.3-.1-2.5-.1-2.5 0-4.1 1.5-4.1 4.2v2.1H7.7v3.6h2.7V22H14v-9.9h2.7l.4-3.6H14z"/></svg>'
I_YT = '<svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true"><path fill="currentColor" d="M22 8.2a3 3 0 0 0-2.1-2.1C18 5.6 12 5.6 12 5.6s-6 0-7.9.5A3 3 0 0 0 2 8.2 31 31 0 0 0 1.6 12 31 31 0 0 0 2 15.8a3 3 0 0 0 2.1 2.1c1.9.5 7.9.5 7.9.5s6 0 7.9-.5a3 3 0 0 0 2.1-2.1c.3-1.2.4-2.5.4-3.8s-.1-2.6-.4-3.8zM10 15V9l5.2 3L10 15z"/></svg>'


def redes():
    itens = [("instagram", "Instagram", I_INSTA), ("facebook", "Facebook", I_FACE), ("youtube", "YouTube", I_YT)]
    links = "".join(f'<a href="{E(CFG[k])}" target="_blank" rel="noopener" aria-label="{n}">{i}</a>' for k, n, i in itens if CFG.get(k))
    return f'<div class="redes">{links}</div>' if links else ""


def site_oficial_txt():
    return re.sub(r"^https?://(www\.)?", "", CFG["site_oficial"]).rstrip("/")


def contatos(classe="contatos"):
    return (f'<ul class="{classe}">'
            f'<li><a href="{link_whats()}" target="_blank" rel="noopener">{ICON_WA}{E(CFG["whatsapp_exibicao"])}</a></li>'
            f'<li><a href="tel:+55{re.sub(r"[^0-9]", "", CFG["telefone"])}">{I_FONE}{E(CFG["telefone"])}</a></li>'
            f'<li><a href="mailto:{E(CFG["email"])}">{I_MAIL}{E(CFG["email"])}</a></li>'
            f'<li>{I_LOJA}<span>{E(CFG["endereco"])}</span></li>'
            f'<li>{I_HORA}<span>{E(CFG["horario"])}</span></li>'
            f'<li><a href="{E(CFG["site_oficial"])}" target="_blank" rel="noopener">{I_SITE}Site oficial: {E(site_oficial_txt())}</a></li>'
            + '</ul>')


def cabecalho_secao(titulo_txt, sub="", tag="h2"):
    return f'<div class="secao-tit"><{tag}>{E(titulo_txt)}</{tag}>{f"<p>{E(sub)}</p>" if sub else ""}<span class="traco"></span></div>'


def baixar_banner(url):
    """Copia o banner da loja para assets/banners (uma vez só). Se não conseguir, usa o link original."""
    import hashlib, subprocess
    if not url.startswith(("http", "//")):
        return url  # imagem já está no projeto
    if url.startswith("//"):
        url = "https:" + url
    pasta = os.path.join(BASE, "assets", "banners")
    os.makedirs(pasta, exist_ok=True)
    nome = hashlib.md5(url.encode()).hexdigest()[:12] + ".webp"
    destino = os.path.join(pasta, nome)
    if not os.path.exists(destino):
        r = subprocess.run(["curl", "-sfL", "--max-time", "30", "-o", destino, url])
        if r.returncode != 0 or not os.path.exists(destino) or os.path.getsize(destino) < 1000:
            if os.path.exists(destino):
                os.remove(destino)
            return url
    return f"assets/banners/{nome}"


def carrossel():
    slides = CFG.get("banners") or []
    if not slides:
        return ""
    itens = []
    for i, b in enumerate(slides):
        pc, cel = baixar_banner(b["computador"]), baixar_banner(b["celular"])
        img = (f'<picture><source media="(max-width: 760px)" srcset="{E(cel)}">'
               f'<img src="{E(pc)}" alt="{E(b.get("alt", "CBMaq"))}" {"" if i == 0 else "loading=lazy "}width="1920" height="700"></picture>')
        if b.get("busca"):
            img = f'<a href="index.html?q={quote(b["busca"])}#busca">{img}</a>'
        itens.append(f'<div class="slide{" ativo" if i == 0 else ""}{" contem" if b.get("fundo_branco") else ""}">{img}</div>')
    pontos = "".join(f'<button type="button" aria-label="Banner {i + 1}"{" class=ativo" if i == 0 else ""}></button>' for i in range(len(slides)))
    return f"""<section class="carrossel" id="carrossel">{''.join(itens)}
<button type="button" class="seta ant" aria-label="Anterior">‹</button><button type="button" class="seta prox" aria-label="Próximo">›</button>
<div class="pontos">{pontos}</div></section>
<script>(function(){{var c=document.getElementById('carrossel');if(!c)return;var s=c.querySelectorAll('.slide'),p=c.querySelectorAll('.pontos button'),i=0,t;
function ir(n){{s[i].classList.remove('ativo');p[i].classList.remove('ativo');i=(n+s.length)%s.length;s[i].classList.add('ativo');p[i].classList.add('ativo');}}
function auto(){{clearInterval(t);t=setInterval(function(){{ir(i+1)}},5000);}}
c.querySelector('.ant').onclick=function(){{ir(i-1);auto()}};c.querySelector('.prox').onclick=function(){{ir(i+1);auto()}};
p.forEach(function(b,k){{b.onclick=function(){{ir(k);auto()}}}});
var x0=null;c.addEventListener('touchstart',function(e){{x0=e.touches[0].clientX}},{{passive:true}});
c.addEventListener('touchend',function(e){{if(x0===null)return;var d=e.changedTouches[0].clientX-x0;if(Math.abs(d)>40){{ir(i+(d<0?1:-1));auto()}}x0=null}});auto();}})();</script>"""


def rastreio():
    """Medição de acessos. Fica desligado até preencher no config.json:
    - "ga4_id": ID do Google Analytics 4 (ex.: G-XXXXXXX) -> relatórios do Google;
    - "supabase_url" + "supabase_chave_publica": grava cada clique na tabela "eventos" -> painel/ranking próprio.
    Eventos: visita de página, clique em produto, clique no WhatsApp (com a referência da peça)."""
    ga, su, sk = CFG.get("ga4_id", ""), CFG.get("supabase_url", ""), CFG.get("supabase_chave_publica", "")
    if not (ga or (su and sk)):
        return ""
    tag = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={E(ga)}"></script>'
           f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag('js',new Date());gtag('config','{E(ga)}');</script>") if ga else ""
    return tag + f"""<script>(function(){{
var SU={json.dumps(su)},SK={json.dumps(sk)};
function envia(tipo,ref,extra){{
  try{{if(window.gtag)gtag('event',tipo,Object.assign({{referencia:ref||'',pagina:location.pathname}},extra||{{}}));}}catch(e){{}}
  if(!SU||!SK)return;
  try{{fetch(SU.replace(/\\/$/,'')+'/rest/v1/eventos',{{method:'POST',keepalive:true,headers:{{'apikey':SK,'Authorization':'Bearer '+SK,'Content-Type':'application/json','Prefer':'return=minimal'}},
    body:JSON.stringify({{tipo:tipo,referencia:ref||null,pagina:location.pathname,titulo:document.title.slice(0,200),origem:document.referrer.slice(0,300)||null,
      campanha:new URLSearchParams(location.search).get('utm_campaign'),celular:innerWidth<760}})}});}}catch(e){{}}
}}
var ref=(document.querySelector('.h1-ref')||{{}}).textContent||null;
envia('visita',ref);
document.addEventListener('click',function(e){{
  var a=e.target.closest('a');if(!a)return;
  if(a.href.indexOf('wa.me/')>-1){{var li=a.closest('li'),r=li&&li.querySelector('.ref');envia('clique_whatsapp',(r&&r.textContent)||ref);}}
  else if(a.classList.contains('nome')){{var r2=a.querySelector('.ref');envia('clique_produto',r2&&r2.textContent);}}
}},true);
}})();</script>"""


def pagina(titulo, descricao, url_rel, corpo, prof=0, jsonld=None, barra="", classe="", rodape_completo=True):
    r = "../" * prof
    canonical = f"{CFG['dominio'].rstrip('/')}/{url_rel}"
    lds = jsonld if isinstance(jsonld, list) else ([jsonld] if jsonld else [])
    ld = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in lds)
    return f"""<!doctype html>
<html lang="pt-BR"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(titulo)}</title>
<meta name="description" content="{E(descricao[:158])}">
<link rel="canonical" href="{E(canonical)}">
<meta property="og:title" content="{E(titulo)}"><meta property="og:description" content="{E(descricao[:158])}">
<meta property="og:type" content="website"><meta property="og:url" content="{E(canonical)}">
<link rel="icon" href="{r}{E(CFG['logo'])}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{r}assets/style.css?v={VERSAO}">
{ld}
</head><body class="{('com-barra ' if barra else '') + classe}">
{SPRITE}
<div class="faixa"><div class="faixa-in" id="faixa">{''.join(f'<span>{E(m)}</span>' for m in CFG['faixa'])}</div></div>
<input type="checkbox" id="menu-abre" class="menu-chk" aria-hidden="true">
<header class="topo"><div class="wrap topo-in">
  <label for="menu-abre" class="hamburguer" aria-label="Abrir menu">{I_MENU}</label>
  <a href="{r}index.html" class="logo"><img src="{r}{E(CFG['logo'])}" alt="{E(CFG['empresa'])}" width="190" height="51"></a>
  <form class="busca" action="{r}index.html" method="get" role="search">
    <input name="q" type="search" placeholder="Referência ou nome da peça" aria-label="Buscar produto">
    <button type="submit" aria-label="Buscar"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg></button>
  </form>
  <a class="btn-wa topo-wa" href="{link_whats()}" target="_blank" rel="noopener">{ICON_WA}<span>Falar com consultor</span></a>
</div>
<nav class="menu"><div class="wrap">{links_menu(r)}</div></nav>
</header>
<label for="menu-abre" class="gaveta-fundo" aria-hidden="true"></label>
<aside class="gaveta">
  <div class="gaveta-topo"><span>Menu</span><label for="menu-abre" aria-label="Fechar menu">✕</label></div>
  <nav>{links_menu(r)}</nav>
  {contatos()}
  {redes()}
</aside>
<main class="wrap">{corpo}</main>
<footer class="rodape"><div class="wrap rod-in">
  <div><img class="rod-logo" src="{r}{E(CFG['logo'])}" alt="{E(CFG['empresa'])}" width="190" height="51"><p>{E(CFG['sobre'])}</p><p><a class="link-site" href="{E(CFG['site_oficial'])}" target="_blank" rel="noopener">Site oficial: {E(site_oficial_txt())} ›</a></p>{redes()}</div>
  <div><h3>Navegação</h3><nav class="rod-nav">{links_menu(r)}</nav></div>
  <div><h3>Entre em Contato</h3>{contatos()}</div>
</div>{rodape_links(r) if rodape_completo else rodape_curto(r)}<div class="copy"><strong>{E(CFG['empresa']).upper()}</strong><br>©{date.today().year}. {E(CFG['empresa'])} - {E(CFG['cnpj'])}. Todos os direitos reservados.</div></footer>
<a class="wa-flutuante" href="{link_whats()}" target="_blank" rel="noopener" aria-label="WhatsApp">{ICON_WA}</a>
{barra}
{rastreio()}
<script>(function(){{var f=document.getElementById('faixa');if(!f||f.children.length<2)return;var i=0;setInterval(function(){{i=(i+1)%f.children.length;f.style.transform='translateY(-'+(i*100)+'%)';}},3500);}})();</script>
</body></html>"""


def rodape_links(r):
    return (f'''<div class="wrap rod-marcas"><h3>Marcas</h3><p>{' · '.join(f'<a href="{r}{url_marca(m["nome"])}">{E(m["nome"])}</a>' for m in SEO["marcas"])}</p>
<h3>Máquinas</h3><p>{' · '.join(f'<a href="{r}{url_maquina(m["nome"])}">{E(m["nome"])}</a>' for m in SEO["maquinas"])}</p>
<p class="nota-marca">As marcas citadas pertencem a seus respectivos fabricantes. · <a href="{r}mapa-do-site.html">Mapa do site</a></p></div>''')


def rodape_curto(r):
    return (f'<div class="wrap rod-marcas"><p class="nota-marca"><a href="{r}marcas.html">Marcas</a> · <a href="{r}maquinas.html">Máquinas</a> · '
            f'<a href="{r}mapa-do-site.html">Mapa do site</a> · As marcas citadas pertencem a seus respectivos fabricantes.</p></div>')


def titulo(p):
    return " – ".join(x for x in (p["referencia"], p["nome"]) if x)


def unidades(n):
    return f"{fmt(n)} {'unidade' if n == 1 else 'unidades'}"


def selo_estoque(p):
    # Com estoque: mostra a quantidade. Sem estoque: não mostra nada (só o botão Consultar).
    return f'<span class="estoque">{fmt(p["estoque"])} em estoque</span>' if p["estoque"] > 0 else ""


def etiquetas(p):
    """Categoria e Tipo de peça em texto cinza discreto. Só mostra os que existem."""
    cat, tipo = p.get("categoria", ""), p.get("tipo", "")
    if cat and tipo and cat.lower() == tipo.lower():
        tipo = ""
    selos = ""
    if cat:
        selos += f'<span class="tag"><small>Categoria:</small> {E(cat)}</span>'
    if tipo:
        selos += f'<span class="tag"><small>Tipo de peça:</small> {E(tipo)}</span>'
    return f'<div class="tags">{selos}</div>' if selos else ""


def opcoes(produtos, campo):
    cont = {}
    for p in produtos:
        if p.get(campo):
            cont[p[campo]] = cont.get(p[campo], 0) + 1
    return "".join(f'<option value="{E(v)}">{E(v)} ({fmt(n)})</option>' for v, n in sorted(cont.items(), key=lambda x: x[0].lower()))


def linha_produto(p, r):
    return (f'<li><div class="info"><a class="nome" href="{r}p/{p["slug"]}.html"><span class="ref">{E(p["referencia"])}</span> {E(p["nome"])}</a>{etiquetas(p)}</div>'
            f'{selo_estoque(p)}'
            f'<a class="btn-wa mini" href="{link_whats(p)}" target="_blank" rel="noopener">{ICON_WA}<span>Consultar</span></a></li>')


def paginacao(atual, total, prefixo):
    if total <= 1:
        return ""
    itens = []
    for n in range(1, total + 1):
        if n in (1, total) or abs(n - atual) <= 2:
            itens.append(f'<span class="atual">{n}</span>' if n == atual else f'<a href="{prefixo}{n}.html">{n}</a>')
        elif itens and itens[-1] != "…":
            itens.append("…")
    return f'<nav class="paginas">{"".join(itens)}</nav>'


# ---------------------------------------------------------------- geração
def gerar(produtos):
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    for d in ("p", "produtos", "assets", "marcas", "maquinas", "pecas"):
        os.makedirs(os.path.join(OUT, d))
    for f in os.listdir(os.path.join(BASE, "assets")):
        orig = os.path.join(BASE, "assets", f)
        (shutil.copytree if os.path.isdir(orig) else shutil.copy)(orig, os.path.join(OUT, "assets", f))
    css = open(os.path.join(OUT, "assets", "style.css"), encoding="utf-8").read()
    css = re.sub(r"--prim: #[0-9A-Fa-f]{6}", f"--prim: {CFG['cor_primaria']}", css, count=1)
    css = re.sub(r"--sec: #[0-9A-Fa-f]{6}", f"--sec: {CFG['cor_secundaria']}", css, count=1)
    open(os.path.join(OUT, "assets", "style.css"), "w", encoding="utf-8").write(css)
    global VERSAO   # muda sempre que o CSS ou a busca mudam -> o navegador não usa a cópia antiga
    js = open(os.path.join(OUT, "assets", "busca.js"), encoding="utf-8").read()
    VERSAO = hashlib.sha1((css + js).encode("utf-8")).hexdigest()[:8]
    # listas em ordem de mais estoque (depois pelo nome)
    produtos = sorted(produtos, key=lambda p: (-p["estoque"], p["nome"].lower(), p["referencia"]))

    emp, urls = CFG["empresa"], []
    cats = {}
    for p in produtos:
        cats.setdefault(p["categoria"] or p["tipo"] or "Outros", []).append(p)

    def salvar(rel, conteudo, prioridade="0.5"):
        open(os.path.join(OUT, rel), "w", encoding="utf-8").write(conteudo)
        urls.append((rel, prioridade))

    # --- páginas de produto
    for p in produtos:
        desc = f"Referência {p['referencia']} – {p['nome']}" + "" + \
               (f". {unidades(p['estoque'])} em estoque na {emp}. Consulte o preço pelo WhatsApp." if p["estoque"] > 0
                else f". Consulte preço e disponibilidade com a {emp} pelo WhatsApp.")
        grupo = p["categoria"] or p["tipo"] or "Outros"
        relacionados = [x for x in cats[grupo] if x is not p][:8]
        img = f'<img class="foto" src="{E(p["imagem"])}" alt="{E(p["nome"])}" loading="lazy">' if p["imagem"] else ""
        alt = p["ref_compacta"] if p["ref_compacta"] != p["referencia"] else ""
        cod_int = p["codigo"] if p["codigo"] and p["codigo"] != p["referencia"] else ""
        dados = [("Referência", p["referencia"]), ("Referência alternativa", alt), ("Código interno", cod_int), ("Categoria", p["categoria"]), ("Tipo de peça", p["tipo"]), ("Aplicação", p["aplicacao"])]
        tabela = "".join(f"<tr><th>{k}</th><td>{E(v)}</td></tr>" for k, v in dados if v)
        corpo = f"""
<nav class="trilha"><a href="../index.html">Início</a> › {(E(p['categoria']) + ' › ') if p['categoria'] else ''}Ref. {E(p['referencia'])}</nav>
<article class="produto">{img}
  <div><p class="ref-rotulo">Referência</p><h1><span class="h1-ref">{E(p['referencia'])}</span> {E(p["nome"])}</h1>
  {etiquetas(p)}
  
  {f'<p class="estoque grande">{unidades(p["estoque"])} em estoque</p>' if p["estoque"] > 0 else ''}
  <a class="btn-wa grande" href="{link_whats(p)}" target="_blank" rel="noopener">{ICON_WA}<span>Consultar no WhatsApp</span></a>
  <p class="aviso">Resposta rápida de um consultor {E(emp)} · {E(CFG['horario'])}</p>
  <table class="ficha">{tabela}</table></div>
</article>
{(cabecalho_secao('Outros produtos em ' + grupo if grupo != 'Outros' else 'Outros produtos') + '<ul class="lista">' + ''.join(linha_produto(x, '../') for x in relacionados) + '</ul>') if relacionados else ''}"""
        ld = {"@context": "https://schema.org", "@type": "Product", "name": titulo(p), "sku": p["codigo"] or p["referencia"], "mpn": p["referencia"],
              "description": desc}
        if p["categoria"] or p["tipo"]:
            ld["category"] = " > ".join(x for x in (p["categoria"], p["tipo"]) if x)
        if p["imagem"]:
            ld["image"] = p["imagem"]
        salvar(f"p/{p['slug']}.html", pagina(f"{titulo(p)} | {emp}", desc, f"p/{p['slug']}.html", corpo, 1, ld, rodape_completo=False,
               barra=f'<div class="barra-wa"><div class="barra-info"><strong>{E(p["referencia"])}</strong>'
                     + (f'<span class="estoque">{fmt(p["estoque"])} em estoque</span>' if p["estoque"] > 0 else '<span>Preço sob consulta</span>')
                     + f'</div><a class="btn-wa" href="{link_whats(p)}" target="_blank" rel="noopener">{ICON_WA}<span>Consultar</span></a></div>'), "0.6")

    # --- lista completa paginada
    pp = int(CFG.get("produtos_por_pagina", 300))
    total = max(1, -(-len(produtos) // pp))
    for n in range(1, total + 1):
        fatia = produtos[(n - 1) * pp: n * pp]
        corpo = f"""<div class="pag-tit"><h1>Todos os Produtos</h1><nav class="trilha"><a href="../index.html">Início</a> › Todos os Produtos</nav></div>
<p class="sub centro-txt">{fmt(len(produtos))} produtos · página {n} de {total} · clique em “Consultar” para falar com um consultor</p>
{paginacao(n, total, '')}<ul class="lista">{''.join(linha_produto(p, '../') for p in fatia)}</ul>{paginacao(n, total, '')}
{bloco_nao_achou()}"""
        salvar(f"produtos/{n}.html", pagina(f"Todos os produtos – página {n} | {emp}", CFG["descricao_site"], f"produtos/{n}.html", corpo, 1), "0.7")

    # --- categorias: apenas informativas (sem link)
    nomes_cats = CFG.get("categorias") or sorted(cats, key=str.lower)
    cards = "".join(f'<li>{E(c)}</li>' for c in nomes_cats)

    # --- quem somos
    qs = "".join(f"<p>{t}</p>" for t in CFG["quem_somos"])
    corpo = f"""<div class="pag-tit"><h1>Quem Somos</h1><nav class="trilha"><a href="index.html">Início</a> › Quem Somos</nav></div>
<article class="texto"><h2 class="tit-texto">{E(CFG['quem_somos_titulo'])}</h2>{qs}
<p><a class="btn" href="{E(CFG['site_oficial'])}" target="_blank" rel="noopener">Conheça o site oficial: {E(site_oficial_txt())}</a></p></article>
<section class="numeros">{''.join(f'<div><strong>{E(a)}</strong><span>{E(b)}</span></div>' for a, b in CFG['destaques'])}</section>"""
    salvar("quem-somos.html", pagina(f"Quem Somos | {emp}", CFG["sobre"], "quem-somos.html", corpo), "0.6")

    # --- páginas de marcas e máquinas (SEO)
    gerar_paginas_seo(produtos, salvar)

    # --- índice de busca (leve) + home
    idx = [[p["referencia"], p["nome"], "", p["slug"], p["codigo"] if p["codigo"] != p["referencia"] else "", p["estoque"],
            p["categoria"], p["tipo"]] for p in produtos]
    json.dump(idx, open(os.path.join(OUT, "busca.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    corpo = carrossel() + catalogo(produtos, "", "Catálogo de Peças", populares=True)
    ld = {"@context": "https://schema.org", "@type": "WebSite", "name": emp, "url": CFG["dominio"],
          "potentialAction": {"@type": "SearchAction", "target": CFG["dominio"].rstrip("/") + "/index.html?q={search_term_string}",
                              "query-input": "required name=search_term_string"}}
    destaque = [m["nome"] for m in SEO["marcas"] if m.get("destaque")][:3]
    ld = [ld, dados_empresa()]
    salvar("index.html", pagina(f"Peças para Tratores e Máquinas Pesadas | {', '.join(destaque[:2])} | {emp}",
                                f"Catálogo com {fmt(len(produtos))} peças para tratores, pás carregadeiras, escavadeiras e motores: {', '.join(m['nome'] for m in SEO['marcas'][:8])} e mais. Consulte pelo WhatsApp.",
                                "", corpo, 0, ld, classe="home"), "1.0")

    # --- sitemap + robots
    dom = CFG["dominio"].rstrip("/")
    hoje = date.today().isoformat()
    blocos = [urls[i:i + 45000] for i in range(0, len(urls), 45000)]
    for i, b in enumerate(blocos, 1):
        xml = "".join(f"<url><loc>{dom}/{'' if u == 'index.html' else u}</loc><lastmod>{hoje}</lastmod><priority>{pr}</priority></url>" for u, pr in b)
        open(os.path.join(OUT, f"sitemap-{i}.xml"), "w").write(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{xml}</urlset>')
    idx_xml = "".join(f"<sitemap><loc>{dom}/sitemap-{i}.xml</loc></sitemap>" for i in range(1, len(blocos) + 1))
    open(os.path.join(OUT, "sitemap.xml"), "w").write(f'<?xml version="1.0" encoding="UTF-8"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{idx_xml}</sitemapindex>')
    open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {dom}/sitemap.xml\n")
    return len(urls)


def norm_txt(t):
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()


def trilha_ld(itens):
    dom = CFG["dominio"].rstrip("/")
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": f"{dom}/{u}"} for i, (n, u) in enumerate(itens)]}


def dados_empresa():
    end = CFG["endereco"]
    return {"@context": "https://schema.org", "@type": "AutoPartsStore", "name": CFG["empresa"],
            "url": CFG["dominio"], "logo": CFG["dominio"].rstrip("/") + "/" + CFG["logo"],
            "telephone": "+55" + re.sub(r"[^0-9]", "", CFG["telefone"]), "email": CFG["email"],
            "address": {"@type": "PostalAddress", "streetAddress": end.split(" - ")[0], "addressLocality": "Brasília",
                        "addressRegion": "DF", "postalCode": re.findall(r"\d{5}-?\d{3}", end)[-1] if re.findall(r"\d{5}-?\d{3}", end) else "", "addressCountry": "BR"},
            "openingHours": "Mo-Fr 08:00-18:00", "areaServed": "BR",
            "sameAs": [CFG[k] for k in ("instagram", "facebook", "youtube", "site_oficial") if CFG.get(k)],
            "brand": [m["nome"] for m in SEO["marcas"]]}


def link_whats_txt(msg):
    return f"https://wa.me/{CFG['whatsapp']}?text={quote(msg)}"


def gerar_paginas_seo(produtos, salvar):
    """Páginas de entrada do Google (ex.: "peças Mahindra"). Mostram o catálogo COMPLETO,
    porque os produtos não têm marca cadastrada: a pessoa pesquisa a peça que quer."""
    emp = CFG["empresa"]
    marcas, maquinas = SEO["marcas"], SEO["maquinas"]
    todas = ", ".join(m["nome"] for m in marcas)
    for m in marcas:
        n = m["nome"]
        rel = url_marca(n)
        sub = f"A {emp} trabalha com peças {n} e de todas as marcas da linha agrícola e da linha amarela. Pesquise sua peça:"
        desc = f"{n}: peças {n} e peças para máquinas pesadas, agrícolas e linha amarela de todas as marcas. Estoque próprio em Brasília, entrega para todo o Brasil. Consulte pelo WhatsApp."
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"Peças {n}", "about": {"@type": "Brand", "name": n}}
        salvar(rel, pagina(f"{n} | Peças {n} com Pronta Entrega | {emp}", desc, rel,
                           catalogo(produtos, "../", f"Peças {n}", sub), 1,
                           [ld, trilha_ld([("Início", "index.html"), ("Marcas", "marcas.html"), (f"Peças {n}", rel)])], classe="home"), "0.9")
    for m in maquinas:
        n, pl = m["nome"], m["plural"]
        rel = url_maquina(n)
        sub = f"A {emp} trabalha com peças para {pl} de todas as marcas. Pesquise sua peça:"
        desc = f"Peças para {pl}: {todas[:120]} e mais. Estoque próprio, entrega para todo o Brasil. Consulte pelo WhatsApp."
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"Peças para {n}"}
        salvar(rel, pagina(f"Peças para {n} – Pronta Entrega | {emp}", desc, rel,
                           catalogo(produtos, "../", f"Peças para {n}", sub), 1,
                           [ld, trilha_ld([("Início", "index.html"), ("Máquinas", "maquinas.html"), (f"Peças para {n}", rel)])], classe="home"), "0.9")
    # páginas por tipo de peça (as buscas mais comuns no Google)
    TIPO_TXT = {"colheitadeira": "colheitadeira", "pulverizador": "pulverizador", "carregador frontal": "carregador frontal", "minicarregadeira": "minicarregadeira", "miniescavadeira": "miniescavadeira", "manipulador telescópico": "manipulador telescópico", "trator": "trator", "pá carregadeira": "pá carregadeira", "escavadeira": "escavadeira hidráulica", "retroescavadeira": "retroescavadeira",
                "motor": "motor", "rolo compactador": "rolo compactador", "motoniveladora": "motoniveladora"}
    mapa = []
    for t in SEO.get("tipos_peca", []):
        n = t["nome"]
        rel = f"pecas/{slug(n)}.html"
        sub = f"{n} para {t['para']}. Pesquise pela referência ou pelo nome no estoque {emp}:"
        desc = f"{n} para {t['para']}. Estoque próprio em Brasília, entrega para todo o Brasil. Consulte preço pelo WhatsApp."
        salvar(rel, pagina(f"{t.get('titulo', n)} | {emp}", desc, rel, catalogo(produtos, "../", n, sub), 1,
                           [{"@context": "https://schema.org", "@type": "CollectionPage", "name": n}], classe="home"), "0.8")
        mapa.append((n, rel))
    # páginas por modelo de máquina (ex.: "Peças Lovol TE254")
    mapa_mod = []
    PRIO = {1: "0.9", 2: "0.8", 3: "0.6"}
    # buscas reais do Google (marca + peça, filtros, cidade...), em ordem de prioridade
    mapa_busca = []
    for bq in sorted(SEO.get("buscas", []), key=lambda x: x["prio"]):
        h1 = bq["h1"]
        rel = f"pecas/{slug(h1)}.html"
        sub = bq.get("sub") or f"{h1} para {bq['para']}. Pesquise sua peça pela referência ou pelo nome no estoque {emp}:"
        desc = f"{h1} para {bq['para']}. Estoque próprio em Brasília-DF e entrega para todo o Brasil. Consulte pelo WhatsApp."
        lds = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": h1}]
        if bq["grupo"] == "local":
            lds.append(dados_empresa())
        salvar(rel, pagina(f"{bq['titulo']} | {emp}" if bq.get("titulo") else f"{h1} – Pronta Entrega | {emp}", desc, rel, catalogo(produtos, "../", h1, sub), 1, lds, classe="home"),
               PRIO[bq["prio"]])
        mapa_busca.append((bq["grupo"], h1, rel))
    for m in SEO.get("modelos", []):
        marca, modelo, tipo = m["marca"], m["modelo"], m["tipo"]
        maq = TIPO_TXT.get(tipo, tipo)
        nome = f"{marca} {modelo}"
        h1 = f"Peças {nome}"
        rel = f"pecas/pecas-{slug(nome)}.html"
        oque = f"do motor {nome}" if tipo == "motor" else f"para {maq} {nome}"
        apel = m.get("alias")
        if apel:
            oque += f" ({apel})"
        sub = f"Peças {oque}: filtros, motor, transmissão, hidráulica e elétrica. Pesquise sua peça no estoque {emp}:"
        desc = f"Peças {oque}. Filtros, peças de motor, hidráulica e elétrica com estoque próprio e entrega para todo o Brasil. Consulte pelo WhatsApp."
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": h1,
              "about": {"@type": "Product", "name": nome, "brand": {"@type": "Brand", "name": marca}}}
        tit = f"{h1} ({apel}) | {maq.capitalize()} {nome} | {emp}" if apel else f"{h1} | {maq.capitalize()} {nome} | {emp}"
        salvar(rel, pagina(tit, desc, rel, catalogo(produtos, "../", h1, sub), 1, [ld], classe="home"), PRIO.get(m.get("prio", 3), "0.6"))
        mapa_mod.append((marca, h1, rel))
    # mapa do site (link discreto no rodapé) para o Google achar todas as páginas
    grupos = {}
    for marca, h1, rel in mapa_mod:
        grupos.setdefault(marca, []).append((h1, rel))
    def bloco(titulo_b, itens):
        return f'<h2 class="tit-texto">{E(titulo_b)}</h2><nav class="indice">{"".join(f"<a href=\"{u}\">{E(n)}</a>" for n, u in itens)}</nav>'
    corpo = ('<div class="pag-tit"><h1>Mapa do site</h1></div>'
             + bloco("Marcas", [(m["nome"], url_marca(m["nome"])) for m in marcas])
             + bloco("Máquinas", [(m["nome"], url_maquina(m["nome"])) for m in maquinas])
             + bloco("Peças", mapa)
             + bloco("Buscas por marca", [(h, u) for g, h, u in mapa_busca if g == "marca"])
             + bloco("Filtros", [(h, u) for g, h, u in mapa_busca if g == "filtros"])
             + bloco("Mais procurados", [(h, u) for g, h, u in mapa_busca if g == "geral"])
             + bloco("Atendimento por região", [(h, u) for g, h, u in mapa_busca if g == "local"])
             + "".join(bloco(f"Modelos {g}", it) for g, it in grupos.items()))
    salvar("mapa-do-site.html", pagina(f"Mapa do site | {emp}", f"Todas as páginas do catálogo de peças {emp}: marcas, máquinas, modelos, tipos de peça e atendimento por região.", "mapa-do-site.html", corpo), "0.5")

    corpo = f"""<div class="pag-tit"><h1>Marcas</h1><nav class="trilha"><a href="index.html">Início</a> › Marcas</nav></div>
<p class="sub centro-txt">Trabalhamos com peças para as principais marcas da linha agrícola, da linha amarela e de motores diesel.</p>
<nav class="indice">{''.join(f'<a href="{url_marca(m["nome"])}">{E(m["nome"])}</a>' for m in marcas)}</nav>"""
    salvar("marcas.html", pagina(f"Marcas – Peças {', '.join(m['nome'] for m in marcas[:5])} e mais | {emp}", f"Peças para {todas}.", "marcas.html", corpo), "0.8")
    corpo = f"""<div class="pag-tit"><h1>Máquinas</h1><nav class="trilha"><a href="index.html">Início</a> › Máquinas</nav></div>
<p class="sub centro-txt">Trabalhamos com peças para tratores, máquinas agrícolas, linha amarela e motores diesel.</p>
<nav class="indice">{''.join(f'<a href="{url_maquina(m["nome"])}">{E(m["nome"])}</a>' for m in maquinas)}</nav>"""
    salvar("maquinas.html", pagina(f"Máquinas – Peças para Tratores, Pás Carregadeiras, Escavadeiras | {emp}",
                                   "Peças para " + ", ".join(m["plural"] for m in maquinas) + ".", "maquinas.html", corpo), "0.8")


def mais_procurados(r):
    top = [b for b in SEO.get("buscas", []) if b["prio"] == 1 and b["grupo"] != "local"][:8]
    if not top:
        return ""
    return '<p class="trabalhamos">Mais procurados: ' + " · ".join(f'<a href="{r}pecas/{slug(b["h1"])}.html">{E(b["h1"])}</a>' for b in top) + "</p>"


def bloco_nao_achou():
    """Aviso fixo no fim da lista: a peça pode estar em estoque sem publicação ou vir de fábrica."""
    msg = f"Olá! Não encontrei a peça que procuro no catálogo da {CFG['empresa']}. Vocês conseguem verificar a disponibilidade?"
    return (f'<div id="nao-achou-fixo" class="nao-achou suave"><h2>Não encontrou a peça?</h2>'
            f'<p>Nem todo o estoque está publicado, e também trazemos peças direto da fábrica. Fale com um consultor.</p>'
            f'<a class="btn-wa grande" href="{link_whats_txt(msg)}" target="_blank" rel="noopener">{ICON_WA}<span>Consultar disponibilidade</span></a></div>')


def catalogo(produtos, r, h1, sub=None, populares=False):
    """Busca + lista completa de produtos (usada na página inicial e nas páginas de marca/máquina)."""
    sub = sub or "Peças para máquinas pesadas, agrícolas e linha amarela de todas as marcas."
    marcas = " · ".join(f'<a href="{r}{url_marca(m["nome"])}">{E(m["nome"])}</a>' for m in SEO["marcas"][:8]) + f' · <a href="{r}marcas.html">e outras marcas</a>'
    return f"""
<section class="hero" id="busca">
  <h1>{E(h1)}</h1>
  <p>{E(sub)}</p>
  <form class="busca grande" onsubmit="return false" role="search">
    <input id="q" name="q" type="search" placeholder="Referência ou nome da peça" autocomplete="off" aria-label="Buscar produto">
  </form>
  <div class="filtros">
    <label class="f-cat"><span>Categoria</span><select id="f-cat"><option value="">Todas as categorias</option>{opcoes(produtos, "categoria")}</select></label>
    <label class="f-tipo"><span>Tipo de peça</span><select id="f-tipo"><option value="">Todos os tipos</option>{opcoes(produtos, "tipo")}</select></label>
    <button type="button" id="f-limpar" class="f-limpar" hidden>Limpar filtros</button>
  </div>
  <p class="trabalhamos">Trabalhamos com: {marcas}</p>{mais_procurados(r) if populares else ""}
</section>
<p id="info" class="sub centro-txt"></p>
<ul id="resultados" class="lista"></ul>
<div id="nao-achou" class="nao-achou" hidden>
  <h2>Peça não encontrada no catálogo</h2>
  <p>Podemos ter em estoque ou trazer direto da fábrica. Fale com um consultor e confirme a disponibilidade.</p>
  <a id="nao-achou-wa" class="btn-wa grande" href="{link_whats()}" target="_blank" rel="noopener">{ICON_WA}<span>Consultar disponibilidade</span></a>
</div>
<div id="inicial">
  <ul class="lista">{''.join(linha_produto(p, r) for p in produtos[:60])}</ul>
  <p class="centro"><a class="btn" href="{r}produtos/1.html">Ver todos os {fmt(len(produtos))} produtos</a></p>
</div>
{bloco_nao_achou()}
<script>window.CBMAQ={{raiz:{json.dumps(r)},wa:{json.dumps(CFG['whatsapp'])},tpl:{json.dumps(CFG['mensagem_whatsapp'])},empresa:{json.dumps(CFG['empresa'])},ico:{json.dumps(ICON_WA)}}};</script>
<script src="{r}assets/busca.js?v={VERSAO}" defer></script>"""


def manter_removidos(prods):
    """Produtos apagados do banco continuam no ar (sem estoque, só "Consultar"),
    para não perder a posição no Google. O histórico fica em historico_produtos.json."""
    arq = os.path.join(BASE, "historico_produtos.json")
    hist = ler_json(arq, {})
    atuais = {p["referencia"].upper() for p in prods}
    mantidos = []
    for chave, p in hist.items():
        if chave not in atuais:
            p = dict(p, estoque=0)
            mantidos.append(p)
    for p in prods:
        hist[p["referencia"].upper()] = p
    json.dump(hist, open(arq, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    todos = prods + mantidos
    todos.sort(key=lambda p: (p["nome"].lower(), p["referencia"]))
    return todos, len(mantidos)


if __name__ == "__main__":
    arq = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "produtos.csv")
    prods, n_mantidos = manter_removidos(ler_produtos(arq))
    if os.environ.get("SO_COM_ESTOQUE") == "1":
        # publicação parcial: só as peças com saldo (o histórico continua com todas)
        prods = [p for p in prods if p["estoque"] > 0]
        print(f"SO_COM_ESTOQUE=1: publicando só {len(prods)} peças com estoque")
    if os.environ.get("LIMITE_PRODUTOS"):
        # teste de publicação: limita a quantidade de peças (0 = só as páginas fixas, sem produtos)
        prods = prods[:int(os.environ["LIMITE_PRODUTOS"])]
        print(f"LIMITE_PRODUTOS: publicando só {len(prods)} peças")
    n = gerar(prods)
    json.dump(URLS, open(ARQ_URLS, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    print(f"{len(prods)} produtos ({n_mantidos} fora do banco, mantidos com 'Consultar') -> {n} páginas geradas em {OUT}")
