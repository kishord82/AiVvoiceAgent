# ============================================================
# Vaya — Shell Aliases (source this or add to ~/.zshrc)
# ============================================================

# Start all Vaya services (Docker + Voice Pipeline + Control Plane + Dashboard)
alias vaya-up='open -a Docker && echo "⏳ Waiting for Docker..." && sleep 15 && cd ~/dev/AiVvoiceAgent/docker && docker compose up -d && sleep 5 && kill -9 $(lsof -t -i :8100) 2>/dev/null; cd ~/dev/AiVvoiceAgent/services/voice-pipeline && source .venv/bin/activate && nohup python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8100 > /tmp/vaya-voice.log 2>&1 & kill -9 $(lsof -t -i :8202) 2>/dev/null; cd ~/dev/AiVvoiceAgent/services/control-plane && nohup go run cmd/server/main.go > /tmp/vaya-control.log 2>&1 & kill -9 $(lsof -t -i :3000) 2>/dev/null; cd ~/dev/AiVvoiceAgent/services/dashboard && nohup npm run dev > /tmp/vaya-dashboard.log 2>&1 & echo "✅ All Vaya services starting. Logs at /tmp/vaya-*.log"'

# Stop all Vaya services
alias vaya-down='kill -9 $(lsof -t -i :8100) $(lsof -t -i :8202) $(lsof -t -i :3000) 2>/dev/null; cd ~/dev/AiVvoiceAgent/docker && docker compose down && echo "✅ All Vaya services stopped"'

# Health check all services
alias vaya-status='echo "--- Voice Pipeline (8100) ---"; curl -s http://localhost:8100/health 2>/dev/null || echo "NOT RUNNING"; echo; echo "--- Control Plane (8202) ---"; curl -s http://localhost:8202/health 2>/dev/null || echo "NOT RUNNING"; echo; echo "--- Dashboard (3000) ---"; curl -s -o /dev/null -w "HTTP %{http_code}" http://localhost:3000 2>/dev/null || echo "NOT RUNNING"; echo'

# View logs
alias vaya-logs-voice='tail -f /tmp/vaya-voice.log'
alias vaya-logs-control='tail -f /tmp/vaya-control.log'
alias vaya-logs-dashboard='tail -f /tmp/vaya-dashboard.log'
