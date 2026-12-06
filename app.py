from flask import Flask,  render_template, request, redirect, url_for, flash, session
import os
import mysql.connector
from werkzeug.security import check_password_hash
from dotenv import load_dotenv

app = Flask(__name__)

# secret key
app.secret_key = os.urandom(32)
app.config["SESSION_PERMANENT"] = False

SCHOOL_NAME = "ALLIED GRAMER SCHOOL SYSTEM"

# connect database
load_dotenv()

DB_HOST = os.getenv("DB_HOST")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME")

app.jinja_env.globals["school_name"] = SCHOOL_NAME

def get_connection():
    return mysql.connector.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME
    )
    
def show_database_error(error):
    if error.errno == 1062:
        flash("This record already exists.", "error")
    elif error.errno == 1451:
        flash("Cannot delete this record because other records are using it.", "error")
    elif error.errno == 1452:
        flash("The selected student, class or subject does not exist.", "error")
    else:
        flash("Database error: " + str(error), "error")


def get_data(sql, values=()):
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(sql, values)
        rows = cursor.fetchall()
        cursor.close()
        connection.close()
        return rows
    except mysql.connector.Error as error:
        show_database_error(error)
        return []
    
def run_query(sql, values=()):
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(sql, values)
        connection.commit()         
        cursor.close()
        connection.close()
        return True
    except mysql.connector.Error as error:
        show_database_error(error)
        return False
    
      
def get_number(sql):
    rows = get_data(sql)
    if len(rows) == 0:
        return 0
    first_value = list(rows[0].values())[0]
    if first_value is None:
        return 0
    return first_value

def logged_in():
    return session.get("logged_in") == True

def calculate_grade(percentage):
    if percentage >= 85:
        return "A"
    elif percentage >= 75:
        return "B"
    elif percentage >= 65:
        return "C"
    elif percentage >= 55:
        return "D"
    else:
        return "F"
    
    
# login and log out route
@app.route("/", methods=["GET", "POST"])
def login():
    if logged_in():
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT * FROM admin WHERE username = %s", (username,))
        admin = cursor.fetchone()

        cursor.close()
        connection.close()

        if admin and check_password_hash(admin["password"], password):
            session["logged_in"] = True
            return redirect(url_for("dashboard"))
        else:
            flash("Incorrect username or password.", "error")
            return redirect(url_for("login"))

    return render_template("login.html")  

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


# dashboard route 
@app.route("/dashboard")
def dashboard():
    if not logged_in():
        return redirect(url_for("login"))

    total_students = get_number("SELECT COUNT(*) FROM students")
    total_teachers = get_number("SELECT COUNT(*) FROM teachers")
    total_classes = get_number("SELECT COUNT(*) FROM classes")
    total_fees = get_number("SELECT SUM(amount) FROM fees WHERE status = 'Paid'")

    recent_students = get_data(
        "SELECT students.name, students.roll_number, students.admission_date, classes.class_name "
        "FROM students JOIN classes ON students.class_id = classes.id "
        "ORDER BY students.id DESC LIMIT 5"
    )
    recent_fees = get_data(
        "SELECT students.name, fees.amount, fees.payment_date, fees.status "
        "FROM fees JOIN students ON fees.student_id = students.id "
        "ORDER BY fees.id DESC LIMIT 5"
    )

    return render_template(
        "dashboard.html",
        total_students=total_students,
        total_teachers=total_teachers,
        total_classes=total_classes,
        total_fees=total_fees,
        recent_students=recent_students,
        recent_fees=recent_fees
    )
    
    
