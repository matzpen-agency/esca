import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from broker_app.main import app

with open("openapi.json", "w") as f:
    json.dump(app.openapi(), f)
