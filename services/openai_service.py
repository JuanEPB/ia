import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    raise ValueError("❌ Falta la clave OPENAI_API_KEY en el archivo .env")

client = OpenAI(api_key=api_key)

def generar_descripcion_ia(nombre: str, categoria: str = "", proveedor: str = "") -> str:
    """Genera una descripción tipo Google sobre el medicamento."""
    contexto = ""
    if categoria or proveedor:
        contexto = f"\n📂 Categoría: {categoria}\n🏭 Proveedor: {proveedor}\n"

    prompt = f"""
Eres un asistente farmacéutico profesional que responde como Google o Wikipedia.
Explica qué es, para qué sirve y cómo se usa el siguiente medicamento:

💊 Medicamento: {nombre}
{contexto}

Responde de forma breve, natural y profesional.
"""

    try:
        respuesta = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "Eres un experto en farmacología y redacción médica."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=300
        )
        return respuesta.choices[0].message.content.strip()
    except Exception as e:
        return f"⚠️ Error al generar descripción IA: {str(e)}"
