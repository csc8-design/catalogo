"""Funções comuns: lê o .env e abre a conexão com o SQL Server do Dealernet (somente leitura)."""
import os, re, sys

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


# ---- textos do Dealernet que vão para o site ("Categoria" e "Tipo de peça") ----
# O Dealernet usa nomes internos (ex.: "PECAS LOVOL - CBMAQ"). Aqui viram rótulos limpos
# ("Peças Lovol"); os que não informam nada ao cliente ficam vazios e não aparecem no site.
_OCULTAR = {"", "NONE", "DIVERSOS", "OUTRAS MERCADORIAS", "MERCAD. E-COMMERCE", "MATERIAL DE CONSUMO",
            "1° LINHA", "1º LINHA"}
_MINUSCULAS = {"e", "de", "da", "do", "das", "dos", "com", "para"}
_SIGLAS = {"JCB", "XGMA", "YTO", "FPS", "FPT", "BKT", "SDLG", "AUSA", "C.L.M"}
_TROCAS = [(r"\bPECAS\b", "PEÇAS"), (r"\bPECA\b", "PEÇA"), (r"\bN ORIGINAIS\b", "NÃO ORIGINAIS"),
           (r"\bCAMERAS\b", "CÂMERAS"), (r"\bACESSORIOS\b", "ACESSÓRIOS"), (r"\bAGRICOLA\b", "AGRÍCOLA"),
           (r"\bQUIMICOS\b", "QUÍMICOS"), (r"\bINDUSTRIA\b", "INDÚSTRIA"), (r"\bCOMBUSTIVEIS\b", "COMBUSTÍVEIS"),
           (r"\s*\\\s*", " / ")]


_GRAFIA = {"LIUGONG": "LiuGong"}


def _capitaliza(w):
    if w in _SIGLAS:
        return w
    if w in _GRAFIA:
        return _GRAFIA[w]
    return "-".join(x[:1] + x[1:].lower() for x in w.split("-"))   # E-BIKE -> E-Bike


def rotulo_publico(texto):
    t = " ".join(str(texto or "").split()).upper()
    t = re.sub(r"\s*-\s*CBMAQ\b", "", t).strip(" -")
    if t in _OCULTAR or t.startswith("INDEFINIDO"):
        return ""
    for a, b in _TROCAS:
        t = re.sub(a, b, t)
    return " ".join(w.lower() if i and w.lower() in _MINUSCULAS else _capitaliza(w) for i, w in enumerate(t.split()))
