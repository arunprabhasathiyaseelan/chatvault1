import csv
import io
from flask import make_response
from flask import (
    Flask, render_template, request,
    redirect, url_for, flash
)

import json

from database import (
    init_db,
    add_sample_data,
    get_all_questions,
    add_question,
    import_conversations,
    toggle_bookmark,
    get_question_by_id,
    update_question,
    delete_question
)


app = Flask(__name__)
init_db()
add_sample_data()
app.secret_key = "chatvault-local-secret-key"



@app.route("/")
def home():
    search_query = request.args.get("q", "").strip()
    category_filter = request.args.get("category", "all")
    bookmark_filter = request.args.get("bookmarked", "0")

    all_questions = get_all_questions()

    # AI search
  if search_query:
    search_text = search_query.lower()

    questions = [
        q for q in all_questions
        if search_text in (q["question"] or "").lower()
        or search_text in (q["answer"] or "").lower()
    ]
else:
    questions = all_questions  

    # Category filter
    if category_filter != "all":
        questions = [
            q for q in questions
            if q["category"] == category_filter
        ]

    # Bookmark filter
    if bookmark_filter == "1":
        questions = [
            q for q in questions
            if q["is_bookmarked"] == 1
        ]

    # Dashboard statistics
    total_questions = len(all_questions)

    categories = set(
        q["category"] for q in all_questions
        if q["category"]
    )

    total_categories = len(categories)

    total_bookmarks = sum(
        1 for q in all_questions
        if q["is_bookmarked"] == 1
    )

    return render_template(
        "index.html",
        questions=questions,
        search_query=search_query,
        category_filter=category_filter,
        bookmark_filter=bookmark_filter,
        total_questions=total_questions,
        total_categories=total_categories,
        total_bookmarks=total_bookmarks
    )

@app.route("/add-question", methods=["POST"])
def add_new_question():

    question = request.form.get("question", "").strip()
    answer = request.form.get("answer", "").strip()
    category = request.form.get("category", "General").strip()

    if question and answer:
        add_question(question, answer, category)
        flash("Question saved successfully!", "success")

    return redirect(url_for("home"))
@app.route("/bookmark/<int:question_id>", methods=["POST"])
def bookmark_question(question_id):
    toggle_bookmark(question_id)
    return redirect(url_for("home"))

@app.route("/import", methods=["POST"])
def import_chatgpt_data():

    uploaded_file = request.files.get("file")

    if not uploaded_file or not uploaded_file.filename:
        flash("Please select a JSON file.", "error")
        return redirect(url_for("home"))

    if not uploaded_file.filename.lower().endswith(".json"):
        flash("Please upload a .json file.", "error")
        return redirect(url_for("home"))

    try:
        conversations = json.load(uploaded_file.stream)

        if not isinstance(conversations, list):
            flash("Invalid ChatGPT export format.", "error")
            return redirect(url_for("home"))

        imported, skipped = import_conversations(conversations)

        flash(
            f"Import completed! {imported} question(s) imported. "
            f"{skipped} duplicate or incomplete item(s) skipped.",
            "success"
        )

    except json.JSONDecodeError:
        flash("The uploaded file is not valid JSON.", "error")

    except Exception as error:
        flash(f"Import failed: {error}", "error")

    return redirect(url_for("home"))

# EDIT QUESTION
@app.route("/edit/<int:question_id>", methods=["GET", "POST"])
def edit_question(question_id):

    question_data = get_question_by_id(question_id)

    if question_data is None:
        flash("Question not found.", "error")
        return redirect(url_for("home"))

    if request.method == "POST":

        question = request.form.get("question", "").strip()
        answer = request.form.get("answer", "").strip()
        category = request.form.get("category", "").strip()

        if question and answer and category:
            update_question(
                question_id,
                question,
                answer,
                category
            )

            flash("Question updated successfully!", "success")
            return redirect(url_for("home"))

        flash("Please fill in all fields.", "error")

    return render_template(
        "edit_question.html",
        question=question_data
    )


# DELETE QUESTION
@app.route("/delete/<int:question_id>", methods=["POST"])
def delete_question_route(question_id):

    delete_question(question_id)

    flash("Question deleted successfully!", "success")

    return redirect(url_for("home"))

# EXPORT QUESTIONS TO CSV
@app.route("/export-csv")
def export_csv():

    questions = get_all_questions()

    output = io.StringIO()
    writer = csv.writer(output)

    # CSV column headings
    writer.writerow([
        "ID",
        "Question",
        "Answer",
        "Category",
        "Conversation",
        "Bookmarked"
    ])

    # Add database questions
    for q in questions:
        writer.writerow([
            q["id"],
            q["question"],
            q["answer"],
            q["category"],
            q["conversation_title"],
            q["is_bookmarked"]
        ])

    response = make_response("\ufeff" + output.getvalue())

    response.headers["Content-Disposition"] = (
        "attachment; filename=chatvault_questions.csv"
    )

    response.headers["Content-Type"] = "text/csv; charset=utf-8"

    return response


if __name__ == "__main__":
    init_db()
    add_sample_data()
    app.run(debug=True)