# student route
@app.route("/students", methods=["GET", "POST"])
def students():
    if not logged_in():
        return redirect(url_for("login"))
    if request.method == "POST":
        roll_number = request.form.get("roll_number", "").strip()
        name = request.form.get("name", "").strip()
        father_name = request.form.get("father_name", "").strip()
        class_id = request.form.get("class_id", "")
        contact = request.form.get("contact", "").strip()
        address = request.form.get("address", "").strip()
        admission_date = request.form.get("admission_date", "")

        if not (roll_number and name and father_name and class_id and contact and address and admission_date):
            flash("Please fill in all the fields.", "error")
            return redirect(url_for("students"))

        sql = ("INSERT INTO students (roll_number, name, father_name, class_id, contact, address, admission_date) "
               "VALUES (%s, %s, %s, %s, %s, %s, %s)")
        values = (roll_number, name, father_name, class_id, contact, address, admission_date)
        if run_query(sql, values):
            flash("Student added successfully.", "success")
        return redirect(url_for("students"))
    classes_list = get_data("SELECT * FROM classes ORDER BY class_name")
    students_list = get_data(
        "SELECT students.*, classes.class_name FROM students "
        "JOIN classes ON students.class_id = classes.id ORDER BY students.id DESC"
    )
    edit_student = None
    edit_id = request.args.get("edit")
    if edit_id:
        found = get_data("SELECT * FROM students WHERE id = %s", (edit_id,))
        if len(found) > 0:
            edit_student = found[0]

    return render_template("students.html", classes_list=classes_list,students_list=students_list, edit_student=edit_student)


@app.route("/students/update/<int:student_id>", methods=["POST"])
def update_student(student_id):
    if not logged_in():
        return redirect(url_for("login"))

    roll_number = request.form.get("roll_number", "").strip()
    name = request.form.get("name", "").strip()
    father_name = request.form.get("father_name", "").strip()
    class_id = request.form.get("class_id", "")
    contact = request.form.get("contact", "").strip()
    address = request.form.get("address", "").strip()
    admission_date = request.form.get("admission_date", "")

    if not (roll_number and name and father_name and class_id and contact and address and admission_date):
        flash("Please fill in all the fields.", "error")
        return redirect(url_for("students", edit=student_id))

    sql = ("UPDATE students SET roll_number = %s, name = %s, father_name = %s, class_id = %s, "
           "contact = %s, address = %s, admission_date = %s WHERE id = %s")
    values = (roll_number, name, father_name, class_id, contact, address, admission_date, student_id)
    if run_query(sql, values):
        flash("Student updated successfully.", "success")
    return redirect(url_for("students"))


@app.route("/students/delete/<int:student_id>", methods=["POST"])
def delete_student(student_id):
    if not logged_in():
        return redirect(url_for("login"))

    if run_query("DELETE FROM students WHERE id = %s", (student_id,)):
        flash("Student deleted successfully.", "success")
    return redirect(url_for("students"))


#teacher route

@app.route("/teachers", methods=["GET", "POST"])
def teachers():
    if not logged_in():
        return redirect(url_for("login"))

    if request.method == "POST":
        teacher_id = request.form.get("teacher_id", "").strip()
        name = request.form.get("name", "").strip()
        contact = request.form.get("contact", "").strip()
        email = request.form.get("email", "").strip()
        subject = request.form.get("subject", "").strip()
        salary = request.form.get("salary", "").strip()

        if not (teacher_id and name and contact and email and subject and salary):
            flash("Please fill in all the fields.", "error")
            return redirect(url_for("teachers"))

        try:
            salary = float(salary)
        except ValueError:
            flash("Salary must be a number.", "error")
            return redirect(url_for("teachers"))

        sql = ("INSERT INTO teachers (teacher_id, name, contact, email, subject, salary) "
               "VALUES (%s, %s, %s, %s, %s, %s)")
        if run_query(sql, (teacher_id, name, contact, email, subject, salary)):
            flash("Teacher added successfully.", "success")
        return redirect(url_for("teachers"))

    teachers_list = get_data("SELECT * FROM teachers ORDER BY id DESC")

    edit_teacher = None
    edit_id = request.args.get("edit")
    if edit_id:
        found = get_data("SELECT * FROM teachers WHERE id = %s", (edit_id,))
        if len(found) > 0:
            edit_teacher = found[0]

    return render_template("teachers.html", teachers_list=teachers_list, edit_teacher=edit_teacher)


