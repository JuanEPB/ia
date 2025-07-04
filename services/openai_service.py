from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import requests
import openai
import os

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Cambiar a los dominios reales en producción
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Servir archivos estáticos (tu index.html)
app.mount("/static", StaticFiles(directory="static"), name="static")

# GET raíz para servir el HTML
@app.get("/", response_class=HTMLResponse)
async def root():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return f.read()

# API KEY DE OPENAI (usa tu clave real configurada en variables de entorno)
openai.api_key = os.getenv("OPENAI_API_KEY")

class ChatRequest(BaseModel):
    mensaje: str

@app.post("/chat")
async def chat(req: ChatRequest):
    try:
        mensaje_usuario = req.mensaje

        # Obtener datos de medicamentos desde tu API de NestJS
        response = requests.get("http://localhost:3000/api/medicamentos/all")
        response.raise_for_status()
        medicamentos = response.json()

        # Generar un listado simple solo con nombre y descripción
        resumen = "\n".join(
            [f"- {m.get('nombre', 'Sin nombre')} ({m.get('descripcion', 'Sin descripción')})" for m in medicamentos]
        )

        # Prompt mejorado para que la IA responda ordenadamente y profesional
        prompt = f"""
Eres un asistente farmacéutico profesional. Aquí tienes un listado de medicamentos registrados:

{resumen}

El usuario pregunta: "{mensaje_usuario}"

Por favor, responde con una lista clara, ordenada y profesional de los medicamentos mencionados, sin repeticiones. También responde a la pregunta con claridad y formalidad.
"""

        openai_response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "Eres un experto en farmacología."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=500,
            temperature=0.7
        )

        texto = openai_response["choices"][0]["message"]["content"]
        return {"respuesta": texto}

    except Exception as e:
        return {"respuesta": f"Lo siento, hubo un error al procesar tu mensaje: {str(e)}"}
