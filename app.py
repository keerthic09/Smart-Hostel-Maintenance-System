from aws_config import s3, BUCKET_NAME
from flask import Flask, render_template, request, redirect, session, flash
import os
from werkzeug.utils import secure_filename
from config import Config
from database import db, User, Complaint

# ==========================
# Flask Configuration
# ==========================

app = Flask(__name__)
app.secret_key = "hostel_secret_key"

app.config.from_object(Config)

db.init_app(app)

# ==========================
# Create Database & Admin
# ==========================

with app.app_context():
    db.create_all()

    print("Checking admin user...")

    admin = User.query.filter_by(email="admin@hostel.com").first()

    if admin is None:
        print("Creating admin user...")

        admin = User(
            name="Admin",
            email="admin@hostel.com",
            password="admin123",
            role="admin"
        )

        db.session.add(admin)
        db.session.commit()

        print("Admin created successfully!")

    else:
        print("Admin already exists!")


# ==========================
# Login
# ==========================
@app.route("/", methods=["GET", "POST"])
def home():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(
            email=email,
            password=password
        ).first()

        if user:

            session["user_id"] = user.id
            session["user_name"] = user.name
            session["role"] = user.role

            print("DEBUG - User name:", user.name)
            print("DEBUG - Session name:", session["user_name"])

            if user.role == "admin":
                return redirect("/admin-dashboard")

            return redirect("/student-dashboard")

        else:
            flash("Invalid Email or Password!", "danger")
            return redirect("/")

    return render_template("login.html")
# ==========================
# Registration
# ==========================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]
        confirm_password = request.form["confirm_password"]

        if password != confirm_password:
            flash("Passwords do not match!", "danger")
            return redirect("/register")

        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            flash("Email already exists!", "warning")
            return redirect("/register")

        new_user = User(
            name=name,
            email=email,
            password=password,
            role="student"
        )

        db.session.add(new_user)
        db.session.commit()
        flash("Registration Successful! Please Login.", "success")
        return redirect("/")

    return render_template("register.html")


@app.route("/student-dashboard")
def student_dashboard():

    if "user_id" not in session:
        return redirect("/")
    print("Session:", dict(session))

    print("Username in session:", session.get("user_name"))

    total = Complaint.query.filter_by(
        student_id=session["user_id"]
    ).count()

    pending = Complaint.query.filter_by(
        student_id=session["user_id"],
        status="Pending"
    ).count()

    resolved = Complaint.query.filter_by(
        student_id=session["user_id"],
        status="Resolved"
    ).count()

    complaints = Complaint.query.filter_by(
        student_id=session["user_id"]
    ).order_by(
        Complaint.created_date.desc()
    ).limit(5).all()

    return render_template(
        "student_dashboard.html",
        username=session["user_name"],
        total=total,
        pending=pending,
        resolved=resolved,
        complaints=complaints
    )
# ==========================
# Raise Complaint
# ==========================

@app.route("/raise-complaint", methods=["GET", "POST"])
def raise_complaint():

    if "user_id" not in session:
        return redirect("/")

    if request.method == "POST":

        room_no = request.form["room_no"]
        category = request.form["category"]
        description = request.form["description"]
        image = request.files["image"]
        image_name = ""

        if image and image.filename != "":
            image_name = image.filename

            s3.upload_fileobj(
                image,
                BUCKET_NAME,
                image_name
            )

        image = request.files.get("image")

        image_name = None

        if image and image.filename != "":

            image_name = secure_filename(image.filename)

            upload_folder = os.path.join(
                app.root_path,
                "static",
                "uploads"
            )

            os.makedirs(upload_folder, exist_ok=True)

            image.save(
                os.path.join(
                    upload_folder,
                    image_name
                )
            )

        complaint = Complaint(
    student_id=session["user_id"],
    room_no=room_no,
    category=category,
    description=description,
    image_url=image_name
)

        db.session.add(complaint)

        db.session.commit()
        flash("Complaint submitted successfully!", "success")
        return redirect("/my-complaints")

    return render_template(
        "raise_complaint.html",
        username=session["user_name"]
    )
# ==========================
# My Complaints
# ==========================

@app.route("/my-complaints")
def my_complaints():

    if "user_id" not in session:
        return redirect("/")

    search = request.args.get("search", "")
    status = request.args.get("status", "All")

    query = Complaint.query.filter(
        Complaint.student_id == session["user_id"]
    )

    if search:
        query = query.filter(
            db.or_(
                Complaint.category.ilike(f"%{search}%"),
                Complaint.description.ilike(f"%{search}%")
            )
        )

    if status != "All":
        query = query.filter_by(status=status)

    complaints = query.order_by(
        Complaint.created_date.desc()
    ).all()

    return render_template(
        "my_complaints.html",
        complaints=complaints,
        username=session["user_name"],
        search=search,
        status=status
    )
# ==========================
# Student Profile
# ==========================

@app.route("/profile", methods=["GET", "POST"])
def profile():

    if "user_id" not in session:
        return redirect("/")

    user = User.query.get(session["user_id"])

    if request.method == "POST":

        user.name = request.form["name"]
        user.email = request.form["email"]

        db.session.commit()

        session["user_name"] = user.name

        return redirect("/profile")

    total = Complaint.query.filter_by(student_id=user.id).count()

    pending = Complaint.query.filter_by(
        student_id=user.id,
        status="Pending"
    ).count()

    resolved = Complaint.query.filter_by(
        student_id=user.id,
        status="Resolved"
    ).count()

    return render_template(
        "profile.html",
        user=user,
        total=total,
        pending=pending,
        resolved=resolved,
        username=session["user_name"]
    )
# ==========================
# Admin Dashboard
# ==========================
@app.route("/admin-dashboard")
def admin_dashboard():

    if "user_id" not in session:
        return redirect("/")

    search = request.args.get("search", "")
    status = request.args.get("status", "All")

    query = Complaint.query

    if search:
        query = query.filter(
            db.or_(
                Complaint.category.ilike(f"%{search}%"),
                Complaint.description.ilike(f"%{search}%"),
                Complaint.assigned_worker.ilike(f"%{search}%")
            )
        )

    if status != "All":
        query = query.filter_by(status=status)

    complaints = query.order_by(
        Complaint.created_date.desc()
    ).all()

    total = Complaint.query.count()

    pending = Complaint.query.filter_by(
        status="Pending"
    ).count()

    progress = Complaint.query.filter_by(
        status="In Progress"
    ).count()

    resolved = Complaint.query.filter_by(
        status="Resolved"
    ).count()

    return render_template(
        "admin_dashboard.html",
        complaints=complaints,
        total=total,
        pending=pending,
        progress=progress,
        resolved=resolved,
        username=session["user_name"],
        search=search,
        status=status
    )

# ==========================
# Update Complaint
# ==========================

@app.route("/update/<int:id>", methods=["GET", "POST"])
def update_complaint(id):

    if "user_id" not in session:
        return redirect("/")

    complaint = Complaint.query.get_or_404(id)

    if request.method == "POST":

        complaint.assigned_worker = request.form["worker"]
        complaint.status = request.form["status"]

        db.session.commit()
        flash("Complaint updated successfully!", "success")
        return redirect("/admin-dashboard")

    return render_template(
        "update_complaint.html",
        complaint=complaint,
        username=session["user_name"]
    )


# ==========================
# Logout
# ==========================

@app.route("/logout")
def logout():

    session.clear()

    return redirect("/")


# ==========================
# Run Application
# ==========================

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)