"""
Main Routes
===========
Handles the main page and static content delivery.
"""

from flask import Blueprint, render_template

# Create blueprint for main routes
main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    """
    Render the main streaming interface.
    This is the single-page application entry point.
    """
    return render_template('index.html')
