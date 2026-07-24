from typing import TypedDict, List, Dict, Any, Optional
from backend.climate_service import fetch_climate_and_compute_gdd
from backend.vision_agent import analyze_image_with_gemma4

# Tenta importar o LangGraph oficial; caso não esteja instalado no Python local, utiliza a classe fallback didática
try:
    from langgraph.graph import StateGraph, END
    USING_OFFICIAL_LANGGRAPH = True
except ImportError:
    USING_OFFICIAL_LANGGRAPH = False
    END = "__END__"

    class StateGraph:
        """
        Classe Fallback Didática que simula a execução do Grafo de Estados do LangGraph
        quando o pacote 'langgraph' não está instalado no ambiente Python.
        """
        def __init__(self, state_schema):
            self.nodes = {}
            self.edges = {}
            self.entry_point = None

        def add_node(self, name, func):
            self.nodes[name] = func

        def set_entry_point(self, name):
            self.entry_point = name

        def add_edge(self, start, end):
            self.edges[start] = end

        def compile(self):
            class CompiledGraph:
                def __init__(self, graph):
                    self.graph = graph

                def invoke(self, initial_state):
                    current_state = dict(initial_state)
                    current_node = self.graph.entry_point

                    while current_node and current_node != END:
                        node_func = self.graph.nodes.get(current_node)
                        if not node_func:
                            break
                        updates = node_func(current_state)
                        current_state.update(updates)
                        current_node = self.graph.edges.get(current_node, END)

                    return current_state

            return CompiledGraph(self)

# Histórico global em memória para gerar sparklines de tendência
HISTORY_ECC: List[float] = [3.2, 3.1, 3.0, 2.9]
HISTORY_FECAL: List[float] = [3.0, 3.2, 2.8, 2.5]

class PastureSSDState(TypedDict):
    # Entradas do Usuário
    area_ha: float
    num_animals_ua: float
    municipality: str
    cost_gmd: float
    
    # Configurações & Agentes Gemma 4
    api_key: str
    prompt_ecc: str
    prompt_fecal: str
    image_ecc_b64: Optional[str]
    image_fecal_b64: Optional[str]
    
    # Resultados Climáticos
    climate_info: Dict[str, Any]
    pasture_yield_kg_ha: float
    
    # Inferências Visuais Gemma 4
    ecc_score: float
    ecc_analysis: str
    fecal_score: float
    fecal_analysis: str
    
    # Balanço de Mantença & Arrobas
    stocking_rate_ua_ha: float
    carrying_capacity_ua_ha: float
    maintenance_dmi_kg_ha_day: float
    cost_dmi_kg_ha_day: float
    real_gmd_kg_day: float
    gmd_status_color: str
    arrobas_balance_month: float
    arrobas_ha_month: float
    
    # Decisão & Setas Direcionais
    decision_action: str
    recommended_reduction_ua: float
    trend_arrow: str
    recommendation_summary: str
    
    # Histórico para Sparklines
    sparkline_ecc: List[float]
    sparkline_fecal: List[float]
    
    # Rastreio de Nós Ativos do Grafo
    active_nodes: List[str]

# --- DEFINIÇÃO DOS NÓS DO LANGGRAPH ---

def node_climate(state: PastureSSDState) -> Dict[str, Any]:
    """Nó 1: Coleta dados agrometeorológicos (Open-Meteo) e calcula produção de capim (Modelo Embrapa)."""
    res = fetch_climate_and_compute_gdd(state["municipality"])
    active = state.get("active_nodes", []) + ["node_climate"]
    return {
        "climate_info": res,
        "pasture_yield_kg_ha": res["pasture_yield_kg_ha"],
        "active_nodes": active
    }

def node_vision_ecc(state: PastureSSDState) -> Dict[str, Any]:
    """Nó 2A: Executa o agente Gemma 4 26B para Escore de Condição Corporal (ECC)."""
    score, analysis = analyze_image_with_gemma4(
        api_key=state.get("api_key", ""),
        prompt=state.get("prompt_ecc", ""),
        image_b64=state.get("image_ecc_b64"),
        default_score=2.8
    )
    active = state.get("active_nodes", []) + ["node_vision_ecc"]
    return {
        "ecc_score": score,
        "ecc_analysis": analysis,
        "active_nodes": active
    }

