import os
import re
import hashlib
from datetime import datetime
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from playwright.sync_api import sync_playwright


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRINTS_DIR = os.path.join(BASE_DIR, "prints")

os.makedirs(PRINTS_DIR, exist_ok=True)


WHITELIST_EXTERIOR_URLS = [
    "https://www.wbparts.com/",
    "https://pilotshq.com/",
    "https://www.scross.com/",
    "https://www.airpowerinc.com/",
    "https://www.aircraftspruce.com/",
    "https://ottosenprop.com/",
    "https://www.roctexo.com/",
    "https://www.partsbase.com/",
    "https://www.ilsmart.com/",
    "https://skygeek.com/",
    "https://shop.boeing.com/",
    "https://pilotjohn.com/",
    "https://digchip.com/",
]


WHITELIST_NACIONAL_URLS = [
    "https://globalparts.com.br/",
    "https://sommaaviation.com.br/",
    "https://apexshop.com.br/",
    "https://aristek.com.br/",
]


BLACKLIST_DOMINIOS = [
    # Redes sociais
    "facebook.com",
    "instagram.com",
    "linkedin.com",
    "x.com",
    "twitter.com",
    "youtube.com",
    "tiktok.com",
    "pinterest.com",
    "reddit.com",

    # Marketplaces genéricos
    "ebay.com",
    "amazon.com",
    "aliexpress.com",
    "mercadolivre.com.br",
    "shopee.com.br",

    # Wikis / conteúdo informativo
    "wikipedia.org",
    "wikidata.org",
    "wikiwand.com",
    "fandom.com",

    # Notícias, imóveis, carros, câmbio, política, irrelevantes
    "otempo.com.br",
    "transfermarkt.com",
    "moneyexchangerate.org",
    "weichert.com",
    "chapmanchevy.com",
    "decrypt.co",
    "mskagency.ru",
    "chitai-gorod.ru",
    "adilet.zan.kz",
    "zakon.uchet.kz",
    "bizup.kz",
    "matf.bg.ac.rs",

    # Agregadores ruins / baixa qualidade
    "buybestonlineproductoffers.com",

    # Arquivos/documentos nacionais que poluem resultado
    "correios.com.br",
    "imprensaoficial.com.br",
    "mga.com.br",
    "acfb.com.br",
    "oficinadecestas.com.br",
    "reposicaoonline.com.br",
]


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}


def normalizar_texto(texto: str):
    """
    Remove tudo que não for letra/número.
    Ex:
    AA55628-83 -> aa5562883
    """
    if not texto:
        return ""

    return re.sub(r"[^a-zA-Z0-9]", "", texto).lower()


def limpar_texto_busca(texto: str):
    if not texto:
        return ""

    return (
        texto.replace(",", " ")
        .replace(";", " ")
        .replace("/", " ")
        .replace("\\", " ")
        .strip()
    )


def dominio_base(url: str):
    """
    Agrupa subdomínios no mesmo site base.

    Exemplos:
    www.scross.com -> scross.com
    dev-store.scross.com -> scross.com
    shop.boeing.com -> boeing.com
    globalparts.com.br -> globalparts.com.br
    www.globalparts.com.br -> globalparts.com.br
    """
    if not url:
        return "-"

    netloc = urlparse(url).netloc.lower().strip()
    netloc = netloc.replace("www.", "")

    partes = netloc.split(".")

    # Domínios brasileiros tipo empresa.com.br, empresa.net.br, empresa.org.br
    if len(partes) >= 3 and partes[-1] == "br":
        return ".".join(partes[-3:])

    if len(partes) >= 2:
        return ".".join(partes[-2:])

    return netloc


def identificar_fonte(url: str):
    if not url:
        return "-"

    return urlparse(url).netloc.replace("www.", "")


def obter_dominios(lista_urls):
    dominios = []

    for url in lista_urls:
        dominio = dominio_base(url)

        if dominio and dominio not in dominios:
            dominios.append(dominio)

    return dominios


WHITELIST_EXTERIOR_DOMINIOS = obter_dominios(WHITELIST_EXTERIOR_URLS)
WHITELIST_NACIONAL_DOMINIOS = obter_dominios(WHITELIST_NACIONAL_URLS)


def dominio_esta_na_blacklist(url: str):
    site = dominio_base(url)

    if not site:
        return False

    return site in BLACKLIST_DOMINIOS


