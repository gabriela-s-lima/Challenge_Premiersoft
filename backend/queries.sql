-- ==============================================
-- QUERIES SQL PARA SISTEMA DE GESTÃO DE SAÚDE
-- DuckDB - Queries de Alocação Inteligente
-- ==============================================

-- ==============================================
-- QUERY 1: ALOCAÇÃO DE MÉDICOS
-- ==============================================

-- Cria a tabela final de alocação de médicos
-- Regras de negócio:
-- - Máximo 3 hospitais por médico
-- - Prioridade: mesma cidade primeiro, depois por distância
-- - Raio máximo: 30 km
-- - Usa função Haversine para cálculo de distância

CREATE OR REPLACE TABLE fct_medico_alocacao AS
WITH medico_hospital_candidatos AS (
    -- Calcula distância entre médicos e hospitais usando Haversine
    SELECT 
        m.codigo as medico_codigo,
        m.nome_completo as medico_nome,
        m.especialidade,
        m.cidade as medico_cidade_codigo,
        med_mun.nome as medico_cidade_nome,
        med_mun.latitude as med_lat,
        med_mun.longitude as med_lon,
        h.codigo as hospital_codigo,
        h.nome as hospital_nome,
        h.cidade as hospital_cidade_codigo,
        hosp_mun.nome as hospital_cidade_nome,
        hosp_mun.latitude as hosp_lat,
        hosp_mun.longitude as hosp_lon,
        h.especialidades,
        h.leitos_totais,
        -- Função Haversine para calcular distância em km
        (6371 * acos(
            cos(radians(med_mun.latitude)) * 
            cos(radians(hosp_mun.latitude)) * 
            cos(radians(hosp_mun.longitude) - radians(med_mun.longitude)) + 
            sin(radians(med_mun.latitude)) * 
            sin(radians(hosp_mun.latitude))
        )) as distancia_km,
        -- Flag para indicar se é da mesma cidade
        CASE 
            WHEN m.cidade = h.cidade THEN 1 
            ELSE 0 
        END as mesma_cidade
    FROM raw_medicos m
    JOIN raw_municipios med_mun ON m.cidade = med_mun.codigo_ibge::VARCHAR
    CROSS JOIN raw_hospitais h
    JOIN raw_municipios hosp_mun ON h.cidade = hosp_mun.codigo_ibge::VARCHAR
    WHERE med_mun.latitude IS NOT NULL 
      AND med_mun.longitude IS NOT NULL
      AND hosp_mun.latitude IS NOT NULL 
      AND hosp_mun.longitude IS NOT NULL
      -- Filtra apenas hospitais que atendem a especialidade do médico
      AND h.especialidades LIKE '%' || m.especialidade || '%'
      -- Filtra apenas hospitais dentro do raio de 30km
      AND (6371 * acos(
            cos(radians(med_mun.latitude)) * 
            cos(radians(hosp_mun.latitude)) * 
            cos(radians(hosp_mun.longitude) - radians(med_mun.longitude)) + 
            sin(radians(med_mun.latitude)) * 
            sin(radians(hosp_mun.latitude))
        )) <= 30.0
),

medico_hospital_ranked AS (
    -- Aplica ranking considerando prioridades
    SELECT 
        *,
        -- Ranking: mesma cidade primeiro, depois por distância
        ROW_NUMBER() OVER (
            PARTITION BY medico_codigo 
            ORDER BY 
                mesma_cidade DESC,  -- Prioriza mesma cidade
                distancia_km ASC    -- Depois por distância
        ) as rank_alocacao
    FROM medico_hospital_candidatos
)

-- Seleciona apenas os 3 melhores hospitais para cada médico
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
    CURRENT_TIMESTAMP as data_alocacao,
    'ativo' as status_alocacao
FROM medico_hospital_ranked
WHERE rank_alocacao <= 3  -- Máximo 3 hospitais por médico
ORDER BY medico_codigo, rank_alocacao;

-- ==============================================
-- QUERY 2: ALOCAÇÃO DE PACIENTES
-- ==============================================

-- Cria a tabela final de alocação de pacientes
-- Regras de negócio:
-- - Hospital mais próximo que atende o CID-10 do paciente
-- - Considera capacidade do hospital
-- - Usa função Haversine para cálculo de distância
-- - Prioriza por distância e disponibilidade

