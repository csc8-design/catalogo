#!/usr/bin/env python3
"""PASSO 3 – Roda toda semana (Agendador de Tarefas do Windows) num computador da rede da empresa.
Lê o estoque do Dealernet com a consulta_estoque.sql e envia para o Supabase (tabela "produtos").
Só sai da empresa: referência, código, nome, categoria e saldo. Nada de preço, custo ou cliente.
Uso:  python exportar_estoque.py            (envia ao Supabase)
      python exportar_estoque.py --csv      (só gera produtos.csv, para conferir)"""
import csv, json, os, re, sys, urllib.request
from datetime import datetime
from comum import conectar, PASTA, rotulo_publico

MINIMO = 100  # trava: se vier menos que isso, algo deu errado e nada é enviado

sql = open(os.path.join(PASTA, "consulta_estoque.sql"), encoding="utf-8").read()
if "SELECT" not in "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--")).upper():
    sys.exit("A consulta_estoque.sql ainda não foi preenchida (passo 2).")
con = conectar(); cur = con.cursor(as_dict=True)
cur.execute(sql)
linhas = []
for r in cur.fetchall():
    r = {k.lower(): v for k, v in r.items()}
    ref = str(r.get("referencia") or r.get("codigo") or "").strip()
    nome = re.sub(r"^[\s\-–—.]+", "", " ".join(str(r.get("nome") or "").split()))   # tira "-" do início
    if not ref or not nome:
        continue
    est = r.get("estoque") or 0
    linhas.append({"referencia": ref, "codigo": str(r.get("codigo") or "").strip(), "nome": nome,
                   "categoria": rotulo_publico(r.get("categoria")), "tipo": rotulo_publico(r.get("tipo")),
                   "aplicacao": "",
                   "estoque": max(0, int(float(est)))})
print(f"{len(linhas)} produtos lidos do Dealernet")
# A mesma referência pode estar em mais de um cadastro (ex.: item antigo e item novo da LiuGong).
# No catálogo cada referência é uma página só: soma o estoque e usa o nome do cadastro com mais
# estoque (empate: o cadastro mais novo = maior código).
def _cod(x):
    return int(x["codigo"]) if x["codigo"].isdigit() else 0
grupos = {}
for x in linhas:
    grupos.setdefault(x["referencia"].upper(), []).append(x)
unidos = []
for itens in grupos.values():
    base = dict(max(itens, key=lambda x: (x["estoque"], _cod(x))))
    base["estoque"] = sum(x["estoque"] for x in itens)
    unidos.append(base)
if len(unidos) < len(linhas):
    print(f"{len(linhas) - len(unidos)} cadastros com referência repetida unidos -> {len(unidos)} peças")
linhas = unidos
if len(linhas) < MINIMO:
    sys.exit(f"Só {len(linhas)} produtos: envio cancelado por segurança.")

if "--csv" in sys.argv:
    with open(os.path.join(PASTA, "produtos.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]), delimiter=";"); w.writeheader(); w.writerows(linhas)
    sys.exit("produtos.csv gerado para conferência.")

url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/produtos?on_conflict=referencia"
chave = os.environ["SUPABASE_SERVICE_KEY"]
agora = datetime.utcnow().isoformat() + "Z"
for i in range(0, len(linhas), 1000):
    lote = [dict(x, atualizado_em=agora) for x in linhas[i:i + 1000]]
    req = urllib.request.Request(url, data=json.dumps(lote).encode("utf-8"), method="POST", headers={
        "apikey": chave, "Authorization": f"Bearer {chave}", "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates,return=minimal"})
    urllib.request.urlopen(req, timeout=120).read()
    print(f"  enviados {min(i + 1000, len(linhas))}/{len(linhas)}")
# produtos que sumiram do Dealernet ficam com estoque 0 (a página continua no ar com "Consultar")
req = urllib.request.Request(os.environ["SUPABASE_URL"].rstrip("/") + f"/rest/v1/produtos?atualizado_em=lt.{agora}",
                             data=json.dumps({"estoque": 0}).encode(), method="PATCH",
                             headers={"apikey": chave, "Authorization": f"Bearer {chave}", "Content-Type": "application/json"})
urllib.request.urlopen(req, timeout=120).read()
print("Estoque enviado ao Supabase. O site atualiza na próxima publicação automática.")
