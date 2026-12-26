
from datetime import datetime
from database import save_reservation, get_reservation
from zoneinfo import ZoneInfo

def create_reservation(name, guests, date, time):

    if not name or not name.strip():
        return {"error": "Customer name is required."}

    if not isinstance(guests, int) or guests < 1:
        return {"error": "Invalid guest count."}

    # Validate reservation date
    try:
        reservation_date = datetime.strptime(
            date, "%Y-%m-%d"
        ).date()
    except (ValueError, TypeError):
        return {
            "error": "Invalid date. Use YYYY-MM-DD internally."
        }

    # Reject dates in the past
    today = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    if reservation_date < today:
        return {
            "error": "Reservation date is in the past. Ask the customer for a valid date."
        }

    # Validate reservation time
    try:
        datetime.strptime(time, "%H:%M")
    except (ValueError, TypeError):
        return {
            "error": "Invalid time. Use HH:MM format."
        }

    # Save reservation
    reservation_id = save_reservation(
        name.strip(),
        guests,
        date,
        time
    )

    return {
        "status": "success",
        "reservation_id": reservation_id,
        "message": "Reservation request saved successfully."
    }


def check_reservation(reservation_id):

    reservation = get_reservation(reservation_id)

    if reservation:
        return {
            "status": "success",
            "reservation": reservation
        }

    return {
        "status": "error",
        "message": "Reservation not found."
    }