@app.route("/teachers/update/<int:id>", methods=["POST"])
def update_teacher(id):
    if not logged_in():
        return redirect(url_for("login"))

    teacher_id = request.form.get("teacher_id", "").strip()
    name = request.form.get("name", "").strip()
    contact = request.form.get("contact", "").strip()
    email = request.form.get("email", "").strip()
    subject = request.form.get("subject", "").strip()
    salary = request.form.get("salary", "").strip()

    if not (teacher_id and name and contact and email and subject and salary):
        flash("Please fill in all the fields.", "error")
        return redirect(url_for("teachers", edit=id))

    try:
        salary = float(salary)
    except ValueError:
        flash("Salary must be a number.", "error")
        return redirect(url_for("teachers", edit=id))

    sql = ("UPDATE teachers SET teacher_id = %s, name = %s, contact = %s, email = %s, "
           "subject = %s, salary = %s WHERE id = %s")
    if run_query(sql, (teacher_id, name, contact, email, subject, salary, id)):
        flash("Teacher updated successfully.", "success")
    return redirect(url_for("teachers"))


@app.route("/teachers/delete/<int:id>", methods=["POST"])
def delete_teacher(id):
    if not logged_in():
        return redirect(url_for("login"))

    if run_query("DELETE FROM teachers WHERE id = %s", (id,)):
        flash("Teacher deleted successfully.", "success")
    return redirect(url_for("teachers"))

#Class and subject  route

@app.route("/classes", methods=["GET", "POST"])
def classes():
    if not logged_in():
        return redirect(url_for("login"))
    if request.method == "POST":
        class_name = request.form.get("class_name", "").strip()
        if not class_name:
            flash("Please enter a class name.", "error")
            return redirect(url_for("classes"))

        if run_query("INSERT INTO classes (class_name) VALUES (%s)", (class_name,)):
            flash("Class added successfully.", "success")
        return redirect(url_for("classes"))

    classes_list = get_data("SELECT * FROM classes ORDER BY class_name")
    subjects_list = get_data(
        "SELECT subjects.id, subjects.subject_name, classes.class_name "
        "FROM subjects JOIN classes ON subjects.class_id = classes.id "
        "ORDER BY classes.class_name, subjects.subject_name"
    )
    return render_template("classes.html", classes_list=classes_list, subjects_list=subjects_list)


@app.route("/subjects/add", methods=["POST"])
def add_subject():
    if not logged_in():
        return redirect(url_for("login"))

    subject_name = request.form.get("subject_name", "").strip()
    class_id = request.form.get("class_id", "")

    if not subject_name or not class_id:
        flash("Please enter a subject name and select a class.", "error")
        return redirect(url_for("classes"))

    sql = "INSERT INTO subjects (subject_name, class_id) VALUES (%s, %s)"
    if run_query(sql, (subject_name, class_id)):
        flash("Subject added successfully.", "success")
    return redirect(url_for("classes"))


@app.route("/classes/delete/<int:class_id>", methods=["POST"])
def delete_class(class_id):
    if not logged_in():
        return redirect(url_for("login"))
    if run_query("DELETE FROM classes WHERE id = %s", (class_id,)):
        flash("Class deleted successfully.", "success")
    return redirect(url_for("classes"))


@app.route("/subjects/delete/<int:subject_id>", methods=["POST"])
def delete_subject(subject_id):
    if not logged_in():
        return redirect(url_for("login"))
    if run_query("DELETE FROM subjects WHERE id = %s", (subject_id,)):
        flash("Subject deleted successfully.", "success")
    return redirect(url_for("classes"))


# attendnce route
@app.route("/attendance", methods=["GET", "POST"])
def attendance():
    if not logged_in():
        return redirect(url_for("login"))

    if request.method == "POST":
        student_id = request.form.get("student_id", "")
        attendance_date = request.form.get("attendance_date", "")
        status = request.form.get("status", "")

        if not (student_id and attendance_date and status):
            flash("Please fill in all the fields.", "error")
            return redirect(url_for("attendance"))

        sql = "INSERT INTO attendance (student_id, attendance_date, status) VALUES (%s, %s, %s)"
        if run_query(sql, (student_id, attendance_date, status)):
            flash("Attendance saved successfully.", "success")
        return redirect(url_for("attendance"))

    students_list = get_data("SELECT id, roll_number, name FROM students ORDER BY name")
    attendance_list = get_data(
        "SELECT attendance.attendance_date, attendance.status, students.name, students.roll_number "
        "FROM attendance JOIN students ON attendance.student_id = students.id "
        "ORDER BY attendance.attendance_date DESC, students.name"
    )
    return render_template("attendance.html", students_list=students_list, attendance_list=attendance_list)