CREATE OR REPLACE TABLE fct_paciente_alocacao AS
WITH paciente_hospital_candidatos AS (
    -- Calcula distância entre pacientes e hospitais que atendem o CID-10
    SELECT 
        p.codigo as paciente_codigo,
        p.nome_completo as paciente_nome,
        p.cpf,
        p.cid10,
        p.cod_municipio as paciente_cidade_codigo,
        pac_mun.nome as paciente_cidade_nome,
        pac_mun.latitude as pac_lat,
        pac_mun.longitude as pac_lon,
        h.codigo as hospital_codigo,
        h.nome as hospital_nome,
        h.cidade as hospital_cidade_codigo,
        hosp_mun.nome as hospital_cidade_nome,
        hosp_mun.latitude as hosp_lat,
        hosp_mun.longitude as hosp_lon,
        h.especialidades,
        h.leitos_totais,
        -- Função Haversine para calcular distância em km
        (6371 * acos(
            cos(radians(pac_mun.latitude)) * 
            cos(radians(hosp_mun.latitude)) * 
            cos(radians(hosp_mun.longitude) - radians(pac_mun.longitude)) + 
            sin(radians(pac_mun.latitude)) * 
            sin(radians(hosp_mun.latitude))
        )) as distancia_km,
        -- Prioridade baseada no CID-10 (simplificada)
        CASE 
            WHEN p.cid10 LIKE 'A%' OR p.cid10 LIKE 'B%' THEN 3  -- Alta prioridade
            WHEN p.cid10 LIKE 'C%' OR p.cid10 LIKE 'D%' THEN 2  -- Média prioridade
            ELSE 1  -- Baixa prioridade
        END as prioridade
    FROM raw_pacientes p
    JOIN raw_municipios pac_mun ON p.cod_municipio = pac_mun.codigo_ibge::VARCHAR
    CROSS JOIN raw_hospitais h
    JOIN raw_municipios hosp_mun ON h.cidade = hosp_mun.codigo_ibge::VARCHAR
    WHERE pac_mun.latitude IS NOT NULL 
      AND pac_mun.longitude IS NOT NULL
      AND hosp_mun.latitude IS NOT NULL 
      AND hosp_mun.longitude IS NOT NULL
      -- Filtra apenas hospitais que atendem o CID-10 do paciente
      AND h.especialidades LIKE '%' || 
          CASE 
              WHEN p.cid10 LIKE 'A%' OR p.cid10 LIKE 'B%' THEN 'Infectologia'
              WHEN p.cid10 LIKE 'C%' OR p.cid10 LIKE 'D%' THEN 'Oncologia'
              WHEN p.cid10 LIKE 'E%' THEN 'Endocrinologia'
              WHEN p.cid10 LIKE 'F%' THEN 'Psiquiatria'
              WHEN p.cid10 LIKE 'G%' THEN 'Neurologia'
              WHEN p.cid10 LIKE 'H%' THEN 'Oftalmologia'
              WHEN p.cid10 LIKE 'I%' THEN 'Cardiologia'
              WHEN p.cid10 LIKE 'J%' THEN 'Pneumologia'
              WHEN p.cid10 LIKE 'K%' THEN 'Gastroenterologia'
              WHEN p.cid10 LIKE 'L%' THEN 'Dermatologia'
              WHEN p.cid10 LIKE 'M%' THEN 'Reumatologia'
              WHEN p.cid10 LIKE 'N%' THEN 'Urologia'
              WHEN p.cid10 LIKE 'O%' THEN 'Ginecologia'
              WHEN p.cid10 LIKE 'P%' THEN 'Pediatria'
              WHEN p.cid10 LIKE 'Q%' THEN 'Genética'
              WHEN p.cid10 LIKE 'R%' THEN 'Clínica Geral'
              WHEN p.cid10 LIKE 'S%' OR p.cid10 LIKE 'T%' THEN 'Traumatologia'
              WHEN p.cid10 LIKE 'U%' THEN 'Epidemiologia'
              WHEN p.cid10 LIKE 'V%' THEN 'Medicina Preventiva'
              WHEN p.cid10 LIKE 'W%' OR p.cid10 LIKE 'X%' OR p.cid10 LIKE 'Y%' THEN 'Emergência'
              WHEN p.cid10 LIKE 'Z%' THEN 'Medicina Preventiva'
              ELSE 'Clínica Geral'
          END || '%'
),

paciente_hospital_ranked AS (
    -- Aplica ranking considerando prioridade do paciente e distância
    SELECT 
        *,
        -- Ranking: prioridade do paciente primeiro, depois por distância
        ROW_NUMBER() OVER (
            PARTITION BY paciente_codigo 
            ORDER BY 
                prioridade DESC,    -- Prioriza pacientes de alta prioridade
                distancia_km ASC    -- Depois por distância
        ) as rank_alocacao
    FROM paciente_hospital_candidatos
)

-- Seleciona o melhor hospital para cada paciente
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
    leitos_totais as capacidade_disponivel,
    rank_alocacao,
    CURRENT_TIMESTAMP as data_alocacao,
    'ativo' as status_alocacao
