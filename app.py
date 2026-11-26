from flask import Flask
from throth_api import throth_bp

app = Flask(__name__)
app.register_blueprint(throth_bp, url_prefix="/api/throth")
