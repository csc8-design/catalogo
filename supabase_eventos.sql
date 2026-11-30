-- Cole no Supabase (SQL Editor) para guardar os acessos do catálogo.
create table if not exists eventos (
  id bigint generated always as identity primary key,
  criado_em timestamptz not null default now(),
  tipo text not null,            -- visita | clique_produto | clique_whatsapp
  referencia text,               -- referência da peça (quando houver)
  pagina text, titulo text, origem text, campanha text, celular boolean
);
alter table eventos enable row level security;
-- o site só pode GRAVAR eventos; ninguém de fora consegue ler
create policy "site grava eventos" on eventos for insert to anon with check (true);

-- Rankings prontos (consultas para o painel):
create or replace view ranking_whatsapp as
  select referencia, count(*) as cliques from eventos where tipo='clique_whatsapp' and referencia is not null group by referencia order by cliques desc;
create or replace view ranking_paginas as
  select titulo, pagina, count(*) as visitas from eventos where tipo='visita' group by titulo, pagina order by visitas desc;
create or replace view resumo_diario as
  select date(criado_em) as dia, count(*) filter (where tipo='visita') as visitas,
         count(*) filter (where tipo='clique_whatsapp') as cliques_whatsapp from eventos group by 1 order by 1 desc;