def url_deve_ser_ignorada(url: str):
    if not url:
        return True

    url_lower = url.lower()

    if dominio_esta_na_blacklist(url):
        return True

    extensoes_bloqueadas = [
        ".pdf",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".ppt",
        ".pptx",
        ".txt",
        ".csv",
        ".zip",
        ".rar",
    ]

    if any(url_lower.endswith(ext) for ext in extensoes_bloqueadas):
        return True

    padroes_ruins = [
        "/wp-content/uploads/",
        "/arquivo-download/",
        "/gatewaypdf",
        "facebook.com/",
        "wikipedia.org/",
        "ebay.com/",
    ]

    if any(padrao in url_lower for padrao in padroes_ruins):
        return True

    return False


def categoria_site(url: str):
    """
    Retorna:
    exterior
    nacional
    geral
    """
    site = dominio_base(url)

    if site in WHITELIST_EXTERIOR_DOMINIOS:
        return "exterior"

    if site in WHITELIST_NACIONAL_DOMINIOS:
        return "nacional"

    return "geral"


def prioridade_categoria(categoria: str):
    """
    Quanto menor, maior a prioridade.
    """
    prioridades = {
        "exterior": 0,
        "nacional": 1,
        "geral": 2,
    }

    return prioridades.get(categoria, 2)


def eh_whitelist(url: str):
    return categoria_site(url) in ["exterior", "nacional"]


def pn_aparece_no_texto(pn: str, texto: str):
    pn_norm = normalizar_texto(pn)
    texto_norm = normalizar_texto(texto)

    if not pn_norm or not texto_norm:
        return False

    return pn_norm in texto_norm


def pn_aparece_no_resultado_busca(pn: str, titulo: str, corpo: str, url: str):
    texto = f"{titulo or ''} {corpo or ''} {url or ''}"
    return pn_aparece_no_texto(pn, texto)


def converter_preco_para_numero(preco: str):
    if not preco:
        return None

    texto = preco.upper()
    texto = texto.replace("R$", "")
    texto = texto.replace("US$", "")
    texto = texto.replace("USD", "")
    texto = texto.replace("$", "")
    texto = texto.strip()

    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        texto = texto.replace(",", ".")
    else:
        texto = texto.replace(",", "")

    try:
        return float(texto)
    except ValueError:
        return None


def extrair_precos_do_texto(texto: str):
    if not texto:
        return []

    padroes = [
        r"R\$\s?\d{1,3}(?:\.\d{3})*(?:,\d{2})",
        r"R\$\s?\d+(?:,\d{2})",
        r"US\$\s?\d{1,3}(?:,\d{3})*(?:\.\d{2})",
        r"USD\s?\d{1,3}(?:,\d{3})*(?:\.\d{2})",
        r"\$\s?\d{1,3}(?:,\d{3})*(?:\.\d{2})",
    ]

    precos = []

    for padrao in padroes:
        encontrados = re.findall(padrao, texto, flags=re.IGNORECASE)

        for encontrado in encontrados:
            valor = converter_preco_para_numero(encontrado)

            if valor is not None:
                precos.append(
                    {
                        "texto": encontrado.strip(),
                        "valor": valor,
                    }
                )

    unicos = []
    vistos = set()

    for preco in precos:
        chave = preco["texto"]

        if chave not in vistos:
            vistos.add(chave)
            unicos.append(preco)

    return unicos


def extrair_preco_de_jsonld(soup: BeautifulSoup):
    scripts = soup.find_all("script", type="application/ld+json")

    for script in scripts:
        conteudo = script.get_text(" ", strip=True)

        if not conteudo:
            continue

        precos = extrair_precos_do_texto(conteudo)

        if precos:
            menor = sorted(precos, key=lambda x: x["valor"])[0]

            return {
                "preco": menor["texto"],
                "preco_numero": menor["valor"],
                "metodo": "json-ld",
            }

    return None


def extrair_preco_de_meta_tags(soup: BeautifulSoup):
    seletores = [
        {"property": "product:price:amount"},
        {"property": "og:price:amount"},
        {"property": "og:price"},
        {"name": "twitter:data1"},
        {"itemprop": "price"},
    ]

    for seletor in seletores:
        meta = soup.find("meta", attrs=seletor)

        if not meta:
            continue

        conteudo = meta.get("content")

        if not conteudo:
            continue

        valor = converter_preco_para_numero(conteudo)

        if valor is not None:
            return {
                "preco": conteudo,
                "preco_numero": valor,
                "metodo": "meta",
            }

    return None


