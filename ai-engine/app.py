from flask import Flask, request, jsonify
from werkzeug.utils import secure_filename
import os
import PyPDF2
from keybert import KeyBERT
from groq import Groq
from dotenv import load_dotenv
import logging
from datetime import datetime
from flask_expects_json import expects_json
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Load environment variables
load_dotenv()

# Initialize logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('syllabus_processor.log'),
        logging.StreamHandler()
    ]
)

# Initialize Flask app
app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize services with error handling
try:
    # Initialize Groq client (simplified initialization)
    groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    logging.info("Groq client initialized successfully")
except Exception as e:
    logging.error(f"Failed to initialize Groq client: {str(e)}")
    raise

try:
    kw_model = KeyBERT()
    logging.info("KeyBERT model loaded successfully")
except Exception as e:
    logging.error(f"Failed to initialize KeyBERT: {str(e)}")
    raise

# Rate limiting
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

# Request logging middleware
@app.before_request
def log_request():
    logging.info(f"Incoming request: {request.method} {request.path}")

@app.after_request
def log_response(response):
    logging.info(f"Response status: {response.status_code}")
    return response

# JSON schemas for validation
questions_schema = {
    "type": "object",
    "properties": {
        "topics": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 1
        }
    },
    "required": ["topics"]
}

hint_schema = {
    "type": "object",
    "properties": {
        "question": {"type": "string", "minLength": 10},
        "topic": {"type": "string", "minLength": 3}
    },
    "required": ["question", "topic"]
}

# Constants
GROQ_MODEL = "llama3-70b-8192"
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

@app.route("/extract-topics", methods=["POST"])
def extract_topics():
    """Endpoint for extracting topics from uploaded PDF"""
    try:
        # Validate file upload
        if 'pdf' not in request.files:
            return jsonify({"error": "No file part"}), 400

        file = request.files['pdf']
        if file.filename == '':
            return jsonify({"error": "No selected file"}), 400

        # Validate file size
        file.seek(0, os.SEEK_END)
        file_length = file.tell()
        file.seek(0)
        if file_length > MAX_FILE_SIZE:
            return jsonify({"error": f"File too large. Max size is {MAX_FILE_SIZE/1024/1024}MB"}), 400

        # Save and process file
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        # Extract text from PDF
        text = ""
        with open(filepath, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text += page.extract_text() or ""

        if not text.strip():
            return jsonify({"error": "No text extracted from PDF"}), 400

        # Extract keywords
        keywords = kw_model.extract_keywords(
            text,
            keyphrase_ngram_range=(1, 3),
            stop_words='english',
            top_n=10
        )
        topics = [kw[0] for kw in keywords]

        # Clean up
        os.remove(filepath)

        return jsonify({"topics": topics})

    except Exception as e:
        logging.error(f"Error in extract_topics: {str(e)}")
        return jsonify({"error": "Internal server error"}), 500

@app.route("/generate-questions", methods=["POST"])
@expects_json(questions_schema)
@limiter.limit("10 per minute")
def generate_questions():
    """Endpoint for generating questions from topics"""
    try:
        data = request.get_json()
        topics = data.get("topics", [])[:10]  # Limit to 10 topics

        generated = []
        for topic in topics:
            try:
                prompt = f"""
                Generate 3 high-quality questions about '{topic}':
                1. A multiple-choice question with 4 options (mark correct answer with *)
                2. A short answer question
                3. An essay-style question

                Format as:
                1. [MCQ] Question text
                Options:
                - A) Option 1
                - B) Option 2
                - C) Option 3
                - D) Option 4*
                2. [Short] Question text
                3. [Essay] Question text
                """

                chat_completion = groq_client.chat.completions.create(
                    messages=[
                        {
                            "role": "system",
                            "content": "You are an expert educator creating exam questions."
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    model=GROQ_MODEL,
                    temperature=0.7,
                    max_tokens=800
                )

                generated.append({
                    "topic": topic,
                    "questions": chat_completion.choices[0].message.content
                })

            except Exception as e:
                logging.error(f"Error generating questions for {topic}: {str(e)}")
                generated.append({
                    "topic": topic,
                    "error": str(e),
                    "questions": None
                })

        return jsonify(generated)

    except Exception as e:
        logging.error(f"Error in generate_questions: {str(e)}")
        return jsonify({"error": "Internal server error"}), 500

@app.route("/generate-hint", methods=["POST"])
@expects_json(hint_schema)
@limiter.limit("30 per minute")
def generate_hint():
    """Endpoint for generating study hints"""
    try:
        data = request.get_json()
        question = data.get("question", "")
        topic = data.get("topic", "")

        prompt = f"""
        Provide a helpful study hint (1-2 sentences) for this question about {topic}:
        Question: {question}
        The hint should:
        - Guide without giving the answer
        - Suggest thinking strategies
        - Be concise and actionable
        """

        chat_completion = groq_client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": "You are a helpful study assistant."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            model=GROQ_MODEL,
            temperature=0.5,
            max_tokens=100
        )

        hint = chat_completion.choices[0].message.content.strip()
        return jsonify({"hint": hint})

    except Exception as e:
        logging.error(f"Error in generate_hint: {str(e)}")
        return jsonify({
            "error": "Failed to generate hint",
            "hint": "Break the question into smaller parts and analyze each component."
        }), 500

@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Endpoint not found"}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({"error": "Internal server error"}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)