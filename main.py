import os
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from backend.schemas import SimulationRequest, SettingsPayload, SimulationResponse
from backend.state_graph import langgraph_app

# Instância padrão FastAPI no nível superior exigida pelo Vercel CLI
app = FastAPI(
    title="SSD Manejo de Pastagens com LangGraph e Gemma 4",
    description="Sistema de Suporte à Decisão para Manejo de Pastagens de Brachiaria Marandu"
)

# Estado global persistido em memória para as configurações
CURRENT_SETTINGS = SettingsPayload(
    api_key="",
    prompt_ecc="Você é um zootecnista sênior. Analise a imagem do bovino no pasto de Brachiaria e determine o Escore de Condição Corporal (ECC) em uma escala de 1.0 a 5.0 (onde 1.0 é extremamente magro e 5.0 é obeso). Responda com 'Score: X.X' na primeira linha e 2 frases curtas com a justificativa técnica.",
    prompt_fecal="Você é um especialista em nutrição de ruminantes. Analise a imagem das fezes e determine o Escore Fecal de 1.0 a 5.0 (1.0 diarreica/líquida, 3.0 pastosa ideal, 5.0 dura/ressecada). Responda com 'Score: X.X' na primeira linha e 2 frases curtas com a justificativa técnica.",
    image_ecc_b64=None,
    image_fecal_b64=None
)

# Servir arquivos estáticos do frontend
frontend_dir = os.path.join(os.path.dirname(__file__), "frontend")
if os.path.exists(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")

@app.get("/", response_class=HTMLResponse)
async def get_index():
    index_path = os.path.join(frontend_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return "<h1>SSD Pastagens rodando no Vercel.</h1>"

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

@app.post("/api/run-simulation", response_model=SimulationResponse)
async def run_simulation(req: SimulationRequest):
    if not CURRENT_SETTINGS.api_key:
        raise HTTPException(
            status_code=400,
            detail="A Chave de API do Google AI Studio é OBRIGATÓRIA. Insira a API Key na Aba de Configurações."
        )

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

    try:
        final_state = langgraph_app.invoke(initial_state)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao executar o Grafo LangGraph: {str(e)}")

    return SimulationResponse(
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
        arrobas_balance_month=final_state["arrobas_balance_month"],
        arrobas_ha_month=final_state["arrobas_ha_month"],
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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
