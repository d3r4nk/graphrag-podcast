import json
import os

from flask import Flask, render_template, request

from backend.service import get_service
from config import EDA_DIR, PROCESSED_DIR


def create_app(service=None) -> Flask:
    app = Flask(__name__)
    app.config["SERVICE"] = service if service is not None else get_service()

    @app.get("/")
    def index():
        return render_template("index.html", status=app.config["SERVICE"].status())

    @app.get("/data")
    def data_page():
        stats_path = EDA_DIR / "eda_stats.json"
        stats = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.exists() else None
        documents_path = PROCESSED_DIR / "documents.jsonl"
        documents = []
        if documents_path.exists():
            documents = [json.loads(line) for line in documents_path.read_text(encoding="utf-8").splitlines()]
        return render_template("data.html", stats=stats, documents=documents)

    @app.get("/chunk-size")
    def chunk_size_page():
        selection_path = EDA_DIR.parent / "chunk_eval" / "selection.json"
        results_path = EDA_DIR.parent / "chunk_eval" / "results.csv"
        selection = json.loads(selection_path.read_text(encoding="utf-8")) if selection_path.exists() else None
        results = results_path.read_text(encoding="utf-8-sig") if results_path.exists() else None
        return render_template("chunk_size.html", selection=selection, results=results)

    @app.route("/ask", methods=["GET", "POST"])
    def ask():
        service_impl = app.config["SERVICE"]
        conditions = service_impl.available_conditions()
        answers = []
        question = ""
        if request.method == "POST":
            question = request.form.get("question", "").strip()
            requested = request.form.getlist("conditions")
            for condition in requested:
                if condition not in conditions:
                    continue
                try:
                    answers.append(service_impl.answer(condition, question))
                except (ConnectionError, OSError, RuntimeError, TimeoutError, ValueError) as exc:
                    from backend.service import Answer

                    answers.append(Answer(condition, question, "", error=str(exc)))
        return render_template(
            "ask.html", conditions=conditions, answers=answers, question=question
        )

    @app.get("/healthz")
    def healthz():
        return app.config["SERVICE"].status()

    return app


_application = None


def app(environ, start_response):
    global _application
    if _application is None:
        _application = create_app()
    return _application(environ, start_response)


if __name__ == "__main__":
    create_app().run(debug=True, port=int(os.environ.get("PORT", "5000")))
