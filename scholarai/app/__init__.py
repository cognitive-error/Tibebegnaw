from flask import Flask, jsonify

from config import Config


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.config["MAX_CONTENT_LENGTH"] = 256 * 1024

    from app.routes import main_bp

    app.register_blueprint(main_bp)

    @app.get("/api/health")
    def health():
        return jsonify({
            "status": "ok",
            "integrations": {
                "scholarxiv_configured": bool(app.config.get("SCHOLARXIV_API_KEY")),
                "gemini_configured": bool(app.config.get("GEMINI_API_KEY")),
                "claude_configured": bool(app.config.get("ANTHROPIC_API_KEY")),
                "direct_sources_enabled": bool(app.config.get("DIRECT_SCIENTIFIC_SOURCES")),
                "database_configured": bool(app.config.get("DATABASE_PATH")),
            },
        })

    return app
