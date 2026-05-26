import os
import json
import datetime
from dotenv import load_dotenv

from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from groq import Groq

from core.database import SessionLocal, init_db
from models.schemas import User, Assignment

# Load keys from environment configuration
load_dotenv()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Initialize API Engines
groq_client = Groq(api_key=GROQ_API_KEY)
init_db()  # Ensure database structures are instantiated

print("🤖 Classroom Companion Bot initialized. Listening for commands...")

# ───────────────────────────────────────────────────────────────────────
# 1. CORE REGISTRATION PIPELINE
# ───────────────────────────────────────────────────────────────────────
async def register_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Registers a user profile natively into the MySQL system layout."""
    user_id = update.effective_user.id
    args = context.args

    if len(args) < 2:
        await update.message.reply_text(
            "⚠️ **Format Error!**\nUse: `/register [teacher|student] [Your Full Name]`\n\n"
            "Example: `/register student Anil kumar`",
            parse_mode="Markdown"
        )
        return

    role = args[0].lower()
    full_name = " ".join(args[1:])

    if role not in ["teacher", "student"]:
        await update.message.reply_text("⚠️ Role specification must be either `teacher` or `student`.")
        return

    db = SessionLocal()
    try:
        # Check if the user already exists
        existing_user = db.query(User).filter(User.telegram_id == str(user_id)).first()
        if existing_user:
            await update.message.reply_text(
                f"ℹ️ Your account is already registered as a **{existing_user.role.upper()}** "
                f"under the name **{existing_user.name}**.",
                parse_mode="Markdown"
            )
            return

        # Commit new user profile instance
        new_user = User(telegram_id=str(user_id), name=full_name, role=role)
        db.add(new_user)
        db.commit()

        await update.message.reply_text(
            f"🎉 **Registration Successful!**\n"
            f"👤 **Name:** {full_name}\n"
            f"🔑 **Assigned Role:** {role.upper()}\n\n"
            f"The system can now dynamically route curriculum analytics to your workspace.",
            parse_mode="Markdown"
        )
    except Exception as e:
        print(f"❌ Registration database failure: {e}")
        await update.message.reply_text("❌ A critical database mapping conflict occurred. Please contact admin.")
    finally:
        db.close()

# ───────────────────────────────────────────────────────────────────────
# 2. CHAT TEXT ROUTER (TEACHER ENGINE VS. STUDENT ENGINE)
# ───────────────────────────────────────────────────────────────────────
async def handle_incoming_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Intercepts natural text streams and routes them through the Groq AI analytical matrix."""
    sender_tg_id = str(update.effective_user.id)
    user_message = update.message.text

    db = SessionLocal()
    try:
        # Identify sender identity profile
        user_profile = db.query(User).filter(User.telegram_id == sender_tg_id).first()

        if not user_profile:
            await update.message.reply_text(
                "👋 Welcome to Classroom Companion! Before sending logs, please register:\n"
                "`/register [role] [Your Name]`",
                parse_mode="Markdown"
            )
            return

        # Route text handling based on role
        if user_profile.role == "teacher":
            await process_teacher_intent(update, context, db, user_message)
        elif user_profile.role == "student":
            await process_student_intent(update, context, db, user_profile, user_message)

    except Exception as general_err:
        print(f"❌ Core processing runtime exception: {general_err}")
        await update.message.reply_text("⚠️ System pipeline encountered an unexpected validation failure.")
    finally:
        db.close()

