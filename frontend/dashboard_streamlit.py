import streamlit as st
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import os
from components.chat_popup_gemini import render_chat_popup, render_chat_sidebar

st.set_page_config(
    page_title="Sistema de Gestão de Saúde",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personalizado para melhorar a aparência
st.markdown("""
<style>
    .main-header {
        font-size: 3rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
        font-weight: bold;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .sidebar .sidebar-content {
        background-color: #f8f9fa;
    }
    .stAlert {
        border-radius: 0.5rem;
    }
</style>
""", unsafe_allow_html=True)

def conectar_banco():
    """
    Conecta ao banco de dados DuckDB em modo somente leitura
    """
    try:
        db_path = "saude.db"
        if not os.path.exists(db_path):
            st.error(f"❌ Banco de dados não encontrado: {db_path}")
            return None
        
        conn = duckdb.connect(db_path, read_only=True)
        return conn
    except Exception as e:
        st.error(f"❌ Erro ao conectar ao banco: {str(e)}")
        return None

def carregar_dados_medicos(conn):
    """
    Carrega dados de alocação de médicos
    """
    try:
        query = """
        SELECT 
            medico_codigo,
            medico_nome,
            especialidade,
            medico_cidade_codigo,
            medico_cidade_nome,
            hospital_codigo,
            hospital_nome,
            hospital_cidade_codigo,
            hospital_cidade_nome,
            distancia_km,
            mesma_cidade,
            leitos_totais,
            rank_alocacao,
            data_alocacao,
            status_alocacao
        FROM fct_medico_alocacao
        WHERE status_alocacao = 'ativo'
        """
        # Converte a conexão DuckDB para string URI
        return conn.execute(query).df()
    except Exception as e:
        st.error(f"❌ Erro ao carregar dados de médicos: {str(e)}")
        return pd.DataFrame()

def carregar_dados_pacientes(conn):
    """
    Carrega dados de alocação de pacientes
    """
    try:
        query = """
        SELECT 
            paciente_codigo,
            paciente_nome,
            cpf,
            cid10,
            prioridade,
            paciente_cidade_codigo,
            paciente_cidade_nome,
            hospital_codigo,
            hospital_nome,
            hospital_cidade_codigo,
            hospital_cidade_nome,
            distancia_km,
            capacidade_disponivel,
            data_alocacao,
            status_alocacao
        FROM fct_paciente_alocacao
        WHERE status_alocacao = 'ativo'
        """
        # Converte a conexão DuckDB para string URI
        return conn.execute(query).df()
    except Exception as e:
        st.error(f"❌ Erro ao carregar dados de pacientes: {str(e)}")
        return pd.DataFrame()

def carregar_dados_hospitais(conn):
    """
    Carrega dados de hospitais
    """
    try:
        query = """
        SELECT 
            h.codigo,
            h.nome,
            h.cidade as cidade_codigo,
            h.bairro,
            h.especialidades,
            h.leitos_totais,
            m.nome as cidade_nome,
            m.latitude,
            m.longitude,
            e.uf,
            e.nome as estado_nome
        FROM raw_hospitais h
        JOIN raw_municipios m ON h.cidade = m.codigo_ibge::VARCHAR
        JOIN raw_estados e ON m.codigo_uf = e.codigo_uf
        WHERE m.latitude IS NOT NULL AND m.longitude IS NOT NULL
        """
        # Converte a conexão DuckDB para string URI
        return conn.execute(query).df()
    except Exception as e:
        st.error(f"❌ Erro ao carregar dados de hospitais: {str(e)}")
        return pd.DataFrame()

def carregar_kpis(conn):
    """
    Carrega KPIs principais do sistema
    """
    try:
        # KPI 1: Total de médicos alocados
        total_medicos = conn.execute("""
            SELECT COUNT(DISTINCT medico_codigo) as total
            FROM fct_medico_alocacao
            WHERE status_alocacao = 'ativo'
        """).fetchone()[0]
        
        # KPI 2: Total de pacientes alocados
        total_pacientes = conn.execute("""
            SELECT COUNT(DISTINCT paciente_codigo) as total
            FROM fct_paciente_alocacao
            WHERE status_alocacao = 'ativo'
        """).fetchone()[0]
        
        # KPI 3: Total de hospitais ativos
        total_hospitais = conn.execute("""
            SELECT COUNT(DISTINCT hospital_codigo) as total
            FROM fct_medico_alocacao
            WHERE status_alocacao = 'ativo'
        """).fetchone()[0]
        
        # KPI 4: Distância média de alocação
        distancia_media = conn.execute("""
            SELECT AVG(distancia_km) as media
            FROM fct_medico_alocacao
            WHERE status_alocacao = 'ativo'
        """).fetchone()[0]
        
        return {
            'total_medicos': total_medicos,
            'total_pacientes': total_pacientes,
            'total_hospitais': total_hospitais,
            'distancia_media': round(distancia_media, 2) if distancia_media else 0
        }
    except Exception as e:
        st.error(f"❌ Erro ao carregar KPIs: {str(e)}")
        return {
            'total_medicos': 0,
            'total_pacientes': 0,
            'total_hospitais': 0,
            'distancia_media': 0
        }

def criar_mapa_hospitais(df_hospitais, df_pacientes):
    """
    Cria mapa interativo com localização dos hospitais
    """
    if df_hospitais.empty:
        st.warning("⚠️ Nenhum dado de hospital disponível para o mapa")
        return
    
    # Adiciona contagem de pacientes por hospital
    df_hospitais_com_pacientes = df_hospitais.copy()
    df_hospitais_com_pacientes['pacientes_alocados'] = 0
    
    if not df_pacientes.empty:
        pacientes_por_hospital = df_pacientes.groupby('hospital_codigo').size().reset_index(name='pacientes_alocados')
        df_hospitais_com_pacientes = df_hospitais_com_pacientes.merge(
            pacientes_por_hospital, 
            left_on='codigo', 
            right_on='hospital_codigo', 
            how='left'
        )
        # Garante que a coluna existe e preenche valores nulos
        if 'pacientes_alocados_y' in df_hospitais_com_pacientes.columns:
            df_hospitais_com_pacientes['pacientes_alocados'] = df_hospitais_com_pacientes['pacientes_alocados_y'].fillna(0)
            df_hospitais_com_pacientes = df_hospitais_com_pacientes.drop('pacientes_alocados_y', axis=1)
        else:
            df_hospitais_com_pacientes['pacientes_alocados'] = df_hospitais_com_pacientes['pacientes_alocados'].fillna(0)
    
    # Cria o mapa
    fig = px.scatter_mapbox(
        df_hospitais_com_pacientes,
        lat="latitude",
        lon="longitude",
        hover_name="nome",
        hover_data={
            "cidade_nome": True,
            "leitos_totais": True,
            "pacientes_alocados": True,
            "latitude": False,
            "longitude": False
        },
        color="pacientes_alocados",
        size="leitos_totais",
        color_continuous_scale="Reds",
        size_max=20,
        zoom=10,
        height=500
    )
    
    fig.update_layout(
        mapbox_style="open-street-map",
        title="📍 Localização dos Hospitais e Pacientes Alocados",
        title_x=0.5
    )
    
    st.plotly_chart(fig, use_container_width=True)

def criar_grafico_medicos_por_hospital(df_medicos):
    """
    Cria gráfico de barras com número de médicos por hospital
    """
    if df_medicos.empty:
        st.warning("⚠️ Nenhum dado de médico disponível para o gráfico")
        return
    
    # Agrupa médicos por hospital
    medicos_por_hospital = df_medicos.groupby(['hospital_nome', 'hospital_cidade_nome']).size().reset_index(name='total_medicos')
    medicos_por_hospital = medicos_por_hospital.sort_values('total_medicos', ascending=True)
    
    # Cria o gráfico
    fig = px.bar(
        medicos_por_hospital,
        x='total_medicos',
        y='hospital_nome',
        color='hospital_cidade_nome',
        title="👨‍⚕️ Número de Médicos Alocados por Hospital",
        labels={'total_medicos': 'Número de Médicos', 'hospital_nome': 'Hospital'},
        height=400
    )
    
    fig.update_layout(
        title_x=0.5,
        yaxis={'categoryorder': 'total ascending'}
    )
    
    st.plotly_chart(fig, use_container_width=True)

def criar_grafico_pacientes_por_prioridade(df_pacientes):
    """
    Cria gráfico de pizza com distribuição de pacientes por prioridade
    """
    if df_pacientes.empty:
        st.warning("⚠️ Nenhum dado de paciente disponível para o gráfico")
        return
    
    # Agrupa pacientes por prioridade
    pacientes_por_prioridade = df_pacientes.groupby('prioridade').size().reset_index(name='total')
    pacientes_por_prioridade['prioridade_label'] = pacientes_por_prioridade['prioridade'].map({
        1: 'Baixa Prioridade',
        2: 'Média Prioridade', 
        3: 'Alta Prioridade'
    })
    
    # Cria o gráfico
    fig = px.pie(
        pacientes_por_prioridade,
        values='total',
        names='prioridade_label',
        title="🎯 Distribuição de Pacientes por Prioridade",
        color_discrete_sequence=['#ff9999', '#ffcc99', '#ff6666']
    )
    
    fig.update_layout(title_x=0.5)
    
    st.plotly_chart(fig, use_container_width=True)

def main():
    """
    Função principal do dashboard
    """
    # Título principal
    col1, col2 = st.columns([4, 1])
    with col1:
        st.markdown('<h1 class="main-header">🏥 Sistema de Gestão de Saúde</h1>', unsafe_allow_html=True)
    with col2:
        render_chat_popup()
    
    # Conecta ao banco de dados
    conn = conectar_banco()
    if conn is None:
        st.stop()
    
    # Sidebar com filtros
    st.sidebar.header("🔍 Filtros")
    
    # Carrega dados
    with st.spinner("📊 Carregando dados..."):
        df_medicos = carregar_dados_medicos(conn)
        df_pacientes = carregar_dados_pacientes(conn)
        df_hospitais = carregar_dados_hospitais(conn)
        kpis = carregar_kpis(conn)
    
    # Filtros na sidebar
    if not df_medicos.empty:
        cidades_medicos = ['Todas'] + sorted(df_medicos['medico_cidade_nome'].unique().tolist())
        cidade_selecionada = st.sidebar.selectbox("🏙️ Filtrar por Cidade", cidades_medicos)
        
        if cidade_selecionada != 'Todas':
            df_medicos = df_medicos[df_medicos['medico_cidade_nome'] == cidade_selecionada]
            df_pacientes = df_pacientes[df_pacientes['hospital_cidade_nome'] == cidade_selecionada]
            df_hospitais = df_hospitais[df_hospitais['cidade_nome'] == cidade_selecionada]
    
    # Filtro por especialidade
    if not df_medicos.empty:
        especialidades = ['Todas'] + sorted(df_medicos['especialidade'].unique().tolist())
        especialidade_selecionada = st.sidebar.selectbox("🩺 Filtrar por Especialidade", especialidades)
        
        if especialidade_selecionada != 'Todas':
            df_medicos = df_medicos[df_medicos['especialidade'] == especialidade_selecionada]
    
    # Filtro por prioridade de paciente
    if not df_pacientes.empty:
        prioridades = ['Todas'] + sorted(df_pacientes['prioridade'].unique().tolist())
        prioridade_selecionada = st.sidebar.selectbox("🎯 Filtrar por Prioridade", prioridades)
        
        if prioridade_selecionada != 'Todas':
            df_pacientes = df_pacientes[df_pacientes['prioridade'] == prioridade_selecionada]
    
    # Chat na sidebar
    render_chat_sidebar()
    
    # Seção de KPIs
    st.header("📈 Indicadores Principais")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="👨‍⚕️ Médicos Alocados",
            value=kpis['total_medicos'],
            delta=None
        )
    
    with col2:
        st.metric(
            label="🏥 Hospitais Ativos",
            value=kpis['total_hospitais'],
            delta=None
        )
    
    with col3:
        st.metric(
            label="👥 Pacientes Alocados",
            value=kpis['total_pacientes'],
            delta=None
        )
    
    with col4:
        st.metric(
            label="📏 Distância Média (km)",
            value=kpis['distancia_media'],
            delta=None
        )
    
    # Seção de visualizações
    st.header("📊 Visualizações")
    
    # Primeira linha: Mapa e gráfico de médicos
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📍 Mapa de Hospitais")
        criar_mapa_hospitais(df_hospitais, df_pacientes)
    
    with col2:
        st.subheader("👨‍⚕️ Médicos por Hospital")
        criar_grafico_medicos_por_hospital(df_medicos)
    
    # Segunda linha: Gráfico de prioridades e tabela de resumo
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("🎯 Pacientes por Prioridade")
        criar_grafico_pacientes_por_prioridade(df_pacientes)
    
    with col2:
        st.subheader("📋 Resumo por Cidade")
        if not df_pacientes.empty:
            resumo_cidade = df_pacientes.groupby('hospital_cidade_nome').agg({
                'paciente_codigo': 'count',
                'distancia_km': 'mean',
                'prioridade': lambda x: (x == 3).sum()  # Alta prioridade
            }).round(2)
            resumo_cidade.columns = ['Total Pacientes', 'Distância Média (km)', 'Alta Prioridade']
            st.dataframe(resumo_cidade, use_container_width=True)
        else:
            st.info("ℹ️ Nenhum dado disponível para resumo")
    
    # Seção de dados detalhados
    st.header("📋 Dados Detalhados")
    
    tab1, tab2, tab3 = st.tabs(["👨‍⚕️ Médicos", "👥 Pacientes", "🏥 Hospitais"])
    
    with tab1:
        if not df_medicos.empty:
            st.dataframe(df_medicos, use_container_width=True)
        else:
            st.info("ℹ️ Nenhum dado de médico disponível")
    
    with tab2:
        if not df_pacientes.empty:
            st.dataframe(df_pacientes, use_container_width=True)
        else:
            st.info("ℹ️ Nenhum dado de paciente disponível")
    
    with tab3:
        if not df_hospitais.empty:
            st.dataframe(df_hospitais, use_container_width=True)
        else:
            st.info("ℹ️ Nenhum dado de hospital disponível")
    
    # Footer
    st.markdown("---")
    st.markdown(
        "<div style='text-align: center; color: #666;'>"
        "🏥 Sistema de Gestão de Saúde - Desenvolvido para Hackathon Premiersoft Challenge"
        "</div>",
        unsafe_allow_html=True
    )
    
    # Fecha a conexão
    conn.close()

if __name__ == "__main__":
    main()
