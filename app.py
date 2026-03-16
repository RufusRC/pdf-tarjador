#!/usr/bin/env python
# coding: utf-8

# In[ ]:


from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import os
import shutil
import zipfile
import uuid

from tarja_script import processar_pasta

app = FastAPI()

@app.get("/")
def home():
    return FileResponse("static/index.html")

# Pastas
UPLOAD = "uploads"
OUTPUT = "outputs"

os.makedirs(UPLOAD, exist_ok=True)
os.makedirs(OUTPUT, exist_ok=True)

# Servir arquivos estáticos
app.mount("/static", StaticFiles(directory="static"), name="static")


# Página inicial
@app.get("/")
def home():
    return FileResponse("static/index.html")


# Processar PDFs
@app.post("/processar")
async def processar(
    files: list[UploadFile] = File(...),

    cpf: bool = Form(False),
    cnpj: bool = Form(False),
    telefone: bool = Form(False),
    email: bool = Form(False),
    valor: bool = Form(False),
    endereco: bool = Form(False),
    placa: bool = Form(False),
    empresa: bool = Form(False),
    coord: bool = Form(False),
    imagem: bool = Form(False)
):

    job_id = str(uuid.uuid4())

    pasta_upload = os.path.join(UPLOAD, job_id)
    pasta_saida = os.path.join(OUTPUT, job_id)

    os.makedirs(pasta_upload)
    os.makedirs(pasta_saida)

    # salvar arquivos enviados
    for file in files:

        caminho = os.path.join(pasta_upload, file.filename)

        with open(caminho, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

    # opções escolhidas pelo usuário
    opcoes = {
        "cpf": cpf,
        "cnpj": cnpj,
        "telefone": telefone,
        "email": email,
        "valor": valor,
        "endereco": endereco,
        "placa": placa,
        "empresa": empresa,
        "coord": coord,
        "imagem": imagem
    }

    # executar script de tarja
    processar_pasta(pasta_upload, pasta_saida, opcoes)

    # gerar ZIP
    zip_path = os.path.join(pasta_saida, "resultado.zip")

    with zipfile.ZipFile(zip_path, "w") as zipf:

        for raiz, dirs, arquivos in os.walk(pasta_saida):

            for a in arquivos:

                if a.endswith(".pdf"):

                    caminho = os.path.join(raiz, a)

                    zipf.write(caminho, a)

    return {"download": f"/download/{job_id}"}


# Download do resultado
@app.get("/download/{job_id}")
def download(job_id: str):

    zip_path = os.path.join(OUTPUT, job_id, "resultado.zip")

    return FileResponse(
        zip_path,
        filename="pdfs_tarjados.zip",
        media_type="application/zip"
    )