# ───────────────────────────────────────────────────────────────────────
# 3. TEACHER INTENT ENGINE (PROCESSES ASSIGNMENTS + INSTANT NOTIFICATION)
# ───────────────────────────────────────────────────────────────────────
async def process_teacher_intent(update: Update, context: ContextTypes.DEFAULT_TYPE, db, text_input: str):
    """Extracts instructional directives using Groq AI and notifies students immediately."""
    await update.message.reply_chat_action(action="typing")

    # Construct strict JSON processing blueprint for Groq AI
    system_prompt = (
        "You are an administrative AI parser. Extract the target assignment structural fields "
        "from the teacher's command. Return exactly a valid JSON object. Do not include extra text.\n\n"
        "JSON Schema specifications:\n"
        "{\n"
        '  "student_name": "string (The name of the target student, e.g. Anil kumar)",\n'
        '  "title": "string (Clear summary of task topic)",\n'
        '  "due_days_count": int (Number of days until due date, default to 3 if unmentioned)\n'
        "}"
    )

    try:
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": text_input}
            ],
            temperature=0.0,
            response_format={"type": "json_object"}
        )

        extracted_json = json.loads(response.choices[0].message.content)
        target_name = extracted_json.get("student_name")
        task_title = extracted_json.get("title")
        days_allocated = extracted_json.get("due_days_count", 3)

        # Look up target student account entry
        student_record = db.query(User).filter(
            User.role == "student", 
            User.name.like(f"%{target_name}%")
        ).first()

        if not student_record:
            await update.message.reply_text(
                f"❌ **Routing Failure:** Could not locate a registered student matching the name *'{target_name}'*.",
                parse_mode="Markdown"
            )
            return

        # Compute calculated deadline date
        calculated_deadline = datetime.datetime.now() + datetime.timedelta(days=int(days_allocated))

        # Commit task configuration to MySQL
        new_assignment = Assignment(
            student_id=student_record.id,
            title=task_title,
            deadline=calculated_deadline,
            status="assigned",
            feedback="Awaiting student progress check-in..."
        )
        db.add(new_assignment)
        db.commit()
        db.refresh(new_assignment)

        # ─── CRITICAL ADDITION: INSTANT STUDENT ALERT PIPELINE ──────────────────
        try:
            if student_record.telegram_id:
                notification_text = (
                    f"🔔 **NEW ASSIGNMENT RECEIVED** 🔔\n\n"
                    f"Hello {student_record.name},\n"
                    f"Your instructor has just assigned you a new task:\n\n"
                    f"📖 **Task:** {new_assignment.title}\n"
                    f"⏳ **Due Date:** {new_assignment.deadline.strftime('%Y-%m-%d %H:%M')}\n\n"
                    f"You can view this on your web dashboard or update your progress right here anytime!"
                )
                
                # Directly dispatch message to the student's personal account
                await context.bot.send_message(
                    chat_id=int(student_record.telegram_id), 
                    text=notification_text, 
                    parse_mode="Markdown"
                )
                print(f"🚀 [Instant Alert] Dispatched confirmation directly to {student_record.name}")
        except Exception as alert_err:
            print(f"⚠️ Non-breaking student alert dispatch error: {alert_err}")
        # ─── END OF STUDENT NOTIFICATION CODE ───────────────────────────────────

        # Confirm success to the teacher
        await update.message.reply_text(
            f"📝 **Assignment Successfully Tracked!**\n\n"
            f"👤 **Student Name:** {student_record.name}\n"
            f"📖 **Curriculum Item:** {task_title}\n"
            f"⏳ **Target Window:** Due in {days_allocated} days ({calculated_deadline.strftime('%Y-%m-%d')})\n\n"
            f"📡 *The student has been sent an instant alert in their direct messaging chat environment.*",
            parse_mode="Markdown"
        )

    except Exception as llm_err:
        print(f"❌ Groq processing or DB schema injection failure: {llm_err}")
        await update.message.reply_text("❌ System failed to map that instruction cleanly. Please refine phrasing.")

# ───────────────────────────────────────────────────────────────────────
# 4. STUDENT INTENT ENGINE (NLP PROGRESS CAPTURE)
# ───────────────────────────────────────────────────────────────────────
async def process_student_intent(update: Update, context: ContextTypes.DEFAULT_TYPE, db, student, text_input: str):
    """Processes natural student statements to evaluate tracking blockages or task completions."""
    await update.message.reply_chat_action(action="typing")

    system_prompt = (
        "Analyze this student check-in message. Classify their status state into exactly ONE option:\n"
        "1. 'completed' (if they explicitly state they are finished, done, or submitted)\n"
        "2. 'stuck' (if they mention problems, blockers, errors, bugs, or needing help)\n"
        "3. 'in_progress' (if they are currently working on it, making headway, or updating details)\n\n"
        "Return structured JSON format exactly as follows:\n"
        "{\n"
        '  "status": "completed|stuck|in_progress",\n'
        '  "extracted_feedback": "A brief clean summary sentence of their actual text situation"\n'
        "}"
    )

    try:
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": text_input}
            ],
            temperature=0.0,
            response_format={"type": "json_object"}
        )

        extracted_json = json.loads(response.choices[0].message.content)
        parsed_status = extracted_json.get("status")
        parsed_feedback = extracted_json.get("extracted_feedback")

        # Fetch the student's latest active assignment row
        latest_task = db.query(Assignment).filter(
            Assignment.student_id == student.id
        ).order_by(Assignment.id.desc()).first()

        if not latest_task:
            await update.message.reply_text("📭 You do not have any active running assignment records assigned to your profile.")
            return

        # Apply state changes to MySQL database schema
        latest_task.status = parsed_status
        latest_task.feedback = parsed_feedback
        db.commit()

        # Build clean confirmation badge responses
        emoji_map = {"completed": "✅ COMPLETED", "stuck": "🚨 STUCK / BLOCKAGE ENCOUNTERED", "in_progress": "⚡ IN PROGRESS"}
        
        await update.message.reply_text(
            f"🔄 **Workload Metrics Sync Success!**\n\n"
            f"📘 **Task Target:** {latest_task.title}\n"
            f"📊 **Assigned State:** {emoji_map.get(parsed_status, parsed_status.upper())}\n"
            f"📝 **Captured Update Note:** _\"{parsed_feedback}\"_\n\n"
            f"The central administration grid matrix has updated its visual parameters live.",
            parse_mode="Markdown"
        )

    except Exception as student_pipe_err:
        print(f"❌ Student telemetry parsing extraction failure: {student_pipe_err}")
        await update.message.reply_text("⚠️ Failed to parse status telemetry. Try stating your progress explicitly.")

# ───────────────────────────────────────────────────────────────────────
# 5. INITIALIZATION ENTRY POINT
# ───────────────────────────────────────────────────────────────────────
def main():
    """Initializes runtime handlers and spins up polling loops."""
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Commands Setup
    app.add_handler(CommandHandler("register", register_command))

    # Core message receiver handler hook
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_incoming_messages))

    # Activate operational long-polling pipeline
    app.run_polling()

if __name__ == "__main__":
    main()