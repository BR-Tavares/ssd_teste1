# Blueprint Estratégico: SSD em Manejo de Pastagens com LangGraph e Gemma 4

## 1. Visão Geral do Sistema

Este blueprint estabelece a arquitetura estratégica e visual do Sistema de Suporte à Decisão (SSD) didático para manejo de pastagens de *Brachiaria brizantha* cv. Marandu. O sistema combina regras de transição de estado biológicas em **LangGraph**, modelos de visão multimodal **Gemma 4 26B** (via API Google AI Studio) para escores de animais e fezes, resgate agrometeorológico de Graus-Dia Efetivos ($GDD$ via Open-Meteo) para cálculo da produção de capim, e uma arquitetura orientada ao **GitHub Actions** (deploy automático no GitHub Pages e execução de simulações interativas via workflows do GitHub).

---

## 2. Conceitos Zootécnicos e Regras de Equilíbrio

### A. Entradas do Usuário
* **Área da Propriedade (ha):** Área total útil de pastagem.
* **Número de Animais em UAs:** Quantidade total de Unidades Animais ($1\text{ UA} = 450\text{ kg de peso vivo}$).
* **Município:** Localização para geocodificação e busca agrometeorológica.
* **Custo da Atividade em GMD ($GMD_{\text{custo}}$ em kg/dia por UA):** Ganho médio diário equivalente necessário para cobrir os custos operacionais (ex: $0.30\text{ kg/dia}$).

### B. Produção de Capim via Graus-Dia Efetivos ($GDD$) & Fonte Metodológica
* **Fonte Metodológica:** O cálculo do acúmulo de matéria seca da *Brachiaria brizantha* cv. Marandu baseia-se nos **Modelos Agrometeorológicos de Acúmulo de Forragem da Embrapa Pecuária Sudeste e ESALQ/USP** (*Cruz et al., Pezzopane et al., Villa Nova et al.*).
* **Fórmula do Modelo Agrometeorológico:**
  $$GDD = \sum_{d=1}^{30} \max(0, T_{\text{méd}, d} - 15^\circ\text{C}) \times \text{Fator\_Umidade\_Solo}_d$$
  $$\text{Taxa de Acúmulo diária (kg MS/ha/dia)} = 15.0 + (GDD_d \times 0.85) \times f(\text{Umidade\_Solo}_d)$$
  $$\text{Produção MS Estimada (kg MS/ha)} = \sum \text{Taxa de Acúmulo diária}$$

### C. Ponto de Mantença, Custo da Atividade e Balanço de Arrobas (@)
1. **Taxa de Lotação ($TL$):** $TL = \frac{\text{Total UAs}}{\text{Área (ha)}}$.
2. **Linha de Mantença ($GMD = 0\text{ kg/dia}$):**
   * Exigência diária para sobrevivência: $9.0\text{ kg MS/dia por UA}$ ($2,0\%$ do peso vivo de 450 kg).
3. **Linha de Custo da Atividade ($GMD_{\text{custo}}$):**
   * Ingestão necessária para pagar os custos operacionais: $CMS_{\text{custo}} = 9.0 + (GMD_{\text{custo}} \times 6.0)\text{ kg MS/dia/UA}$.
4. **Balanço de Desempenho e Cores dos Indicadores:**
   * **Cor VERDE (Lucro Real):** $GMD_{\text{real}} > GMD_{\text{custo}}$.
   * **Cor AMARELA (Cobertura Parcial):** $0 \le GMD_{\text{real}} \le GMD_{\text{custo}}$.
   * **Cor VERMELHA (Prejuízo / Deficit):** $GMD_{\text{real}} < 0$.

---

## 3. Arquitetura de Execução via GitHub Actions

```mermaid
graph TD
    SubGraph1[Desenvolvedor / Usuário Push] --> Action1[GitHub Action: CI Test Suite .github/workflows/ci.yml]
    SubGraph1 --> Action2[GitHub Action: Deploy Pages .github/workflows/deploy-pages.yml]
    Action2 --> PagesURL[Navegador: GitHub Pages Dashboard Online]
    
    SubGraph2[Execução Manual via Workflow Dispatch] --> Action3[GitHub Action: .github/workflows/ssd-simulation-action.yml]
    Action3 --> ScriptRun[Executa run_action.py com Python & LangGraph]
    ScriptRun --> OpenMeteo[API Open-Meteo GDD Clima]
    ScriptRun --> Gemma4[API Google AI Studio Gemma 4]
    ScriptRun --> SummaryReport[Relatório Markdown em Job Summary]
```

---

## 4. Especificação dos Workflows do GitHub Actions

| Arquivo do Workflow | Gatilho (Trigger) | Função / Ação Executada |
| :--- | :--- | :--- |
| **`.github/workflows/ci.yml`** | Push / Pull Request em `main` | Executa a suíte de testes unitários `unittest` garantindo que as regras do LangGraph estão corretas. |
| **`.github/workflows/deploy-pages.yml`** | Push em `main` ou Manual | Constrói e publica o Dashboard estático no **GitHub Pages** (dispensando hosting local). |
| **`.github/workflows/ssd-simulation-action.yml`** | `workflow_dispatch` (Manual) | Executa o motor LangGraph via container Python no GitHub Actions recebendo inputs (`area_ha`, `num_animals_ua`, `municipality`, `cost_gmd`) e gera um relatório Markdown completo. |
