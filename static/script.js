const form = document.getElementById("chat-form");
const input = document.getElementById("user-input");
const chatBox = document.getElementById("chat-box");

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const userMessage = input.value.trim();
    if (!userMessage) return;

    chatBox.innerHTML += `<div><strong>Tú:</strong> ${escapeHtml(userMessage)}</div>`;
    chatBox.innerHTML += `<div id="loading"><em>Pharma AI está escribiendo...</em></div>`;
    chatBox.scrollTop = chatBox.scrollHeight;
    input.value = "";

    try {
        const response = await fetch("/chat", {
            method: "POST",
            body: new URLSearchParams({ mensaje: userMessage }),
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
        });

        const data = await response.json();
        document.getElementById("loading").remove();
        chatBox.innerHTML += `<div><strong>Pharma AI:</strong> ${escapeHtml(data.respuesta)}</div>`;
    } catch (err) {
        document.getElementById("loading")?.remove();
        chatBox.innerHTML += `<div style="color:red;"><strong>Pharma AI:</strong> Error al procesar tu mensaje.</div>`;
    }

    chatBox.scrollTop = chatBox.scrollHeight;
});
 

async function enviarMensaje() {
    const input = document.getElementById("mensajeInput");
    const mensaje = input.value.trim();
    if (!mensaje) return;

    mostrarMensaje("Tú", mensaje);
    input.value = "";

    try {
      // CORREGIDO: endpoint correcto
      const res = await fetch("http://localhost:8000/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mensaje: mensaje })
      });

      if (!res.ok) throw new Error("Error en la respuesta del servidor");

      const data = await res.json();

      if (data.url_descarga && data.mensaje) {
        mostrarMensaje("Pharma AI", data.mensaje);

        // Descarga automática
        const enlace = document.createElement("a");
        enlace.href = data.url_descarga;
        enlace.download = ""; // El nombre lo pone el servidor
        document.body.appendChild(enlace);
        enlace.click();
        document.body.removeChild(enlace);
      } else if (data.respuesta) {
        mostrarMensaje("Pharma AI", data.respuesta);
      } else {
        mostrarMensaje("Pharma AI", "Sin respuesta del servidor.");
      }
    } catch (error) {
      console.error("Error:", error);
      mostrarMensaje("Pharma AI", "Error al procesar tu mensaje.");
    }
  }

  function mostrarMensaje(remitente, texto) {
    const chatbox = document.getElementById("chatbox");
    const div = document.createElement("div");
    div.className = "mensaje " + (remitente === "Tú" ? "usuario" : "bot");
    div.textContent = `${remitente}: ${texto || "sin respuesta"}`;
    chatbox.appendChild(div);
    chatbox.scrollTop = chatbox.scrollHeight;
  }
