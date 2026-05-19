

import mysql.connector
import csv
import hashlib
import datetime
import os
import getpass


DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "momo",       # Change this if your MySQL password is different
    "database": "spa_db"
}


current_user = {
    "id": None,
    "username": None,
    "role": None,
    "student_id": None
}


def get_connection():
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except mysql.connector.Error as e:
        print(f"[ERROR] Could not connect to database: {e}")
        return None


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def print_separator(char="─", width=60):
    print(char * width)

def print_header(title):
    print_separator()
    print(f"  {title}")
    print_separator()

def print_table(headers, rows):
    if not rows:
        print("  (no records found)")
        return
    col_widths = [len(h) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(val)))
    fmt = "  " + "  ".join(f"{{:<{w}}}" for w in col_widths)
    print(fmt.format(*headers))
    print("  " + "  ".join("─" * w for w in col_widths))
    for row in rows:
        print(fmt.format(*[str(v) for v in row]))


def log_audit(action, details=""):
    
    try:
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO audit_log (user_id, action, details, timestamp) "
            "VALUES (%s, %s, %s, %s)",
            (current_user["id"], action, details, datetime.datetime.now())
        )
        conn.commit()
        cur.close()
        conn.close()
    except Exception:
        pass   # Audit must never crash the app


def login():
    
    print_header("Student Performance Analyzer — Login")
    username = input("  Username: ").strip()
    password = getpass.getpass("  Password: ")

    conn = get_connection()
    if not conn:
        return False

    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(
            "SELECT id, username, password_hash, role, is_active "
            "FROM users WHERE username = %s",
            (username,)
        )
        user = cur.fetchone()
        cur.close()
        conn.close()

        if not user:
            print("  [!] Username not found.")
            log_audit("LOGIN_FAIL", f"unknown user: {username}")
            return False

        if not user["is_active"]:
            print("  [!] Account is disabled. Contact your administrator.")
            log_audit("LOGIN_FAIL", f"inactive account: {username}")
            return False

        if user["password_hash"] != hash_password(password):
            print("  [!] Incorrect password.")
            log_audit("LOGIN_FAIL", f"wrong password for: {username}")
            return False

        # Successful login — populate session
        current_user["id"]       = user["id"]
        current_user["username"] = user["username"]
        current_user["role"]     = user["role"]

        # If student role, fetch linked student_id
        if user["role"] == "student":
            conn2 = get_connection()
            cur2  = conn2.cursor()
            cur2.execute("SELECT id FROM students WHERE user_id = %s", (user["id"],))
            row = cur2.fetchone()
            current_user["student_id"] = row[0] if row else None
            cur2.close()
            conn2.close()

        log_audit("LOGIN_SUCCESS", f"role={user['role']}")
        print(f"\n  Welcome, {user['username']}!  (role: {user['role']})\n")
        return True

    except mysql.connector.Error as e:
        print(f"  [ERROR] Login query failed: {e}")
        return False

# ── STUDENT CRUD ─────────────────────────────────────────────────────────────

def add_student():
    """Insert a new student record into the students table."""
    print_header("Add Student")
    try:
        name   = input("  Full name       : ").strip()
        dept   = input("  Department      : ").strip()
        marks_input = input("  Marks (0-100)   : ").strip()
        marks  = float(marks_input)
        if not (0 <= marks <= 100):
            print("  [!] Marks must be between 0 and 100.")
            return

        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO students (name, department, marks, enrolled_at) "
            "VALUES (%s, %s, %s, %s)",
            (name, dept, marks, datetime.datetime.now())
        )
        conn.commit()
        student_id = cur.lastrowid
        cur.close()
        conn.close()
        log_audit("ADD_STUDENT", f"id={student_id} name={name} dept={dept} marks={marks}")
        print(f"  [✓] Student '{name}' added successfully (ID: {student_id}).")
    except ValueError:
        print("  [!] Invalid marks value. Please enter a number.")
    except mysql.connector.Error as e:
        print(f"  [ERROR] Could not add student: {e}")

