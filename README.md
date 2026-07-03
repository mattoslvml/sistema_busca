# Sistema de Busca de Preços por PN

MVP para pesquisa automatizada de preços e fornecedores a partir de **PN — Part Number** e, opcionalmente, **fabricante ou descrição**.

O sistema realiza buscas em sites priorizados, consulta páginas candidatas, tenta extrair preços, filtra resultados irrelevantes e gera prints das páginas encontradas com **URL + data/hora da máquina**.

---

## 1. Objetivo

A aplicação foi criada para apoiar a pesquisa inicial de preços de peças, componentes e materiais, reduzindo o tempo gasto em buscas manuais.

O sistema não substitui cotação formal, validação técnica ou conferência manual. Ele serve como ferramenta de apoio para encontrar URLs candidatas, identificar preços disponíveis e gerar evidências da consulta.

---

## 2. Funcionalidades principais

* Busca por PN.
* Campo opcional para fabricante ou descrição.
* Priorização de sites internacionais da whitelist.
* Priorização secundária de sites nacionais da whitelist.
* Busca geral na internet via DuckDuckGo.
* Blacklist para remover sites irrelevantes.
* Filtro de precisão para aceitar apenas páginas onde o PN aparece.
* Exibição de apenas um resultado por site base.
* Tentativa de extração automática de preço.
* Ordenação por origem e preço.
* Geração de print da página consultada.
* Download do print diretamente pela tabela final.
* Execução via Docker Compose.

---

## 3. Ordem de busca

A busca segue a seguinte prioridade:

```text
1. Sites internacionais da whitelist
2. Sites nacionais da whitelist
3. Busca geral na internet
```

Dentro dos resultados, o sistema prioriza:

```text
1. Resultados com preço encontrado
2. Menor preço dentro da mesma categoria
3. Maior relevância interna
4. Resultados sem preço, se necessário
```

---

## 4. Whitelist

### Sites internacionais

```text
wbparts.com
pilotshq.com
scross.com
airpowerinc.com
aircraftspruce.com
ottosenprop.com
roctexo.com
partsbase.com
ilsmart.com
skygeek.com
boeing.com
pilotjohn.com
digchip.com
```

### Sites nacionais

```text
globalparts.com.br
sommaaviation.com.br
apexshop.com.br
aristek.com.br
```

---

## 5. Blacklist

A blacklist remove domínios que normalmente não são úteis para cotação técnica, como redes sociais, marketplaces genéricos, wikis, notícias, sites de imóveis, carros, câmbio e documentos genéricos.

Exemplos:

```text
facebook.com
instagram.com
ebay.com
amazon.com
wikipedia.org
mercadolivre.com.br
shopee.com.br
moneyexchangerate.org
weichert.com
chapmanchevy.com
```

Também são ignorados arquivos e padrões como:

```text
.pdf
.doc
.xls
.zip
/wp-content/uploads/
/arquivo-download/
/gatewaypdf
```

---

## 6. Estrutura do projeto

```text
sistema-busca/
├── app.py
├── serpapi_client.py
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── .gitignore
└── prints/
```

### Arquivos principais

```text
app.py
```

Interface web em FastAPI.

```text
serpapi_client.py
```

Lógica de busca, whitelist, blacklist, extração de preço, filtro de PN e geração de prints.

```text
Dockerfile
```

Imagem Docker da aplicação.

```text
docker-compose.yml
```

Orquestração do container.

```text
prints/
```

Pasta onde os prints gerados são armazenados. Não deve ser versionada no Git.

---

## 7. Requisitos

Para execução via Docker:

```text
Docker
Docker Compose
Acesso à internet a partir do servidor
```

A aplicação usa Playwright/Chromium para geração de prints. Por isso, a imagem Docker utiliza base oficial do Playwright.

---

## 8. Como subir com Docker Compose

Na raiz do projeto:

```bash
docker compose up -d --build
```

Verificar logs:

```bash
docker compose logs -f
```

Parar o sistema:

```bash
docker compose down
```

Recriar após alterações:

```bash
docker compose up -d --build
```

---

## 9. Porta de acesso

O container roda internamente na porta `8000`, mas é exposto no host pela porta `3001`.

Acesse:

```text
http://IP_DO_SERVIDOR:3001/
```

Em ambiente local:

```text
http://127.0.0.1:3001/
```

---

## 10. Docker Compose utilizado

```yaml
services:
  sistema-busca:
    build: .
    container_name: sistema-busca
    restart: unless-stopped

    ports:
      - "3001:8000"

    volumes:
      - ./prints:/app/prints

    environment:
      - TZ=America/Sao_Paulo
      - PYTHONUNBUFFERED=1
      - PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

    shm_size: "1gb"

    security_opt:
      - seccomp:unconfined
```

---

## 11. Dockerfile utilizado

