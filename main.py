from fastapi import FastAPI, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from core.database import get_db, engine, Base
from models.schemas import Assignment, User

# Ensure tables are built
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Classroom Companion Dashboard API")
templates = Jinja2Templates(directory="templates")

@app.get("/", response_class=HTMLResponse)
def view_dashboard(request: Request, db: Session = Depends(get_db)):
    """Simple API view pulling real data from MySQL for monitoring views."""
    tasks = db.query(Assignment).all()
    # For a placeholder UI dashboard context injection
    return templates.TemplateResponse("dashboard.html", {"request": request, "tasks": tasks})

@app.get("/api/health")
def health_check():
    return {"status": "operational", "database": "healthy"}