from sample_project.invoice import generate_invoice


def create_order(amount):
    total = generate_invoice(amount)
    return f"Order Total: {total}"