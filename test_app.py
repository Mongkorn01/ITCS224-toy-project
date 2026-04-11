from app import app, BOOKING_FILE


def backup_booking_file() -> str | None:
    try:
        with BOOKING_FILE.open('r', encoding='utf-8') as handle:
            return handle.read()
    except FileNotFoundError:
        return None


def restore_booking_file(contents: str | None) -> None:
    if contents is None:
        try:
            BOOKING_FILE.unlink()
        except FileNotFoundError:
            pass
    else:
        with BOOKING_FILE.open('w', encoding='utf-8') as handle:
            handle.write(contents)


def run_tests() -> None:
    original = backup_booking_file()
    client = app.test_client()

    try:
        # Home page
        response = client.get('/')
        assert response.status_code == 200, 'Home page should return 200'
        assert b'Room types' in response.data, 'Home page should list room types'

        # Invalid date search
        response = client.post('/search', data={'checkin': '2026-05-10', 'checkout': '2026-05-05'})
        assert b'Check-out date must be later than check-in date.' in response.data

        # Valid date search
        response = client.post('/search', data={'checkin': '2026-05-10', 'checkout': '2026-05-12'})
        assert response.status_code == 200
        assert b'Confirm your reservation' in response.data
        assert b'Nights' in response.data

        # Booking with missing info should show error
        response = client.post('/book', data={
            'checkin': '2026-05-10',
            'checkout': '2026-05-12',
            'room_type': 'Deluxe',
            'guest_name': '',
            'guest_email': '',
        })
        assert b'Please provide your name and email address.' in response.data

        # Create a valid booking
        booking_response = client.post('/book', data={
            'checkin': '2026-05-10',
            'checkout': '2026-05-12',
            'room_type': 'Suite',
            'guest_name': 'Test User',
            'guest_email': 'test@example.com',
        })
        assert booking_response.status_code == 200
        assert b'Booking confirmed' in booking_response.data
        assert b'Booking reference' in booking_response.data

        # Extract reference from confirmation page
        import re

        match = re.search(rb'Booking reference</dt><dd>(H[0-9A-Z]{7})</dd>', booking_response.data)
        assert match, 'Booking reference should appear in confirmation output'
        reference = match.group(1).decode('utf-8')

        # Cancel page should render successfully on GET
        response = client.get('/cancel')
        assert response.status_code == 200, 'Cancel page GET should return 200'
        assert b'Cancel a booking' in response.data

        # Cancel the valid booking
        response = client.post('/cancel', data={'reference': reference})
        assert b'has been canceled' in response.data

        # Canceling the same reference again should show not found
        response = client.post('/cancel', data={'reference': reference})
        assert b'No booking found with reference' in response.data

        print('ALL TESTS PASSED')
    finally:
        restore_booking_file(original)


if __name__ == '__main__':
    run_tests()
