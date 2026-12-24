from sample_project.invoice import generate_invoice


def create_audit(amount):
    total = generate_invoice(amount)
    return f"Audit Total: {total}"