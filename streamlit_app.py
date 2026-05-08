import streamlit as st
import time
from pathlib import Path

from enrollment_starter import (
    AVAILABLE_COURSE_KEYS,
    CURRENT_STUDENT,
    DB_PATH,
    SAMPLE_ENROLLMENTS,
    EnrollmentDatabase,
    EnrollmentService,
)


st.set_page_config("Enrollment App", layout="centered")


# session state
if "page" not in st.session_state:
    st.session_state["page"] = "dashboard"

if "selected_class" not in st.session_state:
    st.session_state["selected_class"] = None

if "role" not in st.session_state:
    st.session_state["role"] = "student"

if "message" not in st.session_state:
    st.session_state["message"] = ""

if "message_type" not in st.session_state:
    st.session_state["message_type"] = ""


# build database and service (set up data on first run)
database = EnrollmentDatabase(DB_PATH)
database.create_tables()
database.seed_courses(AVAILABLE_COURSE_KEYS)
database.seed_enrollments(SAMPLE_ENROLLMENTS)
service = EnrollmentService(database)


# role check
if st.session_state["role"] != "student":
    st.error("This app is only for students.")
    st.stop()


# dashboard page
if st.session_state["page"] == "dashboard":
    user_id = CURRENT_STUDENT["user_id"]
    email = CURRENT_STUDENT["email"]
    name = CURRENT_STUDENT["name"]

    st.title("My Classes")
    st.caption(f"Logged in as {name}")

    # show message if there is one
    if st.session_state["message"]:
        if st.session_state["message_type"] == "success":
            st.success(st.session_state["message"])
        elif st.session_state["message_type"] == "error":
            st.error(st.session_state["message"])
        elif st.session_state["message_type"] == "warning":
            st.warning(st.session_state["message"])
        # clear after showing
        st.session_state["message"] = ""
        st.session_state["message_type"] = ""

    # list of enrolled classes
    enrolled = service.get_dashboard(user_id)

    if len(enrolled) == 0:
        st.warning("You are not enrolled in any classes yet.")
    else:
        for course in enrolled:
            with st.container(border=True):
                col1, col2 = st.columns([3, 2])

                with col1:
                    st.subheader(course["course_name"])
                    st.caption(f"{course['course_id']} - {course['instructor']}")

                with col2:
                    if st.button("Go to Class",
                                 key=f"go_{course['course_id']}",
                                 use_container_width=True):
                        st.session_state["selected_class"] = course
                        st.session_state["page"] = "class"
                        st.rerun()

                    if st.button("Unenroll",
                                 key=f"unenroll_{course['course_id']}",
                                 use_container_width=True):
                        service.soft_unenroll(user_id, course["course_id"])
                        st.session_state["message"] = f"Unenrolled from {course['course_name']}."
                        st.session_state["message_type"] = "success"
                        st.rerun()

    st.divider()

    # enroll with key
    st.subheader("Enroll with a key")
    with st.container(border=True):
        key_input = st.text_input("Enrollment key",
                                  key="key_input",
                                  placeholder="ex. WEB220-SPRING")

        if st.button("Enroll",
                     key="enroll_btn",
                     type="primary",
                     use_container_width=True):
            if not key_input.strip():
                st.session_state["message"] = "Please enter a key."
                st.session_state["message_type"] = "warning"
                st.rerun()
            else:
                with st.spinner("Enrolling..."):
                    time.sleep(1)
                    result = service.enroll_with_key(user_id, email, key_input)

                    if result is None:
                        st.session_state["message"] = f"'{key_input}' is not a valid enrollment key."
                        st.session_state["message_type"] = "error"
                        st.rerun()
                    else:
                        course = service.find_course_by_key(key_input)
                        st.session_state["message"] = f"Enrolled in {course['course_name']}."
                        st.session_state["message_type"] = "success"
                        st.session_state["selected_class"] = course
                        st.session_state["page"] = "class"
                        st.rerun()


# class page
elif st.session_state["page"] == "class":
    course = st.session_state["selected_class"]

    if course is None:
        st.session_state["page"] = "dashboard"
        st.rerun()

    st.title(course["course_name"])
    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        st.metric("Course ID", course["course_id"])
    with col2:
        st.metric("Instructor", course["instructor"])

    # find this class in the student's history to show enrolled date
    history = service.get_history(CURRENT_STUDENT["user_id"])
    for record in history:
        if record["course_id"] == course["course_id"]:
            st.caption(f"Enrolled at: {record['enrolled_at']} | Status: {record['status']}")
            break

    st.divider()

    if st.button("Back to Dashboard",
                 key="back_btn",
                 type="primary",
                 use_container_width=True):
        st.session_state["page"] = "dashboard"
        st.session_state["selected_class"] = None
        st.rerun()