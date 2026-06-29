from flask import Flask, render_template, jsonify, redirect, url_for
from scraper import update_prices, get_price_drops, load_prices
from datetime import date
import threading

app = Flask(__name__)
scrape_lock = threading.Lock()
scrape_status = {"running": False, "last_result": None}


@app.route("/")
def index():
    drops, dates = get_price_drops()
    data = load_prices()
    today = str(date.today())
    today_count = len(data.get(today, {}))
    yesterday_count = len(data.get(dates[-2], {})) if len(dates) >= 2 else 0
    return render_template(
        "index.html",
        drops=drops,
        dates=dates,
        today=today,
        today_count=today_count,
        yesterday_count=yesterday_count,
        scraping=scrape_status["running"],
    )


@app.route("/scrape", methods=["POST"])
def scrape():
    def run():
        with scrape_lock:
            scrape_status["running"] = True
            try:
                result = update_prices()
                scrape_status["last_result"] = result
            finally:
                scrape_status["running"] = False

    if not scrape_status["running"]:
        t = threading.Thread(target=run, daemon=True)
        t.start()
    return redirect(url_for("index"))


@app.route("/status")
def status():
    drops, dates = get_price_drops()
    data = load_prices()
    today = str(date.today())
    return jsonify({
        "scraping": scrape_status["running"],
        "dates": dates,
        "today_count": len(data.get(today, {})),
        "drops_count": len(drops),
    })


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=True, port=port)