def extrair_preco_de_classes_comuns(soup: BeautifulSoup):
    seletores_css = [
        "[class*='price']",
        "[class*='Price']",
        "[class*='preco']",
        "[class*='valor']",
        "[id*='price']",
        "[id*='Price']",
        "[id*='preco']",
        "[itemprop='price']",
    ]

    for seletor in seletores_css:
        elementos = soup.select(seletor)

        for elemento in elementos[:20]:
            texto = elemento.get_text(" ", strip=True)
            precos = extrair_precos_do_texto(texto)

            if precos:
                menor = sorted(precos, key=lambda x: x["valor"])[0]

                return {
                    "preco": menor["texto"],
                    "preco_numero": menor["valor"],
                    "metodo": "classe/html",
                }

    return None


def analisar_pagina(url: str, pn: str):
    """
    Entra na URL, verifica se o PN aparece na página e tenta extrair preço.
    Resultado sem PN na página ou no resultado da busca será rejeitado depois.
    """
    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=12,
            allow_redirects=True,
        )

        if response.status_code >= 400:
            return {
                "pagina_ok": False,
                "pn_encontrado": False,
                "preco": None,
                "preco_numero": None,
                "metodo": f"HTTP {response.status_code}",
            }

        html = response.text
        pn_encontrado = pn_aparece_no_texto(pn, html)

        soup = BeautifulSoup(html, "lxml")

        resultado = extrair_preco_de_jsonld(soup)
        if resultado:
            return {
                "pagina_ok": True,
                "pn_encontrado": pn_encontrado,
                **resultado,
            }

        resultado = extrair_preco_de_meta_tags(soup)
        if resultado:
            return {
                "pagina_ok": True,
                "pn_encontrado": pn_encontrado,
                **resultado,
            }

        resultado = extrair_preco_de_classes_comuns(soup)
        if resultado:
            return {
                "pagina_ok": True,
                "pn_encontrado": pn_encontrado,
                **resultado,
            }

        for tag in soup(["script", "style", "noscript", "svg"]):
            tag.decompose()

        texto_visivel = soup.get_text(" ", strip=True)
        pn_encontrado = pn_encontrado or pn_aparece_no_texto(pn, texto_visivel)

        precos = extrair_precos_do_texto(texto_visivel)

        if precos:
            menor = sorted(precos, key=lambda x: x["valor"])[0]

            return {
                "pagina_ok": True,
                "pn_encontrado": pn_encontrado,
                "preco": menor["texto"],
                "preco_numero": menor["valor"],
                "metodo": "texto",
            }

        return {
            "pagina_ok": True,
            "pn_encontrado": pn_encontrado,
            "preco": None,
            "preco_numero": None,
            "metodo": "não encontrado",
        }

    except requests.exceptions.Timeout:
        return {
            "pagina_ok": False,
            "pn_encontrado": False,
            "preco": None,
            "preco_numero": None,
            "metodo": "timeout",
        }

    except requests.exceptions.RequestException as erro:
        return {
            "pagina_ok": False,
            "pn_encontrado": False,
            "preco": None,
            "preco_numero": None,
            "metodo": f"erro conexão: {type(erro).__name__}",
        }

    except Exception as erro:
        return {
            "pagina_ok": False,
            "pn_encontrado": False,
            "preco": None,
            "preco_numero": None,
            "metodo": f"erro parser: {type(erro).__name__}",
        }


def calcular_score_relevancia(
    titulo: str,
    corpo: str,
    url: str,
    pn: str,
    fabricante: str,
    preco_numero,
    categoria: str,
):
    texto = f"{titulo or ''} {corpo or ''} {url or ''}".lower()
    score = 0

    fabricante_limpo = limpar_texto_busca(fabricante).lower()
    termos_fabricante = [
        termo
        for termo in fabricante_limpo.split()
        if len(termo) >= 3
    ]

    if categoria == "exterior":
        score += 200
    elif categoria == "nacional":
        score += 120

    if pn_aparece_no_texto(pn, texto):
        score += 100

    termos_batidos = 0

    for termo in termos_fabricante:
        if termo in texto:
            termos_batidos += 1

    score += termos_batidos * 8

    if preco_numero is not None:
        score += 150

    termos_compra = [
        "price",
        "preço",
        "buy",
        "comprar",
        "shop",
        "store",
        "supplier",
        "fornecedor",
        "quote",
        "cotação",
        "aircraft",
        "aviation",
        "parts",
        "stock",
        "in stock",
    ]

    for termo in termos_compra:
        if termo in texto:
            score += 2

    return score


