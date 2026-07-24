import os
import sys
import json
from backend.state_graph import langgraph_app
from backend.schemas import SimulationRequest

def run_github_action_simulation():
    # Obtém variáveis dos inputs do GitHub Actions ou variáveis de ambiente
    area_ha = float(os.getenv("INPUT_AREA_HA", "50.0"))
    num_animals_ua = float(os.getenv("INPUT_NUM_ANIMALS_UA", "85.0"))
    municipality = os.getenv("INPUT_MUNICIPALITY", "Pirassununga, SP")
    cost_gmd = float(os.getenv("INPUT_COST_GMD", "0.30"))
    api_key = os.getenv("GEMINI_API_KEY", os.getenv("INPUT_API_KEY", ""))

    print(f"=== INICIANDO SIMULAÇÃO SSD NO GITHUB ACTIONS ===")
    print(f"Área: {area_ha} ha | Animais: {num_animals_ua} UAs | Município: {municipality} | Custo GMD: {cost_gmd} kg/dia")

    initial_state = {
        "area_ha": area_ha,
        "num_animals_ua": num_animals_ua,
        "municipality": municipality,
        "cost_gmd": cost_gmd,
        "api_key": api_key,
        "prompt_ecc": "Analise a imagem do bovino e determine o ECC de 1.0 a 5.0.",
        "prompt_fecal": "Analise a imagem das fezes e determine o Score Fecal de 1.0 a 5.0.",
        "image_ecc_b64": None,
        "image_fecal_b64": None,
        "active_nodes": []
    }

    final_state = langgraph_app.invoke(initial_state)

    climate = final_state["climate_info"]
    real_gmd = final_state["real_gmd_kg_day"]
    arrobas = final_state["arrobas_balance_month"]
    action = final_state["decision_action"]
    reduction = final_state["recommended_reduction_ua"]
    summary = final_state["recommendation_summary"]

    report_md = f"""
# 🌾 Relatório do SSD Manejo de Pastagens (GitHub Actions Execution)

## 📊 Parâmetros de Entrada
- **Área da Pastagem:** {area_ha} ha
- **Carga Animal:** {num_animals_ua} UAs (450 kg)
- **Taxa de Lotação:** {final_state['stocking_rate_ua_ha']:.2f} UA/ha
- **Município (Geocodificação):** {climate['municipality']}
- **Custo da Atividade em GMD:** {cost_gmd:.2f} kg/dia por UA

## ☀️ Resgate Agrometeorológico & Modelo Embrapa/ESALQ
- **Graus-Dia Efetivos Acumulados (GDD, Tb=15°C):** {climate['accumulated_gdd']:.1f}
- **Umidade do Solo Média:** {climate['avg_soil_moisture']:.3f} m³/m³
- **Produção Estimada de Capim:** {final_state['pasture_yield_kg_ha']:.1f} kg MS/ha

## ⚖️ Ponto de Mantença & Balanço Zootécnico
- **Consumo de Mantença (GMD = 0):** {final_state['maintenance_dmi_kg_ha_day']:.1f} kg MS/ha/dia
- **Consumo para Cobrir Custo:** {final_state['cost_dmi_kg_ha_day']:.1f} kg MS/ha/dia
- **GMD Real Estimado:** **{real_gmd:.2f} kg/dia** ({'Lucro (> Custo)' if real_gmd > cost_gmd else 'Cobertura Mantença' if real_gmd >= 0 else 'Deficit (< Mantença)'})
- **Balanço Mensal de Arrobas (@):** **{'+' if arrobas >= 0 else ''}{arrobas:.2f} @/mês** ({final_state['arrobas_ha_month']:.2f} @/ha/mês)

## 🎯 Decisão do LangGraph & Recomendação
- **Ação Corretiva:** **{action}** ({'Seta Down Red' if action == 'REDUZIR_LOTACAO' else 'Seta Right Green'})
- **Redução Recomendada:** {reduction:.1f} UA(s)
- **Diagnóstico Técnico:** {summary}

---
*Relatório gerado automaticamente via GitHub Actions com LangGraph & Open-Meteo.*
"""

    print(report_md)

    # Escreve o relatório no GITHUB_STEP_SUMMARY se executado dentro do GitHub Actions
    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write(report_md)

if __name__ == "__main__":
    run_github_action_simulation()
