import requests
import os
import mysql.connector
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
# from flask_mysqldb import MySQL

load_dotenv()

API_KEY = os.getenv("NINJA_API_KEY")

con = mysql.connector.connect(
    host=os.getenv("DB_HOST"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_DATABASE")
    )
cursor= con.cursor(dictionary=True)

if not API_KEY:
    API_KEY = None
    print("Warning: NINJA_API_KEY not found. Falling back to a sample quote. Create a .env with NINJA_API_KEY=YOUR_KEY to enable live quotes.")

API_URL = "https://api.api-ninjas.com/v1/quotes"

headers = {
    "X-Api-Key": API_KEY
}

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret-key")

# Prevent caching
@app.after_request
def set_no_cache(response):
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_email' not in session:
            flash("Please login first", "warning")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Simple in-memory user store: {email: {name, password_hash}}
# USERS = {}

def generate_ai_quote():
    if not API_KEY:
        return ("Be the change that you wish to see in the world.", "Mahatma Gandhi")
    try:
        response = requests.get(API_URL, headers=headers, timeout=5)
        response.raise_for_status()
        data = response.json()
        if isinstance(data, list) and len(data) > 0:
            quote = data[0].get("quote", "No quote received")
            author = data[0].get("author", "Unknown")
            return quote, author
        else:
            return "No quote received", "Unknown"
    except Exception as e:
        print("Quote API error:", e)
        return ("Unable to fetch quote. Try again later.", "Unknown")

@app.route("/quote")
@login_required
def quote_page():
    quote, author = generate_ai_quote()
    return render_template(
        "index.html",
        quote=quote,
        author=author
    )


@app.route("/")
def homepage():
    return render_template("home.html")


@app.route("/home")
def legacy_home():
    return render_template("home.html")


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].lower()
        password = request.form['password']

        cursor.execute("SELECT * FROM registration WHERE email = %s", (email,))
        user = cursor.fetchone()

        if not user:
            flash("No account found", "danger")
            return render_template('login.html')

        if check_password_hash(user['password'], password):
            session['user_email'] = user['email']
            session['username'] = user['username']
            flash(f"Welcome {user['username']}!", "success")
            return redirect(url_for('quote_page'))

        flash("Wrong password", "danger")

    return render_template('login.html')



@app.route('/register', methods=["GET", "POST"])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email'].lower()
        password = generate_password_hash(request.form['password'])

        # check if email already exists
        cursor.execute("SELECT * FROM registration WHERE email = %s", (email,))
        if cursor.fetchone():
            flash("Email already registered", "warning")
            return render_template('register.html')

        # insert user
        cursor.execute(
            "INSERT INTO registration (username, email, password) VALUES (%s, %s, %s)",
            (name, email, password)
        )
        con.commit()

        flash("Registered successfully!", "success")
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out successfully", "success")
    return redirect(url_for('homepage'))


if __name__ == "__main__":
    app.run(debug=True)