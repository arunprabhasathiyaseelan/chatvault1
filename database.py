
import sqlite3

DATABASE_NAME = "chatvault.db"


# Connect to SQLite database
def get_db_connection():

    connection = sqlite3.connect(DATABASE_NAME)

    connection.row_factory = sqlite3.Row

    return connection


# Create database tables
def init_db():

    connection = get_db_connection()

    cursor = connection.cursor()

    # Conversations table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversations (

            id TEXT PRIMARY KEY,

            title TEXT NOT NULL,

            created_at TEXT

        )
    """)
    # Add bookmark column if it does not already exist
    cursor.execute("PRAGMA table_info(questions)")
    columns = [column["name"] for column in cursor.fetchall()]

    if "is_bookmarked" not in columns:
        cursor.execute("""
            ALTER TABLE questions
            ADD COLUMN is_bookmarked INTEGER DEFAULT 0
        """)
    # Questions and answers table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS questions (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            conversation_id TEXT NOT NULL,

            question TEXT NOT NULL,

            answer TEXT,

            category TEXT DEFAULT 'General',

            created_at TEXT,

            FOREIGN KEY (conversation_id)
            REFERENCES conversations(id)

        )
    """)

    connection.commit()

    connection.close()

    print("Database and tables created successfully!")


if __name__ == "__main__":

    init_db()

from datetime import datetime


# Insert sample questions into database
def add_sample_data():

    connection = get_db_connection()

    cursor = connection.cursor()

    conversation_id = "sample-learning"

    # Create sample conversation
    cursor.execute("""
        INSERT OR IGNORE INTO conversations
        (id, title, created_at)
        VALUES (?, ?, ?)
    """, (
        conversation_id,
        "Sample Learning Questions",
        datetime.now().isoformat()
    ))

    # Sample questions and answers
    sample_questions = [

        (
            "What is a Docker image?",
            "A Docker image is a read-only template used to create containers.",
            "Docker"
        ),

        (
            "What is a Docker container?",
            "A Docker container is an isolated running instance of a Docker image.",
            "Docker"
        ),

        (
            "What is Python?",
            "Python is a high-level, general-purpose programming language.",
            "Python"
        ),

        (
            "Explain Kubernetes architecture",
            "Kubernetes consists of a control plane and worker nodes. The control plane manages the cluster, while worker nodes run applications.",
            "Kubernetes"
        )

    ]

    for question, answer, category in sample_questions:

        # Prevent duplicate sample questions
        cursor.execute("""
            SELECT id FROM questions
            WHERE conversation_id = ? AND question = ?
        """, (conversation_id, question))

        existing = cursor.fetchone()

        if existing is None:

            cursor.execute("""
                INSERT INTO questions
                (conversation_id, question, answer, category, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                conversation_id,
                question,
                answer,
                category,
                datetime.now().isoformat()
            ))

    connection.commit()
    connection.close()

    print("Sample questions inserted successfully!")


# Retrieve all questions from database
def get_all_questions():

    connection = get_db_connection()

    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            questions.*,
            conversations.title AS conversation_title
        FROM questions
        JOIN conversations
        ON questions.conversation_id = conversations.id
        ORDER BY questions.id DESC
    """)

    questions = cursor.fetchall()

    connection.close()

    return questions

