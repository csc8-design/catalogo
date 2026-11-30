#!/usr/bin/env python3
"""Baixa o estoque do Supabase (tabela "produtos") e grava em CSV para o gerador.
Usado pela publicação automática. Variáveis: SUPABASE_URL e SUPABASE_KEY (chave de leitura).
Colunas esperadas na tabela: referencia, codigo, nome, categoria, tipo, aplicacao, estoque."""
import csv, json, os, sys, urllib.request

url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/produtos?select=referencia,codigo,nome,categoria,tipo,aplicacao,estoque"
chave = os.environ["SUPABASE_KEY"]
saida = sys.argv[1] if len(sys.argv) > 1 else "produtos.csv"
linhas, inicio, lote = [], 0, 1000
while True:
    req = urllib.request.Request(url, headers={"apikey": chave, "Authorization": f"Bearer {chave}",
                                                "Range": f"{inicio}-{inicio + lote - 1}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        dados = json.loads(r.read().decode("utf-8"))
    linhas += dados
    if len(dados) < lote:
        break
    inicio += lote
if not linhas:
    sys.exit("Supabase não retornou produtos: publicação cancelada para não apagar o catálogo.")
with open(saida, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["referencia", "codigo", "nome", "marca", "categoria", "tipo", "aplicacao", "estoque"], delimiter=";")
    w.writeheader()
    for p in linhas:
        w.writerow({k: (p.get(k) if p.get(k) is not None else "") for k in w.fieldnames})
print(f"{len(linhas)} produtos baixados do Supabase")
