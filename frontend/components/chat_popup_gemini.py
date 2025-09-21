import streamlit as st
import google.generativeai as genai
import json
from datetime import datetime
from typing import List, Dict, Any
import os

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "SUA_CHAVE_API_AQUI")

def configurar_gemini():
    """
    Configura a API do Gemini
    """
    if GEMINI_API_KEY == "SUA_CHAVE_API_AQUI":
        st.warning("⚠️ Chave da API do Gemini não configurada. Configure a variável GEMINI_API_KEY.")
        return False
    
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        return True
    except Exception as e:
        st.error(f"❌ Erro ao configurar Gemini: {str(e)}")
        return False

def obter_contexto_dashboard() -> str:
    """
    Obtém contexto sobre os dados do dashboard para incluir no prompt
    """
    contexto = """
    CONTEXTO DO SISTEMA DE GESTÃO DE SAÚDE:
    
    Este é um sistema de gestão de saúde que gerencia:
    - Alocação inteligente de médicos para hospitais (máximo 3 hospitais por médico, raio de 30km)
    - Alocação de pacientes para hospitais mais próximos que atendem seu CID-10
    - Monitoramento de KPIs como ocupação médica, pacientes por hospital, tempo de atendimento
    - Alertas de sobrecarga hospitalar
    
    DADOS DISPONÍVEIS:
    - Tabela fct_medico_alocacao: médicos alocados para hospitais
    - Tabela fct_paciente_alocacao: pacientes alocados para hospitais
    - Tabela raw_hospitais: informações dos hospitais
    - Tabela raw_medicos: informações dos médicos
    - Tabela raw_pacientes: informações dos pacientes
    - Tabela raw_especialidades: especialidades médicas e CIDs relacionados
    
    KPIs PRINCIPAIS:
    - Total de médicos alocados
    - Total de pacientes alocados
    - Total de hospitais ativos
    - Distância média de alocação
    - Ocupação por hospital
    - Alertas de sobrecarga
    
    REGRAS DE NEGÓCIO:
    - Médicos podem ser alocados para até 3 hospitais
    - Prioridade: mesma cidade primeiro, depois por distância (máximo 30km)
    - Pacientes são alocados para o hospital mais próximo que atende seu CID-10
    - Considera capacidade disponível dos hospitais
    - Prioriza pacientes de alta prioridade
    """
    return contexto

def gerar_resposta_gemini(pergunta: str, contexto: str) -> str:
    """
    Gera resposta usando a API do Gemini
    
    Args:
        pergunta: Pergunta do usuário
        contexto: Contexto sobre o sistema
    
    Returns:
        Resposta do Gemini
    """
    try:
        # Configura o modelo
        model = genai.GenerativeModel('gemini-pro')
        
        # Monta o prompt completo
        prompt = f"""
        {contexto}
        
        PERGUNTA DO USUÁRIO: {pergunta}
        
        INSTRUÇÕES:
        - Responda de forma clara e objetiva em português
        - Use os dados e contexto fornecidos para dar respostas precisas
        - Se a pergunta for sobre dados específicos, sugira consultar as tabelas ou visualizações do dashboard
        - Se não souber algo específico, seja honesto e sugira onde o usuário pode encontrar a informação
        - Mantenha um tom profissional mas amigável
        - Use emojis quando apropriado para tornar a resposta mais amigável
        """
        
        # Gera a resposta
        response = model.generate_content(prompt)
        return response.text
        
    except Exception as e:
        return f"❌ Erro ao gerar resposta: {str(e)}"

def inicializar_historico_chat():
    """
    Inicializa o histórico de chat na session_state
    """
    if 'chat_history' not in st.session_state:
        st.session_state.chat_history = []
    
    if 'chat_count' not in st.session_state:
        st.session_state.chat_count = 0

def adicionar_mensagem_historico(tipo: str, conteudo: str):
    """
    Adiciona uma mensagem ao histórico de chat
    
    Args:
        tipo: 'user' ou 'assistant'
        conteudo: Conteúdo da mensagem
    """
    mensagem = {
        'tipo': tipo,
        'conteudo': conteudo,
        'timestamp': datetime.now().strftime("%H:%M:%S")
    }
    st.session_state.chat_history.append(mensagem)
    st.session_state.chat_count += 1

def exibir_historico_chat():
    """
    Exibe o histórico de chat na interface
    """
    if not st.session_state.chat_history:
        st.info("💬 Olá! Sou seu assistente de IA. Como posso ajudá-lo com o sistema de gestão de saúde?")
        return
    
    # Exibe as mensagens do histórico
    for mensagem in st.session_state.chat_history:
        if mensagem['tipo'] == 'user':
            with st.chat_message("user"):
                st.write(f"**Você ({mensagem['timestamp']}):**")
                st.write(mensagem['conteudo'])
        else:
            with st.chat_message("assistant"):
                st.write(f"**Assistente IA ({mensagem['timestamp']}):**")
                st.write(mensagem['conteudo'])

def limpar_historico_chat():
    """
    Limpa o histórico de chat
    """
    st.session_state.chat_history = []
    st.session_state.chat_count = 0
    st.rerun()

