# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command, api, models


def sort_and_sequence(rows):
    """Sort ``(sort_key, values)`` pairs and return the values, each with a
    ``sequence`` that follows that order."""
    rows.sort(key=lambda row: row[0])
    return [dict(vals, sequence=index) for index, (_key, vals) in enumerate(rows)]


class ProjectAllocationWizardMixin(models.AbstractModel):
    """Keeps ``line_ids`` in sync with the inputs of a wizard.

    A wizard using this mixin must:

    - define ``line_ids``, ``line_key`` and ``selected_employee_ids``;
    - set ``_line_input_fields`` to the fields that change the lines;
    - define ``_onchange_line_inputs`` with ``@api.onchange`` over those
      fields, calling ``_onchange_line_inputs_common``;
    - implement ``_get_line_key``, ``_can_build_lines`` and
      ``_prepare_line_vals``;
    - optionally override ``_sync_selected_employees`` to keep a selection
      after the lines are rebuilt.
    """

    _name = "project.allocation.wizard.mixin"
    _description = "Allocation Wizard Mixin"

    _line_input_fields = ()

    @api.model_create_multi
    def create(self, vals_list):
        wizards = super().create(vals_list)
        wizards._rebuild_line_ids()
        return wizards

    def write(self, vals):
        res = super().write(vals)
        if set(self._line_input_fields) & set(vals):
            self._rebuild_line_ids()
        return res

    def _onchange_line_inputs_common(self):
        # Rebuild only when the inputs changed, so a selection toggle is kept
        if self._get_line_key() != self.line_key:
            self._rebuild_line_ids()

    @api.onchange("line_ids")
    def _onchange_selected_employees(self):
        self.selected_employee_ids = [
            Command.set(self.line_ids.filtered("selected").employee_id.ids)
        ]

    def _get_line_key(self):
        raise NotImplementedError

    def _can_build_lines(self):
        raise NotImplementedError

    def _prepare_line_vals(self):
        raise NotImplementedError

    def _sync_selected_employees(self, rows):
        """Hook called after the lines are rebuilt with their values."""
        return

    def _rebuild_line_ids(self):
        for wizard in self:
            wizard.line_key = wizard._get_line_key()
            commands = [Command.clear()]
            rows = []
            if wizard._can_build_lines():
                rows = wizard._prepare_line_vals()
                commands += [Command.create(vals) for vals in rows]
            wizard.line_ids = commands
            wizard._sync_selected_employees(rows)
