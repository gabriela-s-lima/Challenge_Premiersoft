import duckdb
import pandas as pd
import os
import xml.etree.ElementTree as ET
from pathlib import Path

def processar_pacientes_xml():
    """Processa o arquivo XML de pacientes e converte para DataFrame"""
    print("🔄 Processando arquivo XML de pacientes...")
    
    try:
        # Parse do XML
        tree = ET.parse("data/pacientes.xml")
        root = tree.getroot()
        
        pacientes_data = []
        for paciente in root.findall('Paciente'):
            paciente_dict = {
                'codigo': paciente.find('Codigo').text if paciente.find('Codigo') is not None else '',
                'cpf': paciente.find('CPF').text if paciente.find('CPF') is not None else '',
                'nome_completo': paciente.find('Nome_Completo').text if paciente.find('Nome_Completo') is not None else '',
                'genero': paciente.find('Genero').text if paciente.find('Genero') is not None else '',
                'cod_municipio': paciente.find('Cod_municipio').text if paciente.find('Cod_municipio') is not None else '',
                'bairro': paciente.find('Bairro').text if paciente.find('Bairro') is not None else '',
                'convenio': paciente.find('Convenio').text if paciente.find('Convenio') is not None else '',
                'cid10': paciente.find('CID-10').text if paciente.find('CID-10') is not None else ''
            }
            pacientes_data.append(paciente_dict)
        
        df = pd.DataFrame(pacientes_data)
        print(f"✅ Processados {len(df)} pacientes do XML")
        return df
        
    except Exception as e:
        print(f"❌ Erro ao processar XML de pacientes: {str(e)}")
        return pd.DataFrame()

def iniciar_duckdb():
    """Inicia conexão com o banco de dados DuckDB"""
    print("🔄 Iniciando conexão com DuckDB...")
    db_path = "saude.db"
    conn = duckdb.connect(db_path)
    print(f"✅ Conexão estabelecida: {db_path}")
    return conn

def ingestao_e_carga(conn):
    """Realiza a ingestão e carga dos dados CSV para tabelas raw no DuckDB"""
    print("\n🔄 Iniciando processo de ingestão e carga de dados...")
    
    data_path = Path("data")
    if not data_path.exists():
        print("❌ Erro: Pasta 'data' não encontrada!")
        return
    
    arquivos_csv = {
        "medicos.csv": "raw_medicos", 
        "hospitais.csv": "raw_hospitais",
        "estados.csv": "raw_estados",
        "municipios.csv": "raw_municipios"
    }
    
    # Processa pacientes XML
    print("\n📁 Processando arquivo: pacientes.xml")
    df_pacientes = processar_pacientes_xml()
    if not df_pacientes.empty:
        print(f"   📊 Dados carregados: {len(df_pacientes)} registros, {len(df_pacientes.columns)} colunas")
        print(f"   📋 Colunas: {list(df_pacientes.columns)}")
        
        print(f"   💾 Criando tabela raw_pacientes no DuckDB...")
        conn.execute("DROP TABLE IF EXISTS raw_pacientes")
        conn.execute("CREATE TABLE raw_pacientes AS SELECT * FROM df_pacientes")
        
        resultado = conn.execute("SELECT COUNT(*) FROM raw_pacientes").fetchone()
        registros_inseridos = resultado[0]
        print(f"   ✅ Tabela raw_pacientes criada com sucesso: {registros_inseridos} registros inseridos")
    
    for arquivo, tabela in arquivos_csv.items():
        arquivo_path = data_path / arquivo
        
        print(f"\n📁 Processando arquivo: {arquivo}")
        
        # Verifica se o arquivo existe
        if not arquivo_path.exists():
            print(f"⚠️  Arquivo {arquivo} não encontrado, pulando...")
            continue
        
        try:
            # Lê o arquivo CSV com pandas
            print(f"   📖 Lendo dados do arquivo {arquivo}...")
            df = pd.read_csv(arquivo_path)
            
            print(f"   📊 Dados carregados: {len(df)} registros, {len(df.columns)} colunas")
            print(f"   📋 Colunas: {list(df.columns)}")
            
            # Cria a tabela raw no DuckDB e insere os dados
            print(f"   💾 Criando tabela {tabela} no DuckDB...")
            
            # Remove a tabela se já existir (para recriar com dados atualizados)
            conn.execute(f"DROP TABLE IF EXISTS {tabela}")
            
            # Cria a tabela e insere os dados usando pandas
            conn.execute(f"CREATE TABLE {tabela} AS SELECT * FROM df")
            
            # Verifica quantos registros foram inseridos
            resultado = conn.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()
            registros_inseridos = resultado[0]
            
            print(f"   ✅ Tabela {tabela} criada com sucesso: {registros_inseridos} registros inseridos")
            
        except Exception as e:
            print(f"   ❌ Erro ao processar {arquivo}: {str(e)}")
            continue
    
    print("\n🎉 Processo de ingestão e carga concluído!")

def verificar_tabelas_criadas(conn):
    """
    Verifica e exibe informações sobre as tabelas criadas
    
    Args:
        conn: Conexão ativa com o DuckDB
    """
    print("\n📋 Verificando tabelas criadas...")
    
    # Lista todas as tabelas
    tabelas = conn.execute("SHOW TABLES").fetchall()
    
    if not tabelas:
        print("   ⚠️  Nenhuma tabela encontrada no banco de dados")
        return
    
    print(f"   📊 Total de tabelas: {len(tabelas)}")
    
    for tabela in tabelas:
        nome_tabela = tabela[0]
        print(f"\n   🔍 Tabela: {nome_tabela}")
        
        # Conta registros na tabela
        count_result = conn.execute(f"SELECT COUNT(*) FROM {nome_tabela}").fetchone()
        total_registros = count_result[0]
        
        # Obtém informações das colunas
        columns_info = conn.execute(f"DESCRIBE {nome_tabela}").fetchall()
        
        print(f"      📈 Registros: {total_registros}")
        print(f"      📋 Colunas: {len(columns_info)}")
        
        # Exibe as primeiras colunas
        colunas = [col[0] for col in columns_info[:5]]  # Primeiras 5 colunas
        if len(columns_info) > 5:
            colunas.append("...")
        print(f"      📝 Colunas: {', '.join(colunas)}")

if __name__ == "__main__":
    """
    Função principal que executa o pipeline de dados
    """
    print("🚀 Iniciando Pipeline de Dados - Sistema de Gestão de Saúde")
    print("=" * 60)
    
    try:
        # Inicia conexão com DuckDB
        conn = iniciar_duckdb()
        
        # Realiza ingestão e carga dos dados
        ingestao_e_carga(conn)
        
        # Verifica as tabelas criadas
        verificar_tabelas_criadas(conn)
        
        print("\n" + "=" * 60)
        print("✅ Pipeline executado com sucesso!")
        
    except Exception as e:
        print(f"\n❌ Erro durante execução do pipeline: {str(e)}")
        
    finally:
        # Fecha a conexão
        if 'conn' in locals():
            conn.close()
            print("🔒 Conexão com DuckDB fechada")
