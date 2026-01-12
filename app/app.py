"""
Streaming Platform - Main Application Entry Point
================================================
A Flask application that allows users to stream videos from remote URLs
without waiting for full download using progressive buffering.

Phase 1: Frontend MVP with mock responses
"""

from flask import Flask

# Import route blueprints
from routes.main import main_bp
from routes.stream import stream_bp


def create_app():
    """
    Application factory pattern for Flask.
    This allows for easier testing and multiple instances.
    """
    app = Flask(__name__)
    
    # Configuration
    app.config['SECRET_KEY'] = 'dev-secret-key-change-in-production'
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max request size
    
    # Register blueprints for modular route organization
    app.register_blueprint(main_bp)
    app.register_blueprint(stream_bp, url_prefix='/api')
    
    return app


# Development server entry point
if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, port=5000)
