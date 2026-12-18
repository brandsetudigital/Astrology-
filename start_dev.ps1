# Start FastAPI Backend (port 8000) and React Vite Frontend (port 3000) in parallel PowerShell windows
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\astrology_crm_backend'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\astrology_crm_frontend'; npm run dev"
Write-Host "Started ideologyby_osho Astrology CRM:"
Write-Host "  Backend API : http://127.0.0.1:8000/api/v1/docs"
Write-Host "  Frontend UI : http://127.0.0.1:3000"
