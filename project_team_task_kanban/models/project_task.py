# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from collections import defaultdict

from odoo import api, fields, models

TEAM_PERIODS = [
    ("inbox", "Inbox"),
    ("today", "Today"),
    ("week", "This Week"),
    ("month", "This Month"),
    ("later", "Later"),
    ("done", "Done"),
    ("canceled", "Canceled"),
]
PERIOD_ORDER = {period: index for index, (period, _) in enumerate(TEAM_PERIODS)}


class ProjectTask(models.Model):
    _inherit = "project.task"

    team_personal_stage_ids = fields.One2many(
        "project.task.stage.personal",
        "task_id",
        groups="project.group_project_manager",
    )
    team_period = fields.Selection(
        TEAM_PERIODS,
        compute="_compute_team_period",
        store=True,
        index=True,
        group_expand="_expand_team_period",
        groups="project.group_project_manager",
        help="Earliest personal stage of the task's assignees, in planning order.",
    )

    team_assignee_names = fields.Char(
        string="Assignee Names",
        compute="_compute_team_assignee_names",
        groups="project.group_project_manager",
    )

    @api.depends("user_ids.name")
    def _compute_team_assignee_names(self):
        for task in self:
            task.team_assignee_names = ", ".join(task.user_ids.mapped("name"))

    @api.model
    def _team_period_by_stage_name(self):
        # Personal stages are created with a translated name for each owner.
        period_by_name = {"cancelado": "canceled", "cancelada": "canceled"}
        for lang, _name in self.env["res.lang"].get_installed():
            stages = self.with_context(
                lang=lang
            )._get_default_personal_stage_create_vals(False)
            for (period, _label), stage in zip(TEAM_PERIODS, stages):
                period_by_name[stage["name"].strip().casefold()] = period
        period_by_name.update(
            (label.casefold(), period) for period, label in TEAM_PERIODS
        )
        return period_by_name

    @api.depends("user_ids", "team_personal_stage_ids.stage_id.name")
    def _compute_team_period(self):
        period_by_name = self._team_period_by_stage_name()
        personal_stages = self.env["project.task.stage.personal"].search(
            [("task_id", "in", self.ids)]
        )
        periods_by_task = defaultdict(list)
        for personal_stage in personal_stages:
            name = personal_stage.stage_id.with_context(lang="en_US").name or ""
            period = period_by_name.get(name.strip().casefold(), "inbox")
            periods_by_task[personal_stage.task_id.id].append(period)

        for task in self:
            task.team_period = min(
                periods_by_task[task.id], key=PERIOD_ORDER.get, default="inbox"
            )

    @api.model
    def _expand_team_period(self, periods, domain, order):
        return list(PERIOD_ORDER)

    @api.model
    def read_group(
        self, domain, fields, groupby, offset=0, limit=None, orderby=False, lazy=True
    ):
        groups = super().read_group(
            domain,
            fields,
            groupby,
            offset=offset,
            limit=limit,
            orderby=orderby,
            lazy=lazy,
        )
        groupby = [groupby] if isinstance(groupby, str) else groupby
        if groupby and groupby[0] == "team_period":
            for group in groups:
                group["__fold"] = group["team_period"] in ("done", "canceled")
        return groups
