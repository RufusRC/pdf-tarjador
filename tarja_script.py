#!/usr/bin/env python
# coding: utf-8

# In[ ]:


import fitz
import re
import os
import csv
from concurrent.futures import ThreadPoolExecutor, as_completed

MAX_WORKERS = 4

# =========================================================
# REGEX (SEU BLOCO ORIGINAL SEM ALTERAÇÃO)
# =========================================================

regex = {
    "valor": re.compile(r'R\$\s?\d{1,3}(?:\.\d{3})*,\d{2}'),
    "valor_tabela": re.compile(r'\b\d{1,3}(?:\.\d{3})*,\d{2}\b|\b\d+,\d{2}\b'),
    "valor_extenso": re.compile(r'\([^)]+reais[^)]*\)', re.IGNORECASE),

    "cnpj": re.compile(r'\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}'),
    "cpf": re.compile(r'\d{3}\.\d{3}\.\d{3}-\d{2}'),

    "telefone": re.compile(r'\(\d{2}\)\s?\d{4,5}-\d{4}'),
    "email": re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'),

    "placa": re.compile(r'\b[A-Z]{3}\d{4}\b|\b[A-Z]{3}\d[A-Z0-9]\d{2}\b'),
    "chassi": re.compile(r'\b[A-HJ-NPR-Z0-9]{17}\b'),

    "contrato": re.compile(r'\b\d{8,}\b'),
    "codigo": re.compile(r'\b[A-Z]{3}\d{6,}\b'),
    "protocolo": re.compile(r'\b\d+/\d{4}_[A-Z]+\b'),

    "coord": re.compile(r'-?\d{1,3}\.\d{4,}'),

    "regex_nome_maiusculo": re.compile(
        r'\b[A-ZÁÉÍÓÚÃÕÇ]{3,}\s[A-ZÁÉÍÓÚÃÕÇ]{3,}(?:\s[A-ZÁÉÍÓÚÃÕÇ]{3,}){0,2}\b'
    ),

    "regex_campos_identificacao": re.compile(
        r'(NOME|CARGO|FORMAÇÃO|ART|EMPRESA)\s*:\s*.+',
        re.IGNORECASE
    ),

    "valor_sem_centavos": re.compile(
        r'R\$\s?\d{1,6}\b'
    ),

    "cep": re.compile(
        r'\b\d{5}-\d{3}\b'
    ),

    "previdencia_social": re.compile(
        r'Previd[eê]ncia\s+Social\s+n[º°^s]?\s*\d+[^\n]{0,40}',
        re.IGNORECASE
    ),

    "carteira_trabalho": re.compile(
        r'Carteira\s+de\s+Trabalho\s+e\s+Previd[eê]ncia\s+Social\s+n[º°^]?\s*\d+[^\n]{0,40}',
        re.IGNORECASE
    ),

    "email_quebrado": re.compile(
        r'[A-Z0-9._%+-]+@[A-Z0-9.-]{4,}',
        re.IGNORECASE
    ),

    "logradouro": re.compile(
        r'^(Rua|R\.|Av|Av\.|Avenida|Rodovia|Estrada|Alameda|Praça)$',
        re.IGNORECASE
    ),

    "empresa": re.compile(r'[A-ZÁÉÍÓÚÃÕÇ\s]{5,}(S/A|LTDA)'),

    "telefone_sem_parenteses": re.compile(
        r'\b\d{2}\s?\d{4,5}-\d{4}\b'
    ),

    "telefone_duplo": re.compile(
        r'\b\d{2}\s?\d{4,5}-\d{4}\s*-\s*\d{2}\s?\d{4,5}-\d{4}\b'
    ),

    "cep_ponto": re.compile(
        r'\b\d{2}\.\d{3}-\d{3}\b'
    ),

    "cep_texto": re.compile(
        r'CEP[:\s]*\d{2}\.\d{3}-\d{3}',
        re.IGNORECASE
    ),

    "endereco_completo": re.compile(
        r'(Rua|R\.|Avenida|Av\.|Av|Rodovia|Estrada|Est\.?|Alameda|Praça)\s+[A-Za-zÁÉÍÓÚÃÕÇà-ú0-9\s\-]+,\s*n?[º°]?\s*\d+',
        re.IGNORECASE
    ),

    "endereco_numero": re.compile(
        r'(Rua|R\.|Avenida|Av\.|Av|Rodovia|Estrada|Est\.?|Alameda|Praça)\s+[A-Za-zÁÉÍÓÚÃÕÇà-ú0-9\s\-]+\s+n?[º°]?\s*\d+',
        re.IGNORECASE
    ),

    "endereco_complemento": re.compile(
        r'(Rua|Avenida|Av\.|Rodovia|Estrada|Est\.?)\s+[A-Za-zÁÉÍÓÚÃÕÇà-ú0-9\s\-]+,\s*\d+[^\n]{0,80}',
        re.IGNORECASE
    )
}

