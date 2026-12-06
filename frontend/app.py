import json

from flask import Flask, abort, render_template, request, send_from_directory
from markdown import markdown

from backend.service import Answer, get_service
from config import EDA_DIR, EVALUATE_DIR, PORT, PROCESSED_DIR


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
                    answers.append(
                        Answer(condition, question, "", error="Điều kiện chưa khả dụng")
                    )
                    continue
                try:
                    answers.append(service_impl.answer(condition, question))
                except (ConnectionError, OSError, RuntimeError, TimeoutError, ValueError) as exc:
                    answers.append(Answer(condition, question, "", error=str(exc)))
        return render_template(
            "ask.html", conditions=conditions, answers=answers, question=question
        )

    @app.get("/graph")
    def graph_page():
        from backend.graphdb import GraphDB

        db = GraphDB()
        try:
            counts = db.execute(
                "MATCH (n) RETURN labels(n)[0] AS label, count(*) AS count ORDER BY label"
            )
            levels = db.execute(
                "MATCH (c:Community) RETURN c.paper_level AS level, count(*) AS count "
                "ORDER BY level"
            )
            relationship_count = db.execute(
                "MATCH ()-[r]->() RETURN count(r) AS count"
            )[0]["count"]
            communities = db.execute(
                "MATCH (c:Community) RETURN c.community_id AS community_id, "
                "c.paper_level AS level, c.title AS title, c.summary AS summary "
                "ORDER BY c.paper_level, c.community_id LIMIT 200"
            )
            selected_community = request.args.get("community", "").strip()
            graph_nodes, graph_edges = [], []
            if selected_community:
                graph_rows = db.execute(
                    "MATCH (c:Community {community_id: $community})<-[:IN_COMMUNITY]-(e:Entity) "
                    "WITH c, collect(e)[0..150] AS nodes "
                    "UNWIND nodes AS e "
                    "OPTIONAL MATCH (e)-[r:RELATED]-(other:Entity)-[:IN_COMMUNITY]->(c) "
                    "WHERE other IN nodes "
                    "RETURN e.entity_id AS id, e.name AS name, "
                    "other.entity_id AS other_id, other.name AS other_name LIMIT 500",
                    {"community": selected_community},
                )
                node_names = {}
                edge_pairs = set()
                for row in graph_rows:
                    node_names[row["id"]] = row["name"]
                    if row["other_id"]:
                        node_names[row["other_id"]] = row["other_name"]
                        edge_pairs.add(tuple(sorted((row["id"], row["other_id"]))))
                import math

                radius = 130
                center = 160
                node_ids = sorted(node_names)
                for index, entity_id in enumerate(node_ids):
                    angle = 2 * math.pi * index / max(1, len(node_ids))
                    graph_nodes.append({
                        "id": entity_id, "name": node_names[entity_id],
                        "x": center + radius * math.cos(angle),
                        "y": center + radius * math.sin(angle),
                    })
                graph_edges = [
                    {"source": left, "target": right}
                    for left, right in sorted(edge_pairs)
                ]
            search_term = request.args.get("q", "").strip()
            entities = []
            if search_term:
                entities = db.execute(
                    "MATCH (e:Entity) WHERE toLower(e.name) CONTAINS toLower($q) "
                    "OPTIONAL MATCH (e)-[r:RELATED]-(other:Entity) "
                    "RETURN e.name AS name, e.type AS type, other.name AS related, "
                    "r.description AS relationship ORDER BY e.name LIMIT 50",
                    {"q": search_term},
                )
        finally:
            db.close()
        stats_path = PROCESSED_DIR.parent / "evaluate" / "results" / "graph_stats.json"
        stats = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.exists() else None
        return render_template(
            "graph.html", counts=counts, levels=levels, communities=communities,
            relationship_count=relationship_count,
            stats=stats, entities=entities, search_term=search_term,
            graph_nodes=graph_nodes, graph_edges=graph_edges,
            selected_community=selected_community,
        )

    @app.get("/evaluation")
    def evaluation_page():
        from evaluate.report import build_report

        comparison_path = EVALUATE_DIR / "results" / "compare_cheap.json"
        report_html = markdown(build_report(), extensions=["tables"])
        report_html = report_html.replace(
            'src="figures/', 'src="/evaluation/figures/'
        )
        return render_template(
            "evaluation.html",
            report_html=report_html,
            comparison_ready=comparison_path.exists(),
        )

    @app.get("/evaluation/figures/<filename>")
    def evaluation_figure(filename):
        if filename not in ("context_tokens.png", "entity_mentions.png"):
            abort(404)
        return send_from_directory(
            EVALUATE_DIR / "results" / "figures",
            filename,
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
    create_app().run(debug=True, port=PORT)