# exam and reult route

@app.route("/results", methods=["GET", "POST"])
def results():
    if not logged_in():
        return redirect(url_for("login"))

    if request.method == "POST":
        student_id = request.form.get("student_id", "")
        subject_id = request.form.get("subject_id", "")
        obtained_marks = request.form.get("obtained_marks", "").strip()
        total_marks = request.form.get("total_marks", "").strip()

        if not (student_id and subject_id and obtained_marks and total_marks):
            flash("Please fill in all the fields.", "error")
            return redirect(url_for("results"))

        try:
            obtained_marks = int(obtained_marks)
            total_marks = int(total_marks)
        except ValueError:
            flash("Marks must be whole numbers.", "error")
            return redirect(url_for("results"))

        if total_marks <= 0 or obtained_marks < 0:
            flash("Total marks must be more than 0 and obtained marks cannot be negative.", "error")
            return redirect(url_for("results"))

        if obtained_marks > total_marks:
            flash("Obtained marks cannot be more than total marks.", "error")
            return redirect(url_for("results"))

        sql = ("INSERT INTO results (student_id, subject_id, obtained_marks, total_marks) "
               "VALUES (%s, %s, %s, %s)")
        if run_query(sql, (student_id, subject_id, obtained_marks, total_marks)):
            flash("Result saved successfully.", "success")
        return redirect(url_for("results"))

    students_list = get_data("SELECT id, roll_number, name FROM students ORDER BY name")
    subjects_list = get_data(
        "SELECT subjects.id, subjects.subject_name, classes.class_name "
        "FROM subjects JOIN classes ON subjects.class_id = classes.id "
        "ORDER BY classes.class_name, subjects.subject_name"
    )
    results_list = get_data(
        "SELECT results.id, students.name, students.roll_number, subjects.subject_name, "
        "results.obtained_marks, results.total_marks "
        "FROM results "
        "JOIN students ON results.student_id = students.id "
        "JOIN subjects ON results.subject_id = subjects.id "
        "ORDER BY results.id DESC"
    )
    for result in results_list:
        percentage = result["obtained_marks"] / result["total_marks"] * 100
        result["percentage"] = round(percentage, 1)
        result["grade"] = calculate_grade(percentage)

    return render_template("results.html", students_list=students_list, subjects_list=subjects_list, results_list=results_list)

# fee route
@app.route("/fees", methods=["GET", "POST"])
def fees():
    if not logged_in():
        return redirect(url_for("login"))

    if request.method == "POST":
        student_id = request.form.get("student_id", "")
        amount = request.form.get("amount", "").strip()
        payment_date = request.form.get("payment_date", "")
        status = request.form.get("status", "")

        if not (student_id and amount and payment_date and status):
            flash("Please fill in all the fields.", "error")
            return redirect(url_for("fees"))

        try:
            amount = float(amount)
        except ValueError:
            flash("Amount must be a number.", "error")
            return redirect(url_for("fees"))

        if amount <= 0:
            flash("Amount must be more than 0.", "error")
            return redirect(url_for("fees"))

        sql = "INSERT INTO fees (student_id, amount, payment_date, status) VALUES (%s, %s, %s, %s)"
        if run_query(sql, (student_id, amount, payment_date, status)):
            flash("Fee record saved successfully.", "success")
        return redirect(url_for("fees"))

    students_list = get_data("SELECT id, roll_number, name FROM students ORDER BY name")
    fees_list = get_data(
        "SELECT fees.amount, fees.payment_date, fees.status, students.name, students.roll_number "
        "FROM fees JOIN students ON fees.student_id = students.id "
        "ORDER BY fees.id DESC"
    )
    return render_template("fees.html", students_list=students_list, fees_list=fees_list)


if __name__ == "__main__":
    app.run(debug=True)