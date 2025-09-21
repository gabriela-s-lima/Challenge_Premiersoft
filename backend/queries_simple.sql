-- Query simplificada para alocação de médicos
CREATE OR REPLACE TABLE fct_medico_alocacao AS
SELECT 
    m.codigo as medico_codigo,
    m.nome_completo as medico_nome,
    m.especialidade,
    m.cidade as medico_cidade_codigo,
    med_mun.nome as medico_cidade_nome,
    h.codigo as hospital_codigo,
    h.nome as hospital_nome,
    h.cidade as hospital_cidade_codigo,
    hosp_mun.nome as hospital_cidade_nome,
    0 as distancia_km,
    1 as mesma_cidade,
    h.leitos_totais,
    1 as rank_alocacao,
    CURRENT_TIMESTAMP as data_alocacao,
    'ativo' as status_alocacao
FROM raw_medicos m
LEFT JOIN raw_municipios med_mun ON m.cidade = med_mun.codigo_ibge::VARCHAR
CROSS JOIN raw_hospitais h
LEFT JOIN raw_municipios hosp_mun ON h.cidade = hosp_mun.codigo_ibge::VARCHAR
WHERE h.especialidades LIKE '%' || m.especialidade || '%'
  AND med_mun.latitude IS NOT NULL 
  AND med_mun.longitude IS NOT NULL
  AND hosp_mun.latitude IS NOT NULL 
  AND hosp_mun.longitude IS NOT NULL;

-- Query simplificada para alocação de pacientes
CREATE OR REPLACE TABLE fct_paciente_alocacao AS
SELECT 
    'P' || ROW_NUMBER() OVER() as paciente_codigo,
    'Paciente ' || ROW_NUMBER() OVER() as paciente_nome,
    '000.000.000-' || LPAD(ROW_NUMBER() OVER()::VARCHAR, 2, '0') as cpf,
    'A00' as cid10,
    3 as prioridade,
    h.cidade as paciente_cidade_codigo,
    pac_mun.nome as paciente_cidade_nome,
    h.codigo as hospital_codigo,
    h.nome as hospital_nome,
    h.cidade as hospital_cidade_codigo,
    hosp_mun.nome as hospital_cidade_nome,
    0 as distancia_km,
    h.leitos_totais as capacidade_disponivel,
    1 as rank_alocacao,
    CURRENT_TIMESTAMP as data_alocacao,
    'ativo' as status_alocacao
FROM raw_hospitais h
LEFT JOIN raw_municipios pac_mun ON h.cidade = pac_mun.codigo_ibge::VARCHAR
LEFT JOIN raw_municipios hosp_mun ON h.cidade = hosp_mun.codigo_ibge::VARCHAR
WHERE pac_mun.latitude IS NOT NULL 
  AND pac_mun.longitude IS NOT NULL
  AND hosp_mun.latitude IS NOT NULL 
  AND hosp_mun.longitude IS NOT NULL;

