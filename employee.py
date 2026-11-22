"""Employees: departments, job positions and an org chart.

Both departments and employees refer to themselves (parent department,
manager). The flow defers those fields (`deferred_fields: parent_id`), so
fluvo creates the records first and sets the links in a second pass: the
files need no special order.
"""
from fluvo.lib import mapper
from fluvo.lib.transform import Processor

from common import ORIGIN, out, write_csv
from prefix import DEPARTMENT_PREFIX, EMPLOYEE_PREFIX, JOB_PREFIX

SOURCE = str(ORIGIN / "employee.csv")

department_mapping = {
    "id": mapper.m2o(DEPARTMENT_PREFIX, "Parent Department"),
    "name": mapper.val("Parent Department"),
}
department_mapping = {
    "id": mapper.m2o(DEPARTMENT_PREFIX, "Department"),
    "name": mapper.val("Department"),
    # The parent may come after its child in the file: see deferred_fields
    # in flows.yml.
    "parent_id/id": mapper.m2o(DEPARTMENT_PREFIX, "Parent Department"),
}
job_mapping = {
    "id": mapper.m2o(JOB_PREFIX, "Job"),
    "name": mapper.val("Job"),
}
employee_mapping = {
    "id": mapper.m2o(EMPLOYEE_PREFIX, "Employee No"),
    "name": mapper.concat(" ", "First Name", "Last Name"),
    "job_id/id": mapper.m2o(JOB_PREFIX, "Job"),
    "job_title": mapper.val("Job"),
    "department_id/id": mapper.m2o(DEPARTMENT_PREFIX, "Department"),
    "parent_id/id": mapper.m2o(EMPLOYEE_PREFIX, "Manager No"),
    "work_email": mapper.val("Work Email"),
    # Link the employee to an existing user by login (created by setup.sh).
    "user_id": mapper.val("Login"),
    "image_1920": mapper.binary("Photo", "origin/img/"),
}

employees = Processor(employee_mapping, source_filename=SOURCE)
source = employees.dataframe

departments = Processor(department_mapping, dataframe=source)
departments.process(out("hr.department.csv"), t="set")
write_csv(departments)

jobs = Processor(job_mapping, dataframe=source)
jobs.process(out("hr.job.csv"), t="set")
write_csv(jobs)

employees.process(out("hr.employee.csv"))
write_csv(employees)
