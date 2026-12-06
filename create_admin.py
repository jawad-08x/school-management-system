
import mysql.connector
from werkzeug.security import generate_password_hash

DB_HOST = "localhost"
DB_USER = "root"
DB_PASSWORD = "jt2007"
DB_NAME = "school_management_new"

username = "agss206"
password = "proportional1200"

try:
    connection = mysql.connector.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME
    )

    cursor = connection.cursor()

    hashed_password = generate_password_hash(password)

    cursor.execute(
        "INSERT INTO admin (username, password) VALUES (%s, %s)",
        (username, hashed_password)
    )

    connection.commit()

    print("Admin account created successfully!")

    cursor.close()
    connection.close()

except mysql.connector.Error as error:
    print("Database error:", error)

