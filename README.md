# Commuter Carpool Board
**Jira board:** https://youssefradi1970.atlassian.net/jira/software/projects/CCB/boards/34/backlog
**Live app:** https://joeradi.pythonanywhere.com/

Web app where **drivers** offer rides, **passengers** search and book seats, and **admins**
moderate rides. Phone numbers are shown only after a booking is confirmed.

*SET 312 Agile Software Engineering - Group 1 project.* Stack: **Python, Flask, SQLite**
(one project for front end and back end; the database is a single file, nothing to install).

## Run it in PyCharm (Windows / macOS / Linux)

1. **Open the folder:** `File > Open...` and choose the `commuter-carpool-board` folder.
2. **Create the environment:** PyCharm usually offers to create a virtual environment from
   `requirements.txt` - accept it. Otherwise: `File > Settings > Project > Python Interpreter >
   Add Interpreter > Add Local Interpreter > Virtualenv Environment` (Python 3.10 or newer).
3. **Install packages:** open the *Terminal* tab at the bottom of PyCharm and run
   ```
   pip install -r requirements-dev.txt
   ```
4. **Mark `src` as sources:** right-click the `src` folder > *Mark Directory as* >
   *Sources Root*. (This removes red import underlines in the editor.)
5. **Run:** open `run.py`, right-click in the file > *Run 'run'* (or click the green arrow).
6. Open **http://127.0.0.1:5000** in your browser.

On the first run the app creates `instance/carpool.db` and adds demo data.
To start fresh, stop the app and delete the `instance` folder.

### Demo logins (test data only)

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@campus.test | admin123 |
| Driver | ahmed@campus.test | password1 |
| Driver | mona@campus.test | password1 |
| Passenger | sara@campus.test | password1 |
| Passenger | omar@campus.test | password1 |

Try this journey: log in as **sara** -> *Find a ride* -> open a ride -> *Request Seat* ->
log in as the driver **ahmed** -> open the ride -> *Confirm* -> sara now sees his phone number.

## Run the tests

In the PyCharm *Terminal* (virtual environment active):

```
pytest          # unit tests for the business rules and web pages
behave          # Gherkin (BDD) scenarios in features/
flake8          # linter
```

In PyCharm you can also right-click the `tests` folder > *Run 'pytest in tests'*
(set the default test runner to pytest under `Settings > Tools > Python Integrated Tools`).

## Run with Docker (optional)

```
docker build -t carpool .
docker run -p 8000:8000 -v carpool-data:/data carpool
```
Open http://localhost:8000. Set `SECRET_KEY` with `-e SECRET_KEY=...` for real use.
(Deploying to a free host such as Render: build with the Dockerfile.)

## Project structure

```
run.py                     start the app
src/carpool/
  __init__.py              app factory (creates the database and the admin account)
  services.py              ALL business rules (no Flask code, easy to test)
  routes.py                web pages
  schema.sql, db.py        SQLite database
  templates/, static/      HTML pages and CSS
  seed.py                  demo data
tests/                     unit tests (TDD)
features/                  Gherkin .feature files + step definitions (BDD)
.github/workflows/ci.yml   CI: flake8 + pytest + behave on every push / pull request
docs/project/              vision, definition of done, backlog, sprint reviews, retros, feedback
```

## Database

| Table | Main columns |
|-------|--------------|
| users | name, email (unique), phone, password_hash, role (driver / passenger / admin) |
| rides | driver_id, area, departure_time, total_seats, free_seats (CHECK >= 0), status |
| bookings | ride_id, passenger_id, status (pending / confirmed / rejected / cancelled) |
| notifications | user_id, message, is_read |

## The three key rules and where they are enforced

1. **Free seats never drop below zero** - `confirm_booking` only decrements when
   `free_seats > 0`, and the database has `CHECK (free_seats >= 0)` as a second guard.
2. **A driver cannot book their own ride** - `request_seat` in `services.py`.
3. **Phone numbers appear only after confirmation** - the SQL in `my_bookings` and
   `ride_bookings` only returns a phone for `confirmed` bookings, so no page can leak it.

## MVP stories implemented (US-01 ... US-15)

Register/login, profile, offer ride, view/edit my rides, see bookings on my ride, search by
area and time, ride details, request seat, confirm/reject, my bookings, contact reveal,
cancel booking, cancel ride, in-app notifications with unread counter, admin moderation.
The stretch stories (US-16 ratings, US-17 recurring rides, US-18 preference filters) are
not built yet - good material for Sprint 4.

## Notes

- Test data only: no real payments or real phone numbers.
- `SECRET_KEY` defaults to a development value; set the `SECRET_KEY` environment variable when deploying.
- Forms are protected with a CSRF token.
