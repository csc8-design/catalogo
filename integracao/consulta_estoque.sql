-- PASSO 2 – Consulta que monta a lista de produtos do catálogo.
-- Baseada na consulta que o WMS já usa em produção (~/wms/backend/src/routes/estoqueDealernet.ts):
--   Produto                         -> código, nome, ativo
--   ProdutoMarca                    -> referência (a 1ª por MarcaCod; sem referência usa o código interno,
--                                      mesma regra do WMS)
--   AnaliseItensEmEstoqueCBMaqBI    -> saldo disponível somado de todas as filiais
--   GrupoLucratividade (via ProdutoMarca) -> "Categoria" no site (o nome interno nunca aparece)
--   TipoProduto                     -> "Tipo de peça" no site
-- Colunas devolvidas: referencia, codigo, nome, categoria, tipo, estoque
-- Os textos são limpos no exportar_estoque.py (tira "- CBMAQ", esconde INDEFINIDO/DIVERSOS etc.).
SELECT
    COALESCE(NULLIF(LTRIM(RTRIM(ref.ProdutoMarca_Referencia)), ''), CAST(p.Produto_Codigo AS varchar(50))) AS referencia,
    CAST(p.Produto_Codigo AS varchar(50)) AS codigo,
    p.Produto_Descricao                    AS nome,
    gl.GrupoLucratividade_Descricao        AS categoria,
    tp.TipoProduto_Descricao               AS tipo,
    ISNULL(est.saldo, 0)                   AS estoque
FROM Produto p
OUTER APPLY (
    SELECT TOP 1 pm.ProdutoMarca_Referencia, pm.GrupoLucratividade_Codigo
    FROM ProdutoMarca pm
    WHERE pm.Produto_Codigo = p.Produto_Codigo
    ORDER BY pm.ProdutoMarca_MarcaCod
) ref
OUTER APPLY (
    SELECT SUM(v.QtdeSaldo) AS saldo
    FROM AnaliseItensEmEstoqueCBMaqBI v
    WHERE v.ProdutoCod = p.Produto_Codigo
) est
LEFT JOIN GrupoLucratividade gl ON gl.GrupoLucratividade_Codigo = ref.GrupoLucratividade_Codigo
LEFT JOIN TipoProduto tp        ON tp.TipoProduto_Codigo = p.TipoProduto_Codigo
WHERE p.Produto_Ativo = 1
