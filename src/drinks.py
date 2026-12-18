"""Single source of truth for the drink menu, shared by the machine and the web app."""

PRICE = 1.50

DRINKS = [
    "Peach Tea",
    "Canned Milo",
    "Coca Cola",
    "Fanta",
    "Matcha Latte",
    "Diet Coke",
    "Sprite",
    "Milk Tea",
    "Oatside (Chocolate)",
    "Oatside (Caramel Macchiato)",
]

PRICES = {name: PRICE for name in DRINKS}
