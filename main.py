from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from openai import OpenAI
from fpdf import FPDF
import os
import requests
from dotenv import load_dotenv
import datetime

# Cargar variables de entorno
load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")

client = OpenAI(api_key=api_key)
app = FastAPI()

# CORS y archivos estáticos
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Modelo de entrada
class ChatRequest(BaseModel):
    mensaje: str

@app.get("/", response_class=HTMLResponse)
async def root():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.post("/chat")
async def chat(req: ChatRequest):
    mensaje_usuario = req.mensaje.lower()

    # Consulta a la API de NestJS
    try:
        response = requests.get("http://localhost:3000/api/medicamentos/all")
        response.raise_for_status()
        medicamentos = response.json()
    except:
        return {"respuesta": "❌ No se pudo acceder a la API de medicamentos."}

    # Reporte PDF
    if "reporte" in mensaje_usuario or "pdf" in mensaje_usuario:
        try:
            pdf = FPDF()
            pdf.add_page()
            pdf.set_font("Arial", size=12)
            pdf.cell(200, 10, txt="Reporte de Medicamentos", ln=True, align='C')
            pdf.ln(10)

            for med in medicamentos:
                pdf.cell(200, 10, txt=f"{med['nombre']} - {med.get('descripcion', 'Sin descripción')}", ln=True)

            fecha = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            nombre_pdf = f"static/reportes/reporte_{fecha}.pdf"
            os.makedirs("static/reportes", exist_ok=True)
            pdf.output(nombre_pdf)
            return {"respuesta": f"✅ Reporte generado correctamente. [Descargar PDF]({nombre_pdf})"}
        except Exception as e:
            return {"respuesta": f"❌ Error al generar el reporte: {str(e)}"}

    # Consulta general
    resumen = "\n".join([
        f"- {m.get('nombre', 'Sin nombre')}: {m.get('descripcion', 'Sin descripción')}"
        for m in medicamentos
    ])

    prompt = f"""
Eres un asistente farmacéutico. Aquí tienes un listado de medicamentos registrados:

{resumen}

El usuario pregunta: "{mensaje_usuario}"
Asistente:
"""

    try:
        openai_response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "Eres un experto de farmacia y farmacología. Responde con claridad y precisión."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=500,
            temperature=0.7
        )
        texto = openai_response.choices[0].message.content
        return {"respuesta": texto}
    except Exception as e:
        return {"respuesta": f"❌ Ocurrió un error con la IA: {str(e)}"}
