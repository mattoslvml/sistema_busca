import os
from html import escape

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from serpapi_client import buscar_item_por_pn_fabricante


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRINTS_DIR = os.path.join(BASE_DIR, "prints")

os.makedirs(PRINTS_DIR, exist_ok=True)


app = FastAPI(
    title="Consulta de Preços por PN",
    version="1.0.0",
)

app.mount("/prints", StaticFiles(directory=PRINTS_DIR), name="prints")


def render_layout(conteudo: str):
    return f"""
    <!DOCTYPE html>
    <html lang="pt-br">
    <head>
        <meta charset="UTF-8">
        <title>Consulta de Preços por PN</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                background: #f4f6f8;
                margin: 0;
                padding: 40px;
            }}

            .container {{
                max-width: 1400px;
                margin: auto;
                background: white;
                padding: 30px;
                border-radius: 10px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.12);
            }}

            h1 {{
                margin-top: 0;
                color: #222;
            }}

            form {{
                display: flex;
                gap: 12px;
                margin-bottom: 25px;
                flex-wrap: wrap;
            }}

            input {{
                padding: 12px;
                font-size: 15px;
                border: 1px solid #ccc;
                border-radius: 6px;
                flex: 1;
                min-width: 240px;
            }}

            button {{
                padding: 12px 20px;
                background: #0057b8;
                color: white;
                border: none;
                border-radius: 6px;
                font-size: 15px;
                cursor: pointer;
            }}

            button:hover {{
                background: #003f86;
            }}

            table {{
                width: 100%;
                border-collapse: collapse;
                margin-top: 20px;
                font-size: 13px;
            }}

            th, td {{
                padding: 10px;
                border-bottom: 1px solid #ddd;
                text-align: left;
                vertical-align: top;
            }}

            th {{
                background: #f0f2f5;
            }}

            a {{
                color: #0057b8;
                text-decoration: none;
                font-weight: bold;
            }}

            .consulta {{
                background: #f8f9fb;
                padding: 12px;
                border-radius: 6px;
                margin-bottom: 20px;
                line-height: 1.6;
            }}

            .hint {{
                color: #666;
                font-size: 14px;
            }}

            .erro {{
                background: #ffecec;
                border: 1px solid #ffb3b3;
                padding: 15px;
                border-radius: 6px;
                color: #7a0000;
                white-space: pre-wrap;
            }}

            .preco-ok {{
                color: #0a7a2f;
                font-weight: bold;
            }}

            .preco-vazio {{
                color: #999;
            }}

            .url-cell {{
                max-width: 160px;
                word-break: break-word;
            }}

            .descricao-cell {{
                max-width: 320px;
            }}

            .print-ok {{
                color: #0057b8;
                font-weight: bold;
            }}

            .print-erro {{
                color: #999;
                font-size: 12px;
            }}

            .voltar {{
                display: inline-block;
                margin-top: 20px;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            {conteudo}
        </div>
    </body>
    </html>
    """


def render_form(pn: str = "", fabricante: str = "", texto_botao: str = "Pesquisar"):
    pn_esc = escape(pn or "")
    fabricante_esc = escape(fabricante or "")

    return f"""
    <form action="/buscar" method="get">
        <input
            type="text"
            name="pn"
            value="{pn_esc}"
            placeholder="Digite o PN. Ex: AN310C3"
            required
        >

        <input
            type="text"
            name="fabricante"
            value="{fabricante_esc}"
            placeholder="Fabricante ou Nomenclatura. Ex: NUT PLAIN CASTELLATED HEXAGON"
        >

        <button type="submit">{texto_botao}</button>
    </form>
    """


@app.get("/", response_class=HTMLResponse)
def tela_inicial():
    conteudo = f"""
        <h1>Consulta de Preços por PN</h1>

        {render_form()}

        <p class="hint">
            Informe o PN e, se tiver, o fabricante ou descrição. O sistema busca no DuckDuckGo,
            entra nas URLs encontradas, tenta extrair preço da página e gera um print para download dos 15 melhores resultados.
        </p>
    """

    return render_layout(conteudo)


@app.get("/buscar", response_class=HTMLResponse)
def buscar(
    pn: str = Query(..., description="Part Number do item"),
    fabricante: str = Query("", description="Fabricante ou descrição do item"),
):
    pn_limpo = pn.strip()
    fabricante_limpo = fabricante.strip()

    try:
        resultados = buscar_item_por_pn_fabricante(
            pn=pn_limpo,
            fabricante=fabricante_limpo,
        )
    except Exception as erro:
        conteudo = f"""
            <h1>Erro ao consultar item</h1>

            {render_form(pn_limpo, fabricante_limpo, "Pesquisar novamente")}

            <div class="consulta">
                <strong>PN:</strong> {escape(pn_limpo)}<br>
                <strong>Fabricante/descrição:</strong> {escape(fabricante_limpo or "-")}
            </div>

            <div class="erro">
                {escape(type(erro).__name__)}: {escape(str(erro))}
            </div>

            <a class="voltar" href="/">Nova consulta</a>
        """

        return render_layout(conteudo)

    linhas_tabela = ""

    if resultados:
        for item in resultados:
            titulo = escape(item.get("titulo") or "-")
            loja = escape(item.get("loja") or "-")
            preco = escape(item.get("preco") or "Preço não identificado")
            descricao = escape(item.get("descricao") or "-")
            metodo_preco = escape(item.get("metodo_preco") or "-")
            url = item.get("url") or "#"
            url_esc = escape(url)

            print_url = item.get("print_url")
            print_status = escape(item.get("print_status") or "-")
            print_data_hora = escape(item.get("print_data_hora") or "-")

            classe_preco = (
                "preco-ok"
                if item.get("preco_numero") is not None
                else "preco-vazio"
            )

            if print_url:
                print_html = f"""
                    <a class="print-ok" href="{escape(print_url)}" download>
                        Download print
                    </a>
                    <br>
                    <span class="print-erro">{print_data_hora}</span>
                """
            else:
                print_html = f"""
                    <span class="print-erro">{print_status}</span>
                """

            linhas_tabela += f"""
            <tr>
                <td>{titulo}</td>
                <td>{loja}</td>
                <td class="{classe_preco}">{preco}</td>
                <td>{metodo_preco}</td>
                <td class="descricao-cell">{descricao}</td>
                <td class="url-cell">
                    <a href="{url_esc}" target="_blank">Abrir URL</a>
                </td>
                <td>{print_html}</td>
            </tr>
            """
    else:
        linhas_tabela = """
        <tr>
            <td colspan="7">Nenhum resultado encontrado.</td>
        </tr>
        """

    conteudo = f"""
        <h1>Resultados da Consulta</h1>

        {render_form(pn_limpo, fabricante_limpo, "Pesquisar novamente")}

        <div class="consulta">
            <strong>PN:</strong> {escape(pn_limpo)}<br>
            <strong>Fabricante/descrição:</strong> {escape(fabricante_limpo or "-")}<br>
            <strong>Resultados exibidos:</strong> {len(resultados)} máximo de 15, priorizando menor preço
        </div>

        <table>
            <thead>
                <tr>
                    <th>Título</th>
                    <th>Fonte</th>
                    <th>Preço detectado</th>
                    <th>Método</th>
                    <th>Descrição</th>
                    <th>URL</th>
                    <th>Print da página</th>
                </tr>
            </thead>
            <tbody>
                {linhas_tabela}
            </tbody>
        </table>

        <a class="voltar" href="/">Nova consulta</a>
    """

    return render_layout(conteudo)