```dockerfile
FROM mcr.microsoft.com/playwright/python:v1.49.1-jammy

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV TZ=America/Sao_Paulo
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

COPY requirements.txt .

RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir -r requirements.txt

RUN python -m playwright install --with-deps chromium

COPY app.py .
COPY serpapi_client.py .

RUN mkdir -p /app/prints \
    && chmod -R 777 /app/prints

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 12. Como usar

Acesse a tela inicial e preencha:

```text
PN
```

Campo obrigatório.

Exemplo:

```text
2613439-1
```

Depois, opcionalmente, preencha:

```text
Fabricante ou descrição
```

Exemplo:

```text
2995FA0703339
```

ou:

```text
NUT PLAIN CAP
```

Clique em pesquisar e aguarde o processamento.

---

## 13. Interpretação da tabela

A tabela final exibe até 15 resultados.

Colunas principais:

```text
Título
Fonte
Preço detectado
Método
Descrição
URL
Print da página
```

### Preço detectado

Quando possível, o sistema mostra o preço encontrado na página.

Caso contrário, exibe:

```text
Preço não identificado
```

### Método

Indica como o preço foi encontrado:

```text
json-ld
meta
classe/html
texto
não encontrado
HTTP 403
timeout
erro conexão
```

### URL

Abre a página original consultada.

### Print da página

Permite baixar o print gerado automaticamente. O print contém:

```text
URL da página
Data/hora da máquina no momento da captura
```

---

## 14. Pasta de prints

Os prints são gravados em:

```text
./prints
```

Dentro do container:

```text
/app/prints
```

No navegador, os arquivos ficam disponíveis em:

```text
http://IP_DO_SERVIDOR:3001/prints/NOME_DO_ARQUIVO.png
```

---

## 15. Limpeza de prints

A pasta de prints pode crescer com o uso.

Para apagar prints com mais de 7 dias:

```bash
find ./prints -type f -name "*.png" -mtime +7 -delete
```

Sugestão de cron no servidor:

```cron
0 2 * * * cd /CAMINHO/DO/PROJETO && find ./prints -type f -name "*.png" -mtime +7 -delete
```

---

## 16. Comandos úteis

Subir aplicação:

```bash
docker compose up -d --build
```

Ver logs:

```bash
docker compose logs -f
```

Reiniciar:

```bash
docker compose restart
```

Parar:

```bash
docker compose down
```

Entrar no container:

```bash
docker exec -it sistema-busca bash
```

Testar Playwright dentro do container:

```bash
python -c "from playwright.sync_api import sync_playwright; print('playwright ok')"
```

Testar geração de print:

```bash
python - <<'PY'
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
    page = browser.new_page()
    page.goto("https://example.com", timeout=30000)
    page.screenshot(path="/app/prints/teste_playwright.png")
    browser.close()

print("print ok")
PY
```

---

## 17. Problemas comuns

### Aplicação não abre

Verifique se o container está rodando:

```bash
docker ps
```

Verifique logs:

```bash
docker compose logs -f
```

Confirme a porta:

```text
http://IP_DO_SERVIDOR:3001/
```

---

### Print não é gerado

Verifique logs:

```bash
docker compose logs -f
```

Verifique permissão da pasta:

```bash
ls -lh prints
```

Ajuste, se necessário:

```bash
chmod -R 777 prints
```

Rebuild da imagem:

```bash
docker compose down
docker compose build --no-cache
docker compose up -d
```

---

### Chromium/Playwright com erro

Recrie a imagem sem cache:

```bash
docker compose build --no-cache
docker compose up -d
```

A imagem usa:

```text
mcr.microsoft.com/playwright/python:v1.49.1-jammy
```

Essa imagem já contém dependências adequadas para execução do Chromium em Linux.

---

### Resultados irrelevantes aparecem

Adicionar o domínio à blacklist no arquivo:

```text
serpapi_client.py
```

Lista:

```python
BLACKLIST_DOMINIOS = [...]
```

Depois recriar o container:

```bash
docker compose up -d --build
```

---

### Site bom não aparece

Adicionar o domínio à whitelist correta:

```python
WHITELIST_EXTERIOR_URLS = [...]
```

ou:

```python
WHITELIST_NACIONAL_URLS = [...]
```

Depois recriar o container:

```bash
docker compose up -d --build
```

---

## 18. Limitações conhecidas

Este é um MVP. Limitações esperadas:

```text
1. Alguns sites bloqueiam acesso automatizado.
2. Alguns preços aparecem apenas após login.
3. Alguns fornecedores exigem cotação.
4. Alguns preços são carregados via JavaScript.
5. O DuckDuckGo pode retornar resultados incompletos ou irrelevantes.
6. Nem todo site da whitelist está bem indexado.
7. A geração de prints pode deixar a pesquisa mais lenta.
8. A extração automática pode capturar preço incorreto em páginas mal estruturadas.
```

Por isso, os resultados devem ser validados manualmente antes de qualquer uso formal.

---

## 19. Orientação para testadores

Durante os testes, registrar:

```text
PN pesquisado
Descrição/fabricante informado
Se encontrou resultado útil
Se o preço estava correto
Se o print foi gerado
Se a URL era relevante
Sites bons que não apareceram
Sites ruins que devem ser bloqueados
```

---

## 20. Status do projeto

```text
Status: MVP
Finalidade: teste com usuários
Ambiente recomendado: servidor Linux com Docker Compose
Acesso padrão: http://IP_DO_SERVIDOR:3001/
```
