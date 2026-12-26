from flask import Flask, render_template, request,redirect,session, flash, url_for,g
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from datetime import datetime, timedelta, date
from functools import wraps
from urllib.parse import quote
import psycopg2
import joblib
import qrcode
from dotenv import load_dotenv
import os

risk_model = joblib.load("risk_model.pkl")
def predict_risk(
    principal_amount,
    interest_rate,
    loan_age_days,
    total_payments,
    payment_ratio
):

    prediction = risk_model.predict([
        [
            principal_amount,
            interest_rate,
            loan_age_days,
            total_payments,
            payment_ratio
        ]
    ])

    return prediction[0]
load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY")
if not app.secret_key:
    raise RuntimeError("FLASK_SECRET_KEY is missing")

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing")


def get_db():
    if 'db_conn' not in g:
        g.db_conn = psycopg2.connect(
            DATABASE_URL,
            sslmode="require",
            connect_timeout=10
        )

    return g.db_conn


def get_cursor():
    if 'db_cursor' not in g:
        g.db_cursor = get_db().cursor()

    return g.db_cursor


@app.teardown_appcontext
def close_db(error=None):
    db_cursor = g.pop('db_cursor', None)
    if db_cursor is not None:
        db_cursor.close()

    db_conn = g.pop('db_conn', None)
    if db_conn is not None:
        db_conn.close()

def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))

        return view(*args, **kwargs)

    return wrapped_view

@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not username or not password:
            flash("Please fill all required fields.")
            return redirect(url_for('register'))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for('register'))

        if password != confirm_password:
            flash("Passwords do not match.")
            return redirect(url_for('register'))

        password_hash = generate_password_hash(password)

        try:
            get_cursor().execute("""
                INSERT INTO users (username, password_hash)
                VALUES (%s, %s)
            """, (username, password_hash))

            get_db().commit()

            flash("Registration successful! Please login.")
            return redirect(url_for('login'))

        except psycopg2.IntegrityError:
            get_db().rollback()
            flash("Username already exists. Choose another username.")
            return redirect(url_for('register'))

        except Exception:
            get_db().rollback()
            raise

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        get_cursor().execute("""
            SELECT id, username, password_hash
            FROM users
            WHERE username = %s
        """, (username,))

        user = get_cursor().fetchone()

        if user and check_password_hash(user[2], password):

            session.clear()

            session['user_id'] = user[0]
            session['user'] = user[1]

            return redirect(url_for('home'))

        flash("Invalid username or password.")

    return render_template('login.html')




@app.route('/')
@login_required
def home():
    user_id = session['user_id']

    try:
        get_cursor().execute("""
            SELECT COUNT(*)
            FROM customers
            WHERE user_id = %s
        """, (user_id,))
        total_customers = get_cursor().fetchone()[0]

        get_cursor().execute("""
            SELECT COUNT(*)
            FROM customers
            WHERE user_id = %s AND status = 'ACTIVE'
        """, (user_id,))
        active_customers = get_cursor().fetchone()[0]

        get_cursor().execute("""
            SELECT COUNT(*)
            FROM customers
            WHERE user_id = %s AND status = 'CLOSED'
        """, (user_id,))
        closed_customers = get_cursor().fetchone()[0]

        get_cursor().execute("""
            SELECT COUNT(*)
            FROM customers
            WHERE user_id = %s
              AND status = 'ACTIVE'
              AND due_date <= CURRENT_DATE
        """, (user_id,))
        due_customers = get_cursor().fetchone()[0]

        return render_template(
            '01_index.html',
            total_customers=total_customers,
            active_customers=active_customers,
            closed_customers=closed_customers,
            due_customers=due_customers
        )

    except Exception as e:
        get_db().rollback()
        print("HOME ERROR:", e)
        raise



@app.route('/add_customer')
@login_required
def add_customer():
    return render_template('02_add_customer.html')