def add_question(question, answer, category):

    connection = get_db_connection()

    cursor = connection.cursor()

    conversation_id = "manual-questions"

    # Create a conversation for manually added questions
    cursor.execute("""
        INSERT OR IGNORE INTO conversations
        (id, title, created_at)
        VALUES (?, ?, ?)
    """, (
        conversation_id,
        "Manually Added Questions",
        datetime.now().isoformat()
    ))

    # Insert the question and answer
    cursor.execute("""
        INSERT INTO questions
        (conversation_id, question, answer, category, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (
        conversation_id,
        question,
        answer,
        category,
        datetime.now().isoformat()
    ))

    connection.commit()
    connection.close()

    return True
import json


def extract_message_text(content):
    """Extract readable text from ChatGPT message content."""

    if not isinstance(content, dict):
        return ""

    parts = content.get("parts", [])

    if isinstance(parts, list):
        text_parts = []

        for part in parts:
            if isinstance(part, str):
                text_parts.append(part)

            elif isinstance(part, dict):
                text_value = part.get("text")
                if isinstance(text_value, str):
                    text_parts.append(text_value)

        return "\n".join(text_parts).strip()

    text_value = content.get("text", "")

    if isinstance(text_value, str):
        return text_value.strip()

    return ""


def import_conversations(conversations):
    connection = get_db_connection()
    cursor = connection.cursor()

    imported = 0
    skipped = 0

    for conversation in conversations:

        conversation_id = str(
            conversation.get("id") or ""
        )

        title = conversation.get(
            "title", "Imported Conversation"
        )

        if not conversation_id:
            skipped += 1
            continue

        created_at = conversation.get("create_time")

        cursor.execute("""
            INSERT OR IGNORE INTO conversations
            (id, title, created_at)
            VALUES (?, ?, ?)
        """, (
            conversation_id,
            title,
            str(created_at) if created_at else ""
        ))

        mapping = conversation.get("mapping", {})

        messages = []

        for node in mapping.values():

            if not isinstance(node, dict):
                continue

            message = node.get("message")

            if not isinstance(message, dict):
                continue

            author = message.get("author", {})
            role = author.get("role")

            if role not in ("user", "assistant"):
                continue

            text = extract_message_text(
                message.get("content", {})
            )

            if not text:
                continue

            timestamp = message.get("create_time") or 0

            messages.append({
                "role": role,
                "text": text,
                "timestamp": timestamp
            })

        messages.sort(
            key=lambda item: item["timestamp"]
        )

        current_question = None
        answer_parts = []

        for message in messages:

            if message["role"] == "user":

                if current_question and answer_parts:
                    answer = "\n\n".join(answer_parts)

                    cursor.execute("""
                        SELECT id FROM questions
                        WHERE conversation_id = ?
                        AND question = ?
                        AND answer = ?
                    """, (
                        conversation_id,
                        current_question,
                        answer
                    ))

                    if cursor.fetchone() is None:
                        cursor.execute("""
                            INSERT INTO questions
                            (conversation_id, question, answer,
                             category, created_at)
                            VALUES (?, ?, ?, ?, ?)
                        """, (
                            conversation_id,
                            current_question,
                            answer,
                            "Imported",
                            ""
                        ))
                        imported += 1
                    else:
                        skipped += 1

                current_question = message["text"]
                answer_parts = []

            elif message["role"] == "assistant":

                if current_question:
                    answer_parts.append(message["text"])

        # Save the final question and answer.
        if current_question and answer_parts:

            answer = "\n\n".join(answer_parts)

            cursor.execute("""
                SELECT id FROM questions
                WHERE conversation_id = ?
                AND question = ?
                AND answer = ?
            """, (
                conversation_id,
                current_question,
                answer
            ))

            if cursor.fetchone() is None:
                cursor.execute("""
                    INSERT INTO questions
                    (conversation_id, question, answer,
                     category, created_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    conversation_id,
                    current_question,
                    answer,
                    "Imported",
                    ""
                ))
                imported += 1
            else:
                skipped += 1

    connection.commit()
    connection.close()

    return imported, skipped
def toggle_bookmark(question_id):
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE questions
        SET is_bookmarked = CASE
            WHEN is_bookmarked = 1 THEN 0
            ELSE 1
        END
        WHERE id = ?
    """, (question_id,))

    connection.commit()
    connection.close()

def get_question_by_id(question_id):
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT *
        FROM questions
        WHERE id = ?
    """, (question_id,))

    question = cursor.fetchone()
    connection.close()

    return question


def update_question(question_id, question, answer, category):
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE questions
        SET question = ?, answer = ?, category = ?
        WHERE id = ?
    """, (question, answer, category, question_id))

    connection.commit()
    connection.close()


def delete_question(question_id):
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM questions
        WHERE id = ?
    """, (question_id,))

    connection.commit()
    connection.close()
