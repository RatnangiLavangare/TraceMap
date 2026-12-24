from sample_project.report import create_report


def process_payment(amount):
    invoice_report = create_report(amount)
    return f"Payment Processed: {invoice_report}"