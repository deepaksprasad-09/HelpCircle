from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash, make_response
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from werkzeug.utils import secure_filename

from functools import wraps
import sqlite3
import os
import uuid

from database import get_db, init_db


# FLASK CONFIGURATION

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Set APP_ENV=production and SECRET_KEY in Render environment variables.
APP_ENV = os.environ.get("APP_ENV", "development").lower()
SECRET_KEY = os.environ.get("SECRET_KEY")

if APP_ENV == "production" and not SECRET_KEY:
    raise RuntimeError("SECRET_KEY must be configured in production.")

app.secret_key = SECRET_KEY or "local-development-key-change-before-deployment"

# Use the Render persistent disk for uploads in production.
UPLOAD_FOLDER = os.environ.get(
    "UPLOAD_FOLDER",
    os.path.join(BASE_DIR, "static", "uploads")
)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB maximum upload

# Secure session cookies when served over HTTPS in production.
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=(APP_ENV == "production")
)

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}

# HELPER FUNCTIONS

def get_user():

    if "user_id" not in session:
        return None

    con = get_db()

    user = con.execute(
        "SELECT * FROM users WHERE id = ?",
        (session["user_id"],)
    ).fetchone()

    con.close()

    return user

def login_required(func):

    @wraps(func)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            flash("Please login first.", "warning")
            return redirect(url_for("login"))

        return func(*args, **kwargs)

    return wrapper

def role_required(*roles):

    def decorator(func):

        @wraps(func)
        def wrapper(*args, **kwargs):

            user = get_user()

            if user is None:
                session.clear()
                flash("Please login first.", "warning")
                return redirect(url_for("login"))

            if user["role"] not in roles:
                flash("You are not authorized to access this page.", "danger")
                return redirect(url_for("dashboard"))

            return func(*args, **kwargs)

        return wrapper

    return decorator

def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )

# HOME

@app.route("/")
def home():

    return render_template("index.html")