def node_vision_fecal(state: PastureSSDState) -> Dict[str, Any]:
    """Nó 2B: Executa o agente Gemma 4 26B para Escore Fecal."""
    score, analysis = analyze_image_with_gemma4(
        api_key=state.get("api_key", ""),
        prompt=state.get("prompt_fecal", ""),
        image_b64=state.get("image_fecal_b64"),
        default_score=2.0
    )
    active = state.get("active_nodes", []) + ["node_vision_fecal"]
    return {
        "fecal_score": score,
        "fecal_analysis": analysis,
        "active_nodes": active
    }

def node_mantenance_and_cost(state: PastureSSDState) -> Dict[str, Any]:
    """Nó 3: Calcula Ponto de Mantença, Custo da Atividade em GMD e Balanço de Arrobas."""
    area = state["area_ha"]
    uas = state["num_animals_ua"]
    yield_kg_ha = state["pasture_yield_kg_ha"]
    cost_gmd = state.get("cost_gmd", 0.30)
    
    # 1. Taxa de Lotação Atual (UA/ha)
    stocking_rate = uas / area if area > 0 else 0.0
    
    # 2. Capacidade de Suporte Estimada (CS em UA/ha) para descanso de 30 dias com 60% eficiência
    available_forage_usable = (yield_kg_ha * 0.60) / 30.0  # kg MS/ha/dia útil
    carrying_capacity = available_forage_usable / 11.25 if available_forage_usable > 0 else 0.5
    
    # 3. Consumo de Mantença (GMD = 0 kg/dia): 9.0 kg MS/dia/UA (2% PV de 450 kg)
    mantenance_dmi_ha_day = stocking_rate * 9.0
    
    # 4. Consumo do Custo da Atividade: Mantença + (Custo_GMD * 6.0 kg MS/kg_ganho)
    cost_dmi_ha_day = stocking_rate * (9.0 + (cost_gmd * 6.0))
    
    # 5. Cálculo do GMD Real baseando-se na oferta diária por UA
    forage_per_ua_day = available_forage_usable / stocking_rate if stocking_rate > 0 else 0.0
    surplus_ms_per_ua = forage_per_ua_day - 9.0
    
    if surplus_ms_per_ua >= 0:
        real_gmd = min(1.3, surplus_ms_per_ua / 6.0)
    else:
        real_gmd = max(-0.8, surplus_ms_per_ua / 5.0)
        
    real_gmd = round(real_gmd, 2)
    
    # 6. Regra Tricolor de Cores (GREEN / YELLOW / RED)
    if real_gmd > cost_gmd:
        status_color = "green"   # Lucro Real (acima do custo da atividade)
    elif real_gmd >= 0.0:
        status_color = "yellow"  # Cobertura de Mantença, mas abaixo do custo
    else:
        status_color = "red"     # Deficit de Mantença (perda de peso)
        
    # 7. Balanço de Arrobas (@/mês) - 1 @ = 30 kg de ganho de peso vivo
    total_weight_gain_month = real_gmd * uas * 30.0
    arrobas_balance_month = round(total_weight_gain_month / 30.0, 2)
    arrobas_ha_month = round(arrobas_balance_month / area, 2) if area > 0 else 0.0

    # 8. Série Temporal de GMD dos Últimos 15 Dias
    climate_info = state.get("climate_info", {})
    gdd_15days = climate_info.get("daily_gdd_15days", [])
    dates_15days = climate_info.get("daily_dates_15days", [])
    avg_sm = climate_info.get("avg_soil_moisture", 0.28)
    
    daily_gmd_15days = []
    for gdd_d in gdd_15days:
        moisture_factor = min(1.0, max(0.2, avg_sm / 0.30))
        tams_d = 15.0 + (gdd_d * 3.5 * moisture_factor)
        daily_usable = (tams_d * 0.60)
        forage_per_ua = daily_usable / stocking_rate if stocking_rate > 0 else 0.0
        surplus = forage_per_ua - 9.0
        if surplus >= 0:
            d_gmd = min(1.3, surplus / 6.0)
        else:
            d_gmd = max(-0.8, surplus / 5.0)
        daily_gmd_15days.append(round(d_gmd, 2))
    
    active = state.get("active_nodes", []) + ["node_mantenance_and_cost"]
    
    return {
        "stocking_rate_ua_ha": round(stocking_rate, 2),
        "carrying_capacity_ua_ha": round(carrying_capacity, 2),
        "maintenance_dmi_kg_ha_day": round(mantenance_dmi_ha_day, 1),
        "cost_dmi_kg_ha_day": round(cost_dmi_ha_day, 1),
        "real_gmd_kg_day": real_gmd,
        "gmd_status_color": status_color,
        "arrobas_balance_month": arrobas_balance_month,
        "arrobas_ha_month": arrobas_ha_month,
        "daily_gmd_15days": daily_gmd_15days,
        "daily_dates_15days": dates_15days,
        "active_nodes": active
    }

