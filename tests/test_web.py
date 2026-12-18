"""Tests for the Flask web app (test plan TC20-TC22, plus the collection flow)."""
from drinks import DRINKS, PRICE


def test_tc20_menu_route_accessible(client):
    assert client.get("/menu").status_code == 200


def test_tc21_menu_lists_all_drinks_with_prices(client):
    body = client.get("/menu").get_data(as_text=True)
    for drink in DRINKS:
        assert drink in body
    assert body.count(f"${PRICE:.2f}") == len(DRINKS)


def test_tc22_payment_page_shows_drink_price_and_qr(client):
    body = client.post("/payment", data={"drink": "Milk Tea"}).get_data(as_text=True)
    assert "Milk Tea" in body
    assert f"${PRICE:.2f}" in body
    assert "data:image/png;base64," in body
    assert "Pay with QR" in body
    assert "/collection?" in body


def test_every_menu_drink_has_a_price(client):
    # Regression: the menu and price list used to disagree, giving $0 prices
    for drink in DRINKS:
        assert client.post("/payment", data={"drink": drink}).status_code == 200


def test_payment_rejects_unknown_drink(client):
    assert client.post("/payment", data={"drink": "Beer"}).status_code == 400


def test_collection_page_shows_qr(client):
    resp = client.get("/collection?order_id=ORD1234&drink=Sprite")
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "ORD1234" in body and "Sprite" in body
    assert "data:image/png;base64," in body


def test_collection_rejects_bad_order(client):
    assert client.get("/collection?order_id=&drink=Beer").status_code == 400