# =========================================================
# MAPEAMENTO REGEX → CATEGORIA DO SITE
# =========================================================

categoria_regex = {

    "valor":"valor",
    "valor_tabela":"valor",
    "valor_extenso":"valor",
    "valor_sem_centavos":"valor",

    "cpf":"cpf",
    "cnpj":"cnpj",

    "telefone":"telefone",
    "telefone_sem_parenteses":"telefone",
    "telefone_duplo":"telefone",

    "email":"email",
    "email_quebrado":"email",

    "placa":"placa",
    "chassi":"placa",

    "coord":"coord",

    "empresa":"empresa",

    "cep":"endereco",
    "cep_ponto":"endereco",
    "cep_texto":"endereco",
    "logradouro":"endereco",
    "endereco_completo":"endereco",
    "endereco_numero":"endereco",
    "endereco_complemento":"endereco",

    "regex_nome_maiusculo":"nome",
    "regex_campos_identificacao":"nome",

    "contrato":"codigo",
    "codigo":"codigo",
    "protocolo":"codigo",

    "previdencia_social":"documento",
    "carteira_trabalho":"documento"
}

# =========================================================
# PROCESSAR PDF
# =========================================================

def processar_pdf(caminho_pdf, pasta_saida, opcoes):

    resultado = {"arquivo": caminho_pdf, "tarjas_total": 0, "erro": ""}

    try:

        doc = fitz.open(caminho_pdf)
        total_tarjas = 0

        for page in doc:

            redactions = []

            try:
                text = page.get_text()
            except:
                continue

            # =============================
            # TARJAR TEXTO
            # =============================

            for tipo, r in regex.items():

                categoria = categoria_regex.get(tipo)

                if categoria and not opcoes.get(categoria, False):
                    continue

                try:
                    matches = set(m.group(0) for m in r.finditer(text))
                except:
                    continue

                for m in matches:

                    try:
                        redactions.extend(page.search_for(m))
                    except:
                        pass

            # =============================
            # TARJAR IMAGENS
            # =============================

            if opcoes.get("imagem"):

                try:

                    imagens = page.get_images(full=True)

                    for img in imagens:

                        xref = img[0]

                        rects = page.get_image_rects(xref)

                        for r in rects:
                            redactions.append(r)

                except:
                    pass

            redactions_unicos = list({
                (r.x0, r.y0, r.x1, r.y1): r for r in redactions
            }.values())

            for rect in redactions_unicos:

                try:
                    page.add_redact_annot(rect, fill=(0,0,0))
                except:
                    pass

            try:
                page.apply_redactions()
            except:
                pass

            total_tarjas += len(redactions_unicos)

        os.makedirs(pasta_saida, exist_ok=True)

        saida = os.path.join(pasta_saida, os.path.basename(caminho_pdf))

        doc.save(saida, garbage=4, deflate=True, clean=True)

        doc.close()

        resultado["tarjas_total"] = total_tarjas

    except Exception as e:

        resultado["erro"] = str(e)
        print("ERRO:", caminho_pdf, e)

    return resultado


# =========================================================
# PROCESSAR PASTA
# =========================================================

def processar_pasta(pasta_entrada, pasta_saida, opcoes):

    pdfs = []

    for raiz, dirs, arquivos in os.walk(pasta_entrada):

        for a in arquivos:

            if a.lower().endswith(".pdf"):

                pdfs.append(os.path.join(raiz, a))

    resultados = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:

        futures = [
            executor.submit(processar_pdf, p, pasta_saida, opcoes)
            for p in pdfs
        ]

        for f in as_completed(futures):

            r = f.result()
            resultados.append(r)

    relatorio = os.path.join(pasta_saida, "relatorio_tarjamento.csv")

    if resultados:

        with open(relatorio, "w", newline="", encoding="utf-8") as f:

            writer = csv.DictWriter(f, fieldnames=resultados[0].keys())

            writer.writeheader()

            for r in resultados:
                writer.writerow(r)

    return resultados