@app.route('/save_customer', methods=['POST'])
@login_required
def save_customer():

    try:
        name = request.form['name']
        mobile = request.form['mobile']
        address = request.form['address']

        amount = float(request.form['amount'])
        rate = float(request.form['rate'])

        loan_date = request.form['loan_date']
        duration_type = request.form['duration_type']

        loan_date_obj = datetime.strptime(
            loan_date, "%Y-%m-%d"
        )

        if duration_type == "DAILY":
            due_date_obj = loan_date_obj + timedelta(days=1)

        elif duration_type == "MONTHLY":
            due_date_obj = loan_date_obj + timedelta(days=30)

        elif duration_type == "YEARLY":
            due_date_obj = loan_date_obj + timedelta(days=365)

        else:
            due_date_obj = loan_date_obj

        due_date = due_date_obj.strftime("%Y-%m-%d")

        user_id = session['user_id']

        query = """
            INSERT INTO customers
            (
                user_id,
                name,
                mobile,
                address,
                principal_amount,
                interest_rate,
                loan_date,
                duration_type,
                due_date,
                principal_paid,
                status
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """

        values = (
            user_id,
            name,
            mobile,
            address,
            amount,
            rate,
            loan_date,
            duration_type,
            due_date,
            0,
            "ACTIVE"
        )

        get_cursor().execute(query, values)

        get_db().commit()

        return f"Customer {name} Saved Successfully"

    except Exception as e:

        get_db().rollback()

        print("SAVE CUSTOMER ERROR:", e)

        raise



@app.route('/active_customers')
@login_required
def active_customers():
    user_id = session['user_id']

    try:
        get_cursor().execute("""
            SELECT
                id,
                name,
                mobile,
                principal_amount,
                interest_rate,
                duration_type,
                status,
                due_date
            FROM customers
            WHERE status = 'ACTIVE'
              AND user_id = %s
            ORDER BY id DESC
        """, (user_id,))

        customers = get_cursor().fetchall()
        customers_with_risk = []

        for customer in customers:
            customer_id = customer[0]
            name = customer[1]
            mobile = customer[2]
            principal = float(customer[3])
            rate = float(customer[4])
            duration = customer[5]
            status = customer[6]

            get_cursor().execute("""
                SELECT loan_date
                FROM customers
                WHERE id = %s AND user_id = %s
            """, (customer_id, user_id))

            loan_result = get_cursor().fetchone()

            if not loan_result:
                continue

            loan_date = loan_result[0]

            if isinstance(loan_date, str):
                loan_date = datetime.strptime(
                    loan_date, "%Y-%m-%d"
                ).date()

            loan_age_days = (date.today() - loan_date).days

            get_cursor().execute("""
                SELECT COUNT(*)
                FROM interest_payments
                WHERE customer_id = %s
                  AND user_id = %s
            """, (customer_id, user_id))

            total_payments = get_cursor().fetchone()[0]

            if loan_age_days > 0:
                payment_ratio = total_payments / loan_age_days
            else:
                payment_ratio = 0

            prediction_data = [[
                principal,
                rate,
                loan_age_days,
                total_payments,
                payment_ratio
            ]]

            risk = risk_model.predict(prediction_data)[0]

            probabilities = risk_model.predict_proba(prediction_data)
            confidence = round(max(probabilities[0]) * 100, 2)

            customers_with_risk.append((
                customer_id,
                name,
                mobile,
                principal,
                rate,
                duration,
                status,
                risk,
                confidence
            ))

        return render_template(
            'active_customer.html',
            customers=customers_with_risk
        )

    except Exception as e:
        get_db().rollback()
        print("ACTIVE CUSTOMERS ERROR:", e)
        raise



from flask import redirect


@app.route('/close_loan/<int:customer_id>')
@login_required
def close_loan(customer_id):
    user_id = session['user_id']

    try:
        get_cursor().execute("""
            UPDATE customers
            SET principal_paid = 1,
                status = 'CLOSED'
            WHERE id = %s
              AND user_id = %s
        """, (customer_id, user_id))

        if get_cursor().rowcount == 0:
            get_db().rollback()
            return "Customer not found", 404

        get_db().commit()
        return redirect(url_for('active_customers'))

    except Exception as e:
        get_db().rollback()
        print("CLOSE LOAN ERROR:", e)
        raise



@app.route('/reminders')
@login_required
def reminders():

    from datetime import datetime, timedelta

    get_cursor().execute("""
        SELECT
            id,
            name,
            principal_amount,
            interest_rate,
            due_date,
            duration_type
        FROM customers
        WHERE status='ACTIVE'
        AND due_date <= CURRENT_DATE
        AND user_id = %s
        ORDER BY due_date
    """, (session['user_id'],))

    rows = get_cursor().fetchall()

    customers = []

    today = datetime.today().date()

    for c in rows:

        customer_id = c[0]
        name = c[1]
        principal = float(c[2])
        rate = float(c[3])
        due_date = c[4]
        duration = c[5]

        if isinstance(due_date, str):
            due_date = datetime.strptime(
                due_date,
                "%Y-%m-%d"
            ).date()

        # DAILY CUSTOMERS
        if duration == "DAILY":

            daily_interest = (
                principal * rate
            ) / (100 * 30)

            missed_days = (
                today - due_date
            ).days + 1

            for i in range(missed_days):

                pending_date = (
                    due_date + timedelta(days=i)
                )

                customers.append(
                    (
                        customer_id,
                        name,
                        principal,
                        rate,
                        pending_date,
                        round(daily_interest, 2)
                    )
                )

        # MONTHLY CUSTOMERS
        elif duration == "MONTHLY":

            interest = (
                principal * rate
            ) / 100

            customers.append(
                (
                    customer_id,
                    name,
                    principal,
                    rate,
                    due_date,
                    round(interest, 2)
                )
            )

        # YEARLY CUSTOMERS
        elif duration == "YEARLY":

            interest = (
                principal * rate * 12
            ) / 100

            customers.append(
                (
                    customer_id,
                    name,
                    principal,
                    rate,
                    due_date,
                    round(interest, 2)
                )
            )

    return render_template(
        'reminders.html',
        customers=customers
    )

