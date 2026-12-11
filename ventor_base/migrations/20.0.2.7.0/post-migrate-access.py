# Copyright 2026 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import SUPERUSER_ID, api
from odoo.addons.ventor_base import _enable_stock_picking_batch
from odoo.tools.sql import table_exists


def migrate(cr, version):
    if not version.startswith('19.'):
        return

    env = api.Environment(cr, SUPERUSER_ID, {})
    _enable_stock_picking_batch(env)

    # The old Provide Access button enabled the native base.group_user read grants.
    # The upgrade service can leave them as legacy rows or already convert them.
    grants = env['res.config.settings']._get_ventor_metadata_grants()
    if not grants:
        return
    model_ids = grants.model_id.ids
    group_id = env.ref('base.group_user').id
    enabled = set(env['ir.access'].search([
        ('model_id', 'in', model_ids),
        ('group_id', '=', group_id),
        ('for_read', '=', True),
        ('domain', 'in', [False, '[]']),
    ]).model_id.ids)

    if table_exists(cr, 'ir_model_access'):
        cr.execute("""
            SELECT model_id
              FROM ir_model_access
             WHERE active AND perm_read
               AND group_id = %s AND model_id = ANY(%s)
        """, (group_id, model_ids))
        enabled.update(model_id for model_id, in cr.fetchall())

    grants.filtered(lambda grant: grant.model_id.id in enabled).active = True
