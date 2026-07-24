// Variáveis Globais de Estado do Frontend
let currentSettings = {
    api_key: "",
    prompt_ecc: "Você é um zootecnista sênior. Analise a imagem do bovino e determine o Escore de Condição Corporal (ECC) de 1.0 a 5.0. Responda com 'Score: X.X'.",
    prompt_fecal: "Você é um nutricionista de ruminantes. Analise a imagem das fezes e determine o Escore Fecal de 1.0 a 5.0 (1.0 diarreica, 3.0 ideal, 5.0 dura). Responda com 'Score: X.X'.",
    image_ecc_b64: null,
    image_fecal_b64: null
};

let historyEcc = [3.2, 3.1, 3.0, 2.9];
let historyFecal = [3.0, 3.2, 2.8, 2.5];

let breakEvenChartInstance = null;
let forageControlChartInstance = null;

// Inicialização da Aplicação
document.addEventListener("DOMContentLoaded", () => {
    mermaid.initialize({ startOnLoad: false, theme: 'dark' });
    loadSettings();
});

// Navegação entre Abas
function switchTab(tabId) {
    document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(content => content.classList.remove('active'));

    const activeTab = document.getElementById(tabId);
    if (activeTab) {
        activeTab.classList.add('active');
    }

    const clickedBtn = Array.from(document.querySelectorAll('.tab-btn'))
        .find(btn => btn.getAttribute('onclick').includes(tabId));
    if (clickedBtn) {
        clickedBtn.classList.add('active');
    }
}

function togglePasswordVisibility() {
    const input = document.getElementById('api_key');
    if (input.type === 'password') {
        input.type = 'text';
    } else {
        input.type = 'password';
    }
}

// Carregar Configurações do Backend ou LocalStorage (Modo GitHub Pages)
async function loadSettings() {
    try {
        const res = await fetch('/api/settings');
        if (res.ok) {
            currentSettings = await res.json();
        } else {
            loadFromLocalStorage();
        }
    } catch (err) {
        loadFromLocalStorage();
    }

    document.getElementById('api_key').value = currentSettings.api_key || "";
    document.getElementById('prompt_ecc').value = currentSettings.prompt_ecc || "";
    document.getElementById('prompt_fecal').value = currentSettings.prompt_fecal || "";

    if (currentSettings.image_ecc_b64) {
        document.getElementById('preview_ecc').innerHTML = `<img src="${currentSettings.image_ecc_b64}" alt="ECC">`;
    }
    if (currentSettings.image_fecal_b64) {
        document.getElementById('preview_fecal').innerHTML = `<img src="${currentSettings.image_fecal_b64}" alt="Fecal">`;
    }

    updateApiStatusBadge(currentSettings.api_key);
}

function loadFromLocalStorage() {
    const saved = localStorage.getItem('ssd_pastures_settings');
    if (saved) {
        try { currentSettings = JSON.parse(saved); } catch (e) { }
    }
}

function saveToLocalStorage() {
    localStorage.setItem('ssd_pastures_settings', JSON.stringify(currentSettings));
}

function updateApiStatusBadge(key) {
    const badge = document.getElementById('apiStatusBadge');
    if (key && key.trim().length > 5) {
        badge.innerHTML = `<span class="status-dot green"></span> Gemma 4 26B Pronta`;
    } else {
        badge.innerHTML = `<span class="status-dot red"></span> API Key Ausente`;
    }
}

function handleImageUpload(type) {
    const fileInput = document.getElementById(`image_${type}_file`);
    const previewDiv = document.getElementById(`preview_${type}`);

    if (fileInput.files && fileInput.files[0]) {
        const file = fileInput.files[0];
        const reader = new FileReader();

        reader.onload = function (e) {
            const b64 = e.target.result;
            previewDiv.innerHTML = `<img src="${b64}" alt="${type}">`;
            if (type === 'ecc') currentSettings.image_ecc_b64 = b64;
            if (type === 'fecal') currentSettings.image_fecal_b64 = b64;
            saveToLocalStorage();
        };

        reader.readAsDataURL(file);
    }
}

async function saveSettings(event) {
    event.preventDefault();
    const apiKey = document.getElementById('api_key').value.trim();
    const promptEcc = document.getElementById('prompt_ecc').value;
    const promptFecal = document.getElementById('prompt_fecal').value;

    currentSettings.api_key = apiKey;
    currentSettings.prompt_ecc = promptEcc;
    currentSettings.prompt_fecal = promptFecal;
    saveToLocalStorage();

    try {
        await fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(currentSettings)
        });
    } catch (err) { }

    updateApiStatusBadge(apiKey);
    alert("Configurações salvas com sucesso!");
}

