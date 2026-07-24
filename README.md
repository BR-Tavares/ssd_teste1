# SSD Manejo de Pastagens — Sistema de Suporte à Decisão com LangGraph, Gemma 4 e GitHub Actions

## 1. Contexto e Fundamentação Teórica

O manejo sustentável e produtivo de pastagens de *Brachiaria brizantha* cv. Marandu exige o monitoramento constante do equilíbrio entre a oferta de forragem e a demanda do rebanho. Em sistemas intensivos de pecuária a pastureio, o manejo de pastagens comporta-se de maneira análoga ao controle de processos em linhas de fabricação e à otimização logística industrial. Cada hectare de pasto atua como uma unidade de produção de matéria-prima (matéria seca de forragem), enquanto o rebanho representa o consumidor do processo produtivo.

Este Sistema de Suporte à Decisão (SSD) didático utiliza o **LangGraph** para orquestrar regras de estado biológicas e computacionais, integrando dados climáticos (Graus-Dia Efetivos - GDD), cálculos zootécnicos de ponto de mantença e custo da atividade em GMD, e inferências de visão computacional via **Google Gemma 4 26B** (Google AI Studio) para escores corporais e fecais.

---

## 2. Conceitos Chaves e Regras de Negócio do SSD

### A. Entradas do Usuário e Definição da Carga Animal
* **Área Pastureável:** Área total em hectares ($\text{ha}$).
* **Número de Animais em UAs:** Quantidade total de Unidades Animais na propriedade ($1\text{ UA} = 450\text{ kg de peso vivo}$).
* **Município:** Localização para geocodificação e busca agrometeorológica.
* **Custo da Atividade em GMD ($GMD_{\text{custo}}$):** Ganho médio diário equivalente necessário para cobrir os custos operacionais (ex: $0.30\text{ kg/dia}$).

---

### B. Produção de Capim via Graus-Dia Efetivos (GDD) & Fonte Metodológica
* **Fonte Metodológica:** A estimativa de produção de matéria seca por hectare ($kg\text{ MS/ha}$) baseia-se nos **Modelos Agrometeorológicos de Acúmulo de Forragem da Embrapa Pecuária Sudeste e ESALQ/USP** (*Cruz et al., Pezzopane et al., Villa Nova et al.*).
* **Fórmula do Modelo Agrometeorológico:**
  $$GDD = \sum_{d=1}^{30} \max(0, T_{\text{média}, d} - 15^\circ\text{C}) \times \text{Fator\_Umidade\_Solo}_d$$
  $$\text{Taxa de Acúmulo diária (kg MS/ha/dia)} = 15.0 + (GDD_d \times 0.85) \times f(\text{Umidade\_Solo}_d)$$
  $$\text{Produção MS Estimada (kg MS/ha)} = \sum \text{Taxa de Acúmulo diária}$$
  *(onde $T_b = 15^\circ\text{C}$ é a temperatura base inferior para a forrageira tropical Brachiaria Marandu).*

---

### C. Ponto de Equilíbrio Zootécnico (Mantença), Custo da Atividade e Arrobas (@)

1. **Ponto de Mantença ($GMD = 0\text{ kg/dia}$):**
   * Exigência de Consumo de Matéria Seca (CMS) estritamente necessária para sobrevivência ($9.0\text{ kg MS/dia/UA} = 2,0\% \text{ PV}$).
   * Destacado como **linha de referência de mantença (0 kg/dia)** nos gráficos.
2. **Custo da Atividade em GMD ($GMD_{\text{custo}}$):**
   * Ingestão necessária para pagar os custos operacionais do sistema.
3. **Balanço de Arrobas (@) e Regra de Cores:**
   * $1\text{ Arroba (@)} = 30\text{ kg de ganho de peso vivo}$.
   * **VERDE (Lucro Real em @):** Ocorre somente quando o ganho real é superior ao custo da atividade ($GMD_{\text{real}} > GMD_{\text{custo}}$).
   * **AMARELO (Cobertura Parcial):** Ocorre quando o ganho cobre a mantença, mas não atinge o custo ($0 \le GMD_{\text{real}} \le GMD_{\text{custo}}$).
   * **VERMELHO (Prejuízo / Deficit):** Ocorre quando o ganho está abaixo da mantença ($GMD_{\text{real}} < 0$, perda de peso).

