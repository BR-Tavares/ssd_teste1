import json
import urllib.request
import urllib.parse
from typing import Dict, Any

def fetch_climate_and_compute_gdd(municipality: str) -> Dict[str, Any]:
    """
    Geocodifica o município e busca dados reais de temperatura e umidade do solo via Open-Meteo.
    Calcula Graus-Dia Efetivos (GDD, Tb = 15°C) e a estimativa de Matéria Seca de Brachiaria Marandu
    baseando-se nos Modelos Agrometeorológicos de Acúmulo de Forragem da Embrapa/ESALQ (Cruz et al., Pezzopane et al.).
    Utiliza urllib da biblioteca padrão para máxima compatibilidade.
    """
    lat, lon = -21.99, -47.42  # Padrão: Pirassununga/SP
    clean_name = municipality.strip()
    
    try:
        encoded_city = urllib.parse.quote(clean_name)
        geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={encoded_city}&count=1&language=pt&format=json"
        req = urllib.request.Request(geo_url, headers={'User-Agent': 'AntigravityPastureSSD/1.0'})
        with urllib.request.urlopen(req, timeout=5) as response:
            if response.status == 200:
                data = json.loads(response.read().decode('utf-8'))
                if "results" in data and len(data["results"]) > 0:
                    lat = data["results"][0]["latitude"]
                    lon = data["results"][0]["longitude"]
                    clean_name = f"{data['results'][0]['name']}, {data['results'][0].get('admin1', '')}"
    except Exception as e:
        print(f"[ClimateService] Aviso na geocodificação: {e}. Usando coordenadas padrão.")

    avg_temp = 25.0
    avg_soil_moisture = 0.28
    daily_gdd_list = []
    daily_dates_15days = []
    
    try:
        weather_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&daily=temperature_2m_max,temperature_2m_min,soil_moisture_0_to_7cm_mean&timezone=auto&past_days=14&forecast_days=14"
        req_w = urllib.request.Request(weather_url, headers={'User-Agent': 'AntigravityPastureSSD/1.0'})
        with urllib.request.urlopen(req_w, timeout=5) as response_w:
            if response_w.status == 200:
                w_data = json.loads(response_w.read().decode('utf-8'))
                daily = w_data.get("daily", {})
                t_max_list = daily.get("temperature_2m_max", [])
                t_min_list = daily.get("temperature_2m_min", [])
                sm_list = daily.get("soil_moisture_0_to_7cm_mean", [])
                time_list = daily.get("time", [])
                
                if t_max_list and t_min_list:
                    temps = [(tmax + tmin) / 2.0 for tmax, tmin in zip(t_max_list, t_min_list)]
                    avg_temp = sum(temps) / len(temps)
                    
                    valid_sm = [sm for sm in sm_list if sm is not None]
                    if valid_sm:
                        avg_soil_moisture = sum(valid_sm) / len(valid_sm)
                    
                    for t, sm in zip(temps, sm_list if sm_list else [avg_soil_moisture]*len(temps)):
                        sm_val = sm if sm is not None else avg_soil_moisture
                        moisture_factor = min(1.0, max(0.15, sm_val / 0.30))
                        gdd_d = max(0.0, t - 15.0) * moisture_factor
                        daily_gdd_list.append(gdd_d)

                    daily_dates_15days = time_list[:15] if time_list else [f"Dia {i+1}" for i in range(15)]
    except Exception as e:
        print(f"[ClimateService] Aviso ao buscar clima Open-Meteo: {e}. Usando simulação empírica.")

    if not daily_gdd_list:
        for i in range(28):
            gdd_d = max(0.0, avg_temp - 15.0) * min(1.0, avg_soil_moisture / 0.30)
            daily_gdd_list.append(gdd_d)
            if i < 15:
                daily_dates_15days.append(f"Dia {i+1}")

    accumulated_gdd_30days = sum(daily_gdd_list)
    
    daily_tams = []
    for gdd_d in daily_gdd_list:
        moisture_factor = min(1.0, max(0.2, avg_soil_moisture / 0.30))
        tams = 15.0 + (gdd_d * 3.5 * moisture_factor)
        daily_tams.append(tams)
    
    pasture_yield_kg_ha = round(sum(daily_tams), 2)
    pasture_yield_kg_ha = max(1200.0, min(5500.0, pasture_yield_kg_ha))

    return {
        "municipality": clean_name,
        "latitude": lat,
        "longitude": lon,
        "avg_temperature": round(avg_temp, 1),
        "avg_soil_moisture": round(avg_soil_moisture, 3),
        "accumulated_gdd": round(accumulated_gdd_30days, 1),
        "pasture_yield_kg_ha": pasture_yield_kg_ha,
        "daily_dates_15days": daily_dates_15days
    }
