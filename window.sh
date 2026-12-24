:: Backend
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
copy ..\.env.example ..\.env
pytest
uvicorn app.main:app --reload

:: Frontend (new terminal)
cd frontend
npm install
npm run dev
npm test
