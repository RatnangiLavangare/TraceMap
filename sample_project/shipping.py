from sample_project.invoice import generate_invoice


def calculate_shipping(amount):
    invoice_total = generate_invoice(amount)
    return invoice_total + 50