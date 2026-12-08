# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Project Crew Allocation",
    "summary": "Allocate field employees to tasks by day and shift, "
    "with availability and a timeline per person",
    "version": "18.0.1.0.0",
    "category": "Services/Project",
    "author": "Escodoo",
    "maintainers": ["DenerWilliam"],
    "website": "https://github.com/Escodoo/project-addons",
    "license": "AGPL-3",
    "development_status": "Beta",
    "depends": [
        "project",
        "hr",
        "resource",
        "hr_holidays",
        # web_timeline vem do repo OCA/web (branch 18.0), que precisa
        # estar listado em odoo/custom/src/repos.yaml (e em addons.yaml) do projeto.
        "web_timeline",
    ],
    "data": [
        "security/allocation_security.xml",
        "security/ir.model.access.csv",
        "data/allocation_shift_data.xml",
        "views/project_task_allocation_views.xml",
        "views/res_config_settings_views.xml",
        "views/project_allocation_shift_views.xml",
        "views/project_allocation_team_views.xml",
        "views/hr_employee_views.xml",
        "views/project_task_views.xml",
        "wizards/task_allocation_wizard_views.xml",
        "wizards/allocation_availability_wizard_views.xml",
        "wizards/allocation_substitute_wizard_views.xml",
        "views/menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "project_crew_allocation/static/src/scss/allocation_timeline.scss",
            "project_crew_allocation/static/src/js/timeline_locale.esm.js",
        ],
    },
    "installable": True,
}
