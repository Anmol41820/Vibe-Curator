import sys
import os
from pathlib import Path
from netlify_functions_wsgi import handle_request
from netlify_functions_wsgi.wsgi_handler import NetlifyEventHandler

# Add the project root directory to the path so we can import wsgi_app
# On Netlify, the project root is the current working directory.
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# Import the function that creates our Flask app instance
from wsgi_app import create_app

# Create the Flask application instance
# This is executed once when the Lambda is cold-started.
app = create_app()

def handler(event, context):
    """
    The main handler function for the Netlify/Lambda environment.
    It passes the event to the wsgi wrapper for Flask to process.
    """
    # Use the NetlifyEventHandler, which is better suited for Netlify's specific context.
    return NetlifyEventHandler(app).handle(event, context)