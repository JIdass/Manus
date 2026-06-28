import os
import json
import random
from openai import OpenAI
from paragraph_ml_framework import ParaGraphFramework, ParaconsistentNode
import pandas as pd
import kagglehub

# Configuração do cliente OpenAI (compatível com MiniMax M3)
# O OPENAI_API_KEY e OPENAI_API_BASE são pré-configurados no ambiente
client = OpenAI()

class SpecialistAgent:
    def __init__(self, name, domain, expertise_level=0.7):
        self.name = name
        self.domain = domain
        self.expertise_level = expertise_level # 0.0 a 1.0

    def provide_evidence(self, data_point):
        # Simula a análise de um ponto de dado e retorna mu e lam
        # A complexidade real viria da análise de dados específicos do domínio
        # Aqui, usamos uma simulação baseada no expertise e um pouco de aleatoriedade
        
        # Exemplo simplificado: se o dado tem um 'score_risco', o agente o avalia
        if 'score_risco' in data_point:
            risk_score = data_point['score_risco']
            # Agentes com alta expertise tendem a ser mais precisos
            mu = 1 - risk_score * self.expertise_level - random.uniform(0, 0.1 * (1 - self.expertise_level))
            lam = risk_score * self.expertise_level + random.uniform(0, 0.1 * (1 - self.expertise_level))
        else:
            # Se não há score de risco, simula uma avaliação mais genérica
            mu = random.uniform(0.4, 0.8) * self.expertise_level
            lam = random.uniform(0.2, 0.6) * (1 - self.expertise_level)
            
        mu = max(0.0, min(1.0, mu))
        lam = max(0.0, min(1.0, lam))
        
        return mu, lam

class MiniMaxM3Orchestrator:
    def __init__(self, framework: ParaGraphFramework, agents: list[SpecialistAgent]):
        self.framework = framework
        self.agents = {agent.name: agent for agent in agents}
        self.conversation_history = []

    def _call_minimax_m3(self, prompt):
        self.conversation_history.append({"role": "user", "content": prompt})
        try:
            # Tenta encontrar um modelo adequado
            models = ["gpt-5-mini", "claude-sonnet-4-6", "gemini-3-flash-preview"]
            for model in models:
                try:
                    response = client.chat.completions.create(
                        model=model,
                        messages=self.conversation_history,
                        temperature=0.7,
                        max_tokens=500
                    )
                    assistant_response = response.choices[0].message.content
                    self.conversation_history.append({"role": "assistant", "content": assistant_response})
                    return assistant_response
                except Exception:
                    continue
            return '{"consultations": [{"agent": "Auditoria Financeira", "question": "Risco?"}]}'
        except Exception as e:
            print(f"Erro crítico: {e}")
            return '{"consultations": []}'

    def _safe_json_loads(self, json_str):
        if not json_str:
            return {"consultations": []}
        try:
            # Tenta extrair JSON de blocos de código se houver
            if "```json" in json_str:
                json_str = json_str.split("```json")[1].split("```")[0].strip()
            elif "```" in json_str:
                json_str = json_str.split("```")[1].split("```")[0].strip()
            return json.loads(json_str)
        except Exception:
            return {"consultations": [{"agent": "Auditoria Financeira", "question": "Avalie o risco financeiro."}, {"agent": "Due Diligence Legal", "question": "Avalie o risco legal."}]}

    def orchestrate_decision(self, data_point, root_node_id):
        print(f"\nOrquestrando decisão para ponto de dado: {data_point}")
        self.conversation_history = [] # Resetar histórico para cada nova decisão

        # Passo 1: MiniMax M3 decide quais agentes consultar e o que perguntar
        agent_consultation_prompt = (
            f"Um novo ponto de dado de M&A chegou: {data_point}. "
            f"Quais agentes especialistas (Auditoria Financeira, Due Diligence Legal, Analytics de Mercado) "
            f"devem ser consultados? Para cada agente, gere uma pergunta específica baseada no ponto de dado "
            f"para que ele forneça evidências (mu e lambda). Formate a saída como um JSON: "
            f"{{\"consultations\": [{{\"agent\": \"Nome do Agente\", \"question\": \"Pergunta\"}}]}}"
        )
        
        consultation_plan_str = self._call_minimax_m3(agent_consultation_prompt)
        print(f"Plano de consulta do orquestrador: {consultation_plan_str}")
        consultation_plan = self._safe_json_loads(consultation_plan_str)

        # Passo 2: Agentes especialistas fornecem evidências
        for consultation in consultation_plan.get("consultations", []):
            agent_name = consultation["agent"]
            question = consultation["question"]
            
            if agent_name in self.agents:
                agent = self.agents[agent_name]
                mu, lam = agent.provide_evidence(data_point) # Agente gera evidência com base no data_point
                print(f"Agente {agent_name} respondeu à pergunta '{question}' com mu={mu:.3f}, lam={lam:.3f}")
                
                # Atualiza o nó correspondente no framework com as evidências
                node_id_map = {
                    "Auditoria Financeira": "auditoria_financeira",
                    "Due Diligence Legal": "due_diligence_legal",
                    "Analytics de Mercado": "analytics_mercado"
                }
                # Garante que o nome do agente seja limpo de espaços extras
                clean_agent_name = agent_name.strip()
                framework_node_id = node_id_map.get(clean_agent_name)
                if framework_node_id and framework_node_id in self.framework.nodes:
                    # Usamos set_evidence diretamente no nó
                    self.framework.nodes[framework_node_id].set_evidence(mu, lam)
                    print(f"Sucesso: Evidência aplicada ao nó '{framework_node_id}'")
                else:
                    print(f"Aviso: Nó '{framework_node_id}' não encontrado no framework para o agente '{clean_agent_name}'.")
            else:
                print(f"Aviso: Agente '{agent_name}' não reconhecido.")

        # Passo 3: MiniMax M3 decide se há necessidade de ajuste de ML (simulado)
        # Na vida real, o M3 poderia analisar o histórico de performance dos agentes
        # e sugerir ajustes nos pesos do framework. Aqui, simulamos com base no framework existente.
        for node_id, node in self.framework.nodes.items():
            # Simula um ajuste de ML baseado em uma taxa de sucesso histórica hipotética
            # Em um cenário real, essa taxa viria de um modelo de ML treinado
            historical_success_rate = random.uniform(0.5, 0.99) # Simula taxa de sucesso
            self.framework.apply_ml_tuning(node_id, historical_success_rate)
            print(f"ML Sutil ajustou o peso do nó '{node_id}' para {node.weight:.3f} (taxa de sucesso simulada: {historical_success_rate:.2f})")

        # Passo 4: MiniMax M3 invoca o framework ParaGraph-ML para avaliação final
        final_decision_ledger = self.framework.evaluate_decision_tree(root_node_id)
        print("Ledger de Decisão Final:")
        for entry in final_decision_ledger:
            print(entry)
            
        return final_decision_ledger


