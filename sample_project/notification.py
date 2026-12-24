from sample_project.payment import process_payment


def send_notification(amount):
    payment_status = process_payment(amount)
    return f"Notification: {payment_status}"