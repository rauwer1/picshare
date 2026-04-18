from flask import Flask, render_template, redirect, make_response

app = Flask(__name__)


@app.route("/")
def base():
    return render_template("base.html")


if __name__ == "__main__":
    app.run()
