from sample_project.tax import calculate_tax


def generate_invoice(amount):
    tax = calculate_tax(amount)
    total = amount + tax
    return total