def view_students():
    """Display all students sorted by ID in tabular format."""
    print_header("All Students")
    try:
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, department, marks, enrolled_at "
            "FROM students ORDER BY id"
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
        print_table(
            ["ID", "Name", "Department", "Marks", "Enrolled At"],
            rows
        )
    except mysql.connector.Error as e:
        print(f"  [ERROR] Could not fetch students: {e}")

def search_by_dept():
    """Search students by department (case-insensitive)."""
    print_header("Search by Department")
    try:
        dept = input("  Department name : ").strip()
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, department, marks "
            "FROM students WHERE LOWER(department) = LOWER(%s) ORDER BY marks DESC",
            (dept,)
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
        print(f"\n  Results for department: {dept}")
        print_table(["ID", "Name", "Department", "Marks"], rows)
    except mysql.connector.Error as e:
        print(f"  [ERROR] Search failed: {e}")

def update_student():
    """Update marks or department for a student given their ID."""
    print_header("Update Student")
    try:
        sid = int(input("  Student ID to update : ").strip())
        print("  What to update?")
        print("    1. Marks")
        print("    2. Department")
        choice = input("  Choice: ").strip()

        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()

        if choice == "1":
            new_marks = float(input("  New marks (0-100) : ").strip())
            if not (0 <= new_marks <= 100):
                print("  [!] Marks must be between 0 and 100.")
                return
            cur.execute(
                "UPDATE students SET marks = %s WHERE id = %s",
                (new_marks, sid)
            )
            log_audit("UPDATE_STUDENT", f"id={sid} marks={new_marks}")
        elif choice == "2":
            new_dept = input("  New department : ").strip()
            cur.execute(
                "UPDATE students SET department = %s WHERE id = %s",
                (new_dept, sid)
            )
            log_audit("UPDATE_STUDENT", f"id={sid} dept={new_dept}")
        else:
            print("  [!] Invalid choice.")
            cur.close()
            conn.close()
            return

        if cur.rowcount == 0:
            print(f"  [!] No student found with ID {sid}.")
        else:
            conn.commit()
            print(f"  [✓] Student ID {sid} updated successfully.")
        cur.close()
        conn.close()
    except ValueError:
        print("  [!] Invalid input. Please enter numeric values where required.")
    except mysql.connector.Error as e:
        print(f"  [ERROR] Update failed: {e}")

def delete_student():
    """Delete a student by ID — Admin only, requires confirmation."""
    print_header("Delete Student")
    try:
        sid = int(input("  Student ID to delete : ").strip())
        confirm = input(f"  Confirm delete ID {sid}? (yes/no) : ").strip().lower()
        if confirm != "yes":
            print("  Deletion cancelled.")
            return

        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute("DELETE FROM students WHERE id = %s", (sid,))
        if cur.rowcount == 0:
            print(f"  [!] No student found with ID {sid}.")
        else:
            conn.commit()
            log_audit("DELETE_STUDENT", f"id={sid}")
            print(f"  [✓] Student ID {sid} deleted.")
        cur.close()
        conn.close()
    except ValueError:
        print("  [!] Invalid ID. Please enter a number.")
    except mysql.connector.Error as e:
        print(f"  [ERROR] Delete failed: {e}")

def view_own_record():
    """Student role: view only the record linked to their user_id."""
    print_header("My Record")
    try:
        if not current_user["student_id"]:
            print("  [!] No student record is linked to your account.")
            return
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, department, marks, enrolled_at "
            "FROM students WHERE id = %s",
            (current_user["student_id"],)
        )
        row = cur.fetchone()
        cur.close()
        conn.close()
        if row:
            print_table(["ID", "Name", "Department", "Marks", "Enrolled At"], [row])
        else:
            print("  [!] Record not found.")
    except mysql.connector.Error as e:
        print(f"  [ERROR] Could not fetch record: {e}")

