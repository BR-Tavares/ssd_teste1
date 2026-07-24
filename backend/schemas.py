from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field, asdict

try:
    from pydantic import BaseModel, Field
    HAS_PYDANTIC = True
except ImportError:
    HAS_PYDANTIC = False

if HAS_PYDANTIC:
    class SimulationRequest(BaseModel):
        area_ha: float = Field(..., gt=0)
        num_animals_ua: float = Field(..., ge=0)
        municipality: str
        cost_gmd: float = Field(0.30, ge=0)

    class SettingsPayload(BaseModel):
        api_key: str = ""
        prompt_ecc: str = "Você é um zootecnista sênior. Analise a imagem do bovino no pasto de Brachiaria e determine o Escore de Condição Corporal (ECC) em uma escala de 1.0 a 5.0 (onde 1.0 é extremamente magro e 5.0 é obeso). Responda com 'Score: X.X' na primeira linha e 2 frases curtas com a justificativa técnica."
        prompt_fecal: str = "Você é um especialista em nutrição de ruminantes. Analise a imagem das fezes e determine o Escore Fecal de 1.0 a 5.0 (1.0 diarreica/líquida, 3.0 pastosa ideal, 5.0 dura/ressecada). Responda com 'Score: X.X' na primeira linha e 2 frases curtas com a justificativa técnica."
        image_ecc_b64: Optional[str] = None
        image_fecal_b64: Optional[str] = None

    class ClimateInfo(BaseModel):
        municipality: str
        latitude: float
        longitude: float
        avg_temperature: float
        avg_soil_moisture: float
        accumulated_gdd: float
        method_source: str = "Modelos Agrometeorológicos Embrapa/ESALQ (Cruz et al., Pezzopane et al.) via Open-Meteo"

    class SimulationResponse(BaseModel):
        climate: ClimateInfo
        pasture_yield_kg_ha: float
        pasture_total_ms_kg: float
        stocking_rate_ua_ha: float
        carrying_capacity_ua_ha: float
        maintenance_dmi_kg_ha_day: float
        cost_dmi_kg_ha_day: float
        real_gmd_kg_day: float
        cost_gmd_kg_day: float
        gmd_status_color: str
        daily_gmd_15days: List[float] = []
        daily_dates_15days: List[str] = []
        ecc_score: float
        ecc_analysis: str
        fecal_score: float
        fecal_analysis: str
        decision_action: str
        recommended_reduction_ua: float
        trend_arrow: str
        sparkline_ecc: List[float]
        sparkline_fecal: List[float]
        langgraph_active_nodes: List[str]
        recommendation_summary: str

else:
    @dataclass
    class SimulationRequest:
        area_ha: float
        num_animals_ua: float
        municipality: str
        cost_gmd: float = 0.30

        def model_dump(self):
            return asdict(self)

    @dataclass
    class SettingsPayload:
        api_key: str = ""
        prompt_ecc: str = "Você é um zootecnista sênior. Analise a imagem do bovino no pasto de Brachiaria e determine o Escore de Condição Corporal (ECC) em uma escala de 1.0 a 5.0 (onde 1.0 é extremamente magro e 5.0 é obeso). Responda com 'Score: X.X' na primeira linha e 2 frases curtas com a justificativa técnica."
        prompt_fecal: str = "Você é um especialista em nutrição de ruminantes. Analise a imagem das fezes e determine o Escore Fecal de 1.0 a 5.0 (1.0 diarreica/líquida, 3.0 pastosa ideal, 5.0 dura/ressecada). Responda com 'Score: X.X' na primeira linha e 2 frases curtas com a justificativa técnica."
        image_ecc_b64: Optional[str] = None
        image_fecal_b64: Optional[str] = None

        def model_dump(self):
            return asdict(self)

    @dataclass
    class ClimateInfo:
        municipality: str
        latitude: float
        longitude: float
        avg_temperature: float
        avg_soil_moisture: float
        accumulated_gdd: float
        method_source: str = "Modelos Agrometeorológicos Embrapa/ESALQ (Cruz et al., Pezzopane et al.) via Open-Meteo"

        def model_dump(self):
            return asdict(self)

    @dataclass
    class SimulationResponse:
        climate: Any
        pasture_yield_kg_ha: float
        pasture_total_ms_kg: float
        stocking_rate_ua_ha: float
        carrying_capacity_ua_ha: float
        maintenance_dmi_kg_ha_day: float
        cost_dmi_kg_ha_day: float
        real_gmd_kg_day: float
        cost_gmd_kg_day: float
        gmd_status_color: str
        daily_gmd_15days: List[float] = field(default_factory=list)
        daily_dates_15days: List[str] = field(default_factory=list)
        ecc_score: float
        ecc_analysis: str
        fecal_score: float
        fecal_analysis: str
        decision_action: str
        recommended_reduction_ua: float
        trend_arrow: str
        sparkline_ecc: List[float]
        sparkline_fecal: List[float]
        langgraph_active_nodes: List[str]
        recommendation_summary: str

        def model_dump(self):
            res = asdict(self)
            if hasattr(self.climate, 'model_dump'):
                res['climate'] = self.climate.model_dump()
            return res