@app.route('/show_qr/<int:customer_id>')
@login_required
def show_qr(customer_id):

    try:
        user_id = session['user_id']

        get_cursor().execute("""
            SELECT
                name,
                mobile,
                principal_amount,
                interest_rate,
                duration_type
            FROM customers
            WHERE id = %s
            AND user_id = %s
            AND status = 'ACTIVE'
        """, (customer_id, user_id))

        customer = get_cursor().fetchone()

        if not customer:
            return "Customer Not Found"

        name = customer[0]
        mobile = customer[1]
        principal = float(customer[2])
        rate = float(customer[3])
        duration = customer[4]

        # Calculate interest
        if duration == "DAILY":
            interest_amount = (
                principal * rate
            ) / (100 * 30)

        elif duration == "MONTHLY":
            interest_amount = (
                principal * rate
            ) / 100

        elif duration == "YEARLY":
            interest_amount = (
                principal * rate * 12
            ) / 100

        else:
            interest_amount = 0

        interest_amount = round(interest_amount, 2)

        # UPI Payment Link
        upi_link = (
            f"upi://pay?"
            f"pa=7075868676-4@ybl"
            f"&pn=Finance Collection"
            f"&am={interest_amount:.2f}"
            f"&tn=Interest Payment"
        )

        # Generate QR
        img = qrcode.make(upi_link)

        os.makedirs("static/qr", exist_ok=True)

        qr_path = f"static/qr/customer_{customer_id}.png"

        img.save(qr_path)

        return render_template(
            "show_qr.html",
            customer_name=name,
            mobile=mobile,
            interest_amount=interest_amount,
            qr_image=f"qr/customer_{customer_id}.png"
        )

    except Exception as e:

        get_db().rollback()

        print("SHOW QR ERROR:", e)

        return "Unable to generate QR. Please try again."



@app.route('/collect_interest/<int:customer_id>')
@login_required
def collect_interest(customer_id):

    try:
        user_id = session['user_id']

        # 1. Get customer belonging to logged-in user
        get_cursor().execute("""
            SELECT
                interest_rate,
                principal_amount,
                duration_type,
                due_date
            FROM customers
            WHERE id = %s
            AND user_id = %s
            AND status = 'ACTIVE'
        """, (customer_id, user_id))

        customer = get_cursor().fetchone()

        if not customer:
            return "Customer Not Found"

        rate = float(customer[0])
        principal = float(customer[1])
        duration = customer[2]
        due_date = customer[3]

        if isinstance(due_date, str):
            due_date = datetime.strptime(
                due_date, "%Y-%m-%d"
            ).date()

        # 2. Calculate interest
        if duration == "DAILY":
            interest_amount = (
                principal * rate
            ) / (100 * 30)

        elif duration == "MONTHLY":
            interest_amount = (
                principal * rate
            ) / 100

        elif duration == "YEARLY":
            interest_amount = (
                principal * rate * 12
            ) / 100

        else:
            return "Invalid Interest Duration"

        interest_amount = round(interest_amount, 2)

        # 3. Save payment with user_id
        get_cursor().execute("""
            INSERT INTO interest_payments
            (
                user_id,
                customer_id,
                payment_date,
                interest_amount
            )
            VALUES (%s, %s, %s, %s)
        """, (
            user_id,
            customer_id,
            date.today(),
            interest_amount
        ))

        # 4. Calculate next due date
        if duration == "DAILY":
            next_due = due_date + timedelta(days=1)

        elif duration == "MONTHLY":
            next_due = due_date + timedelta(days=30)

        else:
            next_due = due_date + timedelta(days=365)

        # 5. Update customer
        get_cursor().execute("""
            UPDATE customers
            SET due_date = %s
            WHERE id = %s
            AND user_id = %s
        """, (
            next_due,
            customer_id,
            user_id
        ))

        # 6. Commit both operations together
        get_db().commit()

        flash("Interest collected successfully!")

        return redirect(url_for('reminders'))

    except Exception as e:

        get_db().rollback()

        print("COLLECT INTEREST ERROR:", e)

        flash("Unable to collect interest. Please try again.")

        return redirect(url_for('reminders'))


