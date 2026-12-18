# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, new_test_user


class TestTeamTasks(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(
            cls.env, login="team_manager", groups="project.group_project_manager"
        )
        cls.alice = new_test_user(
            cls.env, login="team_alice", groups="project.group_project_user"
        )
        cls.env["res.lang"]._activate_lang("pt_BR")
        cls.bob = new_test_user(
            cls.env, login="team_bob", groups="project.group_project_user", lang="pt_BR"
        )
        cls.project = cls.env["project.project"].create({"name": "Team project"})
        cls.tasks = cls.env["project.task"].with_user(cls.manager)
        cls.task = cls.tasks.create(
            {
                "name": "Shared task",
                "project_id": cls.project.id,
                "user_ids": [Command.set([cls.alice.id, cls.bob.id])],
            }
        )

    def _move_personal_task(self, user, sequence):
        stage = self.env["project.task.type"].search(
            [
                ("user_id", "=", user.id),
                ("sequence", "=", sequence),
            ],
            limit=1,
        )
        self.assertTrue(stage)
        self.task.with_user(user).write({"personal_stage_type_id": stage.id})
        self.env.flush_all()

    def test_consolidated_period_tracks_personal_stages_and_assignments(self):
        self.assertEqual(self.task.team_period, "inbox")
        self._move_personal_task(self.alice, 2)
        self._move_personal_task(self.bob, 3)
        self.assertEqual(self.task.team_period, "today")
        self._move_personal_task(self.alice, 6)
        self.assertEqual(self.task.team_period, "week")
        self.task.write({"user_ids": [Command.unlink(self.bob.id)]})
        self.assertEqual(self.task.team_period, "done")
        self.task.write({"user_ids": [Command.clear()]})
        self.assertEqual(self.task.team_period, "inbox")
        self.task.write({"user_ids": [Command.link(self.bob.id)]})
        self._move_personal_task(self.bob, 5)
        self.assertEqual(self.task.team_period, "later")

    def test_team_groups_filters_and_access(self):
        self._move_personal_task(self.alice, 6)
        self._move_personal_task(self.bob, 7)
        self.assertEqual(self.task.team_period, "done")
        groups = self.tasks.read_group(
            [("id", "=", self.task.id)], ["team_period"], ["team_period"]
        )
        self.assertEqual(
            [group["team_period"] for group in groups],
            ["inbox", "today", "week", "month", "later", "done", "canceled"],
        )
        self.assertEqual(
            [group["team_period"] for group in groups if group["__fold"]],
            ["done", "canceled"],
        )
        self.assertEqual(sum(group["team_period_count"] for group in groups), 1)
        self.assertIn(self.alice.name, self.task.team_assignee_names)
        self.assertIn(self.bob.name, self.task.team_assignee_names)
        action = self.env.ref("project_team_task_kanban.action_view_team_tasks")
        self.assertNotIn("search_default_my_tasks", action.context)
        self.assertEqual(
            self.tasks.search(
                [
                    ("id", "=", self.task.id),
                    ("team_period", "=", "done"),
                    ("user_ids", "in", self.alice.ids),
                    ("project_id", "=", self.project.id),
                ]
            ),
            self.task,
        )
        with self.assertRaises(AccessError):
            self.task.with_user(self.alice).read(["team_period"])
