import os
import json
from groq import Groq

class LLMService:
    def __init__(self):
        # Fallback handling for environmental keys
        self.api_key = os.getenv("GROQ_API_KEY")
        self.client = Groq(api_key=self.api_key) if self.api_key else None

    def analyze_message(self, message_text: str, sender_role: str):
        """
        Analyzes conversational text from Telegram and classifies the intent 
        alongside extracting relevant metadata.
        """
        if not self.client:
            return {"intent": "unknown", "reply": "LLM Service API key not configured properly."}

        system_instruction = f"""
        You are the core Intent Routing Agent for an AI-powered Classroom Companion System.
        Your job is to analyze incoming text from a user whose registered system role is: '{sender_role}'.

        Classify the message into one of these intents based on the content and role:
        1. 'create_assignment': If a teacher specifies an assignment, a target student name, and a deadline.
        2. 'student_progress': If a student provides updates on their task tracking status (e.g., 'stuck', 'completed', 'done 2 paragraphs').
        3. 'teacher_feedback': If a teacher provides feedback or evaluation on a student's submission.
        4. 'unknown': If the message doesn't cleanly match an academic system action.

        You MUST respond with a valid, raw JSON object matching these schemas exactly. Do not include markdown wraps or conversational filler.

        If intent is 'create_assignment':
        {{
            "intent": "create_assignment",
            "student_name": "Extracted target student name string",
            "title": "Extracted assignment details",
            "days_to_deadline": integer_extracted_days_or_default_3
        }}

        If intent is 'student_progress':
        {{
            "intent": "student_progress",
            "progress_status": "stuck" OR "completed" OR "in_progress",
            "extracted_notes": "A brief summary of what progress they reported"
        }}

        If intent is 'teacher_feedback':
        {{
            "intent": "teacher_feedback",
            "feedback_text": "The feedback provided by the teacher"
        }}
        """

        try:
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",  # ✅ Long-term stable flagship production model
                messages=[
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": message_text}
                ],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            return json.loads(response.choices[0].message.content)
        except Exception as e:
            print(f"Groq Parsing Engine Exception: {e}")
            return {"intent": "unknown", "error": str(e)}


ai_service = LLMService()