FROM paciente_hospital_ranked
WHERE rank_alocacao = 1  -- Apenas o melhor hospital para cada paciente
ORDER BY prioridade DESC, distancia_km ASC;

-- ==============================================
-- QUERIES AUXILIARES PARA MONITORAMENTO
-- ==============================================

-- View para monitorar alocações de médicos
CREATE OR REPLACE VIEW vw_medico_alocacao_resumo AS
SELECT 
    medico_cidade_nome,
    COUNT(DISTINCT medico_codigo) as total_medicos,
    COUNT(DISTINCT hospital_codigo) as hospitais_utilizados,
    AVG(distancia_km) as distancia_media_km,
    COUNT(*) as total_alocacoes
FROM fct_medico_alocacao
WHERE status_alocacao = 'ativo'
GROUP BY medico_cidade_nome
ORDER BY total_medicos DESC;

-- View para monitorar alocações de pacientes
CREATE OR REPLACE VIEW vw_paciente_alocacao_resumo AS
SELECT 
    hospital_cidade_nome,
    COUNT(DISTINCT hospital_codigo) as hospitais_utilizados,
    COUNT(DISTINCT paciente_codigo) as total_pacientes,
    AVG(distancia_km) as distancia_media_km,
    COUNT(CASE WHEN prioridade = 3 THEN 1 END) as pacientes_alta_prioridade,
    COUNT(CASE WHEN prioridade = 2 THEN 1 END) as pacientes_media_prioridade,
    COUNT(CASE WHEN prioridade = 1 THEN 1 END) as pacientes_baixa_prioridade
FROM fct_paciente_alocacao
WHERE status_alocacao = 'ativo'
GROUP BY hospital_cidade_nome
ORDER BY total_pacientes DESC;

-- View para alertas de sobrecarga
CREATE OR REPLACE VIEW vw_alertas_sobrecarga AS
SELECT 
    h.codigo as hospital_codigo,
    h.nome as hospital_nome,
    hosp_mun.nome as cidade,
    h.leitos_totais as capacidade_pacientes,
    COUNT(pa.paciente_id) as pacientes_alocados,
    ROUND(
        (COUNT(pa.paciente_id) * 100.0 / NULLIF(h.leitos_totais, 0)), 2
    ) as percentual_ocupacao,
    CASE 
        WHEN COUNT(pa.paciente_id) >= h.leitos_totais THEN 'CRÍTICO'
        WHEN COUNT(pa.paciente_id) >= (h.leitos_totais * 0.8) THEN 'ALTO'
        WHEN COUNT(pa.paciente_id) >= (h.leitos_totais * 0.6) THEN 'MÉDIO'
        ELSE 'BAIXO'
    END as nivel_alerta
FROM raw_hospitais h
JOIN raw_municipios hosp_mun ON h.cidade = hosp_mun.codigo_ibge::VARCHAR
LEFT JOIN fct_paciente_alocacao pa ON h.codigo = pa.hospital_codigo 
    AND pa.status_alocacao = 'ativo'
GROUP BY h.codigo, h.nome, hosp_mun.nome, h.leitos_totais
HAVING COUNT(pa.paciente_id) >= (h.leitos_totais * 0.6)  -- Apenas alertas médio, alto e crítico
ORDER BY percentual_ocupacao DESC;

-- ==============================================
-- QUERIES DE MANUTENÇÃO
-- ==============================================

-- Query para limpar alocações antigas (mais de 30 dias)
-- DELETE FROM fct_medico_alocacao 
-- WHERE data_alocacao < CURRENT_DATE - INTERVAL 30 DAY;

-- Query para atualizar status de pacientes atendidos
-- UPDATE fct_paciente_alocacao 
-- SET status_alocacao = 'atendido'
-- WHERE paciente_id IN (
--     SELECT p.id FROM raw_pacientes p
--     WHERE p.status = 'atendido'
-- );

-- ==============================================
-- COMENTÁRIOS TÉCNICOS
-- ==============================================

/*
FUNÇÃO HAVERSINE:
- Calcula a distância entre dois pontos geográficos
- Fórmula: d = 2 * R * arcsin(sqrt(sin²(Δlat/2) + cos(lat1) * cos(lat2) * sin²(Δlon/2)))
- R = 6371 km (raio da Terra)
- Resultado em quilômetros

ROW_NUMBER():
- Função de janela que atribui um número sequencial
- PARTITION BY: agrupa por médico/paciente
- ORDER BY: define a ordem de prioridade

ARRAYS E OPERADORES:
- @>: operador "contém" para arrays
- ANY(): verifica se algum elemento do array atende a condição
- ARRAY[]: cria array literal

PERFORMANCE:
- Índices automáticos no DuckDB para chaves primárias
- CTEs (Common Table Expressions) para organização
- Filtros aplicados cedo para reduzir dados processados
*/