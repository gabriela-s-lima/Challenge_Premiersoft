# Sistema de Gestão de Saúde - Premiersoft Challenge
Write-Host "🏥 Sistema de Gestão de Saúde - Premiersoft Challenge" -ForegroundColor Green
Write-Host "====================================================" -ForegroundColor Green
Write-Host ""

Write-Host "🚀 Iniciando sistema..." -ForegroundColor Yellow
docker-compose --file docker/docker-compose.yml up dashboard

Write-Host ""
Write-Host "✅ Sistema finalizado!" -ForegroundColor Green
