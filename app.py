import os

from flask import Flask, jsonify

from models import db
from part3_api_implementation import alerts_bp

def create_app():
    app = Flask(__name__)
    # Use DATABASE_URL when provided; default to SQLite for quick local testing.
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///stockflow.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)
    app.register_blueprint(alerts_bp)

    with app.app_context():
        db.create_all()

    @app.get("/health")
    def health_check():
        return jsonify({"status": "ok"}), 200

    return app

if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=5000, debug=True)