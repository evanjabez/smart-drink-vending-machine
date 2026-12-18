import base64
import io
import random

import qrcode
from flask import Flask, abort, render_template, request

from drinks import DRINKS, PRICES

app = Flask(__name__)


def qr_data_uri(data):
    """Render a QR code as an inline PNG data URI (no files written to disk)."""
    buf = io.BytesIO()
    qrcode.make(data).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


@app.route("/")
@app.route("/menu")
def menu():
    return render_template("menu.html", drinks=DRINKS, prices=PRICES)


@app.route("/payment", methods=["POST"])
def payment():
    drink = request.form.get("drink")
    if drink not in PRICES:
        abort(400, "Please choose a drink from the menu.")

    price = PRICES[drink]
    order_id = "ORD" + str(random.randint(1000, 9999))
    payment_qr = qr_data_uri(f"PAY|{order_id}|{drink}|{price:.2f}")

    return render_template(
        "payment.html",
        drink=drink,
        price=price,
        order_id=order_id,
        payment_qr=payment_qr,
    )


@app.route("/collection")
def collection():
    order_id = request.args.get("order_id")
    drink = request.args.get("drink")
    if not order_id or drink not in PRICES:
        abort(400, "Invalid order.")

    # The machine's Online Order mode expects "order_id|drink"
    collection_qr = qr_data_uri(f"{order_id}|{drink}")

    return render_template(
        "collection.html",
        order_id=order_id,
        drink=drink,
        collection_qr=collection_qr,
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