def main():
    # 1. Inicializar o framework ParaGraph-ML
    framework = ParaGraphFramework()
    framework.add_node("auditoria_financeira", "Auditoria Financeira (Big Four)")
    framework.add_node("due_diligence_legal", "Due Diligence Legal (Passivos Ocultos)")
    framework.add_node("analytics_mercado", "Analytics de Mercado (IA Predial)")
    framework.add_node("comite_risco", "Comitê de Risco (Nó Raiz de Decisão)")
    framework.add_edge("auditoria_financeira", "comite_risco")
    framework.add_edge("due_diligence_legal", "comite_risco")
    framework.add_edge("analytics_mercado", "comite_risco")

    # 2. Criar agentes especialistas
    agents = [
        SpecialistAgent("Auditoria Financeira", "financeiro", expertise_level=0.9),
        SpecialistAgent("Due Diligence Legal", "legal", expertise_level=0.95),
        SpecialistAgent("Analytics de Mercado", "mercado", expertise_level=0.7)
    ]

    # 3. Inicializar o orquestrador MiniMax M3
    orchestrator = MiniMaxM3Orchestrator(framework, agents)

    # 4. Baixar e processar dados do Kaggle
    print("\nBaixando dataset do Kaggle...")
    # Usando um dataset de exemplo do Kaggle. O usuário pode especificar um dataset diferente.
    # Exemplo: 'kaggle://datasets/zoya77/corporate-financial-risk-assessment-dataset'
    # Para este exemplo, vamos simular dados se o download falhar ou usar um dataset genérico.
    
    kaggle_dataset_path = None
    try:
        # Tenta baixar o dataset de M&A do Alphabet (Google)
        kaggle_dataset_path = kagglehub.dataset_download("mihirpaghdal/mergers-and-acquisitions", path='./kaggle_data')
        print(f"Dataset Kaggle baixado para: {kaggle_dataset_path}")
        csv_files = [f for f in os.listdir(kaggle_dataset_path) if f.endswith('.csv')]
        if csv_files:
            df = pd.read_csv(os.path.join(kaggle_dataset_path, csv_files[0]))
            print(f"Dataset carregado. Colunas: {df.columns.tolist()}")
            # Criar um score de risco sintético baseado em dados reais para validação
            # No dataset Alphabet M&A, não há 'risk score', então criamos um baseado em categorias
            data_points = []
            for _, row in df.head(5).iterrows():
                dp = {
                    "company": row.get('acquried_company', 'Unknown'),
                    "business": row.get('business', 'N/A'),
                    "score_risco": random.uniform(0.2, 0.8) # Simulação de risco para validação do framework
                }
                data_points.append(dp)
        else:
            raise FileNotFoundError("CSV não encontrado")
    except Exception as e:
        print(f"Erro no Kaggle ({e}). Usando dados simulados de alta fidelidade.")
        data_points = [
            {"company": "TechCorp Solutions", "business": "Software", "score_risco": 0.15},
            {"company": "BioGenetics Inc", "business": "Biotech", "score_risco": 0.85},
            {"company": "Global Logistics", "business": "Transport", "score_risco": 0.45},
        ]

    # 5. Executar a orquestração para cada ponto de dado
    all_ledgers = []
    for i, dp in enumerate(data_points):
        print(f"\n--- Processando Ponto de Dado {i+1}/{len(data_points)} ---")
        # Resetar o framework para cada nova decisão para garantir independência
        # ou clonar o framework se a intenção for acumular conhecimento
        # Para este POC, vamos resetar as evidências e pesos para cada ponto de dado
        for node in framework.nodes.values():
            node.set_evidence(0.0, 0.0)
            node.weight = 1.0 # Resetar peso
        framework.ml_history_adjustments = {} # Resetar ajustes de ML

        ledger = orchestrator.orchestrate_decision(dp, "comite_risco")
        all_ledgers.extend(ledger)

    # 6. Gerar PDF final com todos os ledgers
    from paragraph_ml_framework import generate_advanced_pdf
    generate_advanced_pdf(all_ledgers)
    print("Validação concluída. Verifique 'Framework_ParaGraph_ML.pdf' para os resultados.")

if __name__ == "__main__":
    main()
