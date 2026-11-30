"""Funções comuns: lê o .env e abre a conexão com o SQL Server do Dealernet (somente leitura)."""
import os, sys

PASTA = os.path.dirname(os.path.abspath(__file__))


def carregar_env():
    # usa o .env desta pasta, ou um .env indicado em ENV_ARQUIVO, ou as variáveis que o servidor já tem
    arq = os.environ.get("ENV_ARQUIVO") or os.path.join(PASTA, ".env")
    if not os.path.exists(arq):
        if os.environ.get("SQLSRV_HOST"):
            return
        sys.exit("Credenciais não encontradas: crie o .env (copie .env.exemplo) ou defina ENV_ARQUIVO.")
    for linha in open(arq, encoding="utf-8"):
        linha = linha.strip()
        if linha and not linha.startswith("#") and "=" in linha:
            k, v = linha.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def conectar():
    carregar_env()
    try:
        import pymssql  # pip install pymssql
    except ImportError:
        sys.exit("Instale o conector: pip install pymssql")
    return pymssql.connect(server=os.environ["SQLSRV_HOST"], port=int(os.environ.get("SQLSRV_PORT", "1433")),
                           user=os.environ["SQLSRV_USER"], password=os.environ["SQLSRV_PASSWORD"],
                           database=os.environ["SQLSRV_DATABASE"], login_timeout=20, timeout=600, charset="UTF-8")
