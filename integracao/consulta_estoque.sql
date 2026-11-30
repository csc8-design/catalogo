-- PASSO 2 – Consulta que monta a lista de produtos do catálogo.
-- Baseada na consulta que o WMS já usa em produção (~/wms/backend/src/routes/estoqueDealernet.ts):
--   Produto                         -> código, nome, ativo
--   ProdutoMarca                    -> referência (a 1ª por MarcaCod; sem referência usa o código interno,
--                                      mesma regra do WMS)
--   AnaliseItensEmEstoqueCBMaqBI    -> saldo disponível somado de todas as filiais
-- Colunas devolvidas: referencia, codigo, nome, categoria, estoque
-- Categoria ainda não mapeada no Dealernet (opcional) -> vazia.
SELECT
    COALESCE(NULLIF(LTRIM(RTRIM(ref.ProdutoMarca_Referencia)), ''), CAST(p.Produto_Codigo AS varchar(50))) AS referencia,
    CAST(p.Produto_Codigo AS varchar(50)) AS codigo,
    p.Produto_Descricao                    AS nome,
    ''                                     AS categoria,
    ISNULL(est.saldo, 0)                   AS estoque
FROM Produto p
OUTER APPLY (
    SELECT TOP 1 pm.ProdutoMarca_Referencia
    FROM ProdutoMarca pm
    WHERE pm.Produto_Codigo = p.Produto_Codigo
    ORDER BY pm.ProdutoMarca_MarcaCod
) ref
OUTER APPLY (
    SELECT SUM(v.QtdeSaldo) AS saldo
    FROM AnaliseItensEmEstoqueCBMaqBI v
    WHERE v.ProdutoCod = p.Produto_Codigo
) est
WHERE p.Produto_Ativo = 1
