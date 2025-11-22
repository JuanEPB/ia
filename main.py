from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import os
import requests
from dotenv import load_dotenv
import datetime
import json
import uuid
from utils import generar_reporte  # módulo PDF
from services.openai_service import generar_descripcion_ia

# =======================
# CONFIGURACIÓN
# =======================
load_dotenv()

app = FastAPI(title="PharmaControl API", version="3.1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Archivos estáticos (Frontend, reportes e historiales)
app.mount("/static", StaticFiles(directory="static"), name="static")

# =======================
# MODELOS
# =======================
class ChatRequest(BaseModel):
    mensaje: str
    session_id: str

# =======================
# HISTORIAL POR SESIÓN
# =======================
sesiones = {}  # {session_id: [mensajes]}


def guardar_historial_json(session_id, historial):
    """Guarda un historial por sesión dentro de /static/historial/"""
    os.makedirs("static/historial", exist_ok=True)
    fname = f"historial_{session_id}.json"
    path = os.path.join("static/historial", fname)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(historial, f, ensure_ascii=False, indent=2)
    return path


# =======================
# FRONTEND
# =======================
@app.get("/", response_class=HTMLResponse)
async def root():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return f.read()


# =======================
# HISTORIALES
# =======================
@app.get("/historial/archivos")
async def listar_historial():
    carpeta = "static/historial"
    if not os.path.exists(carpeta):
        return []
    archivos = []
    for f in os.listdir(carpeta):
        if f.endswith(".json"):
            archivos.append({"archivo": f"/static/historial/{f}", "nombre": f})
    return archivos


@app.delete("/historial/{nombre}")
async def borrar_historial(nombre: str):
    path = os.path.join("static/historial", nombre)
    if os.path.exists(path):
        os.remove(path)
        return {"mensaje": f"✅ Historial {nombre} eliminado correctamente."}
    return {"mensaje": "⚠️ No se encontró el historial solicitado."}


@app.post("/nuevo-chat")
async def iniciar_nuevo_chat():
    """Crea un nuevo chat con session_id único"""
    global sesiones
    session_id = str(uuid.uuid4())[:8]  # ID corto único
    sesiones[session_id] = []

    saludo = (
        "👋 ¡Bienvenido a **PharmaControl**!<br>"
        "Puedo ayudarte con:<br>"
        "💊 *Consultar existencias de medicamentos*<br>"
        "⚠️ *Ver medicamentos sin stock*<br>"
        "📑 *Generar reportes en PDF*<br>"
        "📦 *Listar proveedores*<br>"
        "👤 *Listar usuarios registrados*<br><br>"
        "👉 Ejemplo: escribe `reporte general` o `proveedores`."
    )

    sesiones[session_id].append({
        "rol": "bot",
        "mensaje": saludo,
        "fecha": str(datetime.datetime.now())
    })

    return {"mensaje": "✅ Nuevo chat iniciado.", "session_id": session_id, "saludo": saludo}


# =======================
# CHAT PRINCIPAL
# =======================
@app.post("/chat")
async def chat(req: ChatRequest):
    global sesiones
    mensaje_usuario = req.mensaje.lower().strip()
    session_id = req.session_id

    if session_id not in sesiones:
        return {"respuesta": "⚠️ Sesión inválida. Por favor, inicia un nuevo chat."}

    # Registrar mensaje del usuario
    sesiones[session_id].append({
        "rol": "usuario",
        "mensaje": mensaje_usuario,
        "fecha": str(datetime.datetime.now())
    })

    # Intentar acceder a la API principal de medicamentos
    try:
        resp_med = requests.get("http://18.191.169.4:3000/api/medicamentos/all")
        resp_med.raise_for_status()
        medicamentos = resp_med.json()
    except Exception:
        respuesta = "❌ No se pudo conectar con la API de medicamentos."
        sesiones[session_id].append({"rol": "bot", "mensaje": respuesta, "fecha": str(datetime.datetime.now())})
        guardar_historial_json(session_id, sesiones[session_id])
        return {"respuesta": respuesta}

    # ------------------ LÓGICA UX MEJORADA ------------------
    try:
        if any(saludo in mensaje_usuario for saludo in ["hola", "buenas", "hi", "hello"]):
            respuesta = (
                "👋 ¡Hola! Soy tu asistente de **PharmaControl**.<br>"
                "Puedo ayudarte con:<br>"
                "💊 *Existencias de medicamentos*<br>"
                "⚠️ *Sin stock*<br>"
                "📑 *Reportes PDF*<br>"
                "📦 *Proveedores*<br>"
                "👤 *Usuarios*"
            )

        elif "existencia" in mensaje_usuario and "sin" not in mensaje_usuario:
            disponibles = [m for m in medicamentos if m.get("existencias", 0) > 0]
            nombre_pdf = generar_reporte(disponibles, "Medicamentos en Existencia", tipo="medicamentos")
            total = len(disponibles)
            respuesta = (
                f"💊 **Reporte de Medicamentos en Existencia generado correctamente.**<br>"
                f"📦 Se encontraron **{total} medicamentos disponibles.**<br><br>"
                f"<a href='{nombre_pdf}' target='_blank' class='pdf-btn'>📥 Descargar Reporte</a>"
            )

        elif "sin existencia" in mensaje_usuario or "agotado" in mensaje_usuario:
            sin_stock = [m for m in medicamentos if m.get("existencias", 0) == 0]
            if not sin_stock:
                respuesta = "✅ Todos los medicamentos tienen existencias suficientes 💊."
            else:
                nombre_pdf = generar_reporte(sin_stock, "Medicamentos Sin Existencia", tipo="medicamentos")
                respuesta = (
                    f"⚠️ **Reporte de Medicamentos Sin Existencia generado correctamente.**<br>"
                    f"📄 Incluye {len(sin_stock)} productos agotados.<br><br>"
                    f"<a href='{nombre_pdf}' target='_blank' class='pdf-btn'>📥 Descargar Reporte</a>"
                )

        elif "reporte" in mensaje_usuario and "usuario" not in mensaje_usuario and "proveedor" not in mensaje_usuario:
            nombre_pdf = generar_reporte(medicamentos, "Reporte General de Medicamentos", tipo="medicamentos")
            respuesta = (
                "📑 **Reporte general generado exitosamente.**<br>"
                "📦 Incluye todos los medicamentos registrados.<br><br>"
                f"<a href='{nombre_pdf}' target='_blank' class='pdf-btn'>📥 Descargar Reporte</a>"
            )

        elif "proveedor" in mensaje_usuario:
            resp_prov = requests.get("http://18.191.169.4/api/proveedores/all")
            resp_prov.raise_for_status()
            proveedores = resp_prov.json()
            if proveedores:
                nombre_pdf = generar_reporte(proveedores, "Reporte de Proveedores", tipo="proveedores")
                respuesta = (
                    f"🏭 **Reporte de Proveedores generado correctamente.**<br>"
                    f"Se encontraron **{len(proveedores)} proveedores registrados.**<br><br>"
                    f"<a href='{nombre_pdf}' target='_blank' class='pdf-btn'>📥 Descargar Reporte</a>"
                )
            else:
                respuesta = "📦 No hay proveedores registrados actualmente."

        elif "usuario" in mensaje_usuario:
            resp_user = requests.get("http://localhost:3000/api/users/all")
            resp_user.raise_for_status()
            usuarios = resp_user.json()
            if usuarios:
                nombre_pdf = generar_reporte(usuarios, "Reporte de Usuarios", tipo="usuarios")
                respuesta = (
                    f"👤 **Reporte de Usuarios generado correctamente.**<br>"
                    f"Se encontraron **{len(usuarios)} usuarios registrados.**<br><br>"
                    f"<a href='{nombre_pdf}' target='_blank' class='pdf-btn'>📥 Descargar Reporte</a>"
                )
            else:
                respuesta = "👤 No hay usuarios registrados actualmente."

        # 🧠 Buscar medicamento específico (por nombre exacto o parcial)
        else:
            nombre_busqueda = mensaje_usuario.strip().lower()
            encontrados = [
                m for m in medicamentos
                if nombre_busqueda in m.get("nombre", "").lower()
                or any(nombre_busqueda in palabra.lower() for palabra in m.get("nombre", "").split())
            ]

            if encontrados:
                med = encontrados[0]
                nombre = med.get("nombre", "Medicamento desconocido")
                categoria = (
                    med.get("categoria", {}).get("nombre", "Sin categoría")
                    if isinstance(med.get("categoria"), dict)
                    else med.get("categoria", "Sin categoría")
                )
                proveedor = (
                    med.get("proveedor", {}).get("nombre", "Proveedor no registrado")
                    if isinstance(med.get("proveedor"), dict)
                    else med.get("proveedor", "Proveedor no registrado")
                )

                # 🧩 Llamar al servicio de OpenAI
                descripcion_ia = generar_descripcion_ia(nombre, categoria, proveedor)

                respuesta = (
                    f"💊 **{nombre}**<br>"
                    f"📂 Categoría: *{categoria}*<br>"
                    f"🏭 Proveedor: *{proveedor}*<br><br>"
                    f"🧾 **Descripción generada por IA:**<br>{descripcion_ia}"
                )
            else:
                # 🧠 Si no está en la API, igual pedimos descripción a la IA
                descripcion_ia = generar_descripcion_ia(mensaje_usuario)
                respuesta = (
                    f"💊 **{mensaje_usuario.capitalize()}**<br>"
                    f"📂 No se encontró en la base local, pero aquí tienes información general:<br><br>"
                    f"🧾 **Descripción generada por IA:**<br>{descripcion_ia}"
                )

    except Exception as e:
        respuesta = f"❌ Error inesperado: {str(e)}"

    # Guardar respuesta y devolver
    sesiones[session_id].append({
        "rol": "bot",
        "mensaje": respuesta,
        "fecha": str(datetime.datetime.now())
    })

    guardar_historial_json(session_id, sesiones[session_id])
    return {"respuesta": respuesta}
