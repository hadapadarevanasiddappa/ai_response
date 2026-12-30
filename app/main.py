import os
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from google import genai

# Load .env from the project root (one level above app/)
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Gemini configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
# SQL Server configuration (Windows Authentication)
DB_HOSTNAME = os.getenv("DB_HOSTNAME", ".")
DB_NAME = os.getenv("DB_NAME", "siddu1")
DB_DRIVER = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")

odbc_str = (
    f"DRIVER={{{DB_DRIVER}}};"
    f"SERVER={DB_HOSTNAME};"
    f"DATABASE={DB_NAME};"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

DATABASE_URL = f"mssql+pyodbc:///?odbc_connect={quote_plus(odbc_str)}"

app = FastAPI(title="Simple Gemini AI App")

# Initialize Gemini client if key is present
client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None


class PromptRequest(BaseModel):
    prompt: str


class PromptResponse(BaseModel):
    reply: str
    model: str


@app.get("/", response_class=HTMLResponse)
async def home():
    return """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Simple Gemini AI App</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: system-ui, -apple-system, sans-serif;
      background: #0f172a;
      color: #f8fafc;
      min-height: 100vh;
      display: flex;
      justify-content: center;
      padding: 40px 16px;
    }
    .container {
      width: 100%;
      max-width: 720px;
      display: flex;
      flex-direction: column;
      gap: 20px;
    }
    h1 { font-size: 1.75rem; font-weight: 700; }
    p.subtitle { color: #94a3b8; font-size: 0.95rem; }
    textarea {
      width: 100%;
      min-height: 120px;
      padding: 14px;
      border-radius: 10px;
      border: 1px solid #334155;
      background: #1e293b;
      color: #f8fafc;
      font-size: 1rem;
      resize: vertical;
    }
    textarea:focus { outline: none; border-color: #38bdf8; }
    button {
      align-self: flex-start;
      padding: 10px 22px;
      border: none;
      border-radius: 8px;
      background: #38bdf8;
      color: #0f172a;
      font-weight: 600;
      font-size: 0.95rem;
      cursor: pointer;
    }
    button:disabled { opacity: 0.6; cursor: not-allowed; }
    .response-box {
      padding: 18px;
      border-radius: 10px;
      border: 1px solid #334155;
      background: #1e293b;
      white-space: pre-wrap;
      line-height: 1.6;
      display: none;
    }
    .error { color: #f87171; border-color: #7f1d1d; }
  </style>
</head>
<body>
  <div class="container">
    <div>
      <h1>Simple Gemini AI Website</h1>
      <p class="subtitle">FastAPI + Gemini API</p>
    </div>

    <textarea id="prompt" placeholder="Ask Gemini anything..."></textarea>
    <button id="askBtn" onclick="askGemini()">Ask Gemini</button>

    <div id="response" class="response-box"></div>
  </div>

  <script>
    async function askGemini() {
      const promptInput = document.getElementById("prompt");
      const btn = document.getElementById("askBtn");
      const box = document.getElementById("response");
      const prompt = promptInput.value.trim();

      if (!prompt) return;

      btn.disabled = true;
      btn.textContent = "Thinking...";
      box.style.display = "block";
      box.classList.remove("error");
      box.textContent = "Generating response...";

      try {
        const res = await fetch("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ prompt })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Request failed");
        box.textContent = data.reply;
      } catch (err) {
        box.classList.add("error");
        box.textContent = "Error: " + err.message;
      } finally {
        btn.disabled = false;
        btn.textContent = "Ask Gemini";
      }
    }
  </script>
</body>
</html>
"""


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "gemini_configured": bool(GEMINI_API_KEY),
        "db_host": DB_HOSTNAME,
        "db_name": DB_NAME,
    }


@app.post("/api/ask", response_model=PromptResponse)
async def ask_ai(payload: PromptRequest):
    if not client:
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY is missing in .env file.",
        )

    prompt = payload.prompt.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Prompt cannot be empty.")

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
        )
        return PromptResponse(
            reply=response.text or "No response generated.",
            model=GEMINI_MODEL,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))