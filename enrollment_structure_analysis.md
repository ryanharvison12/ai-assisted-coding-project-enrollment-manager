# Enrollment Backend — Structural Analysis

## My Method Map

- get_student_summary is the only function that's actually just service
- Most "DB" functions also do service stuff. get_course_by_key
  normalizes the key, get_student_enrollments hardcodes the status
  filter, enroll_with_key validates email
- export_database_snapshot is doing 3 things at once
- I think I need a DB class, a service class, and something separate
  for the JSON export

## Structural Issues

| Issue | Where it shows up | Why it's a problem |
|---|---|---|
| Validation inside DB functions | get_course_by_key, enroll_with_key check inputs before SQL | Same checks have to be duplicated for every new caller |
| Key normalization in DB code | get_course_by_key does .strip().upper() | That's a business rule, shouldn't be in the DB layer |
| Status filter hardcoded in SQL | get_student_enrollments has WHERE status='enrolled' | What the dashboard means is a service decision, not a query thing |
| Soft-unenroll rule hidden | soft_unenroll_student quietly does an UPDATE not a DELETE | Easy for someone to add a real delete and break it |
| enroll_with_key does too much | Validates, looks up, upserts all in one function | Hard to add anything new to it |
| JSON export does 3 things | export_database_snapshot pulls data, builds the dict, writes the file | Changing one part affects all three |

## Review Notes

- Matched my thinking: get_student_summary is the only clean service
  function and the rules need to move out of the DB layer.
- Changed my thinking: didn't think about how get_student_summary
  still depends on the dict shape the DB returns.
- Still unclear: whether the DB should have one method with an optional
  status param or two separate ones. Going with the optional param.