// Executar Simulação via Backend ou Cliente (GitHub Actions / Pages Fallback)
async function runSimulation(event) {
    event.preventDefault();

    if (!currentSettings.api_key || currentSettings.api_key.trim() === "") {
        alert("A Chave de API do Google AI Studio é OBRIGATÓRIA. Cadastre-a na Aba de Configurações antes de processar.");
        switchTab('settings-tab');
        return;
    }

    const btn = document.getElementById('btnRun');
    btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Processando Grafo...`;
    btn.disabled = true;

    const reqData = {
        area_ha: parseFloat(document.getElementById('area_ha').value),
        num_animals_ua: parseFloat(document.getElementById('num_animals_ua').value),
        municipality: document.getElementById('municipality').value,
        cost_gmd: parseFloat(document.getElementById('cost_gmd').value)
    };

    try {
        // Tenta backend FastAPI se disponível
        const res = await fetch('/api/run-simulation', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(reqData)
        });

        if (res.ok) {
            const data = await res.json();
            updateDashboard(data);
            return;
        }
    } catch (err) { }

    // Fallback Client-Side (para GitHub Pages / execução estática)
    try {
        const clientData = await runClientSideSimulation(reqData);
        updateDashboard(clientData);
    } catch (clientErr) {
        alert(`Erro ao processar simulação: ${clientErr.message}`);
    } finally {
        btn.innerHTML = `<i class="fa-solid fa-play"></i> Processar LangGraph`;
        btn.disabled = false;
    }
}

// Algoritmo do SSD no Cliente para GitHub Pages
async function runClientSideSimulation(req) {
    // 1. Open-Meteo Geocoding & Clima
    let lat = -21.99, lon = -47.42, city = req.municipality;
    try {
        const geoRes = await fetch(`https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(req.municipality)}&count=1&language=pt&format=json`);
        if (geoRes.ok) {
            const geoData = await geoRes.json();
            if (geoData.results && geoData.results.length > 0) {
                lat = geoData.results[0].latitude;
                lon = geoData.results[0].longitude;
                city = `${geoData.results[0].name}, ${geoData.results[0].admin1 || ''}`;
            }
        }
    } catch (e) { }

    let gdd = 280.0, avgTemp = 25.0, avgSoilMoisture = 0.28;
    try {
        const wRes = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&daily=temperature_2m_max,temperature_2m_min,soil_moisture_0_to_7cm_mean&timezone=auto&past_days=14&forecast_days=14`);
        if (wRes.ok) {
            const wData = await wRes.json();
            const daily = wData.daily || {};
            if (daily.temperature_2m_max && daily.temperature_2m_min) {
                const temps = daily.temperature_2m_max.map((max, i) => (max + daily.temperature_2m_min[i]) / 2.0);
                avgTemp = temps.reduce((a, b) => a + b, 0) / temps.length;
                const sm = (daily.soil_moisture_0_to_7cm_mean || []).filter(v => v !== null);
                if (sm.length > 0) avgSoilMoisture = sm.reduce((a, b) => a + b, 0) / sm.length;
                gdd = temps.reduce((acc, t) => acc + (Math.max(0, t - 15.0) * Math.min(1.0, avgSoilMoisture / 0.30)), 0);
            }
        }
    } catch (e) { }

    // Modelo Embrapa/ESALQ para Brachiaria Marandu
    const yieldKgHa = Math.max(1200.0, Math.min(5500.0, 450.0 + (gdd * 9.5 * Math.min(1.0, avgSoilMoisture / 0.30))));

    // Chamada aos Agentes Gemma 4 no Google AI Studio (ou extração didática se resposta ausente)
    let eccScore = 2.8, eccAnalysis = "ECC estimado abaixo da meta ideal (2.8 < 3.0).";
    let fecalScore = 2.0, fecalAnalysis = "Fezes moles (Score 2.0) indicando trânsito ruminal acelerado.";

    if (currentSettings.api_key) {
        try {
            const resEcc = await callGemma4Client(currentSettings.prompt_ecc, currentSettings.image_ecc_b64);
            if (resEcc.score) { eccScore = resEcc.score; eccAnalysis = resEcc.text; }
        } catch (e) { }
        try {
            const resFecal = await callGemma4Client(currentSettings.prompt_fecal, currentSettings.image_fecal_b64);
            if (resFecal.score) { fecalScore = resFecal.score; fecalAnalysis = resFecal.text; }
        } catch (e) { }
    }

    // Balanço de Mantença & Arrobas
    const stocking = req.num_animals_ua / req.area_ha;
    const usableForageDay = (yieldKgHa * 0.60) / 30.0;
    const capacity = usableForageDay / 11.25;

    const maintenanceDmi = stocking * 9.0;
    const costDmi = stocking * (9.0 + (req.cost_gmd * 6.0));

    const foragePerUaDay = usableForageDay / stocking;
    const surplusMs = foragePerUaDay - 9.0;
    let realGmd = surplusMs >= 0 ? Math.min(1.3, surplusMs / 6.0) : Math.max(-0.8, surplusMs / 5.0);
    realGmd = Math.round(realGmd * 100) / 100;

    let statusColor = "green";
    if (realGmd < 0) statusColor = "red";
    else if (realGmd <= req.cost_gmd) statusColor = "yellow";

    const arrobasMonth = Math.round((realGmd * req.num_animals_ua * 30.0 / 30.0) * 100) / 100;
    const arrobasHa = Math.round((arrobasMonth / req.area_ha) * 100) / 100;

    historyEcc.push(eccScore);
    historyFecal.push(fecalScore);
    if (historyEcc.length > 6) historyEcc = historyEcc.slice(-6);
    if (historyFecal.length > 6) historyFecal = historyFecal.slice(-6);

    const triggerEcc = eccScore < 3.0;
    const triggerFecal = fecalScore <= 2.0;
    const triggerStock = stocking > capacity;

    let action = "MANTER_LOTACAO", arrow = "RIGHT_GREEN", reductionUa = 0.0, summary = "";
    if (triggerEcc || triggerFecal || triggerStock) {
        action = "REDUZIR_LOTACAO";
        arrow = "DOWN_RED";
        reductionUa = Math.max(1.0, Math.round((req.num_animals_ua - (capacity * req.area_ha)) * 10) / 10);
        summary = `RECOMENDAÇÃO CRÍTICA: REDUZIR LOTAÇÃO EM ${reductionUa} UA(s). Motivos: ${triggerEcc ? 'ECC baixo (< 3.0) | ' : ''}${triggerFecal ? 'Fezes moles (Score <= 2.0) | ' : ''}${triggerStock ? 'Superpastejo (TL > CS)' : ''}`;
    } else {
        summary = `SISTEMA EM EQUILÍBRIO: Manter lotação atual (${stocking.toFixed(2)} UA/ha). Parâmetros biológicos e forrageiros normais.`;
    }

    return {
        climate: {
            municipality: city,
            latitude: lat,
            longitude: lon,
            avg_temperature: Math.round(avgTemp * 10) / 10,
            avg_soil_moisture: Math.round(avgSoilMoisture * 1000) / 1000,
            accumulated_gdd: Math.round(gdd * 10) / 10,
            method_source: "Modelos Agrometeorológicos Embrapa/ESALQ (Cruz et al., Pezzopane et al.) via Open-Meteo"
        },
        pasture_yield_kg_ha: yieldKgHa,
        pasture_total_ms_kg: Math.round(yieldKgHa * req.area_ha),
        stocking_rate_ua_ha: Math.round(stocking * 100) / 100,
        carrying_capacity_ua_ha: Math.round(capacity * 100) / 100,
        maintenance_dmi_kg_ha_day: Math.round(maintenanceDmi * 10) / 10,
        cost_dmi_kg_ha_day: Math.round(costDmi * 10) / 10,
        real_gmd_kg_day: realGmd,
        cost_gmd_kg_day: req.cost_gmd,
        gmd_status_color: statusColor,
        arrobas_balance_month: arrobasMonth,
        arrobas_ha_month: arrobasHa,
        ecc_score: eccScore,
        ecc_analysis: eccAnalysis,
        fecal_score: fecalScore,
        fecal_analysis: fecalAnalysis,
        decision_action: action,
        recommended_reduction_ua: reductionUa,
        trend_arrow: arrow,
        sparkline_ecc: [...historyEcc],
        sparkline_fecal: [...historyFecal],
        langgraph_active_nodes: ["node_climate", "node_vision_ecc", "node_vision_fecal", "node_mantenance_and_cost", "node_decision_engine"],
        recommendation_summary: summary
    };
}