def node_decision_engine(state: PastureSSDState) -> Dict[str, Any]:
    """Nó 4: Regras de Estado Didáticas do SSD (Redução de Lotação em caso de Alerta)."""
    ecc = state.get("ecc_score", 3.0)
    fecal = state.get("fecal_score", 3.0)
    stocking = state.get("stocking_rate_ua_ha", 1.5)
    capacity = state.get("carrying_capacity_ua_ha", 1.5)
    uas = state["num_animals_ua"]
    area = state["area_ha"]
    
    trigger_ecc = ecc < 3.0
    trigger_fecal = fecal <= 2.0
    trigger_overstocking = stocking > capacity
    
    global HISTORY_ECC, HISTORY_FECAL
    HISTORY_ECC.append(ecc)
    HISTORY_FECAL.append(fecal)
    if len(HISTORY_ECC) > 6:
        HISTORY_ECC = HISTORY_ECC[-6:]
    if len(HISTORY_FECAL) > 6:
        HISTORY_FECAL = HISTORY_FECAL[-6:]
        
    if trigger_ecc or trigger_fecal or trigger_overstocking:
        action = "REDUZIR_LOTACAO"
        arrow = "DOWN_RED"
        target_uas = max(1.0, capacity * area)
        reduction_ua = max(1.0, round(uas - target_uas, 1))
        
        reasons = []
        if trigger_ecc:
            reasons.append(f"Escore de Condição Corporal baixo (ECC: {ecc:.1f} < 3.0)")
        if trigger_fecal:
            reasons.append(f"Fezes moles/diarreicas (Score Fecal: {fecal:.1f} <= 2.0 - trânsito ruminal rápido)")
        if trigger_overstocking:
            reasons.append(f"Superpastejo (Taxa de Lotação {stocking:.2f} UA/ha > Capacidade {capacity:.2f} UA/ha)")
            
        summary = f"RECOMENDAÇÃO CRÍTICA: REDUZIR LOTAÇÃO EM {reduction_ua:.1f} UA(s). Motivos: " + " | ".join(reasons) + "."
    else:
        action = "MANTER_LOTACAO"
        arrow = "RIGHT_GREEN"
        reduction_ua = 0.0
        summary = f"SISTEMA EM EQUILÍBRIO: Manter lotação atual ({stocking:.2f} UA/ha). Escore corporal ({ecc:.1f}) e escore fecal ({fecal:.1f}) dentro dos parâmetros ideais de manejo."

    active = state.get("active_nodes", []) + ["node_decision_engine"]
    
    return {
        "decision_action": action,
        "recommended_reduction_ua": reduction_ua,
        "trend_arrow": arrow,
        "recommendation_summary": summary,
        "sparkline_ecc": list(HISTORY_ECC),
        "sparkline_fecal": list(HISTORY_FECAL),
        "active_nodes": active
    }

# --- CONSTRUÇÃO DO GRAFO LANGGRAPH ---

def build_pasture_langgraph():
    builder = StateGraph(PastureSSDState)
    
    builder.add_node("node_climate", node_climate)
    builder.add_node("node_vision_ecc", node_vision_ecc)
    builder.add_node("node_vision_fecal", node_vision_fecal)
    builder.add_node("node_mantenance_and_cost", node_mantenance_and_cost)
    builder.add_node("node_decision_engine", node_decision_engine)
    
    builder.set_entry_point("node_climate")
    builder.add_edge("node_climate", "node_vision_ecc")
    builder.add_edge("node_vision_ecc", "node_vision_fecal")
    builder.add_edge("node_vision_fecal", "node_mantenance_and_cost")
    builder.add_edge("node_mantenance_and_cost", "node_decision_engine")
    builder.add_edge("node_decision_engine", END)
    
    return builder.compile()

langgraph_app = build_pasture_langgraph()
