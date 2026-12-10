from formatter import format_money


def calculate_tax(amount, rate):
    tax = round(amount * rate / 100, 2)
    return format_money(tax)
