"""
Module 8 Student Enrollment backend.

Refactored from the procedural starter into three classes:
    - EnrollmentDatabase: SQLite I/O only
    - EnrollmentService: business rules (key normalization, validation,
      dashboard meaning, summary, soft unenroll)
    - SnapshotExporter: builds and writes the JSON snapshot

Run with:
    python enrollment_starter.py
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Optional


# Constants and config

DB_PATH = Path(__file__).with_name("student_enrollment_practice.db")
SNAPSHOT_PATH = Path(__file__).with_name("student_enrollment_snapshot.json")

STATUS_ENROLLED = "enrolled"
STATUS_UNENROLLED = "unenrolled"

CURRENT_STUDENT = {
    "user_id": "u100",
    "name": "Maya Patel",
    "email": "maya.patel@example.edu",
}

AVAILABLE_COURSE_KEYS = [
    {
        "course_id": "MISY350",
        "course_name": "Python for Business Analytics",
        "instructor": "Dr. Rivera",
        "enrollment_key": "MISY350-SPRING",
    },
    {
        "course_id": "DATA210",
        "course_name": "Data Storytelling",
        "instructor": "Prof. Morgan",
        "enrollment_key": "DATA210-SPRING",
    },
    {
        "course_id": "WEB220",
        "course_name": "Web Apps With Streamlit",
        "instructor": "Dr. Chen",
        "enrollment_key": "WEB220-SPRING",
    },
]

SAMPLE_ENROLLMENTS = [
    ("u100", "maya.patel@example.edu", "MISY350", STATUS_ENROLLED),
    ("u100", "maya.patel@example.edu", "DATA210", STATUS_UNENROLLED),
    ("u101", "alex@example.edu", "MISY350", STATUS_ENROLLED),
    ("u102", "blair@example.edu", "WEB220", STATUS_ENROLLED),
]


# Database layer

class EnrollmentDatabase:
    """SQLite operations only. No business rules."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def _rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
        return [dict(row) for row in rows]

    def create_tables(self) -> None:
        """Create the courses and enrollments tables if missing."""
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS courses (
                    course_id TEXT PRIMARY KEY,
                    course_name TEXT NOT NULL,
                    instructor TEXT NOT NULL,
                    enrollment_key TEXT NOT NULL UNIQUE
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS enrollments (
                    enrollment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    email TEXT NOT NULL,
                    course_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'enrolled',
                    enrolled_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, course_id),
                    FOREIGN KEY(course_id) REFERENCES courses(course_id)
                )
                """
            )

    def seed_courses(self, courses: list[dict[str, Any]]) -> None:
        """Insert course rows, ignoring duplicates."""
        with self._connect() as connection:
            connection.executemany(
                """
                INSERT OR IGNORE INTO courses (
                    course_id, course_name, instructor, enrollment_key
                )
                VALUES (?, ?, ?, ?)
                """,
                [
                    (
                        course["course_id"],
                        course["course_name"],
                        course["instructor"],
                        course["enrollment_key"],
                    )
                    for course in courses
                ],
            )

    def seed_enrollments(self, enrollments: list[tuple]) -> None:
        """Insert enrollment rows, ignoring duplicates."""
        with self._connect() as connection:
            connection.executemany(
                """
                INSERT OR IGNORE INTO enrollments (
                    user_id, email, course_id, status
                )
                VALUES (?, ?, ?, ?)
                """,
                enrollments,
            )

    def fetch_all_courses(self) -> list[dict[str, Any]]:
        """Return every course row, ordered by course_id."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT course_id, course_name, instructor, enrollment_key
                FROM courses
                ORDER BY course_id
                """
            ).fetchall()

        return self._rows_to_dicts(rows)

    def fetch_course_by_key(
        self,
        enrollment_key: str,
    ) -> Optional[dict[str, Any]]:
        """Return one course matching the exact enrollment key, or None."""
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT course_id, course_name, instructor, enrollment_key
                FROM courses
                WHERE enrollment_key = ?
                """,
                (enrollment_key,),
            ).fetchone()

        return dict(row) if row else None

    def fetch_enrollments_for_user(
        self,
        user_id: str,
        status: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Return enrollment rows for one student, joined with course data."""
        query = """
            SELECT
                e.enrollment_id,
                e.user_id,
                e.email,
                e.course_id,
                c.course_name,
                c.instructor,
                e.status,
                e.enrolled_at
            FROM enrollments e
            JOIN courses c ON c.course_id = e.course_id
            WHERE e.user_id = ?
        """
        params: list[Any] = [user_id]

        if status is not None:
            query += " AND e.status = ?"
            params.append(status)

        query += " ORDER BY c.course_id"

        with self._connect() as connection:
            rows = connection.execute(query, tuple(params)).fetchall()

        return self._rows_to_dicts(rows)

    def fetch_enrollment_record(
        self,
        user_id: str,
        course_id: str,
    ) -> Optional[dict[str, Any]]:
        """Return one student's record for one course, or None."""
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT enrollment_id, user_id, email, course_id, status, enrolled_at
                FROM enrollments
                WHERE user_id = ? AND course_id = ?
                """,
                (user_id, course_id),
            ).fetchone()

        return dict(row) if row else None

    def upsert_enrollment(
        self,
        user_id: str,
        email: str,
        course_id: str,
        status: str,
    ) -> None:
        """Insert a new enrollment or refresh an existing one."""
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO enrollments (user_id, email, course_id, status)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, course_id)
                DO UPDATE SET
                    email = excluded.email,
                    status = excluded.status,
                    enrolled_at = CURRENT_TIMESTAMP
                """,
                (user_id, email, course_id, status),
            )

    def update_enrollment_status(
        self,
        user_id: str,
        course_id: str,
        status: str,
    ) -> bool:
        """Change the status on one enrollment row."""
        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE enrollments
                SET status = ?
                WHERE user_id = ? AND course_id = ?
                """,
                (status, user_id, course_id),
            )

        return cursor.rowcount > 0

    def fetch_all_enrollments(self) -> list[dict[str, Any]]:
        """Return every enrollment record, joined with course data."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    e.enrollment_id,
                    e.user_id,
                    e.email,
                    e.course_id,
                    c.course_name,
                    c.instructor,
                    e.status,
                    e.enrolled_at
                FROM enrollments e
                JOIN courses c ON c.course_id = e.course_id
                ORDER BY e.user_id, e.course_id
                """
            ).fetchall()

        return self._rows_to_dicts(rows)


# Service layer

class EnrollmentService:
    """Business rules for student enrollment."""

    def __init__(self, database: EnrollmentDatabase) -> None:
        self.database = database

    @staticmethod
    def _normalize_key(enrollment_key: str) -> str:
        """Enrollment keys are case-insensitive and ignore spaces."""
        return enrollment_key.strip().upper()

    @staticmethod
    def _is_valid_email(email: str) -> bool:
        return bool(email) and "@" in email

    def list_available_courses(self) -> list[dict[str, Any]]:
        return self.database.fetch_all_courses()

    def find_course_by_key(
        self,
        enrollment_key: str,
    ) -> Optional[dict[str, Any]]:
        """Look up a course by enrollment key after normalizing it."""
        if not enrollment_key:
            return None
        normalized = self._normalize_key(enrollment_key)
        return self.database.fetch_course_by_key(normalized)

    def get_dashboard(self, user_id: str) -> list[dict[str, Any]]:
        """Dashboard = courses where the student is currently enrolled."""
        if not user_id:
            return []
        return self.database.fetch_enrollments_for_user(
            user_id, status=STATUS_ENROLLED
        )

    def get_history(self, user_id: str) -> list[dict[str, Any]]:
        """History = every enrollment record, including unenrolled."""
        if not user_id:
            return []
        return self.database.fetch_enrollments_for_user(user_id)

    def enroll_with_key(
        self,
        user_id: str,
        email: str,
        enrollment_key: str,
    ) -> Optional[dict[str, Any]]:
        """Enroll or reactivate a student using a course enrollment key."""
        if not user_id or not self._is_valid_email(email):
            return None

        course = self.find_course_by_key(enrollment_key)
        if not course:
            return None

        self.database.upsert_enrollment(
            user_id=user_id,
            email=email,
            course_id=course["course_id"],
            status=STATUS_ENROLLED,
        )
        return self.database.fetch_enrollment_record(
            user_id, course["course_id"]
        )

    def soft_unenroll(self, user_id: str, course_id: str) -> bool:
        """Soft-unenroll = flip status to 'unenrolled'. Never delete a row."""
        if not user_id or not course_id:
            return False
        return self.database.update_enrollment_status(
            user_id=user_id,
            course_id=course_id,
            status=STATUS_UNENROLLED,
        )

    def get_summary(self, user_id: str) -> dict[str, int]:
        """Total, enrolled, and unenrolled counts for one student."""
        summary = {
            "total_records": 0,
            STATUS_ENROLLED: 0,
            STATUS_UNENROLLED: 0,
        }

        for record in self.get_history(user_id):
            summary["total_records"] += 1
            status = record["status"]
            if status in summary:
                summary[status] += 1

        return summary


# Snapshot export

class SnapshotExporter:
    """Builds and writes a JSON snapshot of seeded database content."""

    def __init__(
        self,
        database: EnrollmentDatabase,
        snapshot_path: Path,
        current_student: dict[str, Any],
    ) -> None:
        self.database = database
        self.snapshot_path = snapshot_path
        self.current_student = current_student

    def _build_snapshot(self) -> dict[str, Any]:
        return {
            "current_student": self.current_student,
            "available_course_keys": self.database.fetch_all_courses(),
            "enrollment_table": self.database.fetch_all_enrollments(),
        }

    def export(self) -> Path:
        """Write the snapshot JSON file. Returns the path written."""
        snapshot = self._build_snapshot()
        self.snapshot_path.write_text(
            json.dumps(snapshot, indent=2),
            encoding="utf-8",
        )
        return self.snapshot_path


# Runner

def main() -> None:
    """Wire the three classes together and run the demo flow."""
    database = EnrollmentDatabase(DB_PATH)
    database.create_tables()
    database.seed_courses(AVAILABLE_COURSE_KEYS)
    database.seed_enrollments(SAMPLE_ENROLLMENTS)

    service = EnrollmentService(database)
    exporter = SnapshotExporter(database, SNAPSHOT_PATH, CURRENT_STUDENT)

    user_id = CURRENT_STUDENT["user_id"]
    email = CURRENT_STUDENT["email"]

    print("Current student:")
    print(CURRENT_STUDENT)

    print("\nAvailable enrollment keys:")
    print(service.list_available_courses())

    print("\nInitial enrolled classes:")
    print(service.get_dashboard(user_id))

    print("\nStudent enters key DATA210-SPRING:")
    print(service.enroll_with_key(user_id, email, "DATA210-SPRING"))

    print("\nUpdated enrolled classes:")
    print(service.get_dashboard(user_id))

    print("\nStudent summary:")
    print(service.get_summary(user_id))

    snapshot_path = exporter.export()
    print(f"\nDatabase snapshot written to: {snapshot_path}")


if __name__ == "__main__":
    main()
    