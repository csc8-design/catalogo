#!/usr/bin/env python3
"""PASSO 2 (pós-venda) – Resumo dos serviços já realizados na oficina (Dealernet).
Só números agregados: serviço (TMO), modelo de máquina, tipo de OS, ano, local de realização.
NÃO lê clientes, placas/chassis, valores nem textos livres. Gera "resumo_servicos.txt"."""
import os
from comum import conectar, PASTA

con = conectar()
cur = con.cursor()
V = "[dbo].[rel_OficinaServico] WITH (NOLOCK)"
blocos = [
    ("Totais", f"SELECT COUNT(*), COUNT(DISTINCT K_OS_Codigo), COUNT(DISTINCT ModeloVeiculo_Descricao), MIN(OS_DataCriacao), MAX(OS_DataCriacao) FROM {V}"),
    ("Por ano (serviços, OS)", f"SELECT YEAR(OS_DataCriacao), COUNT(*), COUNT(DISTINCT K_OS_Codigo) FROM {V} GROUP BY YEAR(OS_DataCriacao) ORDER BY 1"),
    ("Tipo de OS", f"SELECT TipoOS_Descricao, COUNT(*), COUNT(DISTINCT K_OS_Codigo) FROM {V} GROUP BY TipoOS_Descricao ORDER BY 2 DESC"),
    ("Local de realização (código)", f"SELECT OS_LocalRealizacaoServico, COUNT(*) FROM {V} GROUP BY OS_LocalRealizacaoServico ORDER BY 2 DESC"),
    ("Empresa/filial", f"SELECT Empresa_Nome, COUNT(*) FROM {V} GROUP BY Empresa_Nome ORDER BY 2 DESC"),
    ("Serviços (TMO) mais realizados", f"SELECT TOP 250 LTRIM(RTRIM(TMO_Descricao)), COUNT(*), COUNT(DISTINCT K_OS_Codigo) FROM {V} GROUP BY LTRIM(RTRIM(TMO_Descricao)) ORDER BY 2 DESC"),
    ("Modelos de máquina atendidos", f"SELECT TOP 200 LTRIM(RTRIM(ModeloVeiculo_Descricao)), COUNT(DISTINCT K_OS_Codigo), COUNT(*) FROM {V} GROUP BY LTRIM(RTRIM(ModeloVeiculo_Descricao)) ORDER BY 2 DESC"),
    ("Serviço x modelo (top 150)", f"SELECT TOP 150 LTRIM(RTRIM(TMO_Descricao)), LTRIM(RTRIM(ModeloVeiculo_Descricao)), COUNT(*) FROM {V} GROUP BY LTRIM(RTRIM(TMO_Descricao)), LTRIM(RTRIM(ModeloVeiculo_Descricao)) ORDER BY 3 DESC"),
]
saida = []
for titulo, sql in blocos:
    saida.append(f"\n===== {titulo} =====")
    try:
        cur.execute(sql)
        for r in cur.fetchall():
            saida.append("   " + " | ".join("" if x is None else str(x) for x in r))
    except Exception as e:
        saida.append(f"   erro: {str(e)[:150]}")
open(os.path.join(PASTA, "resumo_servicos.txt"), "w", encoding="utf-8").write("\n".join(saida))
print("Pronto: resumo_servicos.txt")