# REGISTER

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        locality = request.form.get("locality", "").strip()
        role = request.form.get("role", "").strip()
        organization = request.form.get("organization", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not all([name, email, phone, locality, role, password]):
            flash("Please fill in all required fields.", "danger")
            return render_template("register.html")

        if role not in ("volunteer", "provider"):
            flash("Invalid account role.", "danger")
            return render_template("register.html")

        if role == "provider" and not organization:
            flash("Please enter your organization name.", "danger")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
            return render_template("register.html")

        password_hash = generate_password_hash(password)

        con = get_db()

        try:

            con.execute("""
                INSERT INTO users
                (name, email, phone, locality, role,
                 organization, password_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                name,
                email,
                phone,
                locality,
                role,
                organization if role == "provider" else None,
                password_hash
            ))

            con.commit()

            flash("Registration successful! Please login.", "success")

            return redirect(url_for("login"))

        except sqlite3.IntegrityError:

            flash("This email is already registered.", "danger")

        finally:

            con.close()

    return render_template("register.html")

# LOGIN

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        con = get_db()

        user = con.execute("""
            SELECT * FROM users WHERE email = ?
        """, (email,)).fetchone()

        con.close()

        if user and check_password_hash(
            user["password_hash"], password
        ):

            session.clear()

            session["user_id"] = user["id"]
            session["username"] = user["name"]
            session["role"] = user["role"]

            flash("Login successful!", "success")

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")

# LOGOUT

@app.route("/logout")
@login_required
def logout():

    session.clear()

    flash("You have been logged out.", "success")

    return redirect(url_for("home"))

# DASHBOARD

@app.route("/dashboard")
@login_required
def dashboard():

    user = get_user()

    return render_template(
        "dashboard.html",
        user=user
    )

# DISPLAY OPPORTUNITIES

@app.route("/opportunities")
def opportunities():

    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    payment = request.args.get("payment", "").strip()

    query = """
        SELECT opportunities.*,
               users.name AS provider_name
        FROM opportunities
        JOIN users ON opportunities.provider_id = users.id
        WHERE opportunities.status = 'Approved'
          AND opportunities.city = 'Pune'
    """

    params = []

    if search:

        query += """
            AND (
                opportunities.title LIKE ?
                OR opportunities.location LIKE ?
                OR opportunities.description LIKE ?
            )
        """

        params.extend([
            f"%{search}%",
            f"%{search}%",
            f"%{search}%"
        ])

    if category:

        query += " AND opportunities.category = ?"
        params.append(category)

    if payment:

        query += " AND opportunities.payment_type = ?"
        params.append(payment)

    query += " ORDER BY opportunities.created_at DESC"

    con = get_db()

    records = con.execute(query, params).fetchall()

    con.close()

    return render_template(
        "opportunities.html",
        opportunities=records
    )

# OPPORTUNITY DETAILS

@app.route("/opportunity/<int:id>")
def opportunity_detail(id):

    con = get_db()

    opportunity = con.execute("""
        SELECT opportunities.*,
               users.name AS provider_name
        FROM opportunities
        JOIN users ON opportunities.provider_id = users.id
        WHERE opportunities.id = ?
          AND opportunities.status = 'Approved'
          AND opportunities.city = 'Pune'
    """, (id,)).fetchone()

    if opportunity is None:

        con.close()

        flash("Opportunity not found.", "danger")

        return redirect(url_for("opportunities"))

    benefits = con.execute("""
        SELECT * FROM opportunity_benefits
        WHERE opportunity_id = ?
    """, (id,)).fetchall()

    con.close()

    return render_template(
        "opportunity_detail.html",
        opportunity=opportunity,
        benefits=benefits
    )

# CREATE OPPORTUNITY

@app.route("/create-opportunity", methods=["GET", "POST"])
@login_required
@role_required("provider")
def create_opportunity():

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        location = request.form.get("location", "").strip()

        start_date = request.form.get("start_date", "")
        end_date = request.form.get("end_date", "")

        working_hours = request.form.get("working_hours", "")
        volunteers_required = request.form.get("volunteers_required", "")

        payment_type = request.form.get("payment_type", "")
        payment_amount = request.form.get("payment_amount") or None
        payment_basis = request.form.get("payment_basis", "")

        requirements = request.form.get("requirements", "")

        benefits = request.form.getlist("benefits")
        benefit_details = request.form.get("benefit_details", "")

        if not all([
            title, category, description, location,
            start_date, end_date, working_hours,
            volunteers_required, payment_type
        ]):
            flash("Please complete all required fields.", "danger")
            return render_template("create_opportunity.html")

        try:

            volunteers_required = int(volunteers_required)

            if volunteers_required <= 0:
                raise ValueError

            if payment_type not in ("Paid", "Unpaid"):
                raise ValueError

            if payment_type == "Paid":

                payment_amount = float(payment_amount)

                if payment_amount <= 0:
                    raise ValueError

            else:

                payment_amount = None
                payment_basis = None

        except (ValueError, TypeError):

            flash("Please enter valid volunteer and payment details.", "danger")
            return render_template("create_opportunity.html")

        if end_date < start_date:

            flash("End date cannot be before start date.", "danger")
            return render_template("create_opportunity.html")

        con = get_db()

        try:

            cur = con.execute("""
                INSERT INTO opportunities (
                    provider_id, title, category, description,
                    location, city, start_date, end_date,
                    working_hours, volunteers_required,
                    payment_type, payment_amount,
                    payment_basis, requirements
                )
                VALUES (?, ?, ?, ?, ?, 'Pune', ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                session["user_id"],
                title,
                category,
                description,
                location,
                start_date,
                end_date,
                working_hours,
                volunteers_required,
                payment_type,
                payment_amount,
                payment_basis,
                requirements
            ))

            opportunity_id = cur.lastrowid

            for benefit in benefits:

                con.execute("""
                    INSERT INTO opportunity_benefits
                    (opportunity_id, benefit_type, details)
                    VALUES (?, ?, ?)
                """, (
                    opportunity_id,
                    benefit,
                    benefit_details
                ))

            con.commit()

            flash(
                "Opportunity submitted! It will appear after admin approval.",
                "success"
            )

            return redirect(url_for("dashboard"))

        except sqlite3.Error:

            con.rollback()

            flash("Could not create the opportunity. Please try again.", "danger")

        finally:

            con.close()

    return render_template("create_opportunity.html")

# VOLUNTEER APPLICATION

@app.route("/apply/<int:id>", methods=["POST"])
@login_required
@role_required("volunteer")
def apply(id):

    con = get_db()

    opportunity = con.execute("""
        SELECT id FROM opportunities
        WHERE id = ?
          AND status = 'Approved'
          AND city = 'Pune'
    """, (id,)).fetchone()

    if opportunity is None:

        con.close()

        flash("This opportunity is not available.", "danger")

        return redirect(url_for("opportunities"))

    try:

        con.execute("""
            INSERT INTO applications
            (opportunity_id, volunteer_id)
            VALUES (?, ?)
        """, (id, session["user_id"]))

        con.commit()

        flash("Application submitted successfully!", "success")

    except sqlite3.IntegrityError:

        flash("You have already applied for this opportunity.", "warning")

    finally:

        con.close()

    return redirect(url_for("my_applications"))

# MY APPLICATIONS

@app.route("/my-applications")
@login_required
@role_required("volunteer")
def my_applications():

    con = get_db()

    applications = con.execute("""
        SELECT applications.*,
               opportunities.title,
               opportunities.location,
               opportunities.start_date
        FROM applications
        JOIN opportunities
        ON applications.opportunity_id = opportunities.id
        WHERE applications.volunteer_id = ?
        ORDER BY applications.applied_at DESC
    """, (session["user_id"],)).fetchall()

    con.close()

    return render_template(
        "my_applications.html",
        applications=applications
    )

# PROVIDER: MANAGE APPLICATIONS

@app.route("/manage-applications")
@login_required
@role_required("provider")
def manage_applications():

    con = get_db()

    applications = con.execute("""
        SELECT applications.*,
               users.name AS volunteer_name,
               users.email,
               opportunities.title
        FROM applications
        JOIN users
            ON applications.volunteer_id = users.id
        JOIN opportunities
            ON applications.opportunity_id = opportunities.id
        WHERE opportunities.provider_id = ?
        ORDER BY applications.applied_at DESC
    """, (session["user_id"],)).fetchall()

    con.close()

    return render_template(
        "manage_applications.html",
        applications=applications
    )

# UPDATE APPLICATION STATUS

@app.route("/application/<int:id>/update", methods=["POST"])
@login_required
@role_required("provider")
def update_application(id):

    status = request.form.get("status")

    if status not in ("Accepted", "Rejected"):
        flash("Invalid application status.", "danger")
        return redirect(url_for("manage_applications"))

    con = get_db()

    result = con.execute("""
        UPDATE applications
        SET status = ?
        WHERE id = ?
          AND opportunity_id IN (
              SELECT id FROM opportunities
              WHERE provider_id = ?
          )
    """, (
        status,
        id,
        session["user_id"]
    ))

    con.commit()

    updated = result.rowcount

    con.close()

    if updated:
        flash("Application status updated.", "success")
    else:
        flash("Application not found or access denied.", "danger")

    return redirect(url_for("manage_applications"))

# PROVIDER: EDIT OWN OPPORTUNITY

@app.route("/edit-opportunity/<int:id>", methods=["GET", "POST"])
@login_required
@role_required("provider")
def edit_opportunity(id):

    con = get_db()

    opportunity = con.execute("""
        SELECT * FROM opportunities
        WHERE id = ? AND provider_id = ?
    """, (id, session["user_id"])).fetchone()

    if opportunity is None:

        con.close()

        flash("Opportunity not found.", "danger")

        return redirect(url_for("dashboard"))

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        location = request.form.get("location", "").strip()

        if not all([title, description, location]):

            flash("Please complete the required fields.", "danger")

            con.close()

            return render_template(
                "edit_opportunity.html",
                opportunity=opportunity
            )

        con.execute("""
            UPDATE opportunities
            SET title = ?,
                description = ?,
                location = ?,
                status = 'Pending'
            WHERE id = ? AND provider_id = ?
        """, (
            title,
            description,
            location,
            id,
            session["user_id"]
        ))

        con.commit()
        con.close()

        flash("Opportunity updated and sent for approval again.", "success")

        return redirect(url_for("dashboard"))

    con.close()

    return render_template(
        "edit_opportunity.html",
        opportunity=opportunity
    )

# DELETE OWN OPPORTUNITY

@app.route("/delete-opportunity/<int:id>", methods=["POST"])
@login_required
@role_required("provider")
def delete_opportunity(id):

    con = get_db()

    con.execute("""
        DELETE FROM opportunities
        WHERE id = ? AND provider_id = ?
    """, (id, session["user_id"]))

    con.commit()

    con.close()

    flash("Opportunity deleted if it belonged to your account.", "success")

    return redirect(url_for("dashboard"))

# ADMIN DASHBOARD

@app.route("/admin")
@login_required
@role_required("admin")
def admin():

    con = get_db()

    opportunities = con.execute("""
    SELECT opportunities.*,
           users.name AS provider_name
    FROM opportunities
    JOIN users ON opportunities.provider_id = users.id
    WHERE opportunities.status = 'Pending'
    ORDER BY opportunities.created_at DESC
""").fetchall()

    con.close()

    return render_template(
        "admin.html",
        opportunities=opportunities
    )

# ADMIN: APPROVE / REJECT OPPORTUNITY

@app.route("/admin/opportunity/<int:id>", methods=["POST"])
@login_required
@role_required("admin")
def admin_update_opportunity(id):

    status = request.form.get("status")

    if status not in ("Approved", "Rejected"):
        flash("Invalid opportunity status.", "danger")
        return redirect(url_for("admin"))

    con = get_db()

    con.execute("""
        UPDATE opportunities
        SET status = ?
        WHERE id = ?
    """, (status, id))

    con.commit()

    con.close()

    flash("Opportunity review completed.", "success")

    return redirect(url_for("admin"))

# PROFILE

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():

    con = get_db()

    user = con.execute("""
        SELECT * FROM users WHERE id = ?
    """, (session["user_id"],)).fetchone()

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        locality = request.form.get("locality", "").strip()

        if not all([name, phone, locality]):

            flash("Please fill in all fields.", "danger")

        else:

            con.execute("""
                UPDATE users
                SET name = ?, phone = ?, locality = ?
                WHERE id = ?
            """, (
                name,
                phone,
                locality,
                session["user_id"]
            ))

            con.commit()

            session["username"] = name

            flash("Profile updated successfully.", "success")

            con.close()

            return redirect(url_for("profile"))

    con.close()

    return render_template("profile.html", user=user)

# FILE UPLOAD

@app.route("/upload-document", methods=["POST"])
@login_required
def upload_document():

    if "file" not in request.files:

        flash("No file selected.", "danger")

        return redirect(url_for("profile"))

    file = request.files["file"]

    if not file.filename:

        flash("Please select a file.", "danger")

        return redirect(url_for("profile"))

    if file and allowed_file(file.filename):

        original_filename = secure_filename(file.filename)

        if not original_filename:
            flash("Invalid filename.", "danger")
            return redirect(url_for("profile"))

        # Add a unique value so two uploads never overwrite each other.
        extension = original_filename.rsplit(".", 1)[1].lower()
        filename = (
            f"{session['user_id']}_{uuid.uuid4().hex}.{extension}"
        )

        file.save(
            os.path.join(app.config["UPLOAD_FOLDER"], filename)
        )

        flash("Document uploaded successfully.", "success")

    else:

        flash("Only PDF, JPG and PNG files are allowed.", "danger")

    return redirect(url_for("profile"))

# COOKIE EXAMPLE

@app.route("/save-preference", methods=["POST"])
@login_required
def save_preference():

    preference = request.form.get("preference", "")

    if preference not in ("light", "dark"):
        preference = "light"

    response = make_response(
        redirect(url_for("dashboard"))
    )

    response.set_cookie(
        "theme",
        preference,
        max_age=60 * 60 * 24 * 30,
        httponly=True,
        samesite="Lax"
    )

    return response

# CREATE ADMIN ACCOUNT

@app.cli.command("create-admin")
def create_admin():

    import getpass

    name = input("Admin name: ").strip()
    email = input("Admin email: ").strip().lower()
    phone = input("Admin phone: ").strip()
    locality = input("Admin locality: ").strip()
    password = getpass.getpass("Admin password: ")

    if not all([name, email, phone, locality, password]):
        print("All fields are required.")
        return

    con = get_db()

    try:
        con.execute("""
                INSERT INTO users (
                    name, email, phone, locality,
                    role, password_hash
                )
                VALUES (?, ?, ?, ?, 'admin', ?)
            """, (
                name,
                email,
                phone,
                locality,
                generate_password_hash(password)
            ))
        con.commit()
        print("Admin account created successfully!")

    except sqlite3.IntegrityError:
        print("This email is already registered.")

    finally:
        con.close()

# INITIALIZE DATABASE WHEN THE APP IS IMPORTED.
# Gunicorn imports this module instead of executing it as __main__.
init_db()


# RUN LOCAL DEVELOPMENT SERVER
if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=(APP_ENV == "development")
    )
