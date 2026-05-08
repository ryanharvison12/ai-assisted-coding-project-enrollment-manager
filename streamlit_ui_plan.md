# Streamlit UI Plan — Student Enrollment App

## App Goal
A student-facing enrollment tool. Two pages: dashboard and class page.
Student is already logged in as the seeded user (Maya Patel, u100).

## Assumptions
- Use seeded CURRENT_STUDENT from enrollment_starter.py
- Role check: only "student" role can use the app
- No login, registration, or password handling

## Backend Structure (from Session 1)
- enrollment_starter.py
- EnrollmentDatabase: SQLite I/O
- EnrollmentService: business rules (used by UI)
- SnapshotExporter: JSON output

## Session State
- page: "dashboard" or "class"
- selected_class: dict for the class on page 2
- role: "student"
- message: feedback string, cleared after display
- message_type: "success", "error", or "warning"

## Page 1: Dashboard
- st.title "My Classes"
- st.caption "Logged in as Maya Patel"
- One st.container per enrolled class with st.columns:
  - Left: course name, instructor
  - Right: "Go to Class" and "Unenroll" buttons
- st.divider
- st.text_input for enrollment key + st.button "Enroll"
- st.success / st.warning / st.error from session state

## Page 2: Class Page
- st.title with course name
- st.metric for course ID
- st.metric for instructor
- st.caption with enrolled date
- "Back to Dashboard" button

## Actions
- Valid key → enroll, message, go to class page
- Invalid key → error message, stay on dashboard
- Go to Class → switch page
- Unenroll → soft_unenroll, message, refresh dashboard