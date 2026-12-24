def calculate_total(price, quantity):
    return price * quantity


def calculate_discount(total):
    return total * 0.10


def final_amount(price, quantity):
    total = calculate_total(price, quantity)
    discount = calculate_discount(total)
    return total - discount