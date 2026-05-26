import os
from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from httpcore import request
from sqlalchemy.orm import joinedload
from dotenv import load_dotenv

from core.database import SessionLocal
from models.schemas import Assignment, Attachment, User
import datetime
from uuid import uuid4

load_dotenv()

app = FastAPI(title="Classroom Companion Analytics Dashboard Engine")
templates = Jinja2Templates(directory="templates")
os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

@app.get("/", response_class=HTMLResponse)
async def root():
    return """
    <html>
      <head>
        <title>Classroom Companion</title>
        <style>
          body { font-family: Arial, sans-serif; margin: 40px; }
          h1 { color: #333; }
          .links { margin-top: 24px; }
          .links a { display: inline-block; margin-right: 16px; padding: 12px 18px; background: #1976d2; color: white; text-decoration: none; border-radius: 6px; }
          .links a:hover { background: #115293; }
        </style>
      </head>
      <body>
        <h1>Classroom Companion</h1>
        <p>Choose a dashboard to view:</p>
        <div class="links">
          <a href="/dashboard/teacher">Teacher Dashboard</a>
          <a href="/dashboard/student/1">Student Dashboard</a>
        </div>
      </body>
    </html>
    """

@app.get("/dashboard/teacher", response_class=HTMLResponse)
async def get_teacher_dashboard(request: Request):
    """Fetches all rows across students for teacher administrative review."""
    db = SessionLocal()
    try:
      all_tasks = db.query(Assignment).options(joinedload(Assignment.student), joinedload(Assignment.attachments)).order_by(Assignment.deadline.asc()).all()
      return templates.TemplateResponse("teacher.html", {"request": request, "assignments": all_tasks})
    finally:
        db.close()

@app.get("/dashboard/student/{student_id}", response_class=HTMLResponse)
async def get_student_dashboard(request: Request, student_id: int):
    """Filters data tracking metrics exclusively for an individual student."""
    db = SessionLocal()
    try:
        student_tasks = db.query(Assignment).options(joinedload(Assignment.attachments), joinedload(Assignment.student), joinedload(Assignment.teacher)).filter(Assignment.student_id == student_id).order_by(Assignment.deadline.asc()).all()
        return templates.TemplateResponse("student.html", {"request": request, "assignments": student_tasks})
    finally:
        db.close()
@app.post("/dashboard/teacher/upload/{assignment_id}")
async def upload_note(assignment_id: int, teacher_id: int = Form(...), file: UploadFile = File(...)):
    """Handle teacher file uploads for an assignment and save attachment metadata.
    Only the assignment's teacher (matching `assignment.teacher_id`) with role 'teacher' may upload."""
    db = SessionLocal()
    try:
        assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
        if not assignment:
            return RedirectResponse(url="/dashboard/teacher", status_code=303)

        # verify teacher identity and role
        teacher = db.query(User).filter(User.id == teacher_id).first()
        if not teacher or (getattr(teacher, 'role', None) != 'teacher') or (assignment.teacher_id != teacher_id):
            return HTMLResponse(content="Forbidden: only the assigned teacher may upload.", status_code=403)

        # save uploaded file
        original_name = file.filename
        ext = os.path.splitext(original_name)[1]
        stored_name = f"{uuid4().hex}{ext}"
        dest_path = os.path.join("uploads", stored_name)
        contents = await file.read()
        with open(dest_path, "wb") as f:
            f.write(contents)

        # persist attachment record
        new_att = Attachment(
            assignment_id=assignment_id,
            filename=original_name,
            stored_filename=stored_name,
            mimetype=file.content_type,
            uploaded_at=datetime.datetime.utcnow(),
        )
        db.add(new_att)
        db.commit()
    finally:
        db.close()

    return RedirectResponse(url="/dashboard/teacher", status_code=303)

if __name__ == "__main__":
    import uvicorn
    # Launches web app interface dashboard server locally on Port 8000
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)