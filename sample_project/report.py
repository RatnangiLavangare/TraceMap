from sample_project.invoice import generate_invoice


def create_report(amount):
    total = generate_invoice(amount)
    return f"Final Amount: {total}"