def remover_consultas_duplicadas(consultas):
    unicas = []
    vistas = set()

    for consulta in consultas:
        consulta = consulta.strip()

        if consulta and consulta not in vistas:
            vistas.add(consulta)
            unicas.append(consulta)

    return unicas


def montar_consultas_por_dominios(pn: str, fabricante: str, dominios: list[str]):
    pn_limpo = pn.strip()
    fabricante_sem_virgula = limpar_texto_busca(fabricante)

    consultas = []

    for dominio in dominios:
        if fabricante_sem_virgula:
            consultas.append(f'site:{dominio} "{pn_limpo}" "{fabricante_sem_virgula}"')

        consultas.append(f'site:{dominio} "{pn_limpo}"')

    return remover_consultas_duplicadas(consultas)


def montar_consultas_gerais(pn: str, fabricante: str):
    pn_limpo = pn.strip()
    fabricante_sem_virgula = limpar_texto_busca(fabricante)

    consultas = []

    if fabricante_sem_virgula:
        consultas.append(f'"{pn_limpo}" "{fabricante_sem_virgula}"')
        consultas.append(f'"{pn_limpo}" {fabricante_sem_virgula}')

    consultas.append(f'"{pn_limpo}" aircraft parts')
    consultas.append(f'"{pn_limpo}" aviation parts')
    consultas.append(f'"{pn_limpo}" price')
    consultas.append(f'"{pn_limpo}" buy')
    consultas.append(f'"{pn_limpo}" supplier')
    consultas.append(f'"{pn_limpo}"')

    return remover_consultas_duplicadas(consultas)


def nome_arquivo_print(url: str, indice: int):
    agora_nome = datetime.now().strftime("%Y%m%d_%H%M%S")
    hash_url = hashlib.md5(url.encode("utf-8")).hexdigest()[:10]

    return f"produto_{indice}_{agora_nome}_{hash_url}.png"


def gerar_print_produto(browser, url: str, indice: int):
    nome_arquivo = nome_arquivo_print(url, indice)
    caminho_arquivo = os.path.join(PRINTS_DIR, nome_arquivo)

    data_hora_maquina = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    page = browser.new_page(
        viewport={
            "width": 1366,
            "height": 900,
        }
    )

    try:
        page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=30000,
        )

        page.wait_for_timeout(2500)

        page.evaluate(
            """
            (dados) => {
                const barraExistente = document.getElementById('barra-print-sistema-precos');

                if (barraExistente) {
                    barraExistente.remove();
                }

                const barra = document.createElement('div');
                barra.id = 'barra-print-sistema-precos';

                barra.innerHTML = `
                    <div><strong>URL:</strong> ${dados.url}</div>
                    <div><strong>Data/hora da máquina:</strong> ${dados.dataHora}</div>
                `;

                barra.style.position = 'fixed';
                barra.style.top = '0';
                barra.style.left = '0';
                barra.style.right = '0';
                barra.style.zIndex = '2147483647';
                barra.style.background = '#ffffff';
                barra.style.color = '#000000';
                barra.style.borderBottom = '3px solid #000000';
                barra.style.padding = '10px 14px';
                barra.style.fontFamily = 'Arial, sans-serif';
                barra.style.fontSize = '14px';
                barra.style.lineHeight = '1.4';
                barra.style.boxShadow = '0 2px 8px rgba(0,0,0,0.35)';

                document.body.style.paddingTop = '70px';
                document.body.prepend(barra);
            }
            """,
            {
                "url": url,
                "dataHora": data_hora_maquina,
            },
        )

        page.screenshot(
            path=caminho_arquivo,
            full_page=True,
        )

        return {
            "print_status": "ok",
            "print_arquivo": nome_arquivo,
            "print_url": f"/prints/{nome_arquivo}",
            "print_data_hora": data_hora_maquina,
        }

    except Exception as erro:
        return {
            "print_status": f"erro print: {type(erro).__name__}",
            "print_arquivo": None,
            "print_url": None,
            "print_data_hora": data_hora_maquina,
        }

    finally:
        page.close()


