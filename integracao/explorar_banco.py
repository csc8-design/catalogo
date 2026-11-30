#!/usr/bin/env python3
"""PASSO 1 – Descobrir onde estão produtos e estoque no Dealernet.
Lista as tabelas e colunas com nomes ligados a produto/peça/estoque e quantas linhas cada uma tem.
NÃO lê preços, clientes nem valores: só a ESTRUTURA. Gera "resultado_exploracao.txt" para enviar ao Claude."""
import os
from comum import conectar, PASTA

PALAVRAS = ["prod", "peca", "item", "estoq", "saldo", "refer", "material", "grupo", "famil", "marca", "almox", "deposit"]

con = conectar()
cur = con.cursor()
filtro = " OR ".join(f"LOWER(t.TABLE_NAME) LIKE '%{p}%'" for p in PALAVRAS)
cur.execute(f"""SELECT t.TABLE_SCHEMA, t.TABLE_NAME, t.TABLE_TYPE FROM INFORMATION_SCHEMA.TABLES t
                WHERE {filtro} ORDER BY t.TABLE_SCHEMA, t.TABLE_NAME""")
tabelas = cur.fetchall()
saida = [f"Banco: {os.environ['SQLSRV_DATABASE']} — {len(tabelas)} tabelas/views encontradas\n"]
for esquema, nome, tipo in tabelas:
    try:
        cur.execute(f"SELECT COUNT_BIG(*) FROM [{esquema}].[{nome}] WITH (NOLOCK)")
        n = cur.fetchone()[0]
    except Exception as e:
        n = f"erro: {str(e)[:60]}"
    cur.execute("""SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS
                   WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s ORDER BY ORDINAL_POSITION""", (esquema, nome))
    cols = ", ".join(f"{c}({t})" for c, t in cur.fetchall())
    saida.append(f"\n[{esquema}].[{nome}] ({tipo}) – {n} linhas\n   {cols}")
open(os.path.join(PASTA, "resultado_exploracao.txt"), "w", encoding="utf-8").write("\n".join(saida))
print(f"Pronto: {len(tabelas)} tabelas. Envie o arquivo resultado_exploracao.txt para o Claude.")