---

### D. Análise Visual via Agentes Gemma 4 26B (Google AI Studio)
O sistema utiliza 2 agentes de visão Gemma 4 26B configurados na aba de configurações:
1. **Escore de Condição Corporal (ECC / Score Animal):** Avalia as reservas corporais (1 a 5).
   * *Regra Didática:* Se $\text{ECC} < 3,0$ (animal magro), o sistema recomenda **Redução da Lotação** ($\Downarrow$).
2. **Escore Fecal (Score Fecal):** Bioindicador da eficiência ruminal (1 a 5).
   * *Fezes Moles/Diarreicas ($\le 2$):* Passagem ruminal rápida / excesso de lotação. Recomenda **Redução da Lotação** ($\Downarrow$).
   * *Fezes Firmes/Ideais ($3$):* Estabilidade digestiva. Sem penalidade.

---

## 3. Execução Serverless e CI/CD com GitHub Actions

Em vez de depender de um servidor local hospedado manualmente, o projeto está estruturado para execução e deploy automatizado através do **GitHub Actions**:

### A. Deploy do Dashboard no GitHub Pages (`.github/workflows/deploy-pages.yml`)
- Ao fazer push para a branch `main`, o GitHub Actions constrói e publica o Dashboard estático no **GitHub Pages**.
- A interface roda 100% no navegador e conecta-se diretamente às APIs públicas (Open-Meteo para clima GDD e Google AI Studio para o Gemma 4 26B).

### B. Execução da Simulação via GitHub Actions (`.github/workflows/ssd-simulation-action.yml`)
- Você pode executar a simulação diretamente na aba **Actions** do seu repositório no GitHub:
  1. Vá até a aba **Actions** -> Selecione **Executar Simulação SSD (GitHub Action Manual)**.
  2. Clique em **Run workflow** e informe os parâmetros: `area_ha`, `num_animals_ua`, `municipality` e `cost_gmd`.
  3. Adicione a chave de API do Google AI Studio como Secret do repositório (`GEMINI_API_KEY`) ou informe no input.
  4. O workflow executará o motor de estados LangGraph em Python e gerará o relatório técnico completo no resumo da Action (*Job Summary*).

### C. Testes Automáticos Contínuos (`.github/workflows/ci.yml`)
- A cada commit ou Pull Request, o GitHub Actions executa automaticamente a suíte de testes unitários (`unittest`) validando o cálculo de GDD, mantença e decisões do grafo.

---

## 4. Estrutura do Grafo de Estados (LangGraph)

```
[Início: Entradas (Área, UAs, Município, Custo GMD)]
                │
                ▼
      [Nó 1: Coleta Climática Open-Meteo & Modelo Embrapa] (GDD e Capim kg MS/ha)
                │
                ▼
   ┌────────────┴────────────┐
   │ Gemma 4 26B (AI Studio) │ (Prompts Customizáveis)
   ├─────────────────────────┤
   │ Nó 2A: Visão ECC        │
   │ Nó 2B: Visão Fecal      │
   └────────────┬────────────┘
                │
                ▼
  [Nó 3: Balanço de Mantença & Custo em GMD]
                │
                ▼
   [Nó 4: Motor de Decisão & Setas Orientadas de Ação]
   ├── Comparação: TL vs CS (Gauge Operational)
   ├── Cálculo de Arrobas: VERDE (> Custo) / AMARELO (> Mantença) / VERMELHO (< Mantença)
   ├── Sparklines de Scores (ECC e Fecal)
   └── Avaliação Didática: ECC < 3 OU Fecal <= 2 OU TL > CS -> REDUZIR LOTAÇÃO (Seta Down)
                │
                ▼
   [Nó 5: Síntese de Diagnóstico no Dashboard / Relatório GitHub Actions]
```