def gerar_prints_para_resultados(resultados):
    if not resultados:
        return resultados

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                ],
            )

            try:
                for indice, item in enumerate(resultados, start=1):
                    url = item.get("url")

                    if not url:
                        item["print_status"] = "sem url"
                        item["print_url"] = None
                        continue

                    print(f"Gerando print do produto {indice}: {url}")

                    dados_print = gerar_print_produto(
                        browser=browser,
                        url=url,
                        indice=indice,
                    )

                    item.update(dados_print)

            finally:
                browser.close()

    except Exception as erro:
        for item in resultados:
            item["print_status"] = f"erro playwright: {type(erro).__name__}"
            item["print_url"] = None

    return resultados


def buscar_no_duckduckgo(
    ddgs,
    consultas,
    urls_vistas,
    limite_urls,
    tipo_busca,
    parar_ao_atingir_limite=True,
):
    resultados_brutos = []

    for consulta in consultas:
        print(f"Buscando no DuckDuckGo [{tipo_busca}]: {consulta}")

        try:
            resultados = list(
                ddgs.text(
                    consulta,
                    region="wt-wt",
                    safesearch="off",
                    max_results=10,
                )
            )
        except Exception as erro_consulta:
            print(f"Erro na consulta '{consulta}': {erro_consulta}")
            continue

        print(f"Resultados retornados nesta consulta: {len(resultados)}")

        for item in resultados:
            url = item.get("href") or item.get("url")

            if not url:
                continue

            if url_deve_ser_ignorada(url):
                print(f"IGNORADO BLACKLIST: {url}")
                continue

            if url in urls_vistas:
                continue

            urls_vistas.add(url)

            item["_tipo_busca"] = tipo_busca
            item["_categoria_site"] = categoria_site(url)
            item["_eh_whitelist"] = eh_whitelist(url)

            resultados_brutos.append(item)

        # Para whitelist, não parar cedo.
        # Para busca geral, parar ao atingir limite.
        if parar_ao_atingir_limite and len(urls_vistas) >= limite_urls:
            break

    return resultados_brutos


def manter_um_resultado_por_site(resultados):
    """
    Mantém só o melhor resultado por domínio base.
    Ex:
    scross.com -> 1 resultado
    aircraftspruce.com -> 1 resultado
    skygeek.com -> 1 resultado
    """
    melhores_por_site = {}

    for item in resultados:
        site = dominio_base(item.get("url"))

        if not site:
            continue

        atual = melhores_por_site.get(site)

        if atual is None:
            melhores_por_site[site] = item
            continue

        if item.get("ranking_interno", 0) > atual.get("ranking_interno", 0):
            melhores_por_site[site] = item

    return list(melhores_por_site.values())