# ── ANALYTICS ────────────────────────────────────────────────────────────────

def dashboard():
    """Live analytics dashboard — total, avg, highest, lowest marks."""
    print_header("Analytics Dashboard")
    try:
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute("""
            SELECT
                COUNT(*)            AS total_students,
                ROUND(AVG(marks),2) AS avg_marks,
                MAX(marks)          AS highest_marks,
                MIN(marks)          AS lowest_marks
            FROM students
        """)
        row = cur.fetchone()
        cur.close()
        conn.close()
        if row:
            print(f"  Total students : {row[0]}")
            print(f"  Average marks  : {row[1]}")
            print(f"  Highest marks  : {row[2]}")
            print(f"  Lowest marks   : {row[3]}")
    except mysql.connector.Error as e:
        print(f"  [ERROR] Dashboard query failed: {e}")

def view_analytics():
    """Department-wise average, highest, and lowest marks."""
    print_header("Department-wise Analytics")
    try:
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute("""
            SELECT
                department,
                COUNT(*)            AS students,
                ROUND(AVG(marks),2) AS avg_marks,
                MAX(marks)          AS highest,
                MIN(marks)          AS lowest
            FROM students
            GROUP BY department
            ORDER BY avg_marks DESC
        """)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        print_table(["Department", "Students", "Avg Marks", "Highest", "Lowest"], rows)
    except mysql.connector.Error as e:
        print(f"  [ERROR] Analytics query failed: {e}")

def marks_distribution():
    """Grade distribution using SQL CASE inside SUM()."""
    print_header("Marks Distribution by Grade")
    try:
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute("""
            SELECT
                SUM(CASE WHEN marks >= 90              THEN 1 ELSE 0 END) AS A_grade,
                SUM(CASE WHEN marks >= 75 AND marks < 90 THEN 1 ELSE 0 END) AS B_grade,
                SUM(CASE WHEN marks >= 60 AND marks < 75 THEN 1 ELSE 0 END) AS C_grade,
                SUM(CASE WHEN marks >= 40 AND marks < 60 THEN 1 ELSE 0 END) AS D_grade,
                SUM(CASE WHEN marks <  40              THEN 1 ELSE 0 END) AS F_grade
            FROM students
        """)
        row = cur.fetchone()
        cur.close()
        conn.close()
        if row:
            data = [
                ("A (≥ 90)",   row[0]),
                ("B (75–89)",  row[1]),
                ("C (60–74)",  row[2]),
                ("D (40–59)",  row[3]),
                ("F (< 40)",   row[4]),
            ]
            print_table(["Grade Band", "Count"], data)
    except mysql.connector.Error as e:
        print(f"  [ERROR] Distribution query failed: {e}")

def show_top_performers():
    """Show the top 3 students by marks."""
    print_header("Top 3 Performers")
    try:
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute("""
            SELECT id, name, department, marks
            FROM students
            ORDER BY marks DESC
            LIMIT 3
        """)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        print_table(["ID", "Name", "Department", "Marks"], rows)
    except mysql.connector.Error as e:
        print(f"  [ERROR] Top performers query failed: {e}")

def dept_leaderboard():
    """Departments ranked by average marks descending."""
    print_header("Department Leaderboard")
    try:
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute("""
            SELECT department, ROUND(AVG(marks),2) AS avg_marks
            FROM students
            GROUP BY department
            ORDER BY avg_marks DESC
        """)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        ranked = [(i+1, r[0], r[1]) for i, r in enumerate(rows)]
        print_table(["Rank", "Department", "Avg Marks"], ranked)
    except mysql.connector.Error as e:
        print(f"  [ERROR] Leaderboard query failed: {e}")

