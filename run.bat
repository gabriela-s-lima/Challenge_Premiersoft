@echo off
echo 🏥 Sistema de Gestão de Saúde - Premiersoft Challenge
echo ====================================================
echo.

echo 🚀 Iniciando sistema...
docker-compose --file docker/docker-compose.yml up dashboard

echo.
echo ✅ Sistema finalizado!
pause
