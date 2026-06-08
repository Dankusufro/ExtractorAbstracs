import pandas as pd
import requests
from bs4 import BeautifulSoup
from pathlib import Path
import time
import re

INPUT_TXT = "links.txt"              # archivo con un link por línea
OUTPUT_EXCEL = "abstracts_extraidos.xlsx"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0 Safari/537.36"
    )
}


def limpiar_texto(texto):
    if not texto:
        return ""
    texto = re.sub(r"\s+", " ", texto)
    texto = texto.replace("Abstract", "").strip()
    return texto


def obtener_meta(soup, nombres):
    for nombre in nombres:
        tag = soup.find("meta", attrs={"name": nombre})
        if tag and tag.get("content"):
            return limpiar_texto(tag.get("content"))

        tag = soup.find("meta", attrs={"property": nombre})
        if tag and tag.get("content"):
            return limpiar_texto(tag.get("content"))

    return ""


def extraer_abstract_springer(soup):
    # 1. Meta tags frecuentes
    abstract = obtener_meta(soup, [
        "citation_abstract",
        "dc.description",
        "description",
        "og:description"
    ])

    if abstract and len(abstract) > 80:
        return abstract, "OK - meta"

    # 2. Selectores frecuentes en Springer Nature
    selectores = [
        "#Abs1-content",
        "section#Abs1",
        "div#Abs1-content",
        "section[data-title='Abstract']",
        "div.c-article-section__content",
        "div.Abstract",
        "section.Abstract",
        "div.abstract",
        "section.abstract"
    ]

    for selector in selectores:
        elemento = soup.select_one(selector)
        if elemento:
            texto = limpiar_texto(elemento.get_text(" ", strip=True))
            if texto and len(texto) > 80:
                return texto, "OK - selector"

    # 3. Búsqueda textual de respaldo
    texto_pagina = soup.get_text(" ", strip=True)
    texto_limpio = limpiar_texto(texto_pagina)

    idx = texto_limpio.lower().find("abstract")
    if idx != -1:
        fragmento = texto_limpio[idx:idx + 2500]

        cortes = [
            "Introduction",
            "Keywords",
            "Background",
            "Methods",
            "Resumen",
            "Download PDF"
        ]

        for corte in cortes:
            pos = fragmento.find(corte)
            if pos > 100:
                fragmento = fragmento[:pos]
                break

        fragmento = limpiar_texto(fragmento)

        if len(fragmento) > 80:
            return fragmento, "OK - búsqueda textual"

    return "", "Abstract no encontrado"


def procesar_link(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)

        if r.status_code != 200:
            return {
                "Link": url,
                "DOI": "",
                "Título": "",
                "Abstract": "",
                "Estado": f"Error HTTP {r.status_code}",
                "Fuente": "Springer"
            }

        soup = BeautifulSoup(r.text, "html.parser")

        doi = obtener_meta(soup, [
            "citation_doi",
            "dc.identifier",
            "prism.doi"
        ])

        titulo = obtener_meta(soup, [
            "citation_title",
            "dc.title",
            "og:title"
        ])

        abstract, estado = extraer_abstract_springer(soup)

        return {
            "Link": url,
            "DOI": doi,
            "Título": titulo,
            "Abstract": abstract,
            "Estado": estado,
            "Fuente": "Springer"
        }

    except Exception as e:
        return {
            "Link": url,
            "DOI": "",
            "Título": "",
            "Abstract": "",
            "Estado": f"Error: {str(e)}",
            "Fuente": "Springer"
        }


def leer_links_desde_txt(ruta):
    contenido = Path(ruta).read_text(encoding="utf-8")
    links = []

    for linea in contenido.splitlines():
        linea = linea.strip()
        if linea.startswith("http"):
            links.append(linea)

    return links


def main():
    links = leer_links_desde_txt(INPUT_TXT)

    print(f"Total de links encontrados: {len(links)}")

    resultados = []

    for i, link in enumerate(links, start=1):
        print(f"[{i}/{len(links)}] Procesando: {link}")

        resultado = procesar_link(link)
        resultados.append(resultado)

        # Pausa para evitar bloqueo por exceso de solicitudes
        time.sleep(1.5)

    df = pd.DataFrame(resultados)
    df.to_excel(OUTPUT_EXCEL, index=False)

    print(f"\nArchivo generado: {OUTPUT_EXCEL}")


if __name__ == "__main__":
    main()