# Integração Dealernet → Supabase → site

O banco do Dealernet fica na rede interna (10.16.242.12) e **não deve ser aberto para a internet**.
Por isso esta pasta roda **num computador da empresa** (ligado na rede, Windows ou Linux, com Python 3).

## Instalação (uma vez)
1. Instale o Python 3 (python.org) e rode: `pip install pymssql`
2. Copie esta pasta `integracao` para o computador.
3. Copie `.env.exemplo` para `.env` e preencha usuário/senha do banco e os dados do Supabase.
   **Use um usuário SOMENTE LEITURA** no SQL Server.

## Passo 1 – explorar (uma vez)
`python explorar_banco.py` → gera `resultado_exploracao.txt` (só nomes de tabelas e colunas, sem dados).
Envie esse arquivo para o Claude montar a consulta.

## Passo 2 – consulta
O Claude devolve a `consulta_estoque.sql` pronta. Confira com: `python exportar_estoque.py --csv` (gera produtos.csv).

## Passo 3 – agendar
Agendador de Tarefas do Windows → Criar tarefa básica → semanal, segunda 5h →
Programa: `python`  Argumentos: `exportar_estoque.py`  Iniciar em: a pasta `integracao`.
A publicação do site (GitHub) roda às 6h e já pega o estoque novo.

## No servidor Linux da empresa (192.168.30.223)
```bash
# 1) do seu computador, copiar a pasta para o servidor
scp integracao-dealernet.zip USUARIO@192.168.30.223:~
ssh USUARIO@192.168.30.223
# 2) no servidor
mkdir -p ~/integracao && cd ~/integracao && unzip -o ~/integracao-dealernet.zip
python3 -m pip install --user pymssql
# se o servidor já tem um .env com SQLSRV_..., aponte para ele em vez de criar outro:
export ENV_ARQUIVO=/caminho/do/.env-que-ja-existe      # ou: cp .env.exemplo .env && nano .env
python3 explorar_banco.py            # gera resultado_exploracao.txt (só estrutura, sem dados)
cat resultado_exploracao.txt         # copie e mande para o Claude
```
### Agendar toda segunda às 5h (cron)
`crontab -e` e acrescente (com o caminho do .env, se usar ENV_ARQUIVO):
```
0 5 * * 1 cd ~/integracao && ENV_ARQUIVO=/caminho/do/.env python3 exportar_estoque.py >> exportacao.log 2>&1
```
