# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import datetime, time

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import Form, tagged

from .common import MON, TUE, TZ, AllocationCommon, utc


@tagged("post_install", "-at_install")
class TestEdgeCases(AllocationCommon):
    """Less common paths: no working schedule, invalid periods, screen
    onchanges and absences that do not touch the allocation."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # An employee with no working schedule, not even the company's
        cls.env.company.resource_calendar_id = False
        cls.emp_no_calendar = cls.env["hr.employee"].create(
            {
                "name": "No Schedule",
                "allocation_eligible": True,
                "resource_calendar_id": False,
            }
        )

    def _public_holiday(self, day):
        return self.env["resource.calendar.leaves"].create(
            {
                "name": "Holiday",
                "calendar_id": self.calendar.id,
                "date_from": datetime.combine(day, time(3, 0)),
                "date_to": datetime.combine(day, time(23, 0)),
            }
        )

    # Employee schedule and absences

    def test_no_schedule_has_no_shift(self):
        self.assertIsNone(
            self.emp_no_calendar._get_shift_interval(MON, self.shift_morning)
        )

    def test_no_schedule_has_no_absences(self):
        employees = self.emp_no_calendar | self.emp_a
        absences = employees._get_absence_intervals(
            utc(MON, "00:00"), utc(MON, "23:59")
        )
        self.assertEqual(absences[self.emp_no_calendar.id], [])
        self.assertEqual(
            self.env["hr.employee"]._get_absence_intervals(
                utc(MON, "00:00"), utc(MON, "23:59")
            ),
            {},
        )

    def test_break_is_not_a_shift(self):
        calendar = self.env["resource.calendar"].create(
            {
                "name": "With break",
                "tz": TZ,
                "attendance_ids": [
                    Command.create(
                        {
                            "name": name,
                            "dayofweek": "0",
                            "hour_from": hour_from,
                            "hour_to": hour_to,
                            "day_period": period,
                        }
                    )
                    for name, hour_from, hour_to, period in (
                        ("Morning", 8.0, 12.0, "morning"),
                        ("Break", 12.0, 13.0, "lunch"),
                        ("Afternoon", 13.0, 17.0, "afternoon"),
                    )
                ],
            }
        )
        intervals = self.env["hr.employee"]._get_calendar_shift_intervals(
            calendar, MON, MON, TZ
        )
        self.assertEqual(set(intervals), {(MON, "morning"), (MON, "afternoon")})

    def test_same_absence_twice_counts_once(self):
        for _i in range(2):
            self.env["resource.calendar.leaves"].create(
                {
                    "name": "Time off",
                    "calendar_id": self.calendar.id,
                    "resource_id": self.emp_a.resource_id.id,
                    "date_from": utc(MON, "08:00"),
                    "date_to": utc(MON, "17:00"),
                }
            )
        absences = self.emp_a._get_absence_intervals(
            utc(MON, "00:00"), utc(MON, "23:59")
        )
        self.assertEqual(
            [label for _start, _end, label in absences[self.emp_a.id]], ["leave"]
        )

    def test_absent_for_several_reasons(self):
        status = self.env["hr.employee"]._get_availability_status(
            {"work_shifts": [1], "free_shifts": [], "allocated_shifts": []},
            ["Time off", "Public holiday"],
            {"leave", "public_holiday"},
            {"leave": "Time off", "public_holiday": "Public holiday"},
        )
        self.assertEqual(status, ("absent", "Time off; Public holiday"))

    def test_team_member_count(self):
        team = self.env["project.allocation.team"].create(
            {
                "name": "Team A",
                "member_ids": [Command.set((self.emp_a | self.emp_b).ids)],
            }
        )
        empty = self.env["project.allocation.team"].create({"name": "Team B"})
        self.assertEqual(team.member_count, 2)
        self.assertEqual(empty.member_count, 0)

    # Allocations

    def test_allocation_without_shift_has_no_dates(self):
        allocation = self.env["project.task.allocation"].new(
            {"employee_id": self.emp_a.id, "allocation_date": MON}
        )
        self.assertFalse(allocation.date_start)
        self.assertFalse(allocation.date_end)
        self.assertEqual(allocation.duration_hours, 0.0)
        self.assertFalse(allocation.warning_message)

    def test_warning_only_for_absences_that_touch_it(self):
        self._public_holiday(TUE)
        monday = self._alloc(self.emp_a, MON, self.shift_morning)
        tuesday = self._alloc(self.emp_a, TUE, self.shift_morning)
        (monday | tuesday)._compute_warning_message()
        self.assertFalse(monday.warning_message)
        self.assertIn("a public holiday", tuesday.warning_message)

    def test_create_from_the_timeline(self):
        allocation = self.env["project.task.allocation"].create(
            {
                "employee_id": self.emp_a.id,
                "task_id": self.task_1.id,
                "shift_id": self.shift_morning.id,
                "date_start": utc(TUE, "08:00"),
            }
        )
        self.assertEqual(allocation.allocation_date, TUE)

    def test_resize_with_another_change(self):
        allocation = self._alloc(self.emp_a, MON, self.shift_morning)
        allocation.write(
            {"date_end": utc(MON, "18:00"), "shift_id": self.shift_afternoon.id}
        )
        self.assertEqual(allocation.shift_id, self.shift_afternoon)
        self.assertEqual(allocation.date_end, utc(MON, "17:00"))

    # Available in Period

    def test_availability_invalid_period_has_no_lines(self):
        wizard = self.env["project.allocation.availability.wizard"].create(
            {"date_from": TUE, "date_to": MON}
        )
        self.assertFalse(wizard.line_ids)

    def test_availability_rebuilds_on_write(self):
        wizard = self.env["project.allocation.availability.wizard"].create(
            {"date_from": MON, "date_to": MON}
        )
        self._alloc(self.emp_a, TUE, self.shift_morning)
        self._alloc(self.emp_a, TUE, self.shift_afternoon)
        wizard.write({"date_from": TUE, "date_to": TUE})
        line = wizard.line_ids.filtered(lambda line: line.employee_id == self.emp_a)
        self.assertEqual(line.status, "allocated")

    def test_availability_same_inputs_keep_lines(self):
        wizard = self.env["project.allocation.availability.wizard"].create(
            {"date_from": MON, "date_to": MON}
        )
        lines = wizard.line_ids
        wizard._onchange_line_inputs()
        self.assertEqual(wizard.line_ids, lines)

    def test_availability_allocate_needs_a_selection(self):
        wizard = self.env["project.allocation.availability.wizard"].create(
            {"date_from": MON, "date_to": MON}
        )
        with self.assertRaises(UserError):
            wizard.action_allocate()

    def test_availability_form_selection(self):
        form = Form(self.env["project.allocation.availability.wizard"])
        form.date_from = MON
        form.date_to = MON
        self.assertTrue(len(form.line_ids))
        with form.line_ids.edit(0) as line:
            line.selected = True
            selected = line.employee_id
        self.assertEqual(form.selected_employee_ids[:], selected)

    # Substitute

    def test_substitute_needs_a_single_allocation(self):
        allocations = self._alloc(self.emp_a, MON, self.shift_morning) | self._alloc(
            self.emp_b, MON, self.shift_morning
        )
        Wizard = self.env["project.task.allocation.substitute.wizard"].with_context(
            active_model="project.task.allocation", active_ids=allocations.ids
        )
        with self.assertRaises(UserError):
            Wizard.default_get(["allocation_id"])

    def test_substitute_without_substitute_or_allocation(self):
        Wizard = self.env["project.task.allocation.substitute.wizard"]
        wizard = Wizard.create(
            {"allocation_id": self._alloc(self.emp_a, MON, self.shift_morning).id}
        )
        self.assertFalse(wizard.substitute_conflict_ids)
        self.assertFalse(Wizard.new({}).line_ids)

    # Allocate People

    def _task_wizard(self, **vals):
        return (
            self.env["project.task.allocation.wizard"]
            .with_context(default_task_id=self.task_1.id)
            .create(dict({"date_from": MON, "date_to": MON}, **vals))
        )

    def test_task_wizard_invalid_period_has_no_lines(self):
        self.assertFalse(self._task_wizard(date_from=TUE, date_to=MON).line_ids)

    def test_task_wizard_team_members_only(self):
        team = self.env["project.allocation.team"].create(
            {"name": "Team A", "member_ids": [Command.link(self.emp_a.id)]}
        )
        wizard = self._task_wizard(team_id=team.id, team_members_only=True)
        self.assertEqual(wizard.line_ids.employee_id, self.emp_a)

    def test_task_wizard_same_inputs_keep_lines(self):
        wizard = self._task_wizard()
        lines = wizard.line_ids
        wizard._onchange_line_inputs()
        self.assertEqual(wizard.line_ids, lines)

    def test_task_wizard_skips_employee_without_schedule(self):
        wizard = self._task_wizard()
        vals_list, conflicts = wizard._prepare_allocation_vals(self.emp_no_calendar)
        self.assertEqual((vals_list, conflicts), ([], []))

    def test_task_wizard_form(self):
        form = Form(
            self.env["project.task.allocation.wizard"].with_context(
                default_task_id=self.task_1.id
            )
        )
        form.date_from = TUE
        form.date_to = TUE

        def select_emp_a(selected):
            for index in range(len(form.line_ids)):
                with form.line_ids.edit(index) as line:
                    if line.employee_id == self.emp_a:
                        line.selected = selected

        select_emp_a(True)
        self.assertIn(self.emp_a, form.selected_employee_ids[:])
        select_emp_a(False)
        self.assertNotIn(self.emp_a, form.selected_employee_ids[:])
