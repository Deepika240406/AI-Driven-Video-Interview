cd ai-driven-secure-video-interview-assessment
cd backend
 venv\Scripts\activate  
Terminal 1-Docker/PostgreSQL
cd "C:\Users\PADMA DEEPIKA\Downloads\arena_ai_project\ai-driven-secure-video-interview-assessment"
docker compose up db -d
docker ps

Terminal 2 — Backend
cd "C:\Users\PADMA DEEPIKA\Downloads\arena_ai_project\ai-driven-secure-video-interview-assessment\backend"
.\venv\Scripts\Activate.ps1
alembic upgrade head
uvicorn app.main:asgi_app --reload --host 127.0.0.1 --port 8000

Terminal 3 — Frontend
cd "C:\Users\PADMA DEEPIKA\Downloads\arena_ai_project\ai-driven-secure-video-interview-assessment\frontend"
npm run dev

Terminal 4 — Electron Proctor (if needed)
cd "C:\Users\PADMA DEEPIKA\Downloads\arena_ai_project\ai-driven-secure-video-interview-assessment\electron_proctor"
npm start
