# Copyright 2026 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    # Legacy-model bindings cannot be reused by the new ir.access data files.
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['ir.model.data'].search([
        ('module', '=', 'ventor_base'),
        ('model', 'in', ('ir.rule', 'ir.model.access')),
    ]).unlink()

    # Keep converted records owned by this module eligible for the normal Odoo data update.
    # This also lets Odoo remove retired manager rules, Scrap and duplicate permissions
    # left by conversions that split an old rule into several access records.
    legacy_rule_name = (
        r'^stock_(location|picking_type|scrap|warehouse_orderpoint|quant|warehouse|picking|'
        r'picking_batch|move|move_line|quant_package)_rule_stock_(user|manager)(_[0-9]+)?$'
    )
    cr.execute("""
        UPDATE ir_model_data
           SET noupdate = FALSE
         WHERE module = 'ventor_base'
           AND model = 'ir.access'
           AND (name ~ %s OR name ~ '^stock_picking_batch_rule(_[0-9]+)?$')
    """, [legacy_rule_name])
