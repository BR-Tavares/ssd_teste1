import re
import json
import base64
import urllib.request
import urllib.error
from typing import Tuple, Dict, Any, Optional

def analyze_image_with_gemma4(
    api_key: str,
    prompt: str,
    image_b64: Optional[str],
    default_score: float = 3.0
) -> Tuple[float, str]:
    """
    Chama a API oficial do Google AI Studio para o modelo GEMMA 4 26B (ou equivalente Gemini multimodal).
    Processa o prompt e a imagem enviada em Base64, retornando a pontuação extraída (1.0 a 5.0)
    e a justificativa textual do agente.
    """
    if not api_key or not api_key.strip():
        return default_score, "Chave de API do Google AI Studio ausente. Insira a API Key na aba de configurações."

    if not image_b64:
        image_b64_clean = None
        mime_type = "image/jpeg"
    else:
        if "," in image_b64:
            header, image_b64_clean = image_b64.split(",", 1)
            mime_type = header.split(";")[0].replace("data:", "")
        else:
            image_b64_clean = image_b64
            mime_type = "image/jpeg"

    response_text = ""
    
    # 1. Tentativa via google-genai SDK
    try:
        from google import genai
        from google.genai import types
        
        client = genai.Client(api_key=api_key.strip())
        contents = [prompt]
        if image_b64_clean:
            image_bytes = base64.b64decode(image_b64_clean)
            contents.append(types.Part.from_bytes(data=image_bytes, mime_type=mime_type))
            
        try:
            res = client.models.generate_content(model="gemma-4-26b-it", contents=contents)
            response_text = res.text
        except Exception:
            res = client.models.generate_content(model="gemini-2.5-flash", contents=contents)
            response_text = res.text

    except Exception:
        # 2. Fallback via HTTP REST usando urllib padrão do Python
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key.strip()}"
        parts = [{"text": prompt}]
        if image_b64_clean:
            parts.append({
                "inline_data": {
                    "mime_type": mime_type,
                    "data": image_b64_clean
                }
            })
        
        payload_data = json.dumps({"contents": [{"parts": parts}]}).encode('utf-8')
        req = urllib.request.Request(url, data=payload_data, headers={"Content-Type": "application/json"})
        
        try:
            with urllib.request.urlopen(req, timeout=25) as response:
                res_json = json.loads(response.read().decode('utf-8'))
                try:
                    response_text = res_json["candidates"][0]["content"]["parts"][0]["text"]
                except (KeyError, IndexError):
                    response_text = str(res_json)
        except urllib.error.HTTPError as err:
            err_body = err.read().decode('utf-8', errors='ignore')
            return default_score, f"[Aviso Gemma 4 API ({err.code})]: Chave de API inválida ou limite excedido. ({err_body[:120]})"
        except Exception as err_gen:
            return default_score, f"[Aviso Conexão API]: {str(err_gen)}"

    # Extração numérica do escore (procura valores no formato 1.0 a 5.0 ou 1 a 5)
    extracted_score = default_score
    match = re.search(r'(?:Score|Escore|Nota|Valor)?\s*[:=]?\s*([1-5](?:\.[0-9])?)', response_text, re.IGNORECASE)
    if match:
        try:
            extracted_score = float(match.group(1))
            extracted_score = max(1.0, min(5.0, extracted_score))
        except ValueError:
            extracted_score = default_score

    return extracted_score, response_text