def render_chat_popup():
    """
    Renderiza o pop-up de chat com IA Gemini
    """
    # Inicializa o histórico
    inicializar_historico_chat()
    
    # Botão para abrir o chat
    if st.button("🤖 Assistente IA", help="Clique para abrir o chat com IA"):
        st.session_state.chat_open = True
    
    # Pop-up do chat
    if st.session_state.get('chat_open', False):
        with st.expander("🤖 Assistente IA - Sistema de Gestão de Saúde", expanded=False):
            st.markdown("### 💬 Chat com Assistente IA")
            
            # Configuração da API
            if not configurar_gemini():
                st.stop()
            
            # Exibe o histórico
            exibir_historico_chat()
            
            # Input do usuário
            st.markdown("---")
            pergunta = st.text_input(
                "Digite sua pergunta:",
                placeholder="Ex: Quantos médicos estão alocados? Como funciona a alocação de pacientes?",
                key="chat_input"
            )
            
            # Botões de ação
            col1, col2, col3 = st.columns(3)
            
            with col1:
                if st.button("📤 Enviar", type="primary"):
                    if pergunta.strip():
                        # Adiciona pergunta ao histórico
                        adicionar_mensagem_historico('user', pergunta)
                        
                        # Obtém contexto
                        contexto = obter_contexto_dashboard()
                        
                        # Gera resposta
                        with st.spinner("🤔 Pensando..."):
                            resposta = gerar_resposta_gemini(pergunta, contexto)
                        
                        # Adiciona resposta ao histórico
                        adicionar_mensagem_historico('assistant', resposta)
                        
                        # Limpa o input
                        st.session_state.chat_input = ""
                        st.rerun()
                    else:
                        st.warning("⚠️ Por favor, digite uma pergunta.")
            
            with col2:
                if st.button("🗑️ Limpar"):
                    limpar_historico_chat()
            
            with col3:
                if st.button("❌ Fechar"):
                    st.session_state.chat_open = False
                    st.rerun()
            
            # Sugestões de perguntas
            st.markdown("---")
            st.markdown("### 💡 Sugestões de perguntas:")
            
            sugestoes = [
                "Quantos médicos estão alocados no sistema?",
                "Como funciona a alocação de pacientes?",
                "Quais hospitais têm maior ocupação?",
                "Como é calculada a distância entre médicos e hospitais?",
                "O que são os alertas de sobrecarga?",
                "Como posso filtrar os dados por cidade?",
                "Quais especialidades médicas estão disponíveis?",
                "Como interpretar os KPIs do dashboard?"
            ]
            
            for sugestao in sugestoes:
                if st.button(f"💭 {sugestao}", key=f"sugestao_{sugestao}"):
                    st.session_state.chat_input = sugestao
                    st.rerun()

def render_chat_sidebar():
    """
    Renderiza o chat na sidebar (alternativa ao pop-up)
    """
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 🤖 Assistente IA")
    
    # Inicializa o histórico
    inicializar_historico_chat()
    
    # Configuração da API
    if not configurar_gemini():
        return
    
    # Exibe histórico resumido
    if st.session_state.chat_history:
        st.sidebar.markdown("**Últimas mensagens:**")
        for mensagem in st.session_state.chat_history[-3:]:  # Últimas 3 mensagens
            if mensagem['tipo'] == 'user':
                st.sidebar.markdown(f"**Você:** {mensagem['conteudo'][:50]}...")
            else:
                st.sidebar.markdown(f"**IA:** {mensagem['conteudo'][:50]}...")
    
    # Input na sidebar
    pergunta_sidebar = st.sidebar.text_input(
        "Pergunta rápida:",
        placeholder="Digite sua pergunta...",
        key="chat_sidebar_input"
    )
    
    if st.sidebar.button("📤 Enviar", key="send_sidebar"):
        if pergunta_sidebar.strip():
            # Adiciona pergunta ao histórico
            adicionar_mensagem_historico('user', pergunta_sidebar)
            
            # Obtém contexto
            contexto = obter_contexto_dashboard()
            
            # Gera resposta
            with st.spinner("🤔 Gerando resposta..."):
                resposta = gerar_resposta_gemini(pergunta_sidebar, contexto)
            
            # Adiciona resposta ao histórico
            adicionar_mensagem_historico('assistant', resposta)
            
            # Limpa o input
            st.session_state.chat_sidebar_input = ""
            st.rerun()
    
    # Botão para limpar histórico
    if st.sidebar.button("🗑️ Limpar Chat"):
        limpar_historico_chat()

def obter_estatisticas_chat() -> Dict[str, Any]:
    """
    Retorna estatísticas do chat
    
    Returns:
        Dicionário com estatísticas
    """
    return {
        'total_mensagens': st.session_state.get('chat_count', 0),
        'mensagens_usuario': len([m for m in st.session_state.get('chat_history', []) if m['tipo'] == 'user']),
        'mensagens_ia': len([m for m in st.session_state.get('chat_history', []) if m['tipo'] == 'assistant']),
        'chat_aberto': st.session_state.get('chat_open', False)
    }

# Função principal para uso no dashboard
def main():
    """
    Função principal para teste do módulo
    """
    st.title("🤖 Teste do Chat com IA Gemini")
    
    # Renderiza o chat pop-up
    render_chat_popup()
    
    # Exibe estatísticas
    stats = obter_estatisticas_chat()
    st.markdown("### 📊 Estatísticas do Chat")
    st.json(stats)

if __name__ == "__main__":
    main()
