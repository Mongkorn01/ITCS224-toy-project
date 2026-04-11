from __future__ import annotations
import json
import os
import random
import string
from datetime import datetime
from pathlib import Path

from flask import Flask, redirect, render_template_string, request, url_for

app = Flask(__name__)
app.config["JSONIFY_PRETTYPRINT_REGULAR"] = True

ROOT = Path(__file__).resolve().parent
BOOKING_FILE = ROOT / "bookings.json"

ROOM_TYPES = {
    "Standard": {"price": 120, "description": "Comfortable room with a queen bed."},
    "Deluxe": {"price": 180, "description": "Spacious room with premium amenities."},
    "Suite": {"price": 260, "description": "Large suite with separate living space."},
}

HTML_BASE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Hotel Reservation</title>
  <style>
    :root { font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #1a202c; background: #f8fbff; }
    body { margin: 0; padding: 0; min-height: 100vh; display: flex; justify-content: center; align-items: flex-start; background: #f1f7ff; }
    .page { width: min(1024px, 100%); padding: 24px; }
    .card { background: #ffffff; border-radius: 18px; box-shadow: 0 16px 40px rgba(15, 23, 42, 0.08); padding: 24px; margin-bottom: 20px; }
    h1, h2, h3 { margin-top: 0; }
    .row { display: flex; gap: 20px; flex-wrap: wrap; }
    .room { flex: 1 1 260px; border: 1px solid #e2e8f0; border-radius: 16px; padding: 18px; background: #f8fbff; }
    label { display: block; margin-bottom: 8px; font-weight: 600; }
    input, select, button { width: 100%; padding: 12px 14px; border-radius: 12px; border: 1px solid #cbd5e1; font-size: 1rem; }
    button { background: #2563eb; color: white; border: none; cursor: pointer; margin-top: 12px; }
    button:hover { background: #1d4ed8; }
    .actions { display: grid; gap: 12px; }
    .small-text { color: #475569; font-size: 0.95rem; }
    .message { border-left: 4px solid #2563eb; padding: 12px 16px; background: #eff6ff; margin-bottom: 18px; }
    .error { border-left-color: #dc2626; background: #fee2e2; color: #991b1b; }
    .success { border-left-color: #16a34a; background: #dcfce7; color: #166534; }
    .summary { display: grid; gap: 12px; }
    .summary dt { font-weight: 700; }
    .summary dd { margin: 0 0 12px; }
    @media (max-width: 640px) { .row { flex-direction: column; } }
  </style>
</head>
<body>
  <main class="page">{content}</main>
</body>
</html>
"""

HOME_PAGE = """
<div class="card">
  <h1>Book a hotel room</h1>
  <p class="small-text">Search for available rooms, choose a room type, and reserve your stay online.</p>

  {% if error %}
  <div class="message error">{{ error }}</div>
  {% endif %}

  <form action="{{ url_for('search') }}" method="post">
    <div class="row">
      <div style="flex:1; min-width:220px;">
        <label for="checkin">Check-in date</label>
        <input type="date" id="checkin" name="checkin" value="{{ values.checkin }}" required />
      </div>
      <div style="flex:1; min-width:220px;">
        <label for="checkout">Check-out date</label>
        <input type="date" id="checkout" name="checkout" value="{{ values.checkout }}" required />
      </div>
    </div>
    <button type="submit">Search available rooms</button>
  </form>
</div>

<div class="card">
  <h2>Room types</h2>
  <div class="row">
    {% for name, room in room_types.items() %}
    <article class="room">
      <h3>{{ name }}</h3>
      <p class="small-text">{{ room.description }}</p>
      <p><strong>${{ room.price }}</strong> per night</p>
    </article>
    {% endfor %}
  </div>
</div>

<div class="card">
  <h2>Cancel a booking</h2>
  <p class="small-text">Have a booking reference? Cancel your reservation below.</p>
  <form action="{{ url_for('cancel_booking') }}" method="get">
    <button type="submit">Go to cancellation page</button>
  </form>
</div>
"""

SEARCH_PAGE = """
<div class="card">
  <h1>Confirm your reservation</h1>
  <p class="small-text">Enter your guest details and select the room type for your stay.</p>

  {% if error %}
  <div class="message error">{{ error }}</div>
  {% endif %}

  <form action="{{ url_for('book') }}" method="post">
    <input type="hidden" name="checkin" value="{{ values.checkin }}" />
    <input type="hidden" name="checkout" value="{{ values.checkout }}" />

    <div class="row">
      <div style="flex:1; min-width:220px;">
        <label for="room_type">Room type</label>
        <select id="room_type" name="room_type">
          {% for name, room in room_types.items() %}
          <option value="{{ name }}" {% if values.room_type == name %}selected{% endif %}>{{ name }} — ${{ room.price }}/night</option>
          {% endfor %}
        </select>
      </div>
      <div style="flex:1; min-width:220px;">
        <label for="guest_name">Guest name</label>
        <input type="text" id="guest_name" name="guest_name" value="{{ values.guest_name }}" required />
      </div>
    </div>

    <div style="margin-top: 18px;">
      <label for="guest_email">Guest email</label>
      <input type="email" id="guest_email" name="guest_email" value="{{ values.guest_email }}" required />
    </div>

    <div class="summary">
      <dl>
        <dt>Check-in</dt><dd>{{ values.checkin }}</dd>
        <dt>Check-out</dt><dd>{{ values.checkout }}</dd>
        <dt>Nights</dt><dd>{{ values.nights }}</dd>
        <dt>Nightly rate</dt><dd>${{ values.price }}</dd>
        <dt>Total</dt><dd><strong>${{ values.total }}</strong></dd>
      </dl>
    </div>

    <button type="submit">Confirm booking</button>
  </form>
</div>
"""

CONFIRM_PAGE = """
<div class="card">
  <h1>Booking confirmed</h1>
  <div class="message success">
    Your reservation is complete. Save your booking reference for changes or cancellation.
  </div>
  <div class="summary">
    <dl>
      <dt>Booking reference</dt><dd>{{ booking.reference }}</dd>
      <dt>Guest</dt><dd>{{ booking.guest_name }}</dd>
      <dt>Email</dt><dd>{{ booking.guest_email }}</dd>
      <dt>Room type</dt><dd>{{ booking.room_type }}</dd>
      <dt>Check-in</dt><dd>{{ booking.checkin }}</dd>
      <dt>Check-out</dt><dd>{{ booking.checkout }}</dd>
      <dt>Nights</dt><dd>{{ booking.nights }}</dd>
      <dt>Total price</dt><dd>${{ booking.total }}</dd>
    </dl>
  </div>

  <form action="{{ url_for('home') }}" method="get">
    <button type="submit">Return to home</button>
  </form>
</div>
"""

CANCEL_PAGE = """
<div class="card">
  <h1>Cancel a booking</h1>
  <p class="small-text">Enter your booking reference to cancel your reservation.</p>

  {% if message %}
  <div class="message {{ 'success' if success else 'error' }}">{{ message }}</div>
  {% endif %}

  <form action="{{ url_for('cancel_booking') }}" method="post">
    <label for="reference">Booking reference</label>
    <input type="text" id="reference" name="reference" value="{{ reference }}" required />
    <button type="submit">Cancel booking</button>
  </form>
</div>
"""


def init_booking_file() -> None:
    if not BOOKING_FILE.exists():
        BOOKING_FILE.write_text("[]", encoding="utf-8")


def load_bookings() -> list[dict]:
    init_booking_file()
    try:
        with BOOKING_FILE.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (json.JSONDecodeError, OSError):
        return []


def save_bookings(bookings: list[dict]) -> None:
    with BOOKING_FILE.open("w", encoding="utf-8") as handle:
        json.dump(bookings, handle, indent=2)


def generate_reference(length: int = 8) -> str:
    prefix = "H"
    suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=length - 1))
    return prefix + suffix


def calculate_nights(checkin: str, checkout: str) -> int:
    start = datetime.fromisoformat(checkin)
    end = datetime.fromisoformat(checkout)
    return (end - start).days


def render_page(content: str, **context) -> str:
    html = HTML_BASE.replace("{content}", content)
    return render_template_string(html, **context)


def validate_dates(checkin: str, checkout: str) -> tuple[bool, str | None]:
    try:
        checkin_date = datetime.fromisoformat(checkin)
        checkout_date = datetime.fromisoformat(checkout)
    except ValueError:
        return False, "Please enter valid dates."
    if checkout_date <= checkin_date:
        return False, "Check-out date must be later than check-in date."
    return True, None


@app.route("/", methods=["GET"])
def home() -> str:
    values = {"checkin": "", "checkout": "", "guest_name": "", "guest_email": "", "room_type": "Standard"}
    return render_page(HOME_PAGE, error=None, room_types=ROOM_TYPES, values=values)


@app.route("/search", methods=["POST"])
def search() -> str:
    checkin = request.form.get("checkin", "")
    checkout = request.form.get("checkout", "")
    valid, error = validate_dates(checkin, checkout)
    if not valid:
        values = {"checkin": checkin, "checkout": checkout, "guest_name": "", "guest_email": "", "room_type": "Standard"}
        return render_page(HOME_PAGE, error=error, room_types=ROOM_TYPES, values=values)

    nights = calculate_nights(checkin, checkout)
    base_price = ROOM_TYPES["Standard"]["price"]
    return render_page(
        SEARCH_PAGE,
        error=None,
        room_types=ROOM_TYPES,
        values={
            "checkin": checkin,
            "checkout": checkout,
            "guest_name": "",
            "guest_email": "",
            "room_type": "Standard",
            "nights": nights,
            "price": base_price,
            "total": nights * base_price,
        },
    )


@app.route("/book", methods=["POST"])
def book() -> str:
    checkin = request.form.get("checkin", "")
    checkout = request.form.get("checkout", "")
    room_type = request.form.get("room_type", "Standard")
    guest_name = request.form.get("guest_name", "").strip()
    guest_email = request.form.get("guest_email", "").strip()

    valid, error = validate_dates(checkin, checkout)
    if not valid:
        return render_page(HOME_PAGE, error=error, room_types=ROOM_TYPES, values={"checkin": checkin, "checkout": checkout, "guest_name": guest_name, "guest_email": guest_email, "room_type": room_type})

    if not guest_name or not guest_email:
        error = "Please provide your name and email address."
        nights = calculate_nights(checkin, checkout)
        price = ROOM_TYPES.get(room_type, ROOM_TYPES["Standard"])["price"]
        return render_page(
            SEARCH_PAGE,
            error=error,
            room_types=ROOM_TYPES,
            values={
                "checkin": checkin,
                "checkout": checkout,
                "guest_name": guest_name,
                "guest_email": guest_email,
                "room_type": room_type,
                "nights": nights,
                "price": price,
                "total": nights * price,
            },
        )

    if room_type not in ROOM_TYPES:
        room_type = "Standard"

    nights = calculate_nights(checkin, checkout)
    price = ROOM_TYPES[room_type]["price"]
    total = price * nights

    bookings = load_bookings()
    reference = generate_reference()
    while any(booking["reference"] == reference for booking in bookings):
        reference = generate_reference()

    booking = {
        "reference": reference,
        "guest_name": guest_name,
        "guest_email": guest_email,
        "room_type": room_type,
        "checkin": checkin,
        "checkout": checkout,
        "nights": nights,
        "price": price,
        "total": total,
    }
    bookings.append(booking)
    save_bookings(bookings)
    return render_page(CONFIRM_PAGE, booking=booking)


@app.route("/cancel", methods=["GET", "POST"])
def cancel_booking() -> str:
    messaged = None
    success = False
    reference = ""

    if request.method == "POST":
        reference = request.form.get("reference", "").strip().upper()
        if not reference:
            message = "Please enter a booking reference."
        else:
            bookings = load_bookings()
            remaining = [booking for booking in bookings if booking["reference"] != reference]
            if len(remaining) == len(bookings):
                message = f"No booking found with reference {reference}."
            else:
                save_bookings(remaining)
                message = f"Booking {reference} has been canceled."
                success = True

    return render_page(CANCEL_PAGE, message=message, success=success, reference=reference)


if __name__ == "__main__":
    init_booking_file()
    app.run(host="0.0.0.0", port=5000, debug=True)
