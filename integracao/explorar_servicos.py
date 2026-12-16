#!/usr/bin/env python3
"""PASSO 1 (pós-venda) – Descobrir onde estão os SERVIÇOS / ORDENS DE SERVIÇO no Dealernet.
Gera "resultado_servicos.txt" para enviar ao Claude, com:
  1) as tabelas e colunas ligadas a serviço, OS, oficina, mão de obra, revisão, garantia (só a ESTRUTURA + nº de linhas);
  2) nas tabelas de CADASTRO de serviços (nome com "servic", "maoobra", "mao_obra", "tmo"), a lista dos nomes
     de serviço com a quantidade de vezes que aparecem.
NÃO lê clientes, placas/chassis, valores, preços nem textos livres das OS. Somente leitura."""
import os, re
from comum import conectar, PASTA

PALAVRAS = ["servic", "ordem", "oficin", "maoobra", "mao_obra", "maodeobra", "tmo", "revis", "garant",
            "apont", "mecan", "tecnic", "atendim", "osv", "_os", "os_", "chassi", "equipam", "maquin"]
CADASTRO = re.compile(r"servic|maoobra|mao_obra|maodeobra|tmo", re.I)
COL_NOME = re.compile(r"^(descr|desc_|nome|ds_|titulo)|descricao|_desc$|_nome$", re.I)
COL_PROIBIDA = re.compile(r"client|cpf|cnpj|placa|chassi|valor|preco|preço|custo|obs|histor|laudo|reclam|defeito|email|fone|tel|ender", re.I)

con = conectar()
cur = con.cursor()
filtro = " OR ".join(f"LOWER(t.TABLE_NAME) LIKE '%{p}%'" for p in PALAVRAS)
cur.execute(f"""SELECT t.TABLE_SCHEMA, t.TABLE_NAME, t.TABLE_TYPE FROM INFORMATION_SCHEMA.TABLES t
                WHERE {filtro} ORDER BY t.TABLE_SCHEMA, t.TABLE_NAME""")
tabelas = cur.fetchall()
saida = [f"Banco: {os.environ['SQLSRV_DATABASE']} — {len(tabelas)} tabelas/views ligadas a serviço/OS\n"]
cadastros = []
for esquema, nome, tipo in tabelas:
    try:
        cur.execute(f"SELECT COUNT_BIG(*) FROM [{esquema}].[{nome}] WITH (NOLOCK)")
        n = cur.fetchone()[0]
    except Exception as e:
        n = f"erro: {str(e)[:60]}"
    cur.execute("""SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS
                   WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s ORDER BY ORDINAL_POSITION""", (esquema, nome))
    cols = cur.fetchall()
    saida.append(f"\n[{esquema}].[{nome}] ({tipo}) – {n} linhas\n   " + ", ".join(f"{c}({t})" for c, t in cols))
    if CADASTRO.search(nome) and isinstance(n, int) and 0 < n < 200000:
        for c, t in cols:
            if t in ("varchar", "nvarchar", "char", "nchar") and COL_NOME.search(c) and not COL_PROIBIDA.search(c):
                cadastros.append((esquema, nome, c))
                break

saida.append("\n\n===== NOMES DE SERVIÇO (tabelas de cadastro) =====")
for esquema, nome, col in cadastros:
    try:
        cur.execute(f"""SELECT TOP 400 LTRIM(RTRIM([{col}])) AS s, COUNT(*) FROM [{esquema}].[{nome}] WITH (NOLOCK)
                        WHERE [{col}] IS NOT NULL AND LEN(LTRIM([{col}])) > 2
                        GROUP BY LTRIM(RTRIM([{col}])) ORDER BY COUNT(*) DESC""")
        linhas = cur.fetchall()
    except Exception as e:
        saida.append(f"\n[{esquema}].[{nome}].{col}: erro {str(e)[:80]}")
        continue
    saida.append(f"\n[{esquema}].[{nome}].{col} – {len(linhas)} nomes distintos (até 400):")
    saida += [f"   {q:>6}  {s}" for s, q in linhas]

open(os.path.join(PASTA, "resultado_servicos.txt"), "w", encoding="utf-8").write("\n".join(saida))
print(f"Pronto: {len(tabelas)} tabelas, {len(cadastros)} cadastros de serviço. Envie resultado_servicos.txt para o Claude.")