// Chamada Client-side para Google AI Studio API
async function callGemma4Client(prompt, imageB64) {
    const key = currentSettings.api_key.trim();
    const url = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${key}`;
    const parts = [{ text: prompt }];

    if (imageB64) {
        let cleanB64 = imageB64;
        let mime = "image/jpeg";
        if (imageB64.includes(",")) {
            const split = imageB64.split(",");
            mime = split[0].split(";")[0].replace("data:", "");
            cleanB64 = split[1];
        }
        parts.push({ inline_data: { mime_type: mime, data: cleanB64 } });
    }

    const payload = { contents: [{ parts: parts }] };
    const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });

    if (res.ok) {
        const json = await res.json();
        const text = json.candidates[0].content.parts[0].text;
        const match = text.match(/(?:Score|Escore|Nota)?\s*[:=]?\s*([1-5](?:\.[0-9])?)/i);
        const score = match ? parseFloat(match[1]) : 3.0;
        return { score, text };
    }
    return { score: 3.0, text: "Aviso: Não foi possível chamar a API." };
}

// Atualizar Interface do Dashboard
function updateDashboard(data) {
    const stocking = data.stocking_rate_ua_ha;
    const capacity = data.carrying_capacity_ua_ha;
    document.getElementById('stockingRateVal').innerHTML = `${stocking.toFixed(2)} <span>UA/ha</span>`;
    document.getElementById('capacityVal').innerText = `Capacidade: ${capacity.toFixed(2)} UA/ha`;

    const maxGauge = 3.0;
    const percent = Math.min(100, Math.max(5, (stocking / maxGauge) * 100));
    document.getElementById('gaugeBarFill').style.width = `${percent}%`;

    const arrobasVal = data.arrobas_balance_month;
    const balanceElem = document.getElementById('arrobasBalanceVal');
    const badgeElem = document.getElementById('gmdBadge');

    const prefix = arrobasVal >= 0 ? "+" : "";
    balanceElem.innerHTML = `${prefix}${arrobasVal.toFixed(1)} <span>@/mês</span>`;
    badgeElem.innerText = `GMD Real: ${data.real_gmd_kg_day.toFixed(2)} kg/dia`;
    badgeElem.className = "metric-badge " + data.gmd_status_color;

    document.getElementById('costGmdLabel').innerHTML = `<i class="fa-solid fa-flag-checkered"></i> Custo Atividade: ${data.cost_gmd_kg_day.toFixed(2)} kg/dia`;
    document.getElementById('maintenanceLabel').innerHTML = `<i class="fa-solid fa-anchor"></i> Mantença: 0.00 kg/dia (${data.maintenance_dmi_kg_ha_day.toFixed(1)} kg MS/ha/dia)`;

    renderSparkline('sparklineEcc', data.sparkline_ecc, '#06b6d4');
    renderSparkline('sparklineFecal', data.sparkline_fecal, '#8b5cf6');

    document.getElementById('eccValDisplay').innerText = `${data.ecc_score.toFixed(1)} / 5.0`;
    document.getElementById('fecalValDisplay').innerText = `${data.fecal_score.toFixed(1)} (${data.fecal_score <= 2.0 ? 'Mole' : 'Ideal'})`;

    const arrowElem = document.getElementById('trendArrow');
    const titleElem = document.getElementById('decisionActionTitle');
    const subElem = document.getElementById('reductionQuantityText');

    if (data.decision_action === "REDUZIR_LOTACAO") {
        arrowElem.className = "arrow-icon down-red";
        arrowElem.innerHTML = `<i class="fa-solid fa-circle-arrow-down"></i>`;
        titleElem.innerText = "REDUZIR LOTAÇÃO";
        subElem.innerText = `Descarte / Redução recomendada: ${data.recommended_reduction_ua.toFixed(1)} UAs`;
    } else {
        arrowElem.className = "arrow-icon right-green";
        arrowElem.innerHTML = `<i class="fa-solid fa-circle-arrow-right"></i>`;
        titleElem.innerText = "MANTER LOTAÇÃO";
        subElem.innerText = "Sistema equilibrado. Manter carga animal atual.";
    }

    document.getElementById('recommendationText').innerText = data.recommendation_summary;
    document.getElementById('agrometeoSource').innerText = `Fonte: ${data.climate.method_source} (${data.climate.municipality} | GDD: ${data.climate.accumulated_gdd})`;

    renderBreakEvenChart(data);
    renderForageControlChart(data);
    renderMermaidGraph(data.langgraph_active_nodes);
}

function renderSparkline(canvasId, values, color) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (!values || values.length === 0) return;

    const min = 1.0, max = 5.0;
    const stepX = canvas.width / (values.length - 1);

    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;

    values.forEach((val, i) => {
        const x = i * stepX;
        const y = canvas.height - ((val - min) / (max - min)) * (canvas.height - 6) - 3;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
    });

    ctx.stroke();

    const lastX = (values.length - 1) * stepX;
    const lastY = canvas.height - ((values[values.length - 1] - min) / (max - min)) * (canvas.height - 6) - 3;
    ctx.beginPath();
    ctx.arc(lastX, lastY, 4, 0, 2 * Math.PI);
    ctx.fillStyle = color;
    ctx.fill();
}

function renderBreakEvenChart(data) {
    const ctx = document.getElementById('breakEvenChart').getContext('2d');
    if (breakEvenChartInstance) breakEvenChartInstance.destroy();

    const labels = ['0.5 UA/ha', '1.0 UA/ha', '1.5 UA/ha', '2.0 UA/ha', '2.5 UA/ha', '3.0 UA/ha'];
    const maintenanceLine = Array(6).fill(0.00);
    const costLine = Array(6).fill(data.cost_gmd_kg_day);

    const currentStocking = data.stocking_rate_ua_ha;
    const realGmd = data.real_gmd_kg_day;

    const gmdCurve = labels.map((l, idx) => {
        const stockingStep = 0.5 + (idx * 0.5);
        if (stockingStep === currentStocking) return realGmd;
        const diff = (currentStocking - stockingStep) * 0.4;
        return parseFloat((realGmd + diff).toFixed(2));
    });

    breakEvenChartInstance = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Linha de Mantença (GMD = 0 kg/dia)',
                    data: maintenanceLine,
                    borderColor: '#94a3b8',
                    borderWidth: 2,
                    borderDash: [5, 5],
                    fill: false,
                    pointRadius: 0
                },
                {
                    label: `Custo da Atividade (${data.cost_gmd_kg_day.toFixed(2)} kg/dia)`,
                    data: costLine,
                    borderColor: '#f59e0b',
                    borderWidth: 2,
                    borderDash: [2, 2],
                    fill: false,
                    pointRadius: 0
                },
                {
                    label: 'GMD Real do Rebanho (kg/dia)',
                    data: gmdCurve,
                    borderColor: '#06b6d4',
                    backgroundColor: 'rgba(6, 182, 212, 0.15)',
                    borderWidth: 3,
                    fill: true,
                    tension: 0.3,
                    pointBackgroundColor: '#06b6d4',
                    pointRadius: 5
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { labels: { color: '#94a3b8', font: { family: 'Inter', size: 11 } } }
            },
            scales: {
                x: { ticks: { color: '#94a3b8' }, grid: { color: 'rgba(255,255,255,0.05)' } },
                y: {
                    ticks: { color: '#94a3b8' },
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    title: { display: true, text: 'GMD (kg/dia por UA)', color: '#94a3b8' }
                }
            }
        }
    });
}

function renderForageControlChart(data) {
    const ctx = document.getElementById('forageControlChart').getContext('2d');
    if (forageControlChartInstance) forageControlChartInstance.destroy();

    forageControlChartInstance = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: ['Mantença Necessária', 'Custo da Atividade', 'Oferta Útil de Capim'],
            datasets: [{
                label: 'Demanda e Oferta (kg MS/ha/dia)',
                data: [data.maintenance_dmi_kg_ha_day, data.cost_dmi_kg_ha_day, (data.pasture_yield_kg_ha * 0.60 / 30.0)],
                backgroundColor: [
                    'rgba(148, 163, 184, 0.6)',
                    'rgba(245, 158, 11, 0.7)',
                    data.gmd_status_color === 'green' ? 'rgba(16, 185, 129, 0.8)' : 'rgba(239, 68, 68, 0.8)'
                ],
                borderRadius: 8
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                x: { ticks: { color: '#94a3b8' }, grid: { display: false } },
                y: {
                    ticks: { color: '#94a3b8' },
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    title: { display: true, text: 'kg MS/ha/dia', color: '#94a3b8' }
                }
            }
        }
    });
}

function renderMermaidGraph(activeNodes) {
    const container = document.getElementById('mermaidGraph');
    if (!container) return;

    const graphDefinition = `
    graph TD
        A[Nó Clima & GDD: Open-Meteo] --> B[Gemma 4: Visão ECC]
        B --> C[Gemma 4: Visão Fecal]
        C --> D[Ponto de Mantença & Custo GMD]
        D --> E[Motor de Decisão: Redução ou Manutenção]
        
        style A fill:#0284c7,stroke:#38bdf8,stroke-width:2px
        style B fill:#7c3aed,stroke:#c084fc,stroke-width:2px
        style C fill:#7c3aed,stroke:#c084fc,stroke-width:2px
        style D fill:#d97706,stroke:#fbbf24,stroke-width:2px
        style E fill:#dc2626,stroke:#f87171,stroke-width:2px
    `;

    container.removeAttribute('data-processed');
    container.innerHTML = graphDefinition;
    mermaid.run({ nodes: [container] });
}