@app.route('/payment_history')
@login_required
def payment_history():
    user_id = session['user_id']

    try:
        get_cursor().execute("""
            SELECT
                payment_id,
                customer_id,
                payment_date,
                interest_amount
            FROM interest_payments
            WHERE user_id = %s
            ORDER BY payment_id DESC
        """, (user_id,))

        payments = get_cursor().fetchall()

        return render_template(
            'payment_history.html',
            payments=payments
        )

    except Exception as e:
        get_db().rollback()
        print("PAYMENT HISTORY ERROR:", e)
        raise


@app.route('/customer/<int:customer_id>')
@login_required
def customer_details(customer_id):
    user_id = session['user_id']

    try:
        get_cursor().execute("""
            SELECT
                id,
                name,
                mobile,
                address,
                principal_amount,
                interest_rate,
                loan_date,
                duration_type,
                due_date,
                principal_paid,
                status
            FROM customers
            WHERE id = %s
              AND user_id = %s
        """, (customer_id, user_id))

        customer = get_cursor().fetchone()

        if customer is None:
            return "Customer not found", 404

        get_cursor().execute("""
            SELECT
                payment_date,
                interest_amount
            FROM interest_payments
            WHERE customer_id = %s
              AND user_id = %s
            ORDER BY payment_date DESC
        """, (customer_id, user_id))

        payments = get_cursor().fetchall()

        principal = float(customer[4])
        interest_rate = float(customer[5])
        loan_date = customer[6]

        if isinstance(loan_date, str):
            loan_date = datetime.strptime(
                loan_date, "%Y-%m-%d"
            ).date()

        loan_age_days = (date.today() - loan_date).days
        total_payments = len(payments)

        if loan_age_days > 0:
            payment_ratio = total_payments / loan_age_days
        else:
            payment_ratio = 0

        risk = predict_risk(
            principal,
            interest_rate,
            loan_age_days,
            total_payments,
            payment_ratio
        )

        print(
            "Customer:",
            customer[1],
            "| Risk:",
            risk
        )

        return render_template(
            'customer_details.html',
            customer=customer,
            payments=payments,
            risk=risk
        )

    except Exception as e:
        get_db().rollback()
        print("CUSTOMER DETAILS ERROR:", e)
        raise


# --------------------------------
# ACCOUNT DETAILS
# --------------------------------


@app.route('/account')
@login_required
def account():

    user_id = session['user_id']

    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT username
            FROM users
            WHERE id = %s
        """, (user_id,))

        user = cursor.fetchone()

        if not user:
            flash("Account not found.")
            return redirect(url_for('login'))

        return render_template(
            'account.html',
            username=user[0]
        )

    except Exception as e:
        conn.rollback()
        print("ACCOUNT ERROR:", e)
        raise

    finally:
        cursor.close()



# --------------------------------
# CHANGE PASSWORD
# --------------------------------

@app.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():

    if request.method == 'POST':

        old_password = request.form.get('old_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        user_id = session['user_id']

        if not old_password or not new_password or not confirm_password:
            flash("Please fill all password fields.")
            return redirect(url_for('change_password'))

        if len(new_password) < 8:
            flash("New password must contain at least 8 characters.")
            return redirect(url_for('change_password'))

        if new_password != confirm_password:
            flash("New passwords do not match.")
            return redirect(url_for('change_password'))

        if old_password == new_password:
            flash("New password must be different from old password.")
            return redirect(url_for('change_password'))

        try:
            cursor.execute("""
                SELECT password_hash
                FROM users
                WHERE id = %s
            """, (user_id,))

            user = cursor.fetchone()

            if not user:
                flash("Account not found.")
                return redirect(url_for('login'))

            if not check_password_hash(user[0], old_password):
                flash("Old password is incorrect.")
                return redirect(url_for('change_password'))

            new_password_hash = generate_password_hash(new_password)

            cursor.execute("""
                UPDATE users
                SET password_hash = %s
                WHERE id = %s
            """, (new_password_hash, user_id))

            conn.commit()

            flash("Password changed successfully!")

            return redirect(url_for('account'))

        except Exception:
            conn.rollback()
            raise

    return render_template('change_password.html')

@app.route('/logout')
def logout():

    session.clear()

    return redirect(url_for('login'))
if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5000, debug=True)
