import os
import json
import base64
from backend.schemas import SimulationRequest, SettingsPayload, SimulationResponse
from backend.state_graph import langgraph_app

# Estado global persistido em memória para as configurações
CURRENT_SETTINGS = SettingsPayload(
    api_key="",
    prompt_ecc="Você é um zootecnista sênior. Analise a imagem do bovino no pasto de Brachiaria e determine o Escore de Condição Corporal (ECC) em uma escala de 1.0 a 5.0 (onde 1.0 é extremamente magro e 5.0 é obeso). Responda com 'Score: X.X' na primeira linha e 2 frases curtas com a justificativa técnica.",
    prompt_fecal="Você é um especialista em nutrição de ruminantes. Analise a imagem das fezes e determine o Escore Fecal de 1.0 a 5.0 (1.0 diarreica/líquida, 3.0 pastosa ideal, 5.0 dura/ressecada). Responda com 'Score: X.X' na primeira linha e 2 frases curtas com a justificativa técnica.",
    image_ecc_b64=None,
    image_fecal_b64=None
)

def run_simulation_logic(data: dict) -> dict:
    if not CURRENT_SETTINGS.api_key:
        raise ValueError("A Chave de API do Google AI Studio é OBRIGATÓRIA. Insira sua API Key na Aba de Configurações.")

    req = SimulationRequest(**data)

    initial_state = {
        "area_ha": req.area_ha,
        "num_animals_ua": req.num_animals_ua,
        "municipality": req.municipality,
        "cost_gmd": req.cost_gmd,
        "api_key": CURRENT_SETTINGS.api_key,
        "prompt_ecc": CURRENT_SETTINGS.prompt_ecc,
        "prompt_fecal": CURRENT_SETTINGS.prompt_fecal,
        "image_ecc_b64": CURRENT_SETTINGS.image_ecc_b64,
        "image_fecal_b64": CURRENT_SETTINGS.image_fecal_b64,
        "active_nodes": []
    }

    final_state = langgraph_app.invoke(initial_state)

    resp = SimulationResponse(
        climate=final_state["climate_info"],
        pasture_yield_kg_ha=final_state["pasture_yield_kg_ha"],
        pasture_total_ms_kg=round(final_state["pasture_yield_kg_ha"] * req.area_ha, 1),
        stocking_rate_ua_ha=final_state["stocking_rate_ua_ha"],
        carrying_capacity_ua_ha=final_state["carrying_capacity_ua_ha"],
        maintenance_dmi_kg_ha_day=final_state["maintenance_dmi_kg_ha_day"],
        cost_dmi_kg_ha_day=final_state["cost_dmi_kg_ha_day"],
        real_gmd_kg_day=final_state["real_gmd_kg_day"],
        cost_gmd_kg_day=req.cost_gmd,
        gmd_status_color=final_state["gmd_status_color"],
        daily_gmd_15days=final_state.get("daily_gmd_15days", []),
        daily_dates_15days=final_state.get("daily_dates_15days", []),
        ecc_score=final_state["ecc_score"],
        ecc_analysis=final_state["ecc_analysis"],
        fecal_score=final_state["fecal_score"],
        fecal_analysis=final_state["fecal_analysis"],
        decision_action=final_state["decision_action"],
        recommended_reduction_ua=final_state["recommended_reduction_ua"],
        trend_arrow=final_state["trend_arrow"],
        sparkline_ecc=final_state["sparkline_ecc"],
        sparkline_fecal=final_state["sparkline_fecal"],
        langgraph_active_nodes=final_state["active_nodes"],
        recommendation_summary=final_state["recommendation_summary"]
    )

    return resp.model_dump()

# Tenta usar FastAPI se disponível; caso contrário, executa servidor HTTP da biblioteca padrão
try:
    from fastapi import FastAPI, HTTPException
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse, HTMLResponse
    import uvicorn

    app = FastAPI(title="SSD Manejo de Pastagens com LangGraph e Gemma 4")

    frontend_dir = os.path.join(os.path.dirname(__file__), "frontend")
    if os.path.exists(frontend_dir):
        app.mount("/static", StaticFiles(directory=frontend_dir), name="static")

    @app.get("/", response_class=HTMLResponse)
    async def get_index():
        index_path = os.path.join(frontend_dir, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)
        return "<h1>SSD Pastagens rodando.</h1>"

    @app.get("/api/settings", response_model=SettingsPayload)
    async def get_settings():
        return CURRENT_SETTINGS

    @app.post("/api/settings", response_model=SettingsPayload)
    async def update_settings(payload: SettingsPayload):
        global CURRENT_SETTINGS
        CURRENT_SETTINGS.api_key = payload.api_key.strip()
        CURRENT_SETTINGS.prompt_ecc = payload.prompt_ecc
        CURRENT_SETTINGS.prompt_fecal = payload.prompt_fecal
        if payload.image_ecc_b64:
            CURRENT_SETTINGS.image_ecc_b64 = payload.image_ecc_b64
        if payload.image_fecal_b64:
            CURRENT_SETTINGS.image_fecal_b64 = payload.image_fecal_b64
        return CURRENT_SETTINGS

    @app.post("/api/run-simulation")
    async def run_simulation(req: SimulationRequest):
        try:
            return run_simulation_logic(req.model_dump())
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    def start_server():
        uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)

except ImportError:
    # Servidor Fallback utilizando a biblioteca padrão http.server do Python
    import http.server
    import socketserver

    PORT = 8000
    frontend_dir = os.path.join(os.path.dirname(__file__), "frontend")

    class PastureSSDHandler(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, path):
            if path == "/" or path == "/index.html":
                return os.path.join(frontend_dir, "index.html")
            if path.startswith("/static/"):
                rel_path = path.replace("/static/", "", 1)
                return os.path.join(frontend_dir, rel_path)
            return super().translate_path(path)

        def do_GET(self):
            if self.path == "/api/settings":
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(CURRENT_SETTINGS.model_dump()).encode('utf-8'))
            else:
                super().do_GET()

        def do_POST(self):
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length).decode('utf-8')
            
            try:
                body = json.loads(post_data) if post_data else {}
            except json.JSONDecodeError:
                body = {}

            if self.path == "/api/settings":
                global CURRENT_SETTINGS
                CURRENT_SETTINGS.api_key = body.get("api_key", "").strip()
                CURRENT_SETTINGS.prompt_ecc = body.get("prompt_ecc", CURRENT_SETTINGS.prompt_ecc)
                CURRENT_SETTINGS.prompt_fecal = body.get("prompt_fecal", CURRENT_SETTINGS.prompt_fecal)
                if body.get("image_ecc_b64"):
                    CURRENT_SETTINGS.image_ecc_b64 = body.get("image_ecc_b64")
                if body.get("image_fecal_b64"):
                    CURRENT_SETTINGS.image_fecal_b64 = body.get("image_fecal_b64")

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(CURRENT_SETTINGS.model_dump()).encode('utf-8'))

            elif self.path == "/api/run-simulation":
                try:
                    res_dict = run_simulation_logic(body)
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps(res_dict).encode('utf-8'))
                except ValueError as ve:
                    self.send_response(400)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"detail": str(ve)}).encode('utf-8'))
                except Exception as e:
                    self.send_response(500)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"detail": str(e)}).encode('utf-8'))
            else:
                self.send_response(404)
                self.end_headers()

    def start_server():
        print(f"Iniciando Servidor SSD em http://localhost:{PORT}")
        with socketserver.TCPServer(("127.0.0.1", PORT), PastureSSDHandler) as httpd:
            httpd.serve_forever()

if __name__ == "__main__":
    start_server()