def add_bonus_marks():
    """Add bonus marks to all students in a department; cap at 100 using LEAST()."""
    print_header("Add Bonus Marks")
    try:
        dept  = input("  Department      : ").strip()
        bonus = float(input("  Bonus marks to add : ").strip())
        if bonus <= 0:
            print("  [!] Bonus must be a positive number.")
            return
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute(
            "UPDATE students SET marks = LEAST(marks + %s, 100) "
            "WHERE LOWER(department) = LOWER(%s)",
            (bonus, dept)
        )
        count = cur.rowcount
        conn.commit()
        cur.close()
        conn.close()
        log_audit("BONUS_MARKS", f"dept={dept} bonus={bonus} affected={count}")
        print(f"  [✓] Added {bonus} bonus marks to {count} student(s) in '{dept}'.")
    except ValueError:
        print("  [!] Invalid bonus value.")
    except mysql.connector.Error as e:
        print(f"  [ERROR] Bonus marks update failed: {e}")

def export_high_performers():
    """Export students above the overall average to a timestamped CSV."""
    print_header("Export High Performers to CSV")
    try:
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        # Fetch overall average first
        cur.execute("SELECT AVG(marks) FROM students")
        avg = cur.fetchone()[0]
        if avg is None:
            print("  [!] No students in database.")
            cur.close()
            conn.close()
            return

        cur.execute(
            "SELECT id, name, department, marks, enrolled_at "
            "FROM students WHERE marks > %s ORDER BY marks DESC",
            (avg,)
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename  = f"high_performers_{timestamp}.csv"
        with open(filename, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "Name", "Department", "Marks", "Enrolled At"])
            writer.writerows(rows)

        log_audit("EXPORT_CSV", f"file={filename} count={len(rows)} avg_threshold={round(avg,2)}")
        print(f"  [✓] Exported {len(rows)} student(s) (above avg {round(avg,2)}) to '{filename}'.")
    except mysql.connector.Error as e:
        print(f"  [ERROR] Export failed: {e}")

# ── USER MANAGEMENT (Admin only) ─────────────────────────────────────────────

def create_user():
    """Create a new user account; if student role, also insert into students."""
    print_header("Create User Account")
    try:
        username = input("  Username : ").strip()
        password = getpass.getpass("  Password : ")
        confirm  = getpass.getpass("  Confirm  : ")
        if password != confirm:
            print("  [!] Passwords do not match.")
            return

        print("  Role options: admin / faculty / student")
        role = input("  Role     : ").strip().lower()
        if role not in ("admin", "faculty", "student"):
            print("  [!] Invalid role.")
            return

        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (username, password_hash, role, is_active, created_at) "
            "VALUES (%s, %s, %s, 1, %s)",
            (username, hash_password(password), role, datetime.datetime.now())
        )
        conn.commit()
        new_uid = cur.lastrowid

        if role == "student":
            name  = input("  Student full name  : ").strip()
            dept  = input("  Department         : ").strip()
            marks_input = input("  Initial marks (0-100): ").strip()
            marks = float(marks_input)
            cur.execute(
                "INSERT INTO students (name, department, marks, user_id, enrolled_at) "
                "VALUES (%s, %s, %s, %s, %s)",
                (name, dept, marks, new_uid, datetime.datetime.now())
            )
            conn.commit()
            log_audit("CREATE_USER", f"username={username} role=student + student record created")
        else:
            log_audit("CREATE_USER", f"username={username} role={role}")

        cur.close()
        conn.close()
        print(f"  [✓] User '{username}' created with role '{role}'.")
    except ValueError:
        print("  [!] Invalid marks input.")
    except mysql.connector.IntegrityError:
        print("  [!] Username already exists.")
    except mysql.connector.Error as e:
        print(f"  [ERROR] Create user failed: {e}")

