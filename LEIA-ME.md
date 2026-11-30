# Catálogo CBMaq

Site de catálogo de peças (sem venda): cada peça tem sua página, todas as páginas levam ao WhatsApp.
O site é gerado pelo `gerar_site.py` a partir do estoque e publicado na Hostinger automaticamente.

## Arquivos principais
| Arquivo | Para que serve |
|---|---|
| `gerar_site.py` | Gera o site inteiro na pasta `site/` |
| `config.json` | WhatsApp, domínio, textos, banners, redes sociais, medição |
| `seo.json` | Marcas, máquinas, tipos de peça, buscas e modelos que viram páginas |
| `produtos.csv` | Estoque (substituído pelo Supabase quando estiver ligado) |
| `baixar_estoque.py` | Baixa o estoque do Supabase |
| `assets/` | Logo, banners, estilo e busca |
| `.github/workflows/publicar.yml` | Publicação automática na Hostinger |

## Publicação automática (GitHub → Hostinger)
Roda sozinha **a cada alteração no repositório** e **todo dia às 4h** (o estoque chega ao Supabase às 3h). Também dá para rodar
manualmente em *Actions → Publicar catálogo → Run workflow*.

### Configurar uma única vez
1. **Hostinger:** crie o subdomínio (ex.: `catalogo.cbmaq.com.br`) e anote a pasta dele
   (ex.: `/public_html/catalogo/`). Em *Arquivos → Contas FTP*, crie uma conta FTP **só para essa pasta**.
2. **GitHub:** no repositório, vá em *Settings → Secrets and variables → Actions → New repository secret* e crie:
   - `FTP_SERVER`: o servidor FTP da Hostinger (ex.: `ftp.cbmaq.com.br`)
   - `FTP_USERNAME`: usuário da conta FTP
   - `FTP_PASSWORD`: senha da conta FTP
   - `FTP_PASTA`: pasta de destino, terminando com `/` (ex.: `/` se a conta FTP já abre na pasta do subdomínio)
   - `SUPABASE_URL` e `SUPABASE_KEY`: quando o Supabase estiver pronto (até lá, usa o `produtos.csv`)
3. Em `config.json`, ajuste `"dominio"` para o endereço do subdomínio.

A publicação só envia os arquivos que mudaram e **não apaga** nada que já esteja na pasta.

## Depois de publicar
- Cadastre o site no **Google Search Console** e envie `https://SEU-SUBDOMINIO/sitemap.xml`.
- Opcional: preencha `ga4_id` (Google Analytics) e os dados do Supabase em `config.json` para ligar a medição de cliques.