def buscar_item_por_pn_fabricante(
    pn: str,
    fabricante: str = "",
    pais: str = "br",
    idioma: str = "pt-br",
):
    pn = pn.strip()
    fabricante = fabricante.strip()

    if not pn:
        return []

    consultas_exterior = montar_consultas_por_dominios(
        pn,
        fabricante,
        WHITELIST_EXTERIOR_DOMINIOS,
    )

    consultas_nacional = montar_consultas_por_dominios(
        pn,
        fabricante,
        WHITELIST_NACIONAL_DOMINIOS,
    )

    consultas_gerais = montar_consultas_gerais(pn, fabricante)

    resultados_brutos = []
    urls_vistas = set()

    try:
        with DDGS() as ddgs:
            resultados_exterior = buscar_no_duckduckgo(
                ddgs=ddgs,
                consultas=consultas_exterior,
                urls_vistas=urls_vistas,
                limite_urls=9999,
                tipo_busca="exterior",
                parar_ao_atingir_limite=False,
            )

            resultados_brutos.extend(resultados_exterior)

            resultados_nacional = buscar_no_duckduckgo(
                ddgs=ddgs,
                consultas=consultas_nacional,
                urls_vistas=urls_vistas,
                limite_urls=9999,
                tipo_busca="nacional",
                parar_ao_atingir_limite=False,
            )

            resultados_brutos.extend(resultados_nacional)

            resultados_gerais = buscar_no_duckduckgo(
                ddgs=ddgs,
                consultas=consultas_gerais,
                urls_vistas=urls_vistas,
                limite_urls=55,
                tipo_busca="geral",
                parar_ao_atingir_limite=True,
            )

            resultados_brutos.extend(resultados_gerais)

    except Exception as erro:
        raise RuntimeError(f"Erro ao buscar no DuckDuckGo: {erro}") from erro

    print(f"Total de URLs únicas encontradas antes do filtro: {len(resultados_brutos)}")

    resultados_normalizados = []

    for item in resultados_brutos:
        titulo = item.get("title") or ""
        corpo = item.get("body") or ""
        url = item.get("href") or item.get("url")

        if not url:
            continue

        if url_deve_ser_ignorada(url):
            print(f"IGNORADO BLACKLIST NA ANÁLISE: {url}")
            continue

        categoria = item.get("_categoria_site") or categoria_site(url)
        tipo_busca = item.get("_tipo_busca", "geral")
        item_eh_whitelist = categoria in ["exterior", "nacional"]

        pn_no_resultado_busca = pn_aparece_no_resultado_busca(
            pn=pn,
            titulo=titulo,
            corpo=corpo,
            url=url,
        )

        print(f"Analisando URL: {url}")

        dados_pagina = analisar_pagina(url, pn)

        pn_na_pagina = dados_pagina.get("pn_encontrado", False)

        if not pn_no_resultado_busca and not pn_na_pagina:
            print(f"REJEITADO: PN não encontrado em busca nem página -> {url}")
            continue

        preco = dados_pagina.get("preco")
        preco_numero = dados_pagina.get("preco_numero")
        metodo_preco = dados_pagina.get("metodo")

        score = calcular_score_relevancia(
            titulo=titulo,
            corpo=corpo,
            url=url,
            pn=pn,
            fabricante=fabricante,
            preco_numero=preco_numero,
            categoria=categoria,
        )

        ranking_interno = score

        if pn_na_pagina:
            ranking_interno += 200

        if pn_no_resultado_busca:
            ranking_interno += 100

        if preco_numero is not None:
            ranking_interno += 300

        if categoria == "exterior":
            ranking_interno += 200
        elif categoria == "nacional":
            ranking_interno += 120

        resultados_normalizados.append(
            {
                "pn": pn,
                "fabricante": fabricante,
                "titulo": titulo or "-",
                "loja": identificar_fonte(url),
                "site_base": dominio_base(url),
                "preco": preco or "Preço não identificado",
                "preco_numero": preco_numero,
                "url": url,
                "descricao": corpo or "-",
                "metodo_preco": metodo_preco,
                "score": score,
                "ranking_interno": ranking_interno,
                "eh_whitelist": item_eh_whitelist,
                "categoria_site": categoria,
                "tipo_busca": tipo_busca,
                "pn_no_resultado_busca": pn_no_resultado_busca,
                "pn_na_pagina": pn_na_pagina,
                "print_status": "não gerado",
                "print_url": None,
                "print_data_hora": None,
            }
        )

    print(f"Total após filtro de PN exato: {len(resultados_normalizados)}")

    resultados_unicos_por_site = manter_um_resultado_por_site(resultados_normalizados)

    print(f"Total após remover sites repetidos: {len(resultados_unicos_por_site)}")

    resultados_com_preco = [
        item
        for item in resultados_unicos_por_site
        if item.get("preco_numero") is not None
    ]

    resultados_sem_preco = [
        item
        for item in resultados_unicos_por_site
        if item.get("preco_numero") is None
    ]

    resultados_com_preco = sorted(
        resultados_com_preco,
        key=lambda item: (
            prioridade_categoria(item.get("categoria_site", "geral")),
            item["preco_numero"],
            -item.get("ranking_interno", 0),
        ),
    )

    resultados_sem_preco = sorted(
        resultados_sem_preco,
        key=lambda item: (
            prioridade_categoria(item.get("categoria_site", "geral")),
            -item.get("ranking_interno", 0),
        ),
    )

    resultados_ordenados = resultados_com_preco + resultados_sem_preco
    resultados_finais = resultados_ordenados[:15]

    resultados_finais = gerar_prints_para_resultados(resultados_finais)

    return resultados_finais