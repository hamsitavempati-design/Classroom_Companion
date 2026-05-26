import asyncio
import datetime
import os
from dotenv import load_dotenv
from telegram import Bot

from core.database import SessionLocal
from models.schemas import Assignment, User

load_dotenv()

# Initialize the Telegram Bot instance using your env token
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
bot = Bot(token=BOT_TOKEN)

async def check_deadlines_and_nudge():
    """Scans MySQL for upcoming assignment deadlines and alerts students."""
    print("⏰ [Scheduler] Scanning database for upcoming deadlines...")
    db = SessionLocal()
    
    try:
        now = datetime.datetime.now()
        tomorrow = now + datetime.timedelta(hours=24)

        # 1. Fetch active pending assignments
        upcoming_tasks = db.query(Assignment).filter(
            Assignment.status.in_(["assigned", "in_progress", "stuck"])
        ).all()

        for task in upcoming_tasks:
            # Calculate time remaining
            time_left = task.deadline - now
            
            # Check if deadline is within 24 hours and hasn't passed yet
            if datetime.timedelta(hours=0) < time_left <= datetime.timedelta(hours=24):
                
                # Fetch target student's Telegram ID
                student = db.query(User).filter(User.id == task.student_id).first()
                if student and student.telegram_id:
                    print(f"🔔 [Scheduler] Sending urgent nudge to {student.name} for '{task.title}'")
                    
                    try:
                        alert_message = (
                            f"⏳ **URGENT DEADLINE REMINDER** ⏳\n\n"
                            f"Hi {student.name},\n"
                            f"Your assignment **'{task.title}'** is due in less than 24 hours!\n\n"
                            f"📅 **Due Date:** {task.deadline.strftime('%Y-%m-%d %H:%M')}\n"
                            f"📊 **Current Status:** {task.status.upper()}\n\n"
                            f"Please update your progress in this chat (e.g., let me know if you are 'done' or 'stuck')!"
                        )
                        
                        # Send message asynchronously directly to student's Telegram app
                        await bot.send_message(chat_id=student.telegram_id, text=alert_message, parse_mode="Markdown")
                    except Exception as telegram_error:
                        print(f"❌ [Scheduler] Failed to send Telegram alert: {telegram_error}")
                        
    except Exception as e:
        print(f"❌ [Scheduler] Database query error: {e}")
    finally:
        db.close()

async def main():
    print("🚀 Proactive Reminder Engine Active and Running...")
    # Infinite polling loop
    while True:
        await check_deadlines_and_nudge()
        
        # For testing purposes, it checks every 60 seconds. 
        # (In production, you would change this to 3600 seconds for hourly checks)
        print("💤 [Scheduler] Sleeping for 60 seconds...")
        await asyncio.sleep(1800)

if __name__ == "__main__":
    # Start the async runtime loop
    asyncio.run(main())