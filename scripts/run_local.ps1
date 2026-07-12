$env:APP_MODE = "local"
$env:APP_ENV = "local"
$env:DATABASE_URL = "sqlite:///./data/demo.db"
$env:BACKEND_URL = "http://127.0.0.1:8000"

python database\seed_local.py

Write-Host "frontend: http://localhost:8501"
Write-Host "backend:  http://localhost:8000"

$backend = Start-Process `
    -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "app.backend.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" `
    -PassThru

$frontend = Start-Process `
    -FilePath "streamlit" `
    -ArgumentList "run", "app/frontend/streamlit_app.py", "--server.port", "8501" `
    -PassThru

try {
    Wait-Process -Id $backend.Id, $frontend.Id
}
finally {
    Stop-Process -Id $backend.Id, $frontend.Id -ErrorAction SilentlyContinue
}
