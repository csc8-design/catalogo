-- Cole no Supabase (SQL Editor). Tabela que recebe o estoque vindo do Dealernet.
create table if not exists produtos (
  referencia text primary key,
  codigo text, nome text not null, categoria text, tipo text, aplicacao text,
  estoque integer not null default 0,
  atualizado_em timestamptz default now()
);
alter table produtos enable row level security;
-- leitura liberada (são os mesmos dados que ficam públicos no site); escrita só com a chave service_role
create policy "leitura publica" on produtos for select to anon using (true);
-- Atualização (dez/2026): coluna "tipo" (Tipo de peça) para bancos criados antes dela
alter table produtos add column if not exists tipo text;