def list_users():
    """List all users — never display password hashes."""
    print_header("All User Accounts")
    try:
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute(
            "SELECT id, username, role, is_active, created_at "
            "FROM users ORDER BY id"
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
        active_label = {1: "Active", 0: "Disabled"}
        display = [(r[0], r[1], r[2], active_label.get(r[3], str(r[3])), r[4]) for r in rows]
        print_table(["ID", "Username", "Role", "Status", "Created At"], display)
    except mysql.connector.Error as e:
        print(f"  [ERROR] List users failed: {e}")

def toggle_user():
    """Toggle a user's is_active status to disable or re-enable their account."""
    print_header("Toggle User Status")
    try:
        uid = int(input("  User ID to toggle : ").strip())
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        # Flip the bit
        cur.execute(
            "UPDATE users SET is_active = 1 - is_active WHERE id = %s",
            (uid,)
        )
        if cur.rowcount == 0:
            print(f"  [!] No user found with ID {uid}.")
        else:
            conn.commit()
            # Fetch new status to confirm
            cur.execute("SELECT username, is_active FROM users WHERE id = %s", (uid,))
            row = cur.fetchone()
            status = "Active" if row[1] else "Disabled"
            log_audit("TOGGLE_USER", f"user_id={uid} username={row[0]} new_status={status}")
            print(f"  [✓] User '{row[0]}' is now {status}.")
        cur.close()
        conn.close()
    except ValueError:
        print("  [!] Invalid ID.")
    except mysql.connector.Error as e:
        print(f"  [ERROR] Toggle user failed: {e}")

def create_mysql_users():
    """
    Create MySQL application users spa_admin, spa_faculty, spa_student
    with role-appropriate GRANT permissions.
    """
    print_header("Create MySQL Application Users")
    print("  This will create 3 MySQL app-level users with GRANTs.")
    confirm = input("  Proceed? (yes/no) : ").strip().lower()
    if confirm != "yes":
        print("  Cancelled.")
        return

    try:
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()

        db = DB_CONFIG["database"]

        statements = [
            # Admin — full access
            f"CREATE USER IF NOT EXISTS 'spa_admin'@'localhost' IDENTIFIED BY 'AdminPass@123'",
            f"GRANT ALL PRIVILEGES ON {db}.* TO 'spa_admin'@'localhost'",

            # Faculty — SELECT, INSERT, UPDATE but no DELETE and no user management
            f"CREATE USER IF NOT EXISTS 'spa_faculty'@'localhost' IDENTIFIED BY 'FacultyPass@123'",
            f"GRANT SELECT, INSERT, UPDATE ON {db}.students TO 'spa_faculty'@'localhost'",
            f"GRANT SELECT, INSERT         ON {db}.audit_log TO 'spa_faculty'@'localhost'",
            f"GRANT SELECT                 ON {db}.users    TO 'spa_faculty'@'localhost'",

            # Student — SELECT only on students and users (own record via app logic)
            f"CREATE USER IF NOT EXISTS 'spa_student'@'localhost' IDENTIFIED BY 'StudentPass@123'",
            f"GRANT SELECT ON {db}.students  TO 'spa_student'@'localhost'",
            f"GRANT SELECT ON {db}.users     TO 'spa_student'@'localhost'",
            f"GRANT INSERT ON {db}.audit_log TO 'spa_student'@'localhost'",

            "FLUSH PRIVILEGES",
        ]

        for stmt in statements:
            try:
                cur.execute(stmt)
                print(f"  OK : {stmt[:70]}...")
            except mysql.connector.Error as e:
                print(f"  [!] Skipped: {e}")

        cur.close()
        conn.close()
        log_audit("CREATE_MYSQL_USERS", "spa_admin, spa_faculty, spa_student created/updated")
        print("\n  [✓] MySQL application users configured.")
        print("  Passwords: AdminPass@123 / FacultyPass@123 / StudentPass@123")
        print("  (Change these in production!)")
    except mysql.connector.Error as e:
        print(f"  [ERROR] MySQL user creation failed: {e}")

def view_audit_log():
    """Show the 20 most recent audit log entries in tabular format."""
    print_header("Audit Log (last 20 entries)")
    try:
        conn = get_connection()
        if not conn:
            return
        cur = conn.cursor()
        cur.execute("""
            SELECT a.id, u.username, a.action, a.details, a.timestamp
            FROM audit_log a
            LEFT JOIN users u ON a.user_id = u.id
            ORDER BY a.timestamp DESC
            LIMIT 20
        """)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        print_table(["ID", "User", "Action", "Details", "Timestamp"], rows)
    except mysql.connector.Error as e:
        print(f"  [ERROR] Audit log query failed: {e}")

# ── MENUS ────────────────────────────────────────────────────────────────────

def menu_admin():
    """Full-access menu for Admin role."""
    options = {
        "1":  ("Dashboard",                  dashboard),
        "2":  ("View All Students",           view_students),
        "3":  ("Add Student",                 add_student),
        "4":  ("Update Student",              update_student),
        "5":  ("Delete Student",              delete_student),
        "6":  ("Search by Department",        search_by_dept),
        "7":  ("Analytics (dept-wise)",       view_analytics),
        "8":  ("Grade Distribution",          marks_distribution),
        "9":  ("Top 3 Performers",            show_top_performers),
        "10": ("Department Leaderboard",      dept_leaderboard),
        "11": ("Add Bonus Marks",             add_bonus_marks),
        "12": ("Export High Performers CSV",  export_high_performers),
        "13": ("Create / Manage User",        create_user),
        "14": ("List All Users",              list_users),
        "15": ("Toggle User Active Status",   toggle_user),
        "16": ("Create MySQL App Users",      create_mysql_users),
        "17": ("View Audit Log",              view_audit_log),
        "0":  ("Logout",                      None),
    }
    _run_menu("Admin Menu", options)

def menu_faculty():
    """Faculty menu — no delete, no user management."""
    options = {
        "1": ("Dashboard",                  dashboard),
        "2": ("View All Students",          view_students),
        "3": ("Add Student",                add_student),
        "4": ("Update Student",             update_student),
        "5": ("Search by Department",       search_by_dept),
        "6": ("Analytics (dept-wise)",      view_analytics),
        "7": ("Grade Distribution",         marks_distribution),
        "8": ("Top 3 Performers",           show_top_performers),
        "9": ("Department Leaderboard",     dept_leaderboard),
        "10":("Add Bonus Marks",            add_bonus_marks),
        "11":("Export High Performers CSV", export_high_performers),
        "0": ("Logout",                     None),
    }
    _run_menu("Faculty Menu", options)

def menu_student():
    """Student menu — read-only: own record + shared stats."""
    options = {
        "1": ("View My Record",         view_own_record),
        "2": ("Top 3 Performers",       show_top_performers),
        "3": ("Department Leaderboard", dept_leaderboard),
        "0": ("Logout",                 None),
    }
    _run_menu("Student Menu", options)

def _run_menu(title, options):
    """Generic menu loop used by all three role menus."""
    while True:
        print()
        print_header(title)
        for key, (label, _) in options.items():
            print(f"  [{key}] {label}")
        print_separator()
        choice = input("  Choice: ").strip()

        if choice == "0":
            log_audit("LOGOUT")
            print(f"\n  Goodbye, {current_user['username']}!\n")
            break
        elif choice in options:
            print()
            options[choice][1]()
            input("\n  Press Enter to continue...")
        else:
            print("  [!] Invalid option. Try again.")

# ── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    if not login():
        print("  Login failed. Exiting.\n")
        return

    role = current_user["role"]
    if role == "admin":
        menu_admin()
    elif role == "faculty":
        menu_faculty()
    elif role == "student":
        menu_student()
    else:
        print(f"  [!] Unknown role '{role}'. Contact admin.")

if __name__ == "__main__":
    main()
