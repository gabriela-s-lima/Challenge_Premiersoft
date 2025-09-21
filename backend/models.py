"""
Modelos de dados para o sistema de gestão de saúde
Define as estruturas das tabelas e relacionamentos no DuckDB
Atualizado para usar os dados reais do dataset
"""

from typing import Dict, List, Any
import duckdb

class HealthDataModels:
    """Classe para definir e gerenciar os modelos de dados de saúde"""
    
    def __init__(self, db_path: str = "saude.db"):
        self.db_path = db_path
        self.conn = duckdb.connect(db_path)
        self._create_tables()
    
    def _create_tables(self):
        """Cria todas as tabelas necessárias no DuckDB"""
        
        # Tabela de hospitais (estrutura real dos dados)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS hospitais (
                codigo VARCHAR(50) PRIMARY KEY,
                nome VARCHAR(255) NOT NULL,
                cidade VARCHAR(20), -- Código IBGE da cidade
                bairro VARCHAR(100),
                especialidades TEXT, -- String separada por ponto e vírgula
                leitos_totais INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Tabela de médicos (estrutura real dos dados)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS medicos (
                codigo VARCHAR(50) PRIMARY KEY,
                nome_completo VARCHAR(255) NOT NULL,
                especialidade VARCHAR(100),
                cidade VARCHAR(20), -- Código IBGE da cidade
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Tabela de estados
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS estados (
                codigo_uf INTEGER PRIMARY KEY,
                uf VARCHAR(2),
                nome VARCHAR(100),
                latitude DOUBLE,
                longitude DOUBLE,
                regiao VARCHAR(20)
            )
        """)
        
        # Tabela de municípios
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS municipios (
                codigo_ibge INTEGER PRIMARY KEY,
                nome VARCHAR(100),
                latitude DOUBLE,
                longitude DOUBLE,
                capital BOOLEAN,
                codigo_uf INTEGER,
                siafi_id INTEGER,
                ddd VARCHAR(3),
                fuso_horario VARCHAR(50),
                populacao INTEGER,
                FOREIGN KEY (codigo_uf) REFERENCES estados(codigo_uf)
            )
        """)
        
        # Tabela de pacientes (estrutura simplificada para demonstração)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS pacientes (
                id INTEGER PRIMARY KEY,
                nome VARCHAR(255) NOT NULL,
                cpf VARCHAR(14) UNIQUE NOT NULL,
                data_nascimento DATE,
                sexo VARCHAR(1),
                cidade VARCHAR(20), -- Código IBGE da cidade
                sintomas TEXT,
                cid10 VARCHAR(10),
                prioridade INTEGER DEFAULT 1, -- 1=baixa, 2=média, 3=alta
                status VARCHAR(20) DEFAULT 'aguardando', -- aguardando, alocado, atendido
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Tabela de especialidades
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS especialidades (
                id INTEGER PRIMARY KEY,
                nome VARCHAR(100) NOT NULL,
                descricao TEXT,
                cid10_relacionados TEXT[], -- Array de CIDs relacionados
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Tabela de alocação de médicos
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS medico_hospital (
                id INTEGER PRIMARY KEY,
                medico_codigo VARCHAR(50),
                hospital_codigo VARCHAR(50),
                data_inicio DATE,
                data_fim DATE,
                status VARCHAR(20) DEFAULT 'ativo', -- ativo, inativo
                carga_horaria INTEGER, -- horas por semana
                distancia_km DOUBLE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (medico_codigo) REFERENCES medicos(codigo),
                FOREIGN KEY (hospital_codigo) REFERENCES hospitais(codigo)
            )
        """)
        
        # Tabela de alocação de pacientes
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS paciente_hospital (
                id INTEGER PRIMARY KEY,
                paciente_id INTEGER,
                hospital_codigo VARCHAR(50),
                medico_codigo VARCHAR(50),
                data_alocacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                data_atendimento TIMESTAMP,
                status VARCHAR(20) DEFAULT 'alocado', -- alocado, em_atendimento, atendido
                tempo_espera_minutos INTEGER,
                distancia_km DOUBLE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (paciente_id) REFERENCES pacientes(id),
                FOREIGN KEY (hospital_codigo) REFERENCES hospitais(codigo),
                FOREIGN KEY (medico_codigo) REFERENCES medicos(codigo)
            )
        """)
        
        # Tabela de logs do sistema
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS system_logs (
                id INTEGER PRIMARY KEY,
                tipo VARCHAR(50), -- ingestao, alocacao, erro, info
                mensagem TEXT,
                dados JSON,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Tabela de KPIs
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS kpis (
                id INTEGER PRIMARY KEY,
                nome VARCHAR(100),
                valor DOUBLE,
                unidade VARCHAR(20),
                categoria VARCHAR(50), -- ocupacao, distancia, tempo, alerta
                data_calculo TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
    
    def get_table_schema(self, table_name: str) -> List[Dict[str, Any]]:
        """Retorna o schema de uma tabela específica"""
        result = self.conn.execute(f"DESCRIBE {table_name}").fetchall()
        return [{"column": row[0], "type": row[1], "null": row[2], "key": row[3]} for row in result]
    
    def get_all_tables(self) -> List[str]:
        """Retorna lista de todas as tabelas"""
        result = self.conn.execute("SHOW TABLES").fetchall()
        return [row[0] for row in result]
    
    def close(self):
        """Fecha a conexão com o banco"""
        self.conn.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

# Funções auxiliares para validação de dados
def validate_cpf(cpf: str) -> bool:
    """Valida CPF brasileiro"""
    cpf = ''.join(filter(str.isdigit, cpf))
    if len(cpf) != 11:
        return False
    
    # Verifica se todos os dígitos são iguais
    if cpf == cpf[0] * 11:
        return False
    
    # Calcula primeiro dígito verificador
    soma = sum(int(cpf[i]) * (10 - i) for i in range(9))
    resto = soma % 11
    dv1 = 0 if resto < 2 else 11 - resto
    
    # Calcula segundo dígito verificador
    soma = sum(int(cpf[i]) * (11 - i) for i in range(10))
    resto = soma % 11
    dv2 = 0 if resto < 2 else 11 - resto
    
    return cpf[9] == str(dv1) and cpf[10] == str(dv2)

def calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calcula distância entre duas coordenadas usando fórmula de Haversine"""
    import math
    
    R = 6371  # Raio da Terra em km
    
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    a = (math.sin(delta_lat/2) * math.sin(delta_lat/2) + 
         math.cos(lat1_rad) * math.cos(lat2_rad) * 
         math.sin(delta_lon/2) * math.sin(delta_lon/2))
    
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    distance = R * c
    
    return distance

def parse_especialidades(especialidades_str: str) -> List[str]:
    """Converte string de especialidades separadas por ';' em lista"""
    if not especialidades_str:
        return []
    return [esp.strip() for esp in especialidades_str.split(';') if esp.strip()]

def get_cidade_info(codigo_ibge: str, conn) -> Dict[str, Any]:
    """Obtém informações da cidade pelo código IBGE"""
    try:
        result = conn.execute("""
            SELECT m.nome, m.latitude, m.longitude, e.uf, e.nome as estado_nome
            FROM municipios m
            JOIN estados e ON m.codigo_uf = e.codigo_uf
            WHERE m.codigo_ibge = ?
        """, [int(codigo_ibge)]).fetchone()
        
        if result:
            return {
                'nome': result[0],
                'latitude': result[1],
                'longitude': result[2],
                'uf': result[3],
                'estado_nome': result[4]
            }
        return None
    except:
        return None
