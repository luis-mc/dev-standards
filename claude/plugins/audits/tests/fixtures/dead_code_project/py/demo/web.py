from flask import Flask

app = Flask(__name__)


@app.route("/x")
def index():
    return "ok"


def helper_for_nobody():
    pass
